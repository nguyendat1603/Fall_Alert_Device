package com.iot.fallalert.ui.main

import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MainScreenTest {
  @Test
  fun exportedPagesIncludeLocalStylesAndTabLinks() {
    val assets = InstrumentationRegistry.getInstrumentation().targetContext.assets
    val screens = mapOf("home" to "An toàn", "history" to "Lịch sử sự kiện", "settings" to "Thử còi")
    for ((tab, title) in screens) {
      val page = assets.stitchPage(tab)
      assertTrue(page.contains(title))
      assertTrue(page.contains("stitch.css"))
      assertFalse(page.contains("cdn.tailwindcss.com"))
      for (target in screens.keys) assertTrue(page.contains("https://fallalert.invalid/$target"))
    }
    assets.open("stitch.css").use { assertTrue(it.read() >= 0) }
  }
}
