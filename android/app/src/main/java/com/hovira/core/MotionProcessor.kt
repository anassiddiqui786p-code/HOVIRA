package com.hovira.core

import kotlin.math.*

class MotionProcessor {

    companion object {
        const val WRIST = 0
        const val THUMB_CMC = 1
        const val THUMB_MCP = 2
        const val THUMB_IP = 3
        const val THUMB_TIP = 4
        const val INDEX_MCP = 5
        const val INDEX_PIP = 6
        const val INDEX_DIP = 7
        const val INDEX_TIP = 8
        const val MIDDLE_MCP = 9
        const val MIDDLE_PIP = 10
        const val MIDDLE_DIP = 11
        const val MIDDLE_TIP = 12
        const val RING_MCP = 13
        const val RING_PIP = 14
        const val RING_DIP = 15
        const val RING_TIP = 16
        const val PINKY_MCP = 17
        const val PINKY_PIP = 18
        const val PINKY_DIP = 19
        const val PINKY_TIP = 20

        const val GESTURE_NONE = 0
        const val GESTURE_CURSOR_MOVE = 1
        const val GESTURE_CURSOR_STOP = 2
        const val GESTURE_CLICK_LEFT = 3
        const val GESTURE_DOUBLE_CLICK = 4
        const val GESTURE_CLICK_RIGHT = 5
        const val GESTURE_SCROLL_V = 6
        const val GESTURE_DRAG_DROP = 7
        const val GESTURE_SCROLL_FAST = 8
        const val GESTURE_PAUSE_TOGGLE = 9

        const val PINCH_THRESHOLD = 0.20f
    }

    private var lastIndexCurl: Float? = null
    private var lastCurlTimestampMs: Long = 0L
    private var baselineCurl: Float = 15.0f
    private var isAirTapFlexing: Boolean = false
    private var airTapStartMs: Long = 0L
    private var peakCurl: Float = 0.0f

    fun computePalmScale(landmarks: FloatArray): Float {
        if (landmarks.size < 63) return 1.0f
        val wx = landmarks[WRIST * 3]
        val wy = landmarks[WRIST * 3 + 1]
        val wz = landmarks[WRIST * 3 + 2]

        val mx = landmarks[MIDDLE_MCP * 3]
        val my = landmarks[MIDDLE_MCP * 3 + 1]
        val mz = landmarks[MIDDLE_MCP * 3 + 2]

        val dx = mx - wx
        val dy = my - wy
        val dz = mz - wz
        val dist = sqrt(dx * dx + dy * dy + dz * dz)
        return max(dist, 1e-4f)
    }

    fun computeNormalizedPinchDistance(landmarks: FloatArray, tipA: Int, tipB: Int): Float {
        if (landmarks.size < 63) return 1.0f
        val ax = landmarks[tipA * 3]
        val ay = landmarks[tipA * 3 + 1]
        val az = landmarks[tipA * 3 + 2]

        val bx = landmarks[tipB * 3]
        val by = landmarks[tipB * 3 + 1]
        val bz = landmarks[tipB * 3 + 2]

        val dx = ax - bx
        val dy = ay - by
        val dz = az - bz
        val dist = sqrt(dx * dx + dy * dy + dz * dz)
        val scale = computePalmScale(landmarks)
        return dist / scale
    }

    fun calculateAngle3D(
        landmarks: FloatArray,
        idxA: Int,
        idxB: Int,
        idxC: Int
    ): Float {
        val ax = landmarks[idxA * 3] - landmarks[idxB * 3]
        val ay = landmarks[idxA * 3 + 1] - landmarks[idxB * 3 + 1]
        val az = landmarks[idxA * 3 + 2] - landmarks[idxB * 3 + 2]

        val cx = landmarks[idxC * 3] - landmarks[idxB * 3]
        val cy = landmarks[idxC * 3 + 1] - landmarks[idxB * 3 + 1]
        val cz = landmarks[idxC * 3 + 2] - landmarks[idxB * 3 + 2]

        val normA = sqrt(ax * ax + ay * ay + az * az)
        val normC = sqrt(cx * cx + cy * cy + cz * cz)
        if (normA < 1e-6f || normC < 1e-6f) return 0.0f

        val dot = (ax * cx + ay * cy + az * cz) / (normA * normC)
        val clampedDot = max(-1.0f, min(1.0f, dot))
        return Math.toDegrees(acos(clampedDot.toDouble())).toFloat()
    }

    fun dist3D(landmarks: FloatArray, idxA: Int, idxB: Int): Float {
        if (landmarks.size < 63) return 0.0f
        val dx = landmarks[idxA * 3] - landmarks[idxB * 3]
        val dy = landmarks[idxA * 3 + 1] - landmarks[idxB * 3 + 1]
        val dz = landmarks[idxA * 3 + 2] - landmarks[idxB * 3 + 2]
        return sqrt(dx * dx + dy * dy + dz * dz)
    }

    fun computeFingerCurl(landmarks: FloatArray, fingerIndex: Int): Float {
        if (landmarks.size < 63) return 0.0f
        return if (fingerIndex == 0) { // Thumb
            val a2 = calculateAngle3D(landmarks, THUMB_CMC, THUMB_MCP, THUMB_IP)
            val a3 = calculateAngle3D(landmarks, THUMB_MCP, THUMB_IP, THUMB_TIP)
            max(0.0f, 180.0f - a2) + max(0.0f, 180.0f - a3)
        } else {
            val base = 1 + fingerIndex * 4
            val aPip = calculateAngle3D(landmarks, base, base + 1, base + 2)
            val aDip = calculateAngle3D(landmarks, base + 1, base + 2, base + 3)
            max(0.0f, 180.0f - aPip) + max(0.0f, 180.0f - aDip)
        }
    }

