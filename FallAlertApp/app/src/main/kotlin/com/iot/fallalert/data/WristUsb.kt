package com.iot.fallalert.data

import android.app.PendingIntent
import android.content.*
import android.hardware.usb.*
import android.os.SystemClock
import androidx.core.content.ContextCompat
import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel

// ESP32-C3 built-in USB Serial/JTAG exposes a CDC data interface.
class WristUsb(private val context: Context, private val scope: CoroutineScope) {
  private val manager = context.getSystemService(Context.USB_SERVICE) as UsbManager
  private val permission = "${context.packageName}.USB_PERMISSION"
  private var reader: Job? = null
  private var commands = Channel<String>(8)
  private var waiting: BroadcastReceiver? = null

  fun send(command: String) = reader?.isActive == true && commands.trySend(command).isSuccess

  fun close() {
    waiting?.let { context.unregisterReceiver(it) }
    waiting = null
    reader?.cancel()
    reader = null
    commands.close()
  }

  fun connect(onLine: (String) -> Unit, failed: (String) -> Unit) {
    val previous = reader
    close()
    val device = manager.deviceList.values.firstOrNull {
      it.vendorId == 0x303a && it.productId == 0x1001
    } ?: return failed("Không tìm thấy ESP32-C3. Kiểm tra cáp USB OTG.")
    if (!manager.hasPermission(device)) {
      val receiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
          context.unregisterReceiver(this)
          waiting = null
          if (manager.hasPermission(device)) connect(onLine, failed)
          else failed("Chưa cấp quyền truy cập USB.")
        }
      }
      waiting = receiver
      ContextCompat.registerReceiver(context, receiver, IntentFilter(permission), ContextCompat.RECEIVER_NOT_EXPORTED)
      val token = PendingIntent.getBroadcast(context, 0, Intent(permission).setPackage(context.packageName),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
      manager.requestPermission(device, token)
      return
    }

    val queue = Channel<String>(8)
    commands = queue
    reader = scope.launch {
      previous?.join()
      try {
        withContext(Dispatchers.IO) { read(device, queue, onLine) }
      } catch (cancelled: CancellationException) {
        throw cancelled
      } catch (error: Exception) {
        failed(error.message ?: "Lỗi kết nối USB")
      }
    }
  }

  private suspend fun read(device: UsbDevice, queue: Channel<String>, onLine: (String) -> Unit) {
    val interfaces = (0 until device.interfaceCount).map { device.getInterface(it) }
    val data = interfaces.first { it.interfaceClass == UsbConstants.USB_CLASS_CDC_DATA }
    val endpoints = (0 until data.endpointCount).map { data.getEndpoint(it) }
    val input = endpoints.first { it.direction == UsbConstants.USB_DIR_IN }
    val output = endpoints.first { it.direction == UsbConstants.USB_DIR_OUT }
    val connection = manager.openDevice(device) ?: error("Không thể mở cổng USB.")
    try {
      check(connection.claimInterface(data, true)) { "Cổng USB đang bận." }
      val control = interfaces.first { it.interfaceClass == UsbConstants.USB_CLASS_COMM }
      connection.controlTransfer(0x21, 0x22, 3, control.id, null, 0, 500)
      val buffer = ByteArray(512)
      val line = StringBuilder()
      var lastSample = SystemClock.elapsedRealtime()
      while (currentCoroutineContext().isActive) {
        queue.tryReceive().getOrNull()?.let { command ->
          val bytes = "$command\n".toByteArray()
          check(connection.bulkTransfer(output, bytes, bytes.size, 500) == bytes.size) { "Lỗi gửi lệnh USB." }
        }
        val size = connection.bulkTransfer(input, buffer, buffer.size, 200)
        for (i in 0 until size) {
          val char = buffer[i].toInt().toChar()
          if (char == '\n') {
            val frame = line.toString().trim()
            line.clear()
            if (frame.startsWith("FG1,")) {
              lastSample = SystemClock.elapsedRealtime()
              withContext(Dispatchers.Main) { onLine(frame) }
            }
          } else if (line.length < 512) line.append(char)
        }
        check(SystemClock.elapsedRealtime() - lastSample < 12000) {
          "Không nhận dữ liệu. Kiểm tra USB và firmware FG1."
        }
        if (size < 0) delay(25)
      }
    } finally {
      connection.releaseInterface(data)
      connection.close()
    }
  }
}

