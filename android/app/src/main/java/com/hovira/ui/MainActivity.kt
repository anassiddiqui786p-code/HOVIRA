package com.hovira.ui

import android.Manifest
import android.app.PictureInPictureParams
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.util.Rational
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.google.android.material.tabs.TabLayout
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarkerResult
import com.hovira.R
import com.hovira.core.MediaPipeTracker
import com.hovira.core.MotionProcessor
import com.hovira.mode_b.UdpStreamService
import com.hovira.ui.view.GestureAnimationView
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {

    private lateinit var tabLayout: TabLayout
    private lateinit var viewTracker: View
    private lateinit var viewGuide: View

    private var layoutHeader: View? = null
    private var layoutStreamControls: View? = null
    private var gestureAnimView: GestureAnimationView? = null

    private lateinit var cameraPreview: PreviewView
    private lateinit var btnToggleStream: Button
    private lateinit var editHostIp: EditText
    private lateinit var txtStatus: TextView
    private lateinit var txtGestureBadge: TextView
    private lateinit var txtTelemetry: TextView

    private var isStreaming = false
    private var mediaPipeTracker: MediaPipeTracker? = null
    private val motionProcessor = MotionProcessor()
    private lateinit var cameraExecutor: ExecutorService

    private var frameCount = 0
    private var lastFpsTimestamp = System.currentTimeMillis()
    private var currentFps = 0.0

    companion object {
        private const val TAG = "MainActivity"
        private const val CAMERA_PERMISSION_REQUEST = 101
        private const val DEFAULT_PC_IP = "10.107.16.249"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        tabLayout = findViewById(R.id.tabLayout)
        viewTracker = findViewById(R.id.viewTracker)
        viewGuide = findViewById(R.id.viewGuide)

        layoutHeader = findViewById(R.id.layoutHeader)
        layoutStreamControls = findViewById(R.id.layoutStreamControls)
        gestureAnimView = findViewById(R.id.gestureAnimView)

        cameraPreview = findViewById(R.id.cameraPreview)
        btnToggleStream = findViewById(R.id.btnToggleStream)
        editHostIp = findViewById(R.id.editHostIp)
        txtStatus = findViewById(R.id.txtStatus)
        txtGestureBadge = findViewById(R.id.txtGestureBadge)
        txtTelemetry = findViewById(R.id.txtTelemetry)

        editHostIp.setText(DEFAULT_PC_IP)
        cameraExecutor = Executors.newSingleThreadExecutor()

        setupTabs()
        setupGestureCardClicks()

        btnToggleStream.setOnClickListener {
            toggleStreaming()
        }

        initTracker()

        if (checkCameraPermission()) {
            startCameraPreview()
        } else {
            requestCameraPermission()
        }
    }

    private fun setupTabs() {
        tabLayout.addOnTabSelectedListener(object : TabLayout.OnTabSelectedListener {
            override fun onTabSelected(tab: TabLayout.Tab?) {
                when (tab?.position) {
                    0 -> {
                        viewTracker.visibility = View.VISIBLE
                        viewGuide.visibility = View.GONE
                    }
                    1 -> {
                        viewTracker.visibility = View.GONE
                        viewGuide.visibility = View.VISIBLE
                    }
                }
            }

            override fun onTabUnselected(tab: TabLayout.Tab?) {}
            override fun onTabReselected(tab: TabLayout.Tab?) {}
        })
    }

    private fun setupGestureCardClicks() {
        val anim = gestureAnimView ?: return

        findViewById<View>(R.id.cardGesture1)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_MOVE) }
        findViewById<View>(R.id.cardGesture2)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_AIR_TAP) }
        findViewById<View>(R.id.cardGesture3)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_DOUBLE_TAP) }
        findViewById<View>(R.id.cardGesture4)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_SCROLL_NORMAL) }
        findViewById<View>(R.id.cardGesture5)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_SCROLL_FAST) }
        findViewById<View>(R.id.cardGesture6)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_RIGHT_CLICK) }
        findViewById<View>(R.id.cardGesture7)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_DRAG_DROP) }
        findViewById<View>(R.id.cardGesture8)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_FIST_STOP) }
        findViewById<View>(R.id.cardGesture9)?.setOnClickListener { anim.setGesture(GestureAnimationView.GESTURE_PAUSE_PALM) }
    }

    private fun initTracker() {
        mediaPipeTracker = MediaPipeTracker(
            context = this,
            onResult = { result, timestampMs ->
                handleTrackingResult(result, timestampMs)
            },
            onError = { error ->
                Log.e(TAG, "MediaPipe Error: $error")
                runOnUiThread {
                    txtGestureBadge.text = "Tracking Error: $error"
                }
            }
        )
    }

    private fun handleTrackingResult(result: HandLandmarkerResult, timestampMs: Long) {
        val landmarksList = result.landmarks()

        frameCount++
        val now = System.currentTimeMillis()
        if (now - lastFpsTimestamp >= 1000) {
            currentFps = (frameCount * 1000.0) / (now - lastFpsTimestamp)
            frameCount = 0
            lastFpsTimestamp = now
        }

        if (landmarksList.isNotEmpty()) {
            val hand = landmarksList[0]
            val floatCoords = FloatArray(63)

            for (i in 0 until 21) {
                val pt = hand[i]
                floatCoords[i * 3] = pt.x()
                floatCoords[i * 3 + 1] = pt.y()
                floatCoords[i * 3 + 2] = pt.z()
            }

            val gestureId = motionProcessor.classifyGesture(floatCoords, timestampMs)
            val isLeft = result.handedness().firstOrNull()?.firstOrNull()?.displayName() == "Left"
            val confidence = ((result.handedness().firstOrNull()?.firstOrNull()?.score() ?: 0.9f) * 100).toInt()

            if (isStreaming) {
                UdpStreamService.instance?.sendLandmarks(
                    landmarks = floatCoords,
                    confidence = confidence,
                    gestureId = gestureId,
                    timestampUs = timestampMs * 1000L,
                    isLeftHand = isLeft
                )
            }

            val badgeText = when (gestureId) {
                MotionProcessor.GESTURE_CURSOR_MOVE -> "👆 Move Cursor (Index Only)"
                MotionProcessor.GESTURE_CLICK_LEFT -> "👆 Left Click (Tap / Pinch)"
                MotionProcessor.GESTURE_CLICK_RIGHT -> "🖱️ Right Click (Middle Active)"
                MotionProcessor.GESTURE_SCROLL_V -> "✌️ Normal Scroll (2 Fingers)"
                MotionProcessor.GESTURE_SCROLL_FAST -> "⚡ Fast Scroll (3 Fingers)"
                MotionProcessor.GESTURE_DRAG_DROP -> "🧲 Drag & Drop (Held Pinch)"
                MotionProcessor.GESTURE_PAUSE_TOGGLE -> "🖐️ Paused (Open Palm)"
                MotionProcessor.GESTURE_CURSOR_STOP -> "✊ Stopped (Fist / Guard)"
                else -> "👋 Tracking Hand"
            }

            val service = UdpStreamService.instance
            runOnUiThread {
                txtGestureBadge.text = badgeText
                if (isStreaming && service != null) {
                    txtStatus.text = service.statusMessage
                    val statusColor = if (service.isConnected) R.color.status_green else R.color.amber_gold
                    txtStatus.setTextColor(ContextCompat.getColor(this, statusColor))
                }
                val pkts = service?.packetsSent ?: 0
                txtTelemetry.text = String.format(
                    "FPS: %.1f | Conf: %d%% | Pkts Sent: %d",
                    currentFps, confidence, pkts
                )
            }
        } else {
            runOnUiThread {
                txtGestureBadge.text = "👋 No Hand in View"
                val pkts = UdpStreamService.instance?.packetsSent ?: 0
                txtTelemetry.text = String.format("FPS: %.1f | Pkts: %d | Place hand in frame", currentFps, pkts)
            }
        }
    }

    private fun checkCameraPermission(): Boolean {
        return ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED
    }

    private fun requestCameraPermission() {
        ActivityCompat.requestPermissions(
            this,
            arrayOf(Manifest.permission.CAMERA),
            CAMERA_PERMISSION_REQUEST
        )
    }

    private fun startCameraPreview() {
        val cameraProviderFuture = ProcessCameraProvider.getInstance(this)
        cameraProviderFuture.addListener({
            val cameraProvider = cameraProviderFuture.get()
            val preview = Preview.Builder().build().also {
                it.setSurfaceProvider(cameraPreview.surfaceProvider)
            }

            val imageAnalysis = ImageAnalysis.Builder()
                .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
                .build()
                .also {
                    it.setAnalyzer(cameraExecutor) { imageProxy ->
                        mediaPipeTracker?.processImageProxy(imageProxy)
                    }
                }

            val cameraSelector = CameraSelector.DEFAULT_FRONT_CAMERA

            try {
                cameraProvider.unbindAll()
                cameraProvider.bindToLifecycle(this, cameraSelector, preview, imageAnalysis)
            } catch (e: Exception) {
                Toast.makeText(this, "Failed to start camera: ${e.message}", Toast.LENGTH_SHORT).show()
            }
        }, ContextCompat.getMainExecutor(this))
    }

    private fun toggleStreaming() {
        if (!isStreaming) {
            val rawHost = editHostIp.text?.toString()?.trim() ?: ""
            val host = if (rawHost.isEmpty()) "127.0.0.1" else rawHost

            val serviceIntent = Intent(this, UdpStreamService::class.java).apply {
                putExtra("TARGET_HOST", host)
                putExtra("TARGET_PORT", 54321)
            }
            startService(serviceIntent)

            isStreaming = true
            btnToggleStream.text = getString(R.string.stop_streaming)
            txtStatus.text = "Connecting to Laptop..."
            txtStatus.setTextColor(ContextCompat.getColor(this, R.color.amber_gold))
        } else {
            val serviceIntent = Intent(this, UdpStreamService::class.java)
            stopService(serviceIntent)

            isStreaming = false
            btnToggleStream.text = getString(R.string.start_streaming)
            txtStatus.text = getString(R.string.status_disconnected)
            txtStatus.setTextColor(ContextCompat.getColor(this, R.color.text_secondary))
        }
        updatePipParams()
    }

    private fun updatePipParams() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            try {
                val builder = PictureInPictureParams.Builder()
                    .setAspectRatio(Rational(3, 4))
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    builder.setAutoEnterEnabled(isStreaming)
                }
                setPictureInPictureParams(builder.build())
            } catch (e: Exception) {
                Log.w(TAG, "updatePipParams error: ${e.message}")
            }
        }
    }

    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        // If streaming and user presses Home or switches apps, automatically transition to PiP
        if (isStreaming && Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            enterPipMode()
        }
    }

    private fun enterPipMode() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            try {
                val params = PictureInPictureParams.Builder()
                    .setAspectRatio(Rational(3, 4))
                    .build()
                enterPictureInPictureMode(params)
            } catch (e: Exception) {
                Log.w(TAG, "enterPipMode error: ${e.message}")
            }
        }
    }

    override fun onPictureInPictureModeChanged(
        isInPictureInPictureMode: Boolean,
        newConfig: Configuration
    ) {
        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)
        if (isInPictureInPictureMode) {
            // In PiP mode, hide controls, header, and tabs; keep live camera and gesture HUD visible
            layoutHeader?.visibility = View.GONE
            tabLayout.visibility = View.GONE
            layoutStreamControls?.visibility = View.GONE
            txtTelemetry.visibility = View.GONE
            viewGuide.visibility = View.GONE
            viewTracker.visibility = View.VISIBLE
        } else {
            // Restored from PiP
            layoutHeader?.visibility = View.VISIBLE
            tabLayout.visibility = View.VISIBLE
            layoutStreamControls?.visibility = View.VISIBLE
            txtTelemetry.visibility = View.VISIBLE
            if (tabLayout.selectedTabPosition == 1) {
                viewGuide.visibility = View.VISIBLE
                viewTracker.visibility = View.GONE
            }
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == CAMERA_PERMISSION_REQUEST && grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            startCameraPreview()
        } else {
            Toast.makeText(this, "Camera permission is required for hand tracking", Toast.LENGTH_LONG).show()
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        mediaPipeTracker?.close()
        cameraExecutor.shutdown()
    }
}
