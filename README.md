# HOVIRA — Control Beyond Touch

[![Status](https://img.shields.io/badge/Status-Release%20Candidate%20v2.0-brightgreen.svg)]()
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Android-blue.svg)]()
[![License](https://img.shields.io/badge/License-Proprietary-red.svg)]()

> **"Control Beyond Touch."**  
> An intelligent, touchless Human-Computer Interaction (HCI) platform engineered to translate natural hand and finger biomechanics into sub-pixel, low-latency operating system control.

---

## 1. Operating Modes

* **MODE B (Android Camera → Laptop) — Primary Workflow:**  
  Uses an Android phone (e.g. Vivo T4x 5G) as an edge spatial tracking controller. The phone executes computer vision tracking locally on its NPU/GPU at 60 FPS and streams compact 166-byte encrypted UDP packets over local Wi-Fi. The laptop consumes $< 1.5\%$ CPU with zero thermal throttling.
* **MODE A (Laptop Webcam → Same Laptop):**  
  Uses the laptop's integrated or USB camera for local hand tracking via ONNX Runtime (SSE4.2 vectorization, zero AVX requirement).
* **MODE C (Android Camera → Same Android Device):**  
  Uses the front camera on an Android device to control the Android OS itself via `AccessibilityService.dispatchGesture()` and a floating cursor overlay.

---

## 2. Gesture Control System

| Gesture | Biomechanical Trigger | OS Action |
|---|---|---|
| **Cursor Movement** | Index finger extended only. All other fingers folded. | Relative smooth cursor motion via 1€ Filter. |
| **Cursor Stop / Lock** | Any secondary finger raised (e.g. Middle finger extends). | Instantaneous cursor freeze. |
| **Left Click** | Thumb-to-Index pinch ($< 240\text{ ms}$). | Left mouse click (`MOUSEEVENTF_LEFTDOWN` + `UP`). |
| **Double Click** | Two consecutive Thumb-Index pinches within $340\text{ ms}$. | Double left click. |
| **Right Click** | Thumb-to-Middle pinch while Index remains extended. | Right mouse click. |
| **Scroll** | Index and Middle fingers extended side-by-side (V-shape). | Vertical scrolling proportional to hand movement. |
| **Drag & Drop** | Thumb-Index pinch held for $> 250\text{ ms}$ while moving. | Mouse left button down + move + release. |
| **Pause / Resume** | Open Palm (all 5 fingers extended) held for $> 1.2\text{ s}$. | Toggle tracking engine pause state. |

---

## 3. Project Architecture

```
hovira/
├── core/                              # Platform-Agnostic Core Spatial Engine
│   ├── kinematics/
│   │   ├── biomechanics.py            # Scale-invariant hand frame & 3D angles
│   │   ├── finger_classifier.py       # 5-finger classification with hysteresis
│   │   └── gesture_fsm.py             # Deterministic gesture priority FSM
│   ├── filters/
│   │   ├── one_euro_filter.py         # 1€ Filter with variable timestamps
│   │   └── deadzone.py                # Adaptive lock/unlock FSM with pinch anchor
│   ├── protocols/
│   │   ├── packet_schema.py           # Canonical 166-byte UDP binary wire frame
│   │   ├── crypto.py                  # X25519, HKDF, 6-digit SAS, AES-128-GCM
│   │   └── binary_protocol.py         # Sequence wrapping & heartbeat supervisor
│   └── utils/
│       └── hardware_profiler.py       # Capability-based hardware profiler
│
├── desktop/                           # Windows PC Application
│   ├── main.py                        # Desktop application entrypoint
│   ├── coordinator.py                 # Master processing coordinator
│   ├── capture/
│   │   ├── remote_udp_receiver.py     # High-speed non-blocking UDP socket
│   │   └── camera_grabber.py          # Lock-free latest-frame DirectShow grabber
│   ├── input/
│   │   ├── win32_mouse.py             # Direct Win32 SendInput (DPI & multi-monitor)
│   │   └── acceleration.py            # Non-linear ballistic sigmoid curve
│   ├── vision/
│   │   └── onnx_engine.py             # Non-AVX ONNX Runtime inference engine
│   └── ui/
│       ├── dashboard.py               # Obsidian Dark lightweight Tkinter UI
│       ├── hud_overlay.py             # Translucent floating cursor HUD
│       └── pairing_wizard.py          # Visual SAS pairing code manager
│
├── android/                           # Android Native Client (Modes B & C)
│   ├── app/src/main/
│   │   ├── java/com/hovira/
│   │   │   ├── core/MediaPipeTracker.kt      # CameraX + Tasks Vision GPU/CPU
│   │   │   ├── mode_b/UdpStreamService.kt    # 60 FPS binary UDP packet streamer
│   │   │   ├── mode_c/HoviraAccessibility.kt # dispatchGesture() injection
│   │   │   ├── mode_c/CursorOverlayView.kt   # System floating cursor overlay
│   │   │   └── ui/MainActivity.kt            # Pairing & camera preview activity
│   │   └── AndroidManifest.xml
│   └── build.gradle.kts
│
├── tests/                             # Comprehensive Automated Verification Suite (41 Tests)
├── scripts/
│   ├── run_all_tests.py               # Test runner & benchmark reporter
│   └── build_windows.py               # Packaging script for Windows
├── requirements.txt                   # Minimal pinned dependencies
└── README.md
```

---

## 4. Quick Start Guide

### Desktop Application
1. Install Python 3.10, 3.11, 3.12, or 3.13.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the automated test suite:
   ```bash
   python scripts/run_all_tests.py
   ```
4. Launch the desktop application:
   ```bash
   python hovira/desktop/main.py
   ```
   Or double-click `run_hovira.bat`.

### Android Application (Mode B & C)
1. Open the `android/` directory in Android Studio.
2. Connect your Android device (e.g. Vivo T4x 5G) via USB with developer mode enabled.
3. Build and install the APK on the device.
4. Launch HOVIRA, enter your laptop's local Wi-Fi IP address, and tap **Start Tracking**.
