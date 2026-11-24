package com.hovira.mode_b

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.os.Build
import android.os.IBinder
import android.util.Half
import android.util.Log
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.*
import java.io.OutputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit

class UdpStreamService : Service() {

    private val serviceScope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private var udpSocket: DatagramSocket? = null
    private var tcpSocket: Socket? = null
    private var tcpOutputStream: OutputStream? = null

    // Single-producer, single-consumer frame queue for zero-jitter, strictly sequential delivery
    private val sendQueue = ArrayBlockingQueue<ByteArray>(2)
    private var dispatchJob: Job? = null

    private var targetHost: String = "127.0.0.1"
    private var targetPort: Int = 54321
    private var targetAddress: InetAddress? = null

    var sequenceId: Long = 0
        private set
    var packetsSent: Long = 0
        private set
    var isConnected: Boolean = false
        private set
    var statusMessage: String = "Connecting..."
        private set

    companion object {
        var instance: UdpStreamService? = null
            private set

        private const val TAG = "UdpStreamService"
        const val CHANNEL_ID = "hovira_stream_channel"
        const val NOTIFICATION_ID = 1001
        const val MAGIC_HOVR = 0x52564F48 // "HOVR" in Little-Endian
        const val PROTOCOL_VERSION: Byte = 0x02
        const val PACKET_TYPE_FULL: Byte = 0x01
        const val WIRE_PACKET_SIZE = 166
    }

