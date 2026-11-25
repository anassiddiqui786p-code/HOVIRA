package com.hovira.mode_c

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PixelFormat
import android.os.Build
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import com.hovira.core.MotionProcessor

/**
 * HOVIRA Hardware-Accelerated Floating Cursor Overlay (Mode C UI)
 * Renders spatial cursor position, gesture feedback rings, and stillness lock status over all apps.
 */
class CursorOverlayView(context: Context) : View(context) {

    private val windowManager = context.getSystemService(Context.WINDOW_SERVICE) as WindowManager

    private val paintInner = Paint().apply {
        color = Color.parseColor("#38BDF8") // Cyan default
        style = Paint.Style.FILL
        isAntiAlias = true
    }

    private val paintOuter = Paint().apply {
        color = Color.WHITE
        style = Paint.Style.STROKE
        strokeWidth = 3.5f
        isAntiAlias = true
    }

    private val paintRipple = Paint().apply {
        color = Color.parseColor("#34D399") // Emerald pulse
        style = Paint.Style.STROKE
        strokeWidth = 2.5f
        isAntiAlias = true
    }

    private var cursorX: Float = 500f
    private var cursorY: Float = 800f
    private var isLocked: Boolean = false
    private var currentGesture: Int = MotionProcessor.GESTURE_CURSOR_MOVE
    private var rippleRadius: Float = 0f
    private var isRippling: Boolean = false

    private val layoutParams = WindowManager.LayoutParams().apply {
        width = WindowManager.LayoutParams.MATCH_PARENT
        height = WindowManager.LayoutParams.MATCH_PARENT
        @Suppress("DEPRECATION")
        type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            WindowManager.LayoutParams.TYPE_PHONE
        }
        flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
                WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS
        format = PixelFormat.TRANSLUCENT
        gravity = Gravity.TOP or Gravity.START
    }

    fun attach() {
        if (parent == null) {
            try {
                windowManager.addView(this, layoutParams)
            } catch (e: Exception) {
                // Overlay permission may not be granted yet
            }
        }
    }

    fun detach() {
        if (parent != null) {
            try {
                windowManager.removeView(this)
            } catch (e: Exception) {
                // Ignore
            }
        }
    }

    fun updatePosition(x: Float, y: Float, locked: Boolean = false, gesture: Int = MotionProcessor.GESTURE_CURSOR_MOVE) {
        cursorX = x
        cursorY = y
        isLocked = locked
        currentGesture = gesture

        // Dynamic color scheme based on gesture
        when (gesture) {
            MotionProcessor.GESTURE_CLICK_LEFT, MotionProcessor.GESTURE_DOUBLE_CLICK -> {
                paintInner.color = Color.parseColor("#10B981") // Emerald Green
                triggerRipple()
            }
            MotionProcessor.GESTURE_CLICK_RIGHT -> {
                paintInner.color = Color.parseColor("#8B5CF6") // Purple
                triggerRipple()
            }
            MotionProcessor.GESTURE_SCROLL_V -> {
                paintInner.color = Color.parseColor("#F59E0B") // Amber
            }
            MotionProcessor.GESTURE_SCROLL_FAST -> {
                paintInner.color = Color.parseColor("#EF4444") // Coral Red
            }
            MotionProcessor.GESTURE_DRAG_DROP -> {
                paintInner.color = Color.parseColor("#EC4899") // Hot Pink
            }
            MotionProcessor.GESTURE_CURSOR_STOP -> {
                paintInner.color = Color.parseColor("#64748B") // Slate Muted
            }
            else -> {
                paintInner.color = Color.parseColor("#38BDF8") // HOVIRA Cyan
            }
        }

        invalidate()
    }

    private fun triggerRipple() {
        isRippling = true
        rippleRadius = 14f
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)

        val baseRadius = if (isLocked) 9f else 14f

        // Draw inner cursor dot
        canvas.drawCircle(cursorX, cursorY, baseRadius, paintInner)

        // Draw outer high-contrast border
        canvas.drawCircle(cursorX, cursorY, baseRadius + 3.5f, paintOuter)

        // Draw animated click ripple if active
        if (isRippling) {
            canvas.drawCircle(cursorX, cursorY, rippleRadius, paintRipple)
            rippleRadius += 4f
            if (rippleRadius > 36f) {
                isRippling = false
            } else {
                postInvalidateOnAnimation()
            }
        }
    }
}
