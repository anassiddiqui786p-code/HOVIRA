package com.hovira.mode_c

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Path
import android.view.accessibility.AccessibilityEvent

class HoviraAccessibilityService : AccessibilityService() {

    companion object {
        var instance: HoviraAccessibilityService? = null
            private set
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // No-op for gesture control
    }

    override fun onInterrupt() {
        // Handle interruption
    }

    /**
     * Injects synthetic tap at screen coordinates (x, y).
     */
    fun performTap(x: Float, y: Float) {
        val path = Path().apply {
            moveTo(x, y)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, 40)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        dispatchGesture(gesture, null, null)
    }

    /**
     * Injects synthetic swipe / scroll gesture between two points.
     */
    fun performSwipe(startX: Float, startY: Float, endX: Float, endY: Float, durationMs: Long = 200) {
        val path = Path().apply {
            moveTo(startX, startY)
            lineTo(endX, endY)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, durationMs)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        dispatchGesture(gesture, null, null)
    }

    fun triggerBack() {
        performGlobalAction(GLOBAL_ACTION_BACK)
    }

    fun triggerHome() {
        performGlobalAction(GLOBAL_ACTION_HOME)
    }

    fun triggerRecents() {
        performGlobalAction(GLOBAL_ACTION_RECENTS)
    }
}
