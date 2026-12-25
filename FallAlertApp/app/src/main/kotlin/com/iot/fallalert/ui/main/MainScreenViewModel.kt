package com.iot.fallalert.ui.main

import android.media.AudioManager
import android.media.ToneGenerator
import android.app.Application
import android.content.Context
import androidx.lifecycle.AndroidViewModel
import com.iot.fallalert.data.FallAlertNotifier
import com.iot.fallalert.data.MqttBridgeClient
import com.iot.fallalert.data.MqttEvent
import com.iot.fallalert.data.WristUsb
import org.json.JSONObject
import androidx.lifecycle.viewModelScope
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.random.Random
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class MainScreenViewModel(application: Application) : AndroidViewModel(application) {
  private val _uiState = MutableStateFlow(FallGuardUiState())
  val uiState: StateFlow<FallGuardUiState> = _uiState.asStateFlow()

  private var countdownJob: Job? = null
  private var pendingFall: FallIncidentEvent? = null
  private var toastJob: Job? = null

  private data class FallPreset(
    val title: String,
    val badge: String,
    val shortName: String,
    val smvRange: ClosedFloatingPointRange<Float>,
    val aiRange: ClosedFloatingPointRange<Float>,
    val hrRange: IntRange,
    val spo2Range: IntRange
  )

  private val fallPresets =
    listOf(
      FallPreset(
        title = "CẢNH BÁO: NGÃ NGỬA ĐẬP SÀN!",
        badge = "🚨 PHÁT HIỆN TÉ NGÃ: NGÃ NGỬA ĐẬP SÀN",
        shortName = "Té ngã ngửa",
        smvRange = 21.5f..26.2f,
        aiRange = 91.0f..98.8f,
        hrRange = 115..132,
        spo2Range = 93..96
      ),
      FallPreset(
        title = "CẢNH BÁO: NGÃ CHÚI CHỐNG CỔ TAY!",
        badge = "🚨 PHÁT HIỆN TÉ NGÃ: NGÃ CHÚI VỀ TRƯỚC",
        shortName = "Ngã chúi trước",
        smvRange = 19.5f..24.5f,
        aiRange = 88.0f..97.5f,
        hrRange = 110..126,
        spo2Range = 94..97
      ),
      FallPreset(
        title = "CẢNH BÁO: NGÃ NGHIÊNG ĐẬP HÔNG!",
        badge = "🚨 PHÁT HIỆN TÉ NGÃ: NGÃ NGHIÊNG",
        shortName = "Ngã nghiêng",
        smvRange = 18.2f..23.4f,
        aiRange = 85.0f..96.0f,
        hrRange = 106..122,
        spo2Range = 94..97
      ),
      FallPreset(
        title = "CẢNH BÁO: CHOÁNG NGẤT TỤT HUYẾT ÁP!",
        badge = "🚨 PHÁT HIỆN TÉ NGÃ: CHOÁNG NGẤT NGÃ QUỴ",
        shortName = "Ngất ngã quỵ",
        smvRange = 17.5f..21.8f,
        aiRange = 89.0f..97.0f,
        hrRange = 48..55,
        spo2Range = 89..92
      ),
      FallPreset(
        title = "CẢNH BÁO: TRƯỢT NGÃ KHỎI GHẾ!",
        badge = "🚨 PHÁT HIỆN TÉ NGÃ: TRƯỢT KHỎI GHẾ",
        shortName = "Trượt khỏi ghế",
        smvRange = 17.2f..20.8f,
        aiRange = 82.0f..94.5f,
        hrRange = 102..118,
        spo2Range = 95..97
      )
    )

  private val usb = WristUsb(application, viewModelScope)
  private val mqttClient = MqttBridgeClient(viewModelScope)
  private val notifier = FallAlertNotifier(application)
  private val prefs = application.getSharedPreferences("wrist", Context.MODE_PRIVATE)
  private var liveHistory = emptyList<FallIncidentEvent>()
  private var previousMode: ScenarioMode? = null
  private var useMqtt: Boolean = true

  init {
    _uiState.update {
      it.copy(
        connected = false, waiting = true, scenarioMode = ScenarioMode.SAFE, historyEvents = emptyList(),
        isBuzzerAlerting = false, emergencyContactName = prefs.getString("name", "") ?: "",
        emergencyPhone = prefs.getString("phone", "") ?: "",
        selectedCountdownOption = prefs.getInt("delay", 5), heartAlerts = prefs.getBoolean("heart", true)
      )
    }
    startClock()
    observeMqtt()
    mqttClient.start()
  }

  override fun onCleared() {
    usb.close()
    mqttClient.stop()
    super.onCleared()
  }

  private fun observeMqtt() {
    viewModelScope.launch {
      mqttClient.events.collect { event ->
        if (!useMqtt || _uiState.value.demo) return@collect
        when (event) {
          is MqttEvent.ConnectionState -> {
            _uiState.update {
              it.copy(
                mqttConnected = event.connected,
                connected = event.connected || it.esp32Online,
                waiting = !event.connected && useMqtt
              )
            }
          }
          is MqttEvent.Message -> {
            event.json?.let { handleMqttJson(event.topic, it) }
          }
        }
      }
    }
  }

  private fun handleMqttJson(topic: String, json: JSONObject) {
    val status = json.optString("status", "").uppercase(Locale.US)
    val hr = json.optInt("heart_rate_bpm", _uiState.value.heartRateBpm)
    val spo2 = json.optInt("spo2_pct", _uiState.value.spo2Pct)
    val smv = json.optDouble("max_smv_ms2", _uiState.value.smvMs2.toDouble()).toFloat().round1()
    val ai = json.optDouble("fall_score_pct", _uiState.value.aiFallPercent.toDouble()).toFloat().round1()
    val worn = json.optBoolean("worn", _uiState.value.worn)
    val buzzerActive = json.optBoolean("buzzer_active", false)
    val elderlyMuted = json.optBoolean("elderly_muted", false)
    val now = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())

    val newSmvHistory = (_uiState.value.smvHistory.drop(1) + smv)
    val newPpgHistory = (_uiState.value.ppgHistory.drop(1) + hr.coerceIn(0, 200).toFloat())

    when (status) {
      "FALL_CONFIRMED" -> {
        val event = FallIncidentEvent(
          id = System.currentTimeMillis(),
          category = IncidentCategory.SOS_SENT,
          emoji = "🚨",
          title = "Xác nhận té ngã từ ESP32-C3 (MQTT)",
          tagBadge = "KHẨN CẤP",
          timeAndLocation = "Hôm nay, $now • ESP32-C3 MQTT",
          rightStatusBadge = "FALL_CONFIRMED",
          smvText = "$smv m/s²",
          aiText = "$ai%",
          hrText = if (hr > 0) "$hr BPM" else "—",
          spo2Text = if (spo2 > 0) "$spo2%" else "—",
          actionSummary = "ESP32-C3 xác nhận té ngã sau 30s không hủy. Còi C3 đang hú ($smv m/s², AI $ai%)."
        )
        liveHistory = (listOf(event) + liveHistory).take(200)
        _uiState.update {
          it.copy(
            connected = true,
            mqttConnected = true,
            esp32Online = true,
            waiting = false,
            demo = false,
            liveAlert = true,
            elderlyMuted = false,
            worn = worn,
            updated = now,
            scenarioMode = ScenarioMode.REAL_FALL,
            heroBadge = "🚨 XÁC NHẬN TÉ NGÃ KHẨN CẤP (ESP32-C3)",
            heroTitle = "CẢNH BÁO TAI NẠN TÉ NGÃ KHẨN CẤP!",
            heroSubtitle = "Va đập SMV $smv m/s² • AI TinyML $ai% • Còi Buzzer ESP32-C3 đang hú!",
            heartRateBpm = hr,
            spo2Pct = spo2,
            smvMs2 = smv,
            aiFallPercent = ai,
            smvHistory = newSmvHistory,
            ppgHistory = newPpgHistory,
            layer1Passed = ai >= it.aiThreshold,
            layer2Passed = smv > it.smvThreshold,
            buzzerHardwareState = "🔊 CÒI C3: ĐANG HÚ BÁO ĐỘNG",
            isBuzzerAlerting = buzzerActive || it.buzzerEnabled,
            countdownSeconds = 0,
            historyEvents = liveHistory
          )
        }
        playBeep(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 450)
        showToast("🚨 ESP32-C3 XÁC NHẬN TÉ NGÃ! SMV $smv m/s², AI $ai%")
        notifier.notifyFallAlert(
          "🚨 CẢNH BÁO TÉ NGÃ KHẨN CẤP!",
          "ESP32-C3 xác nhận té ngã (SMV $smv m/s², AI $ai%, HR $hr BPM, SpO2 $spo2%)."
        )
      }

      "ELDERLY_MUTED_AFTER_FALL" -> {
        val event = FallIncidentEvent(
          id = System.currentTimeMillis(),
          category = IncidentCategory.CANCELLED,
          emoji = "⚠️",
          title = "Người đeo đã tự bấm ngắt còi C3 — Vẫn xác nhận té ngã!",
          tagBadge = "TỰ TẮT CÒI",
          timeAndLocation = "Hôm nay, $now • ESP32-C3 GPIO 4",
          rightStatusBadge = "ĐÃ TẮT CÒI C3",
          smvText = "$smv m/s²",
          aiText = "$ai%",
          hrText = if (hr > 0) "$hr BPM" else "—",
          spo2Text = if (spo2 > 0) "$spo2%" else "—",
          actionSummary = "Người đeo bấm nút GPIO 4 tắt còi trên vòng tay, nhưng hệ thống vẫn giữ trạng thái cảnh báo té ngã."
        )
        liveHistory = (listOf(event) + liveHistory).take(200)
        _uiState.update {
          it.copy(
            connected = true,
            mqttConnected = true,
            esp32Online = true,
            waiting = false,
            demo = false,
            liveAlert = true,
            elderlyMuted = true,
            worn = worn,
            updated = now,
            scenarioMode = ScenarioMode.ELDERLY_MUTED_FALL,
            heroBadge = "⚠️ NGƯỜI GIÀ ĐÃ TỰ BẤM NGẮT CÒI — VẪN XÁC NHẬN TÉ NGÃ!",
            heroTitle = "⚠️ NGƯỜI GIÀ ĐÃ TỰ BẤM NGẮT CÒI — VẪN XÁC NHẬN TÉ NGÃ!",
            heroSubtitle = "⚠️ NGƯỜI GIÀ ĐÃ TỰ BẤM NGẮT CÒI — VẪN XÁC NHẬN TÉ NGÃ! (SMV $smv m/s², AI $ai%)",
            heartRateBpm = hr,
            spo2Pct = spo2,
            smvMs2 = smv,
            aiFallPercent = ai,
            smvHistory = newSmvHistory,
            ppgHistory = newPpgHistory,
            buzzerHardwareState = "🔕 Người đeo đã tự tắt còi C3",
            isBuzzerAlerting = false,
            countdownSeconds = 0,
            historyEvents = liveHistory
          )
        }
        playBeep(ToneGenerator.TONE_PROP_BEEP2, 350)
        showToast("⚠️ Người đeo đã tự tắt còi C3 — Vẫn xác nhận té ngã!")
        notifier.notifyFallAlert(
          "⚠️ NGƯỜI GIÀ ĐÃ TỰ BẤM NGẮT CÒI — VẪN XÁC NHẬN TÉ NGÃ!",
          "Người đeo đã bấm nút tắt còi trên ESP32-C3. Vui lòng kiểm tra tình trạng ngay!"
        )
      }

      "SAFE", "VITAL_WARNING" -> {
        val cur = _uiState.value
        if (cur.liveAlert) {
          // Keep active unacknowledged fall alert intact, only refresh sensor & online telemetry
          _uiState.update {
            it.copy(
              connected = true,
              mqttConnected = true,
              esp32Online = true,
              waiting = false,
              worn = worn,
              updated = now,
              heartRateBpm = hr,
              spo2Pct = spo2,
              smvMs2 = smv,
              aiFallPercent = ai,
              smvHistory = newSmvHistory,
              ppgHistory = newPpgHistory
            )
          }
          return
        }

        val isVitalWarning = status == "VITAL_WARNING" && cur.heartAlerts
        val nextMode = if (isVitalWarning) ScenarioMode.CARDIO else ScenarioMode.SAFE
        val subtitle = if (isVitalWarning) {
          "Cảnh báo sinh hiệu MAX30102: Nhịp tim $hr BPM, SpO2 $spo2%. Cần theo dõi."
        } else {
          "ESP32-C3 trực tuyến qua MQTT. Không có dấu hiệu té ngã."
        }
        val transitionedToCardio = isVitalWarning && previousMode != ScenarioMode.CARDIO
        previousMode = nextMode
        if (transitionedToCardio) {
          val cardioEvent = FallIncidentEvent(
            id = System.currentTimeMillis(),
            category = IncidentCategory.CARDIO,
            emoji = "❤️",
            title = "Cảnh báo sinh hiệu ($hr BPM · SpO2 $spo2%)",
            tagBadge = "SINH HIỆU",
            timeAndLocation = "Hôm nay, $now • ESP32-C3 MQTT",
            rightStatusBadge = "$hr BPM",
            smvText = "$smv m/s²",
            aiText = "$ai%",
            hrText = if (hr > 0) "$hr BPM" else "—",
            spo2Text = if (spo2 > 0) "$spo2%" else "—",
            actionSummary = "ESP32-C3 phát hiện bất thường nhịp tim/SpO2 qua MQTT."
          )
          liveHistory = (listOf(cardioEvent) + liveHistory).take(200)
          playBeep(ToneGenerator.TONE_PROP_BEEP2, 250)
        }
        _uiState.update {
          it.copy(
            connected = true,
            mqttConnected = true,
            esp32Online = true,
            waiting = false,
            demo = false,
            elderlyMuted = elderlyMuted,
            worn = worn,
            updated = now,
            scenarioMode = nextMode,
            heroSubtitle = subtitle,
            heartRateBpm = hr,
            spo2Pct = spo2,
            smvMs2 = smv,
            aiFallPercent = ai,
            smvHistory = newSmvHistory,
            ppgHistory = newPpgHistory,
            layer1Passed = ai >= it.aiThreshold,
            layer2Passed = smv > it.smvThreshold,
            buzzerHardwareState = if (buzzerActive) "🔊 CÒI C3: ĐANG HÚ" else "🔕 Buzzer C3: TẮT",
            isBuzzerAlerting = buzzerActive,
            historyEvents = liveHistory
          )
        }
      }
    }
  }

  private fun disconnect() {
    usb.close()
    mqttClient.stop()
    useMqtt = false
    countdownJob?.cancel()
    pendingFall = null
    previousMode = null
    toastJob?.cancel()
    _uiState.update {
      it.copy(connected = false, mqttConnected = false, esp32Online = false, elderlyMuted = false,
        demo = false, liveAlert = false, waiting = false, scenarioMode = ScenarioMode.SAFE,
        historyEvents = liveHistory, isBuzzerAlerting = false, toastMessage = null, worn = false)
    }
  }

  private fun connectMqtt() {
    disconnect()
    useMqtt = true
    _uiState.update { it.copy(waiting = true) }
    mqttClient.start()
    showToast("Đang kết nối MQTT broker.emqx.io...")
  }

  private fun connect() {
    disconnect()
    _uiState.update { it.copy(waiting = true) }
    usb.connect(::sample) { message ->
      disconnect()
      showToast(message)
    }
  }

  private fun sample(frame: String) {
    val values = frame.split(',')
    if (values.size != 11) return
    val ai = values[1].toFloatOrNull()?.takeIf { it in 0f..100f } ?: return
    val smv = values[2].toFloatOrNull()?.takeIf { it.isFinite() && it >= 0 } ?: return
    val hr = values[3].toIntOrNull() ?: return
    val oxygen = values[4].toIntOrNull() ?: return
    val threshold = values[6].toIntOrNull() ?: return
    val limit = values[7].toFloatOrNull()?.takeIf { it in 12f..22f } ?: return
    val mode = when {
      values[5] == "1" -> ScenarioMode.REAL_FALL
      hr > 0 && hr !in 50..120 && _uiState.value.heartAlerts -> ScenarioMode.CARDIO
      smv > limit || ai >= threshold -> ScenarioMode.FALSE_ALARM
      else -> ScenarioMode.SAFE
    }
    val title = when (mode) {
      ScenarioMode.REAL_FALL -> "Thiết bị phát hiện té ngã."
      ScenarioMode.ELDERLY_MUTED_FALL -> "⚠️ NGƯỜI GIÀ ĐÃ TỰ BẤM NGẮT CÒI — VẪN XÁC NHẬN TÉ NGÃ!"
      ScenarioMode.CARDIO -> "Nhịp tim ngoài ngưỡng cài đặt."
      ScenarioMode.FALSE_ALARM -> "Vận động mạnh, chưa đạt cả hai ngưỡng."
      ScenarioMode.SAFE -> "Chưa phát hiện té ngã."
    }
    val now = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())
    val newEvent = previousMode != mode && mode != ScenarioMode.SAFE
    previousMode = mode
    if (newEvent) {
      val category = when (mode) {
        ScenarioMode.REAL_FALL -> IncidentCategory.FALL
        ScenarioMode.CARDIO -> IncidentCategory.CARDIO
        else -> IncidentCategory.FILTERED
      }
      val event = FallIncidentEvent(
        id = System.currentTimeMillis(), category = category, emoji = "", title = title,
        tagBadge = "", timeAndLocation = "Hôm nay, $now", rightStatusBadge = "",
        smvText = "${smv.round1()} m/s²", aiText = "${ai.round1()}%",
        hrText = if (hr > 0) "$hr BPM" else "—", spo2Text = if (oxygen > 0) "$oxygen%" else "—",
        actionSummary = "ESP32-C3 · USB"
      )
      liveHistory = (listOf(event) + liveHistory).take(200)
      if (mode != ScenarioMode.FALSE_ALARM) playBeep(ToneGenerator.TONE_PROP_BEEP2, 250)
    }
    _uiState.update {
      it.copy(connected = true, waiting = false, demo = false, worn = values[9] == "1",
        updated = now, scenarioMode = mode, heroSubtitle = title, heartRateBpm = hr, spo2Pct = oxygen,
        aiFallPercent = ai.round1(), smvMs2 = smv.round1(), aiThreshold = threshold,
        smvThreshold = limit, buzzerEnabled = values[8] == "1", historyEvents = liveHistory,
        layer1Passed = ai >= threshold, layer2Passed = smv > limit,
        isBuzzerAlerting = mode == ScenarioMode.REAL_FALL && values[8] == "1")
    }
    if (values[10] == "1") showToast("ESP32-C3 đã nhận lệnh thử còi.")
    if (newEvent && mode == ScenarioMode.REAL_FALL && !_uiState.value.liveAlert) {
      countdownJob?.cancel()
      val seconds = _uiState.value.selectedCountdownOption
      _uiState.update { it.copy(liveAlert = true, countdownSeconds = seconds) }
      countdownJob = viewModelScope.launch {
        repeat(seconds) {
          delay(1000)
          _uiState.update { it.copy(countdownSeconds = it.countdownSeconds - 1) }
        }
        showToast("Kiểm tra tình trạng và chọn gọi người thân nếu cần.")
      }
    }
  }

  fun action(command: String, value: String) {
    val state = _uiState.value
    when (command) {
      "usb" -> connect()
      "mqtt" -> connectMqtt()
      "disconnect" -> disconnect()
      "demo" -> {
        if (value !in listOf("safe", "false_alarm", "real_fall", "cardio", "random")) return
        if (!state.demo) {
          disconnect()
          _uiState.update { it.copy(demo = true, connected = true, historyEvents = emptyList()) }
        }
        simulateScenario(value)
      }
      "cancel" -> cancelFallAlarm()
      "sos" -> if (state.demo && state.scenarioMode == ScenarioMode.REAL_FALL) callEmergencySos()
      "delay" -> value.toIntOrNull()?.takeIf { it in 5..30 }?.let {
        prefs.edit().putInt("delay", it).apply()
        selectCountdownOption(it)
      }
      "heart" -> {
        prefs.edit().putBoolean("heart", !state.heartAlerts).apply()
        setHeartAlerts(!state.heartAlerts)
      }
      "contact" -> {
        val name = value.substringBefore('|').trim().take(64)
        val phone = value.substringAfter('|', "").trim()
        if (name.isEmpty() || !phone.matches(Regex("[+]?[0-9]{7,15}"))) return showToast("Số điện thoại không hợp lệ.")
        prefs.edit().putString("name", name).putString("phone", phone).apply()
        setContact(name, phone)
      }
      "ai", "smv", "buzzer", "test" -> {
        if (!state.connected && !useMqtt) return showToast("Hãy kết nối MQTT, USB hoặc chọn giả lập.")
        val number = value.toIntOrNull() ?: 0
        val request = when (command) {
          "ai" -> if (number in 50..100) "FG AI $number" else return showToast("AI: 50–100%")
          "smv" -> if (number in 120..220) "FG SMV $number" else return showToast("SMV: 12–22 m/s²")
          "buzzer" -> if (state.buzzerEnabled) "FG BUZZER 0" else "FG BUZZER 1"
          else -> "FG TEST"
        }
        if (state.demo) {
          when (command) {
            "ai" -> setAiThreshold(number)
            "smv" -> updateSmvThreshold(number / 10f)
            "buzzer" -> setBuzzer(!state.buzzerEnabled)
            else -> triggerHardwareBuzzerTest()
          }
        } else if (useMqtt) {
          when (command) {
            "ai" -> {
              setAiThreshold(number)
              saveHardwareConfiguration()
            }
            "smv" -> {
              updateSmvThreshold(number / 10f)
              saveHardwareConfiguration()
            }
            "buzzer" -> {
              val nextBuzzer = !state.buzzerEnabled
              setBuzzer(nextBuzzer)
              viewModelScope.launch {
                val payload = JSONObject().apply {
                  put("cmd", "SET_CONFIG")
                  put("buzzer_enabled", nextBuzzer)
                  put("smv_threshold", state.smvThreshold.toDouble())
                }.toString()
                mqttClient.publishCommand(payload)
              }
            }
            else -> triggerHardwareBuzzerTest()
          }
        } else {
          if (usb.send(request)) showToast("Đang chờ ESP32-C3 cập nhật…") else showToast("Không gửi được lệnh.")
        }
      }
    }
  }

  private fun startClock() {
    viewModelScope.launch {
      val timeFormat = SimpleDateFormat("HH:mm:ss", Locale.getDefault())
      while (true) {
        _uiState.update { it.copy(systemClock = timeFormat.format(Date())) }
        delay(1000L)
      }
    }
  }

  fun setAiThreshold(value: Int) {
    _uiState.update { it.copy(aiThreshold = value) }
  }

  fun setBuzzer(enabled: Boolean) {
    _uiState.update { it.copy(buzzerEnabled = enabled) }
  }

  fun setHeartAlerts(enabled: Boolean) {
    _uiState.update { it.copy(heartAlerts = enabled) }
  }

  fun setContact(name: String, phone: String) {
    _uiState.update { it.copy(emergencyContactName = name, emergencyPhone = phone) }
  }

  private fun startCountdownTimer() {
    countdownJob?.cancel()
    val total = _uiState.value.selectedCountdownOption
    _uiState.update { it.copy(countdownSeconds = total, totalCountdownSeconds = total) }

    countdownJob =
      viewModelScope.launch {
        while (_uiState.value.countdownSeconds > 0 &&
          _uiState.value.scenarioMode == ScenarioMode.REAL_FALL) {
          delay(1000L)
          val remaining = _uiState.value.countdownSeconds - 1
          _uiState.update { it.copy(countdownSeconds = remaining) }
          if (remaining == 0) {
            recordSimulatedSos()
            playBeep(ToneGenerator.TONE_CDMA_EMERGENCY_RINGBACK, 450)
            showToast("Đã hoàn tất mô phỏng SOS. Không gửi tin nhắn hay vị trí.")
          }
        }
      }
  }

  fun switchTab(tab: AppTab) {
    _uiState.update { it.copy(currentTab = tab) }
  }

  fun switchWaveform(mode: WaveformMode) {
    _uiState.update { it.copy(waveformMode = mode) }
  }

  fun filterHistory(filter: HistoryFilter) {
    _uiState.update { it.copy(selectedHistoryFilter = filter) }
  }

  fun resetHistoryFilter() {
    _uiState.update { it.copy(selectedHistoryFilter = HistoryFilter.ALL) }
    showToast("🔄 Đã đặt lại bộ lọc hiển thị nhật ký")
  }

  fun simulateScenario(modeInput: String) {
    val targetMode =
      when (modeInput) {
        "safe" -> ScenarioMode.SAFE
        "false_alarm" -> ScenarioMode.FALSE_ALARM
        "real_fall" -> ScenarioMode.REAL_FALL
        "cardio" -> ScenarioMode.CARDIO
        else -> listOf(ScenarioMode.SAFE, ScenarioMode.FALSE_ALARM, ScenarioMode.REAL_FALL, ScenarioMode.CARDIO).random()
      }

    countdownJob?.cancel()
    pendingFall = null
    val thresh = _uiState.value.smvThreshold
    val nowTime = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())

    when (targetMode) {
      ScenarioMode.SAFE -> {
        val hr = Random.nextInt(70, 84)
        val spo2 = Random.nextInt(97, 100)
        val smv = (9.6f + Random.nextFloat() * 0.8f).round1()
        val ai = (1.2f + Random.nextFloat() * 3.0f).round1()

        _uiState.update {
          it.copy(
            scenarioMode = ScenarioMode.SAFE,
            heroBadge = "TRẠNG THÁI: AN TOÀN",
            heroTitle = "Bạn đang an toàn",
            heroSubtitle =
              "Đứng lên ngồi xuống nhẹ nhàng, không có dấu hiệu va chạm.",
            heartRateBpm = hr,
            heartStatusBadge = "Bình thường (60-100)",
            spo2Pct = spo2,
            spo2StatusBadge = "Tốt (95-100%)",
            smvMs2 = smv,
            aiFallPercent = ai,
            aiClassBadge = "ADL: ${(100f - ai).round1()}%",
            layer1Text = "1. AI TinyML: $ai%",
            layer1Status = "Chưa",
            layer1Passed = false,
            layer2Text = "2. SMV: $smv < ${thresh.round1()}",
            layer2Status = "Chưa",
            layer2Warning = false,
            layer2Passed = false,
            buzzerHardwareState = "🔕 Buzzer C3: TẮT",
            isBuzzerAlerting = false
          )
        }

      }

      ScenarioMode.FALSE_ALARM -> {
        val isWristSwing = Random.nextBoolean()
        val actionTitle =
          if (isWristSwing) "Vung tay mạnh khi với đồ trên cao"
          else "Ngồi phịch mạnh xuống ghế sofa"
        val smv = (thresh + 1.2f + Random.nextFloat() * 2.2f).round1()
        val ai = (16.5f + Random.nextFloat() * 24.0f).round1()
        val hr = Random.nextInt(84, 96)
        val spo2 = Random.nextInt(96, 99)

        val newEvent =
          FallIncidentEvent(
            id = System.currentTimeMillis(),
            category = IncidentCategory.FILTERED,
            emoji = "🛡️",
            title = actionTitle,
            tagBadge = "LỌC BÁO GIẢ",
            timeAndLocation = "Hôm nay, $nowTime • Báo động đã tự lọc",
            rightStatusBadge = "CHẶN THÀNH CÔNG",
            smvText = "$smv m/s²",
            aiText = "$ai%",
            hrText = "$hr BPM",
            spo2Text = "$spo2%",
            actionSummary =
              "Xung lực $smv m/s² vượt ngưỡng nhưng AI TinyML nhận diện sinh hoạt ($ai% fall < 75%). Còi buzzer không hú."
          )

        _uiState.update {
          it.copy(
            scenarioMode = ScenarioMode.FALSE_ALARM,
            heroBadge = "🛡️ ĐÃ LỌC BÁO ĐỘNG GIẢ (ADL FILTERED)",
            heroTitle = actionTitle,
            heroSubtitle =
              "Xung lực SMV đạt $smv m/s² nhưng AI TinyML nhận diện hoạt động sinh hoạt (chỉ $ai% fall). Không kích hoạt còi hú.",
            heartRateBpm = hr,
            heartStatusBadge = "Vận động nhẹ",
            spo2Pct = spo2,
            spo2StatusBadge = "Bình thường",
            smvMs2 = smv,
            aiFallPercent = ai,
            aiClassBadge = "ADL Chặn ($ai%)",
            layer1Text = "1. AI TinyML: $ai%",
            layer1Status = "$ai% (Trượt)",
            layer1Passed = false,
            layer2Text = "2. SMV: $smv > ${thresh.round1()}",
            layer2Status = "$smv m/s² (Vượt)",
            layer2Warning = true,
            layer2Passed = false,
            buzzerHardwareState = "🛡️ Lọc an toàn: CÒI IM LẶNG",
            isBuzzerAlerting = false,
            historyEvents = listOf(newEvent) + it.historyEvents
          )
        }
        showToast("🛡️ Thuật toán kép đã chặn báo giả: $actionTitle")
      }

      ScenarioMode.REAL_FALL -> {
        val preset = fallPresets.random()
        val minSmv = maxOf(preset.smvRange.start, thresh + 1.5f)
        val maxSmv = maxOf(preset.smvRange.endInclusive, minSmv + 2.0f)
        val smv = (minSmv + Random.nextFloat() * (maxSmv - minSmv)).round1()
        val ai =
          (preset.aiRange.start +
              Random.nextFloat() * (preset.aiRange.endInclusive - preset.aiRange.start))
            .round1().coerceAtLeast(_uiState.value.aiThreshold.toFloat())
        val hr = Random.nextInt(preset.hrRange.first, preset.hrRange.last + 1)
        val spo2 = Random.nextInt(preset.spo2Range.first, preset.spo2Range.last + 1)

        pendingFall =
          FallIncidentEvent(
            id = System.currentTimeMillis(),
            category = IncidentCategory.SOS_SENT,
            emoji = "🚨",
            title = "Phát hiện sự cố: ${preset.shortName}",
            tagBadge = "KHẨN CẤP",
            timeAndLocation = "Hôm nay, $nowTime • Cổ tay ESP32-C3",
            rightStatusBadge = "SOS MÔ PHỎNG",
            smvText = "$smv m/s²",
            aiText = "$ai%",
            hrText = "$hr BPM",
            spo2Text = "$spo2%",
            actionSummary =
              "Còi 85dB đã kích hoạt • Va đập $smv m/s² kết hợp AI xác nhận ${preset.shortName} ($ai%)."
          )

        _uiState.update {
          it.copy(
            scenarioMode = ScenarioMode.REAL_FALL,
            heroBadge = preset.badge,
            heroTitle = preset.title,
            heroSubtitle =
              "Va đập cực mạnh SMV $smv m/s² kết hợp mất phương hướng cổ tay. AI TinyML xác nhận té ngã $ai%.",
            heartRateBpm = hr,
            heartStatusBadge = if (hr < 60) "Nhịp chậm ($hr)" else "Tăng vọt (Hồi hộp)",
            spo2Pct = spo2,
            spo2StatusBadge = if (spo2 < 94) "Hơi thấp ($spo2%)" else "Tốt ($spo2%)",
            smvMs2 = smv,
            aiFallPercent = ai,
            aiClassBadge = "${preset.shortName} ($ai%)",
            layer1Text = "1. AI TinyML: $ai%",
            layer1Status = "$ai% (ĐẠT)",
            layer1Passed = true,
            layer2Text = "2. SMV: $smv > ${thresh.round1()}",
            layer2Status = "$smv m/s² (ĐẠT)",
            layer2Warning = false,
            layer2Passed = true,
            buzzerHardwareState = "🔊 CÒI C3: ĐANG HÚ BÁO ĐỘNG",
            isBuzzerAlerting = true
          )
        }
        if (_uiState.value.buzzerEnabled) playBeep(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 350)
        startCountdownTimer()
        showToast("🚨 BÁO ĐỘNG: ${preset.badge}!")
      }

      ScenarioMode.CARDIO, ScenarioMode.ELDERLY_MUTED_FALL -> {
        val hr = Random.nextInt(132, 146)
        val spo2 = Random.nextInt(88, 92)
        val smv = (9.7f + Random.nextFloat() * 0.5f).round1()
        val ai = (1.1f + Random.nextFloat() * 2.0f).round1()

        val newEvent =
          FallIncidentEvent(
            id = System.currentTimeMillis(),
            category = IncidentCategory.CARDIO,
            emoji = "❤️",
            title = "Nhịp tim nhanh ($hr BPM) & SpO2 giảm ($spo2%)",
            tagBadge = "SINH HIỆU",
            timeAndLocation = "Hôm nay, $nowTime • Cảnh báo MAX30102",
            rightStatusBadge = "$hr BPM",
            smvText = "$smv m/s²",
            aiText = "$ai%",
            hrText = "$hr BPM",
            spo2Text = "$spo2%",
            actionSummary =
              "Không có va chạm cơ học nhưng nhịp tim tăng $hr BPM và SpO2 giảm còn $spo2%. Cần nghỉ ngơi theo dõi."
          )

        _uiState.update {
          it.copy(
            scenarioMode = ScenarioMode.CARDIO,
            heroBadge = "❤️ BẤT THƯỜNG SINH HIỆU (MAX30102)",
            heroTitle = "Nhịp tim nhanh ($hr BPM) & SpO2 giảm ($spo2%)",
            heroSubtitle =
              "Không phát hiện va chạm cơ học. Đề xuất người đeo nghỉ ngơi tại chỗ và liên hệ bác sĩ gia đình.",
            heartRateBpm = hr,
            heartStatusBadge = "Nhịp tim nhanh (>120)",
            spo2Pct = spo2,
            spo2StatusBadge = "Thiếu oxy (<92%)",
            smvMs2 = smv,
            aiFallPercent = ai,
            aiClassBadge = "ADL Bình thường",
            layer1Text = "1. AI TinyML: $ai%",
            layer1Status = "Chưa",
            layer1Passed = false,
            layer2Text = "2. SMV: $smv < ${thresh.round1()}",
            layer2Status = "Chưa",
            layer2Warning = false,
            layer2Passed = false,
            buzzerHardwareState = "🔕 Buzzer: TẮT (Báo rung nhẹ)",
            isBuzzerAlerting = false,
            historyEvents = listOf(newEvent) + it.historyEvents
          )
        }
        if (!_uiState.value.heartAlerts) return
        playBeep(ToneGenerator.TONE_PROP_BEEP2, 250)
        showToast("❤️ Cảnh báo sinh hiệu: Nhịp tim $hr BPM & SpO2 $spo2%")
      }
    }
  }

  private fun recordSimulatedSos() {
    val event = pendingFall ?: return
    pendingFall = null
    _uiState.update { it.copy(countdownSeconds = 0, historyEvents = listOf(event) + it.historyEvents) }
  }

  fun cancelFallAlarm() {
    countdownJob?.cancel()
    if (!_uiState.value.demo) {
      if (useMqtt) {
        viewModelScope.launch {
          val ok = mqttClient.publishCommand(JSONObject().apply { put("cmd", "MUTE_BUZZER") }.toString())
          showToast(if (ok) "Đã gửi lệnh tắt còi MUTE_BUZZER tới ESP32-C3." else "Đã đóng cảnh báo trên App.")
        }
      }
      _uiState.update {
        it.copy(
          liveAlert = false,
          elderlyMuted = false,
          isBuzzerAlerting = false,
          scenarioMode = ScenarioMode.SAFE,
          buzzerHardwareState = "🔕 Buzzer C3: TẮT",
          heroSubtitle = "Đã xác nhận xử lý cảnh báo."
        )
      }
      return
    }
    if (pendingFall == null) {
      simulateScenario("safe")
      return
    }
    val elapsed = _uiState.value.totalCountdownSeconds - _uiState.value.countdownSeconds
    val nowTime = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())
    val cur = _uiState.value

    val cancelledEvent =
      FallIncidentEvent(
        id = System.currentTimeMillis(),
        category = IncidentCategory.CANCELLED,
        emoji = "⚠️",
        title = "Người đeo xác nhận an toàn (${cur.aiClassBadge})",
        tagBadge = "ĐÃ TẮT CÒI",
        timeAndLocation = "Hôm nay, $nowTime • Phản hồi trên App",
        rightStatusBadge = "TỰ TẮT (${elapsed}s)",
        smvText = "${cur.smvMs2} m/s²",
        aiText = "${cur.aiFallPercent}%",
        hrText = "${cur.heartRateBpm} BPM",
        spo2Text = "${cur.spo2Pct}%",
        actionSummary =
          "Người dùng bấm \"Tôi ổn (Tắt còi)\" sau $elapsed giây. Đã hủy mô phỏng SOS."
      )

    _uiState.update { it.copy(historyEvents = listOf(cancelledEvent) + it.historyEvents) }
    simulateScenario("safe")
    showToast("Đã hủy cảnh báo mô phỏng.")
  }

  fun callEmergencySos() {
    countdownJob?.cancel()
    recordSimulatedSos()
    playBeep(ToneGenerator.TONE_CDMA_EMERGENCY_RINGBACK, 400)
    showToast("Đã mô phỏng SOS. Không thực hiện cuộc gọi hay gửi tin nhắn.")
  }

  fun updateSmvThreshold(newVal: Float) {
    val rounded = ( kotlin.math.round(newVal * 2f) / 2f )
    _uiState.update { it.copy(smvThreshold = rounded) }
  }

  fun selectCountdownOption(seconds: Int) {
    _uiState.update { it.copy(selectedCountdownOption = seconds) }
  }

  fun triggerHardwareBuzzerTest() {
    if (_uiState.value.isTestingBuzzer) return
    viewModelScope.launch {
      _uiState.update { it.copy(isTestingBuzzer = true) }
      playBeep(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 400)
      if (useMqtt && !_uiState.value.demo) {
        val ok = mqttClient.publishCommand(JSONObject().apply { put("cmd", "TEST_BUZZER") }.toString())
        showToast(if (ok) "Đã gửi lệnh TEST_BUZZER tới ESP32-C3." else "Không gửi được TEST_BUZZER qua MQTT.")
      } else {
        showToast("Đang thử âm báo trên điện thoại.")
      }
      delay(1500L)
      _uiState.update { it.copy(isTestingBuzzer = false) }
    }
  }

  fun saveHardwareConfiguration() {
    if (_uiState.value.isSyncingConfig) return
    viewModelScope.launch {
      _uiState.update { it.copy(isSyncingConfig = true, configSyncedSuccess = false) }
      if (useMqtt && !_uiState.value.demo) {
        val payload = JSONObject().apply {
          put("cmd", "SET_CONFIG")
          put("smv_threshold", _uiState.value.smvThreshold.toDouble())
          put("ai_threshold", _uiState.value.aiThreshold)
        }.toString()
        mqttClient.publishCommand(payload)
      }
      delay(1100L)
      _uiState.update { it.copy(isSyncingConfig = false, configSyncedSuccess = true) }
      playBeep(ToneGenerator.TONE_PROP_ACK, 200)
      showToast("💾 Cấu hình MPU6050 & Ngưỡng ${_uiState.value.smvThreshold} m/s² đã nạp vào ESP32-C3!")
      delay(2000L)
      _uiState.update { it.copy(configSyncedSuccess = false) }
    }
  }

  fun showToast(message: String) {
    toastJob?.cancel()
    _uiState.update { it.copy(toastMessage = message) }
    toastJob =
      viewModelScope.launch {
        delay(3200L)
        _uiState.update { it.copy(toastMessage = null) }
      }
  }

  private fun playBeep(toneType: Int, durationMs: Int) {
    try {
      val toneGen = ToneGenerator(AudioManager.STREAM_NOTIFICATION, 85)
      toneGen.startTone(toneType, durationMs)
    } catch (_: Exception) {}
  }

  private fun Float.round1(): Float = kotlin.math.round(this * 10f) / 10f
}
