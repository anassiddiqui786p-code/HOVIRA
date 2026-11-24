package com.hovira.ui.view

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.*
import android.util.AttributeSet
import android.view.View
import android.view.animation.LinearInterpolator
import kotlin.math.*

class GestureAnimationView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    companion object {
        const val GESTURE_MOVE = 1
        const val GESTURE_AIR_TAP = 2
        const val GESTURE_DOUBLE_TAP = 3
        const val GESTURE_SCROLL_NORMAL = 4
        const val GESTURE_SCROLL_FAST = 5
        const val GESTURE_RIGHT_CLICK = 6
        const val GESTURE_DRAG_DROP = 7
        const val GESTURE_FIST_STOP = 8
        const val GESTURE_PAUSE_PALM = 9
    }

    private var currentGesture = GESTURE_MOVE
    private var animProgress = 0f
    private val animator: ValueAnimator = ValueAnimator.ofFloat(0f, 1f).apply {
        duration = 2000L
        repeatCount = ValueAnimator.INFINITE
        interpolator = LinearInterpolator()
        addUpdateListener {
            animProgress = it.animatedValue as Float
            postInvalidateOnAnimation()
        }
    }

    private val cyanPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#38BDF8")
        style = Paint.Style.STROKE
        strokeWidth = 6f
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }

    private val cyanFill = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#38BDF8")
        style = Paint.Style.FILL
    }

    private val accentGlowPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#0EA5E9")
        style = Paint.Style.STROKE
        strokeWidth = 3f
    }

    private val amberPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#F59E0B")
        style = Paint.Style.STROKE
        strokeWidth = 5f
        strokeCap = Paint.Cap.ROUND
    }

    private val redPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#EF4444")
        style = Paint.Style.STROKE
        strokeWidth = 6f
        strokeCap = Paint.Cap.ROUND
    }

    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textSize = 32f
        textAlign = Paint.Align.CENTER
        typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
    }

    private val subTextPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#94A3B8")
        textSize = 22f
        textAlign = Paint.Align.CENTER
    }

    private val gridPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#1E293B")
        style = Paint.Style.STROKE
        strokeWidth = 2f
    }

    init {
        animator.start()
    }

    fun setGesture(gestureType: Int) {
        if (currentGesture != gestureType) {
            currentGesture = gestureType
            animProgress = 0f
            animator.currentPlayTime = 0
            invalidate()
        }
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (!animator.isRunning) animator.start()
    }

    override fun onDetachedFromWindow() {
        animator.cancel()
        super.onDetachedFromWindow()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0f || h <= 0f) return

        val cx = w / 2f
        val cy = h / 2f + 10f

        // Draw background grid lines for spatial motion cues
        drawMotionGrid(canvas, w, h)

        when (currentGesture) {
            GESTURE_MOVE -> drawMoveAnimation(canvas, cx, cy)
            GESTURE_AIR_TAP -> drawAirTapAnimation(canvas, cx, cy)
            GESTURE_DOUBLE_TAP -> drawDoubleTapAnimation(canvas, cx, cy)
            GESTURE_SCROLL_NORMAL -> drawScrollAnimation(canvas, cx, cy, isFast = false)
            GESTURE_SCROLL_FAST -> drawScrollAnimation(canvas, cx, cy, isFast = true)
            GESTURE_RIGHT_CLICK -> drawRightClickAnimation(canvas, cx, cy)
            GESTURE_DRAG_DROP -> drawDragDropAnimation(canvas, cx, cy)
            GESTURE_FIST_STOP -> drawFistStopAnimation(canvas, cx, cy)
            GESTURE_PAUSE_PALM -> drawPausePalmAnimation(canvas, cx, cy)
        }
    }

    private fun drawMotionGrid(canvas: Canvas, w: Float, h: Float) {
        var x = 40f
        while (x < w) {
            canvas.drawLine(x, 0f, x, h, gridPaint)
            x += 60f
        }
        var y = 20f
        while (y < h) {
            canvas.drawLine(0f, y, w, y, gridPaint)
            y += 50f
        }
    }

    // 1. Move Cursor: Pointing hand moves smoothly in infinity loop / circle with cursor trail
    private fun drawMoveAnimation(canvas: Canvas, cx: Float, cy: Float) {
        val angle = animProgress * 2f * Math.PI.toFloat()
        val offsetX = 70f * sin(angle)
        val offsetY = 35f * sin(2f * angle)

        val hx = cx + offsetX
        val hy = cy + offsetY

        // Draw cursor target trail
        cyanPaint.alpha = 60
        canvas.drawCircle(cx, cy, 65f, cyanPaint)
        cyanPaint.alpha = 255

        // Draw stylized pointing hand
        drawHandSkeleton(canvas, hx, hy, indexStraight = true, middleStraight = false, ringStraight = false)

        // Draw cursor dot at fingertip
        val tipX = hx - 4f
        val tipY = hy - 65f
        canvas.drawCircle(tipX, tipY, 7f, cyanFill)

        // Expanding motion ping
        accentGlowPaint.alpha = ((1f - (animProgress % 0.5f) * 2f) * 200).toInt().coerceIn(0, 255)
        canvas.drawCircle(tipX, tipY, 10f + (animProgress % 0.5f) * 35f, accentGlowPaint)
        accentGlowPaint.alpha = 255

        canvas.drawText("👆 Moving Smoothly", cx, cy + 95f, textPaint)
        canvas.drawText("1€ Filter + Ballistic Acceleration", cx, cy + 125f, subTextPaint)
    }

    // 2. Air-Tap Click: Finger dips down and rebounds with ripple click
    private fun drawAirTapAnimation(canvas: Canvas, cx: Float, cy: Float) {
        val phase = animProgress % 0.5f / 0.5f  // 2 cycles per loop
        val isFlexing = phase in 0.2f..0.5f
        val dipOffset = if (phase in 0.2f..0.35f) {
            ((phase - 0.2f) / 0.15f) * 24f
        } else if (phase in 0.35f..0.5f) {
            (1f - (phase - 0.35f) / 0.15f) * 24f
        } else {
            0f
        }

        drawHandSkeleton(canvas, cx, cy, indexStraight = dipOffset < 10f, indexFlexDip = dipOffset)

        val tipX = cx - 4f
        val tipY = cy - 65f + dipOffset
        canvas.drawCircle(tipX, tipY, 7f, cyanFill)

        // Draw click ripple when finger hits bottom and returns
        if (phase >= 0.35f) {
            val ripProgress = (phase - 0.35f) / 0.15f
            cyanPaint.alpha = ((1f - ripProgress) * 255).toInt().coerceIn(0, 255)
            canvas.drawCircle(tipX, cy - 65f, 10f + ripProgress * 45f, cyanPaint)
            cyanPaint.alpha = 255

            cyanFill.alpha = ((1f - ripProgress) * 255).toInt().coerceIn(0, 255)
            canvas.drawText("CLICK!", tipX, cy - 85f - ripProgress * 20f, textPaint)
            cyanFill.alpha = 255
        }

        canvas.drawText("👆 Dynamic Index Air-Tap", cx, cy + 95f, textPaint)
        canvas.drawText("Dip finger down & up (zero cursor drift)", cx, cy + 125f, subTextPaint)
    }

    // 3. Double Tap: Two quick air-taps in rhythm
    private fun drawDoubleTapAnimation(canvas: Canvas, cx: Float, cy: Float) {
        val t = animProgress * 4f
        val tapNum = if ((t % 2f) < 1f) 1 else 2
        val tapPhase = (t % 1f)
        val dipOffset = if (tapPhase in 0.1f..0.4f) sin((tapPhase - 0.1f) / 0.3f * Math.PI.toFloat()) * 22f else 0f

        drawHandSkeleton(canvas, cx, cy, indexStraight = dipOffset < 10f, indexFlexDip = dipOffset)

        val tipX = cx - 4f
        val tipY = cy - 65f + dipOffset
        canvas.drawCircle(tipX, tipY, 7f, cyanFill)

        if (tapPhase > 0.35f) {
            val rip = (tapPhase - 0.35f) / 0.65f
            cyanPaint.alpha = ((1f - rip) * 255).toInt().coerceIn(0, 255)
            canvas.drawCircle(tipX, cy - 65f, 12f + rip * 40f, cyanPaint)
            cyanPaint.alpha = 255
            canvas.drawText("TAP #$tapNum", tipX, cy - 90f, textPaint)
        }

        canvas.drawText("⏱️ Double Click Cadence", cx, cy + 95f, textPaint)
        canvas.drawText("2 quick air-taps within 340 ms", cx, cy + 125f, subTextPaint)
    }

    // 4 & 5. Normal & Fast Scroll: 2 or 3 fingers moving vertically with arrows
    private fun drawScrollAnimation(canvas: Canvas, cx: Float, cy: Float, isFast: Boolean) {
        val speed = if (isFast) 2f else 1f
        val scrollY = sin(animProgress * 2f * Math.PI.toFloat() * speed) * (if (isFast) 45f else 30f)

        val hx = cx
        val hy = cy + scrollY

        drawHandSkeleton(
            canvas, hx, hy,
            indexStraight = true,
            middleStraight = true,
            ringStraight = isFast
        )

        // Draw animated scroll chevron arrows
        val arrowAlpha = (abs(cos(animProgress * 4f * Math.PI.toFloat())) * 255).toInt().coerceIn(80, 255)
        cyanPaint.alpha = arrowAlpha

        val arrowY = cy - 90f + (if (scrollY > 0) 15f else -15f)
        val p = Path()
        p.moveTo(cx - 20f, arrowY)
        p.lineTo(cx, arrowY - 18f * (if (scrollY < 0) 1f else -1f))
        p.lineTo(cx + 20f, arrowY)
        canvas.drawPath(p, cyanPaint)

        if (isFast) {
            // Second double arrow
            p.reset()
            p.moveTo(cx - 20f, arrowY - 14f * (if (scrollY < 0) 1f else -1f))
            p.lineTo(cx, arrowY - 32f * (if (scrollY < 0) 1f else -1f))
            p.lineTo(cx + 20f, arrowY - 14f * (if (scrollY < 0) 1f else -1f))
            canvas.drawPath(p, cyanPaint)
        }
        cyanPaint.alpha = 255

        if (isFast) {
            canvas.drawText("⚡ 3-Finger Fast Scroll (6x)", cx, cy + 95f, textPaint)
            canvas.drawText("Index + Middle + Ring extended", cx, cy + 125f, subTextPaint)
        } else {
            canvas.drawText("✌️ 2-Finger Normal Scroll (1x)", cx, cy + 95f, textPaint)
            canvas.drawText("Index + Middle extended together", cx, cy + 125f, subTextPaint)
        }
    }

    // 6. Right Click: Middle finger tap / active condyle contact
    private fun drawRightClickAnimation(canvas: Canvas, cx: Float, cy: Float) {
        val tapPhase = (animProgress * 2f) % 1f
        val midDip = if (tapPhase in 0.2f..0.5f) sin((tapPhase - 0.2f) / 0.3f * Math.PI.toFloat()) * 24f else 0f

        drawHandSkeleton(canvas, cx, cy, indexStraight = true, middleStraight = true, middleFlexDip = midDip)

        // Draw context menu badge popping up
        if (tapPhase >= 0.3f) {
            val rip = (tapPhase - 0.3f) / 0.7f
            amberPaint.alpha = ((1f - rip) * 255).toInt().coerceIn(0, 255)
            canvas.drawRoundRect(cx + 40f, cy - 80f, cx + 130f, cy - 10f, 10f, 10f, amberPaint)
            amberPaint.alpha = 255
            canvas.drawText("MENU", cx + 85f, cy - 40f, textPaint)
        }

        canvas.drawText("🖱️ Right Click (Active Middle)", cx, cy + 95f, textPaint)
        canvas.drawText("Curled middle strictly rejects false clicks", cx, cy + 125f, subTextPaint)
    }

    // 7. Drag & Drop: Thumb+Index pinch, box attaches, moves, drops
    private fun drawDragDropAnimation(canvas: Canvas, cx: Float, cy: Float) {
        val dragX = if (animProgress in 0.25f..0.75f) {
            ((animProgress - 0.25f) / 0.5f - 0.5f) * 120f
        } else if (animProgress > 0.75f) {
            60f
        } else {
            -60f
        }

        val isPinching = animProgress in 0.2f..0.8f
        val hx = cx + dragX
        val hy = cy

        drawHandSkeleton(canvas, hx, hy, indexStraight = true, isPinching = isPinching)

        // Draw dragged window / box
        val boxX = hx + 15f
        val boxY = hy - 40f
        val boxPaint = if (isPinching) cyanPaint else amberPaint
        canvas.drawRoundRect(boxX, boxY, boxX + 44f, boxY + 36f, 8f, 8f, boxPaint)

        if (isPinching) {
            canvas.drawText("DRAGGING", hx, hy - 70f, textPaint)
        } else {
            canvas.drawText("RELEASED", hx, hy - 70f, subTextPaint)
        }

        canvas.drawText("🧲 Drag & Drop (Pinch Hold > 280ms)", cx, cy + 95f, textPaint)
        canvas.drawText("Hold pinch to move, open or fist to drop", cx, cy + 125f, subTextPaint)
    }

    // 8. Fist Stop: Hand clenches into red stop shield
    private fun drawFistStopAnimation(canvas: Canvas, cx: Float, cy: Float) {
        val isClenched = (animProgress % 1f) > 0.3f
        if (isClenched) {
            // Clenched fist
            canvas.drawRoundRect(cx - 35f, cy - 35f, cx + 35f, cy + 40f, 20f, 20f, redPaint)
            val pulse = (animProgress % 0.5f) * 2f
            redPaint.alpha = ((1f - pulse) * 200).toInt().coerceIn(0, 255)
            canvas.drawCircle(cx, cy, 50f + pulse * 40f, redPaint)
            redPaint.alpha = 255
            canvas.drawText("STOP", cx, cy + 8f, textPaint)
        } else {
            drawHandSkeleton(canvas, cx, cy, indexStraight = true)
        }

        canvas.drawText("✊ Emergency Hard Stop", cx, cy + 95f, textPaint)
        canvas.drawText("Clenched fist releases all holds instantly", cx, cy + 125f, subTextPaint)
    }

    // 9. Pause Palm: Flat open palm with circular radar scan
    private fun drawPausePalmAnimation(canvas: Canvas, cx: Float, cy: Float) {
        // Flat open hand (all fingers extended)
        drawHandSkeleton(canvas, cx, cy, indexStraight = true, middleStraight = true, ringStraight = true, pinkyStraight = true, thumbSpread = true)

        // Radar scanning arc
        val scanRadius = (animProgress % 1f) * 85f
        accentGlowPaint.alpha = ((1f - (animProgress % 1f)) * 220).toInt().coerceIn(0, 255)
        canvas.drawCircle(cx, cy - 20f, scanRadius, accentGlowPaint)
        accentGlowPaint.alpha = 255

        canvas.drawText("🖐️ Pause / Resume (Open Palm)", cx, cy + 95f, textPaint)
        canvas.drawText("Hold open flat palm steady for 1.0s", cx, cy + 125f, subTextPaint)
    }

    private fun drawHandSkeleton(
        canvas: Canvas,
        x: Float,
        y: Float,
        indexStraight: Boolean = false,
        middleStraight: Boolean = false,
        ringStraight: Boolean = false,
        pinkyStraight: Boolean = false,
        thumbSpread: Boolean = false,
        isPinching: Boolean = false,
        indexFlexDip: Float = 0f,
        middleFlexDip: Float = 0f
    ) {
        // Palm Base (Wrist P0 -> MCP joints)
        val p = Path()
        val wristX = x
        val wristY = y + 40f

        // Draw Palm rounded block
        canvas.drawRoundRect(x - 30f, y - 10f, x + 30f, wristY, 14f, 14f, cyanPaint)

        // Index Finger
        p.reset()
        p.moveTo(x - 14f, y - 10f)
        if (indexStraight) {
            val tipY = y - 65f + indexFlexDip
            p.lineTo(x - 14f, tipY)
        } else {
            p.lineTo(x - 14f, y + 8f) // Curled into palm
        }
        canvas.drawPath(p, cyanPaint)

        // Middle Finger
        p.reset()
        p.moveTo(x, y - 10f)
        if (middleStraight) {
            val tipY = y - 68f + middleFlexDip
            p.lineTo(x, tipY)
        } else {
            p.lineTo(x, y + 10f)
        }
        canvas.drawPath(p, cyanPaint)

        // Ring Finger
        p.reset()
        p.moveTo(x + 14f, y - 10f)
        if (ringStraight) {
            p.lineTo(x + 14f, y - 64f)
        } else {
            p.lineTo(x + 14f, y + 8f)
        }
        canvas.drawPath(p, cyanPaint)

        // Pinky Finger
        p.reset()
        p.moveTo(x + 26f, y - 5f)
        if (pinkyStraight) {
            p.lineTo(x + 26f, y - 50f)
        } else {
            p.lineTo(x + 24f, y + 10f)
        }
        canvas.drawPath(p, cyanPaint)

        // Thumb
        p.reset()
        p.moveTo(x - 26f, y + 15f)
        if (isPinching) {
            // Reaches towards index tip
            p.lineTo(x - 12f, y - 35f)
        } else if (thumbSpread) {
            p.lineTo(x - 48f, y - 5f)
        } else {
            p.lineTo(x - 34f, y + 5f) // Relaxed neutral
        }
        canvas.drawPath(p, cyanPaint)
    }
}
