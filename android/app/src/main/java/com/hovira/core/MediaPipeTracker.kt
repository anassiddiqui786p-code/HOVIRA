package com.hovira.core

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Matrix
import android.util.Log
import androidx.camera.core.ImageProxy
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.core.Delegate
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarker
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarkerResult
import java.io.File
import java.io.FileOutputStream

class MediaPipeTracker(
    private val context: Context,
    private val onResult: (HandLandmarkerResult, Long) -> Unit,
    private val onError: (String) -> Unit
) {
    companion object {
        private const val TAG = "MediaPipeTracker"
        private const val MODEL_NAME = "hand_landmarker.task"
    }

    private var handLandmarker: HandLandmarker? = null
    private var lastProcessedTimestampMs: Long = 0L

    init {
        initLandmarker(useGpu = true)
    }

    private fun getOrExtractModelPath(): String {
        // Priority 1: Extract model to internal files directory so MediaPipe can access
        // a real absolute filesystem path with forward/backward slashes.
        // This avoids native C++ RET_CHECK failures in resource_util_android.cc:86
        // when relative asset paths without slashes are supplied.
        val modelDir = File(context.filesDir, "models")
        if (!modelDir.exists()) {
            modelDir.mkdirs()
        }
        val targetFile = File(modelDir, MODEL_NAME)

        val assetCandidates = listOf("models/$MODEL_NAME", MODEL_NAME)
        for (assetPath in assetCandidates) {
            try {
                context.assets.open(assetPath).use { input ->
                    val assetLength = try {
                        val fd = context.assets.openFd(assetPath)
                        val len = fd.length
                        fd.close()
                        len
                    } catch (_: Exception) {
                        input.available().toLong()
                    }

                    if (!targetFile.exists() || targetFile.length() == 0L || (assetLength > 0 && targetFile.length() != assetLength)) {
                        FileOutputStream(targetFile).use { output ->
                            input.copyTo(output)
                        }
                    }

                    if (targetFile.exists() && targetFile.length() > 0) {
                        Log.i(TAG, "Extracted $assetPath to disk: ${targetFile.absolutePath} (${targetFile.length()} bytes)")
                        return targetFile.absolutePath
                    }
                }
            } catch (e: Exception) {
                Log.w(TAG, "Asset candidate '$assetPath' lookup: ${e.message}")
            }
        }

        if (targetFile.exists() && targetFile.length() > 0) {
            return targetFile.absolutePath
        }

        // Priority 2: Fallback to relative asset path that EXPLICITLY includes a directory slash
        return "models/$MODEL_NAME"
    }

    private fun initLandmarker(useGpu: Boolean) {
        try {
            val modelPath = getOrExtractModelPath()
            Log.i(TAG, "Initializing HandLandmarker with model path: $modelPath (GPU: $useGpu)")

            val baseOptionsBuilder = BaseOptions.builder()
                .setModelAssetPath(modelPath)

            if (useGpu) {
                baseOptionsBuilder.setDelegate(Delegate.GPU)
            } else {
                baseOptionsBuilder.setDelegate(Delegate.CPU)
            }

            val options = HandLandmarker.HandLandmarkerOptions.builder()
                .setBaseOptions(baseOptionsBuilder.build())
                .setNumHands(1)
                .setMinHandDetectionConfidence(0.6f)
                .setMinTrackingConfidence(0.6f)
                .setRunningMode(RunningMode.LIVE_STREAM)
                .setResultListener { result, _ ->
                    onResult(result, result.timestampMs())
                }
                .setErrorListener { error ->
                    val errorMsg = error.message ?: "Unknown MediaPipe error"
                    Log.e(TAG, "MediaPipe error callback: $errorMsg")
                    onError(errorMsg)
                }
                .build()

            handLandmarker = HandLandmarker.createFromOptions(context, options)
            Log.i(TAG, "HandLandmarker initialized successfully (GPU: $useGpu)")
        } catch (e: Exception) {
            Log.e(TAG, "Initialization failed (GPU=$useGpu): ${e.message}", e)
            if (useGpu) {
                // Fallback to CPU delegate if GPU initialization fails (common on some Adreno/Mali drivers)
                Log.w(TAG, "Falling back to CPU delegate...")
                initLandmarker(useGpu = false)
            } else {
                onError("Failed to initialize MediaPipe HandLandmarker: ${e.message}")
            }
        }
    }

    fun processFrame(bitmap: Bitmap, timestampMs: Long) {
        val mpImage = BitmapImageBuilder(bitmap).build()
        handLandmarker?.detectAsync(mpImage, timestampMs)
    }

    fun processImageProxy(imageProxy: ImageProxy) {
        try {
            val bitmap = imageProxy.toBitmap()
            val rotationDegrees = imageProxy.imageInfo.rotationDegrees
            val processedBitmap = if (rotationDegrees != 0) {
                val matrix = Matrix().apply { postRotate(rotationDegrees.toFloat()) }
                val rotated = Bitmap.createBitmap(bitmap, 0, 0, bitmap.width, bitmap.height, matrix, true)
                bitmap.recycle()
                rotated
            } else {
                bitmap
            }
            // Strictly monotonic timestamp required by MediaPipe LIVE_STREAM mode
            val nowMs = System.currentTimeMillis()
            val timestampMs = if (nowMs > lastProcessedTimestampMs) nowMs else lastProcessedTimestampMs + 1
            lastProcessedTimestampMs = timestampMs

            processFrame(processedBitmap, timestampMs)
        } catch (e: Exception) {
            onError("Frame processing error: ${e.message}")
        } finally {
            imageProxy.close()
        }
    }

    fun close() {
        handLandmarker?.close()
        handLandmarker = null
    }
}
