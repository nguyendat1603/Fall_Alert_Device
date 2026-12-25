package com.iot.fallalert.data

import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.EOFException
import java.io.IOException
import java.io.OutputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.charset.StandardCharsets
import java.util.UUID
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONObject

sealed interface MqttEvent {
  data class ConnectionState(val connected: Boolean, val detail: String = "") : MqttEvent
  data class Message(val topic: String, val payload: String, val json: JSONObject?) : MqttEvent
}

/**
 * Lightweight, self-contained MQTT 3.1.1 client over raw TCP [Socket] + Kotlin Coroutines.
 * No external MQTT library dependencies required.
 */
class MqttBridgeClient(
  private val scope: CoroutineScope,
  private val host: String = BROKER_HOST,
  private val port: Int = BROKER_PORT
) {
  companion object {
    const val BROKER_HOST = "broker.emqx.io"
    const val BROKER_PORT = 1883
    const val TOPIC_TELEMETRY = "fall_alert/c3_wrist/telemetry"
    const val TOPIC_ALERT = "fall_alert/c3_wrist/alert"
    const val TOPIC_CMD = "fall_alert/c3_wrist/cmd"

    private const val KEEP_ALIVE_SECONDS = 30
    private const val CONNECT_TIMEOUT_MS = 8000
    private const val READ_TIMEOUT_MS = 45000
    private const val RECONNECT_DELAY_MS = 4000L
  }

  private val _events = MutableSharedFlow<MqttEvent>(extraBufferCapacity = 64)
  val events: SharedFlow<MqttEvent> = _events.asSharedFlow()

  private val writeMutex = Mutex()
  private val packetIdGen = AtomicInteger(1)
  private var connectionJob: Job? = null
  private var pingJob: Job? = null
  @Volatile private var activeSocket: Socket? = null
  @Volatile private var outputStream: OutputStream? = null
  @Volatile private var isConnectedFlag: Boolean = false

  fun start() {
    if (connectionJob?.isActive == true) return
    connectionJob = scope.launch(Dispatchers.IO) {
      while (isActive) {
        try {
          connectAndListen()
        } catch (e: CancellationException) {
          throw e
        } catch (e: Exception) {
          _events.tryEmit(MqttEvent.ConnectionState(false, e.message ?: "Mất kết nối MQTT"))
        } finally {
          cleanupSocket()
        }
        if (isActive) {
          delay(RECONNECT_DELAY_MS)
        }
      }
    }
  }

  fun stop() {
    connectionJob?.cancel()
    connectionJob = null
    pingJob?.cancel()
    pingJob = null
    cleanupSocket()
    _events.tryEmit(MqttEvent.ConnectionState(false, "Đã ngắt kết nối MQTT"))
  }

  suspend fun publishCommand(jsonPayload: String): Boolean {
    return publish(TOPIC_CMD, jsonPayload)
  }

  suspend fun publish(topic: String, payload: String): Boolean {
    val out = outputStream ?: return false
    if (!isConnectedFlag) return false
    return withContext(Dispatchers.IO) {
      try {
        val packet = buildPublishPacket(topic, payload)
        writeMutex.withLock {
          out.write(packet)
          out.flush()
        }
        true
      } catch (_: Exception) {
        false
      }
    }
  }

  private suspend fun connectAndListen() {
    val socket = Socket()
    socket.connect(InetSocketAddress(host, port), CONNECT_TIMEOUT_MS)
    socket.soTimeout = READ_TIMEOUT_MS
    activeSocket = socket
    val input = DataInputStream(BufferedInputStream(socket.getInputStream()))
    val out = socket.getOutputStream()
    outputStream = out

    val clientId = "fallguard_android_${UUID.randomUUID().toString().take(8)}"
    writeMutex.withLock {
      out.write(buildConnectPacket(clientId, KEEP_ALIVE_SECONDS))
      out.flush()
    }

    // Read CONNACK (type 2)
    val connack = readPacket(input)
    if (connack.packetType != 2 || connack.payload.size < 2 || connack.payload[1].toInt() != 0) {
      throw IOException("MQTT CONNACK failed")
    }

    isConnectedFlag = true
    _events.tryEmit(MqttEvent.ConnectionState(true, "Đã kết nối $host"))

    // Subscribe to telemetry and alert topics
    val subPacketId = nextPacketId()
    writeMutex.withLock {
      out.write(buildSubscribePacket(subPacketId, listOf(TOPIC_TELEMETRY, TOPIC_ALERT)))
      out.flush()
    }

    // Start keep-alive PINGREQ loop
    pingJob?.cancel()
    pingJob = scope.launch(Dispatchers.IO) {
      while (isActive && isConnectedFlag) {
        delay((KEEP_ALIVE_SECONDS * 1000L) / 2)
        try {
          writeMutex.withLock {
            outputStream?.write(byteArrayOf(0xC0.toByte(), 0x00))
            outputStream?.flush()
          }
        } catch (_: Exception) {
          break
        }
      }
    }

    // Read loop
    while (scope.isActive && !socket.isClosed) {
      val packet = readPacket(input)
      when (packet.packetType) {
        3 -> { // PUBLISH
          val parsed = parsePublishPayload(packet.flags, packet.payload)
          if (parsed != null) {
            val (topic, msg, packetId) = parsed
            val qos = (packet.flags shr 1) and 0x03
            if (qos == 1 && packetId != null) {
              // Send PUBACK
              writeMutex.withLock {
                out.write(byteArrayOf(0x40, 0x02, (packetId shr 8).toByte(), (packetId and 0xFF).toByte()))
                out.flush()
              }
            }
            val jsonObj = try {
              JSONObject(msg)
            } catch (_: Exception) {
              null
            }
            _events.tryEmit(MqttEvent.Message(topic, msg, jsonObj))
          }
        }
        13 -> { /* PINGRESP */ }
        9 -> { /* SUBACK */ }
        14 -> break // DISCONNECT
      }
    }
  }

  private fun cleanupSocket() {
    isConnectedFlag = false
    pingJob?.cancel()
    pingJob = null
    try {
      activeSocket?.close()
    } catch (_: Exception) {}
    activeSocket = null
    outputStream = null
  }

  private fun nextPacketId(): Int = (packetIdGen.getAndIncrement() and 0x7FFF).coerceAtLeast(1)

  private data class RawPacket(val packetType: Int, val flags: Int, val payload: ByteArray)

  private fun readPacket(input: DataInputStream): RawPacket {
    val first = input.read()
    if (first == -1) throw EOFException("Stream closed")
    val packetType = (first ushr 4) and 0x0F
    val flags = first and 0x0F
    val remainingLength = readRemainingLength(input)
    val payload = ByteArray(remainingLength)
    input.readFully(payload)
    return RawPacket(packetType, flags, payload)
  }

  private fun readRemainingLength(input: DataInputStream): Int {
    var multiplier = 1
    var value = 0
    var count = 0
    do {
      val digit = input.read()
      if (digit == -1) throw EOFException("Stream closed while reading remaining length")
      value += (digit and 127) * multiplier
      if (multiplier > 128 * 128 * 128) throw IOException("Malformed Remaining Length")
      multiplier *= 128
      count++
    } while ((digit and 128) != 0 && count < 4)
    return value
  }

  private fun buildConnectPacket(clientId: String, keepAliveSeconds: Int): ByteArray {
    val variableHeader = ByteArrayOutputStream().apply {
      writeUtf8("MQTT") // Protocol Name
      write(0x04) // Protocol Level 4 (MQTT 3.1.1)
      write(0x02) // Connect Flags: Clean Session = 1
      write((keepAliveSeconds shr 8) and 0xFF)
      write(keepAliveSeconds and 0xFF)
      writeUtf8(clientId)
    }.toByteArray()
    return wrapPacket(0x10, variableHeader)
  }

  private fun buildSubscribePacket(packetId: Int, topics: List<String>): ByteArray {
    val body = ByteArrayOutputStream().apply {
      write((packetId shr 8) and 0xFF)
      write(packetId and 0xFF)
      for (topic in topics) {
        writeUtf8(topic)
        write(0x00) // QoS 0
      }
    }.toByteArray()
    return wrapPacket(0x82, body)
  }

  private fun buildPublishPacket(topic: String, payload: String): ByteArray {
    val body = ByteArrayOutputStream().apply {
      writeUtf8(topic)
      write(payload.toByteArray(StandardCharsets.UTF_8))
    }.toByteArray()
    return wrapPacket(0x30, body) // QoS 0, retain = false
  }

  private fun wrapPacket(headerByte: Int, body: ByteArray): ByteArray {
    val out = ByteArrayOutputStream(body.size + 5)
    out.write(headerByte)
    var x = body.size
    do {
      var encodedByte = x % 128
      x /= 128
      if (x > 0) encodedByte = encodedByte or 128
      out.write(encodedByte)
    } while (x > 0)
    out.write(body)
    return out.toByteArray()
  }

  private fun ByteArrayOutputStream.writeUtf8(text: String) {
    val bytes = text.toByteArray(StandardCharsets.UTF_8)
    write((bytes.size shr 8) and 0xFF)
    write(bytes.size and 0xFF)
    write(bytes)
  }

  private fun parsePublishPayload(flags: Int, data: ByteArray): Triple<String, String, Int?>? {
    if (data.size < 2) return null
    val topicLen = ((data[0].toInt() and 0xFF) shl 8) or (data[1].toInt() and 0xFF)
    var offset = 2
    if (offset + topicLen > data.size) return null
    val topic = String(data, offset, topicLen, StandardCharsets.UTF_8)
    offset += topicLen
    val qos = (flags shr 1) and 0x03
    var packetId: Int? = null
    if (qos > 0) {
      if (offset + 2 > data.size) return null
      packetId = ((data[offset].toInt() and 0xFF) shl 8) or (data[offset + 1].toInt() and 0xFF)
      offset += 2
    }
    val message = String(data, offset, data.size - offset, StandardCharsets.UTF_8)
    return Triple(topic, message, packetId)
  }
}
