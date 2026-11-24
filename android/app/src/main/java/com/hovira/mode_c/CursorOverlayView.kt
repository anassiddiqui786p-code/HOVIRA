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

class CursorOverlayView(context: Context) : View(context) {

    private val windowManager = context.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    private val paintInner = Paint().apply {
        color = Color.parseColor("#38BDF8") // HOVIRA Cyan
        style = Paint.Style.FILL
        isAntiAlias = true
    }
    private val paintOuter = Paint().apply {
        color = Color.WHITE
        style = Paint.Style.STROKE
        strokeWidth = 3f
        isAntiAlias = true
    }

    private var cursorX: Float = 500f
    private var cursorY: Float = 800f
    private var isLocked: Boolean = false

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
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        format = PixelFormat.TRANSLUCENT
        gravity = Gravity.TOP or Gravity.START
    }

    fun attach() {
        if (parent == null) {
            windowManager.addView(this, layoutParams)
        }
    }

    fun detach() {
        if (parent != null) {
            windowManager.removeView(this)
        }
    }

    fun updatePosition(x: Float, y: Float, locked: Boolean = false) {
        cursorX = x
        cursorY = y
        isLocked = locked
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val radius = if (isLocked) 8f else 12f
        canvas.drawCircle(cursorX, cursorY, radius, paintInner)
        canvas.drawCircle(cursorX, cursorY, radius + 4f, paintOuter)
    }
}
