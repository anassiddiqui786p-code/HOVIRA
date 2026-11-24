# HOVIRA ProGuard Configuration

# Keep MediaPipe Tasks Vision classes and native JNI bindings
-keep class com.google.mediapipe.** { *; }
-dontwarn com.google.mediapipe.**

# Keep Kotlin Coroutines
-keepnames class kotlinx.coroutines.** { *; }

# Keep AndroidX Security Crypto
-keep class androidx.security.crypto.** { *; }

# Keep HOVIRA Model & Service Classes
-keep class com.hovira.core.** { *; }
-keep class com.hovira.mode_b.** { *; }
-keep class com.hovira.mode_c.** { *; }
