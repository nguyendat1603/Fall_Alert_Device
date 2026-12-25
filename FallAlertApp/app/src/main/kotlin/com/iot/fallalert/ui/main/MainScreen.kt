package com.iot.fallalert.ui.main

import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.res.AssetManager
import android.net.Uri
import android.webkit.WebChromeClient
import android.widget.Toast
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import org.json.JSONObject
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

private val screens = mapOf(
  "home" to "fallalert_trang_ch",
  "history" to "fallalert_l_ch_s",
  "settings" to "fallalert_c_i_t"
)

// Stitch exports three standalone documents with fragment links and a CDN-based head.
// Keep the exported body and resolve the stylesheet and tab links inside the APK.
internal fun AssetManager.stitchPage(tab: String): String {
  val path = "${screens.getValue(tab)}/code.html"
  val source = open(path).bufferedReader().use { it.readText() }
  val page = source.substringBefore("<script") +
    """<link rel="stylesheet" href="stitch.css">""" +
    source.substring(source.indexOf("<style>"))
  return page
    .replace("</head>", """<style>body{visibility:hidden}</style></head>""")
    .replace("</body>", """<script src="stitch.js"></script></body>""")
    .replace("../home-monitoring/FallAlertHome.html", "#home")
    .replace("../history/FallAlertHistory.html", "#history")
    .replace("../settings/FallAlertSettings.html", "#settings")
    .replace("href=\"#", "href=\"https://fallalert.invalid/")
}

private fun chooseSource(context: Context, model: MainScreenViewModel) {
  val choices = arrayOf("ESP32-C3 · MQTT (broker.emqx.io)", "ESP32-C3 · USB OTG",
    "Giả lập · An toàn", "Giả lập · Vận động mạnh",
    "Giả lập · Té ngã", "Giả lập · Nhịp tim", "Giả lập · Ngẫu nhiên")
  val modes = listOf("safe", "false_alarm", "real_fall", "cardio", "random")
  AlertDialog.Builder(context).setTitle("Nguồn dữ liệu").setItems(choices) { _, index ->
    when (index) {
      0 -> model.action("mqtt", "")
      1 -> model.action("usb", "")
      else -> model.action("demo", modes[index - 2])
    }
  }.show()
}

@Composable
fun MainScreen(model: MainScreenViewModel = viewModel()) {
  val state by model.uiState.collectAsStateWithLifecycle()
  val context = LocalContext.current
  var tab by rememberSaveable { mutableStateOf("home") }
  var loaded by remember { mutableStateOf(false) }
  BackHandler(enabled = tab != "home") { tab = "home" }
  LaunchedEffect(state.liveAlert || (state.demo && state.scenarioMode == ScenarioMode.REAL_FALL) ||
    state.scenarioMode == ScenarioMode.ELDERLY_MUTED_FALL) {
    if (state.liveAlert || (state.demo && state.scenarioMode == ScenarioMode.REAL_FALL) ||
      state.scenarioMode == ScenarioMode.ELDERLY_MUTED_FALL) tab = "home"
  }
  LaunchedEffect(state.toastMessage) {
    state.toastMessage?.let { Toast.makeText(context, it, Toast.LENGTH_SHORT).show() }
  }

  AndroidView(
    modifier = Modifier.fillMaxSize().safeDrawingPadding(),
    factory = { host ->
      WebView(host).apply {
        settings.blockNetworkLoads = true
        settings.allowFileAccess = false
        settings.allowContentAccess = false
        settings.javaScriptEnabled = true
        webChromeClient = WebChromeClient()
        webViewClient = object : WebViewClient() {
          override fun onPageFinished(view: WebView, url: String) {
            loaded = true
          }

          override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val uri = request.url
            if (!request.isForMainFrame || uri.host != "fallalert.invalid") return true
            val destination = uri.lastPathSegment ?: return true
            when (destination) {
              in screens -> tab = destination
              "source" -> chooseSource(context, model)
              "dial" -> {
                val phone = model.uiState.value.emergencyPhone
                if (phone.isBlank()) tab = "settings"
                else try {
                  context.startActivity(Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", phone, null)))
                } catch (_: ActivityNotFoundException) {
                  model.showToast("Không tìm thấy ứng dụng gọi điện.")
                }
              }
              else -> model.action(destination, uri.getQueryParameter("value").orEmpty())
            }
            return true
          }
        }
      }
    },
    onRelease = { it.destroy() },
    update = { browser ->
      val pageReady = loaded
      if (browser.tag != tab) {
        loaded = false
        browser.tag = tab
        browser.loadDataWithBaseURL("file:///android_asset/", browser.context.assets.stitchPage(tab),
          "text/html", "UTF-8", null)
      } else if (pageReady) {
        val json = JSONObject.quote(state.pageData(tab))
        browser.evaluateJavascript("window.render && window.render(JSON.parse($json))", null)
      }
    }
  )
}
