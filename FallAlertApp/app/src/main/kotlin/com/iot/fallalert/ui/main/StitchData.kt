package com.iot.fallalert.ui.main

import org.json.JSONArray
import org.json.JSONObject

internal fun FallGuardUiState.pageData(tab: String): String {
  val events = JSONArray()
  if (tab == "history") historyEvents.forEach { event ->
    events.put(JSONObject().apply {
      put("kind", event.category.name)
      put("title", event.title)
      put("time", event.timeAndLocation.substringAfter(", ").take(8))
      put("day", event.timeAndLocation.substringBefore(","))
      put("details", "SMV ${event.smvText} · AI Fall ${event.aiText} · ${event.hrText} · SpO₂ ${event.spo2Text}")
    })
  }
  return JSONObject().apply {
    put("tab", tab)
    put("connected", connected)
    put("mqttConnected", mqttConnected)
    put("esp32Online", esp32Online)
    put("elderlyMuted", elderlyMuted)
    put("buzzerState", buzzerHardwareState)
    put("demo", demo)
    put("waiting", waiting)
    put("worn", worn)
    put("clock", systemClock)
    put("updated", if (demo) systemClock else updated)
    put("mode", scenarioMode.name)
    put("description", heroSubtitle)
    put("alert", liveAlert || (demo && scenarioMode == ScenarioMode.REAL_FALL))
    put("seconds", countdownSeconds)
    put("heart", heartRateBpm)
    put("oxygen", spo2Pct)
    put("ai", aiFallPercent)
    put("smv", smvMs2)
    put("aiLimit", aiThreshold)
    put("smvLimit", smvThreshold)
    put("aiPassed", if (demo) aiFallPercent >= aiThreshold else layer1Passed)
    put("smvPassed", if (demo) smvMs2 > smvThreshold else layer2Passed)
    put("buzzer", buzzerEnabled)
    put("ringing", isBuzzerAlerting && buzzerEnabled)
    put("heartAlerts", heartAlerts)
    put("delay", selectedCountdownOption)
    put("name", emergencyContactName)
    put("phone", emergencyPhone)
    put("events", events)
    put("count", historyEvents.size)
  }.toString()
}

