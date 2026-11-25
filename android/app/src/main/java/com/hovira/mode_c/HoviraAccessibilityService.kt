package com.hovira.mode_c

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Path
import android.os.Handler
import android.os.Looper
import android.view.accessibility.AccessibilityEvent

/**
 * HOVIRA Native Accessibility Service (Mode C Engine)
 * Translates spatial hand gestures directly into synthetic touchscreen events and system navigation.
 */
class HoviraAccessibilityService : AccessibilityService() {

    companion object {
        var instance: HoviraAccessibilityService? = null
            private set
    }

    private val mainHandler = Handler(Looper.getMainLooper())

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Mode C focuses exclusively on gesture injection
    }

    override fun onInterrupt() {
        // Handled gracefully
    }

    /**
     * Injects synthetic single tap at screen coordinates (x, y).
     */
    fun performTap(x: Float, y: Float) {
        val path = Path().apply {
            moveTo(x, y)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, 45)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        dispatchGesture(gesture, null, null)
    }

    /**
     * Injects synthetic double tap at screen coordinates (x, y).
     */
    fun performDoubleTap(x: Float, y: Float) {
        performTap(x, y)
        mainHandler.postDelayed({
            performTap(x, y)
        }, 90)
    }

    /**
     * Injects synthetic long press at screen coordinates (x, y).
     */
    fun performLongPress(x: Float, y: Float, durationMs: Long = 650) {
        val path = Path().apply {
            moveTo(x, y)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, durationMs)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        dispatchGesture(gesture, null, null)
    }

    /**
     * Injects synthetic swipe / scroll gesture between two points.
     */
    fun performSwipe(startX: Float, startY: Float, endX: Float, endY: Float, durationMs: Long = 180) {
        val path = Path().apply {
            moveTo(startX, startY)
            lineTo(endX, endY)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, durationMs)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        dispatchGesture(gesture, null, null)
    }

    /**
     * Injects sustained drag gesture from start to destination.
     */
    fun performDrag(startX: Float, startY: Float, endX: Float, endY: Float, durationMs: Long = 350) {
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

    fun triggerNotifications() {
        performGlobalAction(GLOBAL_ACTION_NOTIFICATIONS)
    }
}
