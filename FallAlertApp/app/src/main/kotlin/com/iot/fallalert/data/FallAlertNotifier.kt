package com.iot.fallalert.data

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat
import com.iot.fallalert.MainActivity
import com.iot.fallalert.R

/**
 * Posts high-priority local Android notifications for confirmed fall events
 * and elderly-muted-after-fall alerts.
 */
class FallAlertNotifier(private val context: Context) {
  companion object {
    private const val CHANNEL_ID = "fall_alert_emergency_channel"
    private const val CHANNEL_NAME = "Cảnh báo té ngã khẩn cấp"
    private const val NOTIFICATION_ID_FALL = 1001
  }

  private val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

  init {
    ensureChannel()
  }

  private fun ensureChannel() {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      val channel = NotificationChannel(
        CHANNEL_ID,
        CHANNEL_NAME,
        NotificationManager.IMPORTANCE_HIGH
      ).apply {
        description = "Thông báo khẩn cấp khi ESP32-C3 xác nhận té ngã hoặc người đeo tự tắt còi"
        enableVibration(true)
      }
      manager.createNotificationChannel(channel)
    }
  }

  fun notifyFallAlert(title: String, body: String) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
      val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.POST_NOTIFICATIONS
      ) == PackageManager.PERMISSION_GRANTED
      if (!granted) return
    }

    val intent = Intent(context, MainActivity::class.java).apply {
      flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
    }
    val pendingIntent = PendingIntent.getActivity(
      context,
      0,
      intent,
      PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      Notification.Builder(context, CHANNEL_ID)
    } else {
      @Suppress("DEPRECATION")
      Notification.Builder(context).setPriority(Notification.PRIORITY_HIGH)
    }

    val notification = builder
      .setSmallIcon(R.mipmap.ic_launcher)
      .setContentTitle(title)
      .setContentText(body)
      .setStyle(Notification.BigTextStyle().bigText(body))
      .setContentIntent(pendingIntent)
      .setAutoCancel(true)
      .build()

    manager.notify(NOTIFICATION_ID_FALL, notification)
  }
}