    fun computeFingerFlexion(landmarks: FloatArray, fingerIndex: Int): Float {
        return computeFingerCurl(landmarks, fingerIndex)
    }

    fun isFingerExtended(landmarks: FloatArray, fingerIndex: Int): Boolean {
        if (landmarks.size < 63) return false
        if (fingerIndex == 0) { // Thumb
            val tipDist = dist3D(landmarks, THUMB_TIP, INDEX_MCP)
            val scale = computePalmScale(landmarks)
            val curl = computeFingerCurl(landmarks, 0)
            return (tipDist / scale > 0.56f) && (curl < 55.0f)
        } else {
            val base = 1 + fingerIndex * 4
            val tip = base + 3
            val pip = base + 1
            val dTipWrist = dist3D(landmarks, tip, WRIST)
            val dPipWrist = dist3D(landmarks, pip, WRIST)
            val curl = computeFingerCurl(landmarks, fingerIndex)
            return (dTipWrist > dPipWrist * 1.06f) && (curl < 75.0f)
        }
    }

    fun classifyGesture(landmarks: FloatArray, timestampMs: Long = System.currentTimeMillis()): Int {
        if (landmarks.size < 63) return GESTURE_NONE

        val isThumbExtended = isFingerExtended(landmarks, 0)
        val isIndexExtended = isFingerExtended(landmarks, 1)
        val isMiddleExtended = isFingerExtended(landmarks, 2)
        val isRingExtended = isFingerExtended(landmarks, 3)
        val isPinkyExtended = isFingerExtended(landmarks, 4)

        // Priority 1: Fist check: all 4 non-thumb fingers folded
        if (!isIndexExtended && !isMiddleExtended && !isRingExtended && !isPinkyExtended) {
            isAirTapFlexing = false
            return GESTURE_CURSOR_STOP
        }

        // Priority 2: Open palm check: all 5 fingers extended
        if (isThumbExtended && isIndexExtended && isMiddleExtended && isRingExtended && isPinkyExtended) {
            isAirTapFlexing = false
            return GESTURE_PAUSE_TOGGLE
        }

        // Priority 3: Three finger fast scroll: Index, Middle, Ring extended; Pinky folded
        if (isIndexExtended && isMiddleExtended && isRingExtended && !isPinkyExtended) {
            isAirTapFlexing = false
            return GESTURE_SCROLL_FAST
        }

        // Priority 4: Two finger normal scroll: Index and Middle extended; Ring and Pinky folded
        if (isIndexExtended && isMiddleExtended && !isRingExtended && !isPinkyExtended) {
            isAirTapFlexing = false
            return GESTURE_SCROLL_V
        }

        // Priority 5: Index extended only (Middle, Ring, Pinky folded)
        if (isIndexExtended && !isMiddleExtended && !isRingExtended && !isPinkyExtended) {
            val middleCurl = computeFingerCurl(landmarks, 2)

            // Right-click discrimination: strictly rejected if middle finger is folded into palm (curl >= 95 deg)
            if (middleCurl < 95.0f) {
                val pinchThumbMiddle = computeNormalizedPinchDistance(landmarks, THUMB_TIP, MIDDLE_TIP)
                if (pinchThumbMiddle < PINCH_THRESHOLD) {
                    isAirTapFlexing = false
                    return GESTURE_CLICK_RIGHT
                }
            }

            // Thumb-to-Index Pinch
            val pinchThumbIndex = computeNormalizedPinchDistance(landmarks, THUMB_TIP, INDEX_TIP)
            if (pinchThumbIndex < PINCH_THRESHOLD) {
                isAirTapFlexing = false
                return GESTURE_CLICK_LEFT
            }

            // Dynamic Air-Tap Detection (Index finger deflection and rebound)
            val indexCurl = computeFingerCurl(landmarks, 1)
            val prevCurl = lastIndexCurl
            val prevMs = lastCurlTimestampMs
            var airTapClicked = false

            if (prevCurl != null && prevMs > 0 && timestampMs > prevMs) {
                val dtS = max(1e-4f, (timestampMs - prevMs) / 1000.0f)
                val angularVel = (indexCurl - prevCurl) / dtS

                if (!isAirTapFlexing) {
                    if (abs(angularVel) < 45.0f && indexCurl < 40.0f) {
                        baselineCurl = 0.92f * baselineCurl + 0.08f * indexCurl
                    }
                    val deflection = indexCurl - baselineCurl
                    if (deflection >= 10.0f && angularVel >= 120.0f) {
                        isAirTapFlexing = true
                        airTapStartMs = timestampMs
                        peakCurl = indexCurl
                    }
                } else {
                    val elapsedMs = timestampMs - airTapStartMs
                    if (indexCurl > peakCurl) peakCurl = indexCurl

                    if (elapsedMs > 260 || indexCurl > 85.0f) {
                        isAirTapFlexing = false
                    } else if (angularVel < -40.0f && (peakCurl - baselineCurl) >= 20.0f) {
                        if (indexCurl <= baselineCurl + 8.0f && elapsedMs >= 40) {
                            airTapClicked = true
                            isAirTapFlexing = false
                        }
                    }
                }
            }

            lastIndexCurl = indexCurl
            lastCurlTimestampMs = timestampMs

            if (airTapClicked) {
                return GESTURE_CLICK_LEFT
            }

            return GESTURE_CURSOR_MOVE
        }

        isAirTapFlexing = false
        return GESTURE_CURSOR_STOP
    }
}