    override fun onCreate() {
        super.onCreate()
        instance = this
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, buildNotification())
        try {
            udpSocket = DatagramSocket()
        } catch (e: Exception) {
            Log.e(TAG, "Failed creating UDP socket", e)
        }
        startDispatchLoop()
    }

    private fun startDispatchLoop() {
        dispatchJob?.cancel()
        dispatchJob = serviceScope.launch(Dispatchers.IO) {
            while (isActive) {
                val packetData = try {
                    sendQueue.poll(100, TimeUnit.MILLISECONDS) ?: continue
                } catch (_: InterruptedException) {
                    break
                }

                var sent = false

                // Priority 1: Send via TCP (USB Direct or Wi-Fi TCP)
                val out = tcpOutputStream
                if (out != null) {
                    try {
                        out.write(packetData)
                        out.flush()
                        sent = true
                    } catch (e: Exception) {
                        Log.w(TAG, "TCP write failed: ${e.message}, triggering reconnect...")
                        tcpOutputStream = null
                        try { tcpSocket?.close() } catch (_: Exception) {}
                        tcpSocket = null
                        isConnected = false
                        serviceScope.launch { connectTransport() }
                    }
                }

                // Priority 2: Fallback to UDP only if TCP is not connected
                if (!sent) {
                    val addr = targetAddress
                    val sock = udpSocket
                    if (addr != null && sock != null) {
                        try {
                            val dPacket = DatagramPacket(packetData, packetData.size, addr, targetPort)
                            sock.send(dPacket)
                            sent = true
                        } catch (e: Exception) {
                            Log.w(TAG, "UDP send error: ${e.message}")
                        }
                    }
                }

                if (sent) {
                    packetsSent++
                }
            }
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        targetHost = intent?.getStringExtra("TARGET_HOST") ?: "127.0.0.1"
        targetPort = intent?.getIntExtra("TARGET_PORT", 54321) ?: 54321

        serviceScope.launch {
            connectTransport()
        }
        return START_STICKY
    }

    private suspend fun connectTransport() = withContext(Dispatchers.IO) {
        // Try USB Direct (127.0.0.1 via adb reverse) first in <1ms; fallback to specified targetHost
        val candidateHosts = mutableListOf<String>()
        candidateHosts.add("127.0.0.1")
        if (targetHost != "127.0.0.1" && targetHost.isNotEmpty()) {
            candidateHosts.add(targetHost)
        }

        var connectedTcp = false
        for (host in candidateHosts) {
            try {
                Log.i(TAG, "Attempting TCP connection to $host:$targetPort...")
                val sock = Socket()
                sock.connect(InetSocketAddress(host, targetPort), 800)
                sock.tcpNoDelay = true
                tcpSocket = sock
                tcpOutputStream = sock.getOutputStream()
                connectedTcp = true
                targetHost = host
                val transportName = if (host == "127.0.0.1") "USB Direct" else "Wi-Fi"
                statusMessage = "Connected to Laptop ($transportName)"
                isConnected = true
                Log.i(TAG, "Successfully connected to Laptop via $transportName ($host:$targetPort)")
                break
            } catch (e: Exception) {
                Log.w(TAG, "TCP connect to $host failed: ${e.message}")
            }
        }

        // Also resolve UDP address for dual broadcasting
        try {
            targetAddress = InetAddress.getByName(targetHost)
            if (!connectedTcp) {
                statusMessage = "Streaming via UDP ($targetHost)"
                isConnected = true
            }
        } catch (e: Exception) {
            Log.e(TAG, "Failed to resolve address $targetHost", e)
            if (!connectedTcp) {
                statusMessage = "Waiting for Laptop (Start Hovira on PC)"
                isConnected = false
            }
        }

        if (!connectedTcp && targetAddress == null) {
            statusMessage = "Laptop Receiver Not Found (Start on PC)"
            isConnected = false
        }
    }

    fun sendLandmarks(
        landmarks: FloatArray,
        confidence: Int,
        gestureId: Int,
        timestampUs: Long,
        isLeftHand: Boolean
    ) {
        val buffer = ByteBuffer.allocate(WIRE_PACKET_SIZE).order(ByteOrder.LITTLE_ENDIAN)

        // 24-Byte Header
        buffer.putInt(MAGIC_HOVR)                    // 0x00: Magic
        buffer.put(PROTOCOL_VERSION)                 // 0x04: Version
        buffer.put(PACKET_TYPE_FULL)                 // 0x05: Packet Type
        var flagByte: Byte = 1                       // Bit 0: Hand Present
        if (isLeftHand) flagByte = (flagByte.toInt() or (1 shl 1)).toByte()
        buffer.put(flagByte)                         // 0x06: Flags
        buffer.put(0.toByte())                       // 0x07: Reserved padding
        buffer.putInt((sequenceId++ and 0xFFFFFFFFL).toInt()) // 0x08: Sequence ID
        buffer.putLong(timestampUs)                  // 0x0C: Timestamp US
        buffer.put(confidence.toByte())              // 0x14: Tracking Confidence
        buffer.put(gestureId.toByte())               // 0x15: Gesture ID
        buffer.putShort(126.toShort())               // 0x16: Payload Length

        // 126-Byte Payload: 63 floats converted to float16
        for (i in 0 until 63) {
            val fVal = if (i < landmarks.size) landmarks[i] else 0.0f
            val f16: Short = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                Half.toHalf(fVal)
            } else {
                floatToHalfPrecision(fVal)
            }
            buffer.putShort(f16)
        }

        // 16-Byte Auth Tag (Placeholder / AES-GCM MAC)
        val tag = ByteArray(16)
        buffer.put(tag)

        val packetData = buffer.array()

        // Non-blocking dispatch: drop oldest frame if consumer is momentarily busy
        if (sendQueue.remainingCapacity() == 0) {
            sendQueue.poll()
        }
        sendQueue.offer(packetData)
    }

    private fun floatToHalfPrecision(fval: Float): Short {
        if (fval == 0.0f) return 0.toShort()
        if (fval.isNaN()) return 0x7E00.toShort()
        if (fval == Float.POSITIVE_INFINITY) return 0x7C00.toShort()
        if (fval == Float.NEGATIVE_INFINITY) return 0xFC00.toShort()

        val fbits = java.lang.Float.floatToIntBits(fval)
        val sign = (fbits ushr 16) and 0x8000
        var valExp = ((fbits ushr 23) and 0xFF) - 112
        var mantissa = fbits and 0x007FFFFF

        if (valExp <= 0) {
            if (valExp < -10) return sign.toShort()
            mantissa = mantissa or 0x00800000
            val t = 14 - valExp
            val a = (1 shl (t - 1)) - 1
            val b = (mantissa ushr t) and 1
            mantissa = (mantissa + a + b) ushr t
            return (sign or mantissa).toShort()
        } else if (valExp >= 31) {
            return (sign or 0x7C00).toShort()
        }
        mantissa = mantissa + 0x00000FFF + ((mantissa ushr 13) and 1)
        if ((mantissa and 0x00800000) != 0) {
            mantissa = 0
            valExp += 1
        }
        if (valExp >= 31) return (sign or 0x7C00).toShort()
        return (sign or (valExp shl 10) or (mantissa ushr 13)).toShort()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "HOVIRA Controller Service",
                NotificationManager.IMPORTANCE_LOW
            )
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("HOVIRA Active")
            .setContentText("Broadcasting hand tracking coordinates to PC...")
            .setSmallIcon(android.R.drawable.ic_menu_camera)
            .setOngoing(true)
            .build()
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
        dispatchJob?.cancel()
        serviceScope.cancel()
        try {
            tcpOutputStream?.close()
            tcpSocket?.close()
        } catch (_: Exception) {}
        udpSocket?.close()
        udpSocket = null
        tcpSocket = null
        tcpOutputStream = null
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
