"""
HOVIRA Desktop Application Coordinator
Master processing pipeline tying together:
Remote UDP Stream / Camera -> Kinematics -> Gesture FSM -> 1€ Filter -> Deadzone Lock -> Acceleration -> Win32 Input.
"""
import time
import threading
from typing import Optional, Callable, Dict, Any
import numpy as np

from hovira.core.kinematics.biomechanics import Biomechanics, LandmarkIndex
from hovira.core.kinematics.finger_classifier import FingerClassifier, FingerClassificationResult
from hovira.core.kinematics.gesture_fsm import GestureFSM, GestureID, GestureEvent
from hovira.core.filters.one_euro_filter import OneEuroFilter
from hovira.core.filters.deadzone import AdaptiveCursorLock
from hovira.desktop.input.acceleration import AccelerationEngine
from hovira.desktop.input.win32_mouse import Win32MouseController
from hovira.desktop.capture.remote_udp_receiver import RemoteUdpReceiver


class HoviraCoordinator:
    """
    Coordinates the real-time touchless interaction pipeline.
    Runs a high-frequency dispatch loop (up to 120 Hz) consuming the latest hand telemetry.
    """

    def __init__(
        self,
        port: int = 54321,
        sensitivity: float = 1.0,
        enable_mock_mouse: bool = False
    ):
        self.port = port
        self.receiver = RemoteUdpReceiver(port=port)
        self.finger_classifier = FingerClassifier()
        self.gesture_fsm = GestureFSM()
        # Super-stable 1€ filter:
        # min_cutoff=0.85 completely eliminates stationary hand tremor & camera sensor noise
        # beta=0.007 dynamically adapts to provide instantaneous zero-lag tracking when hand moves
        self.filter_x = OneEuroFilter(min_cutoff=0.85, beta=0.007, d_cutoff=1.0)
        self.filter_y = OneEuroFilter(min_cutoff=0.85, beta=0.007, d_cutoff=1.0)
        self.cursor_lock = AdaptiveCursorLock(
            lock_velocity_thresh=18.0,
            lock_duration_ms=120.0,
            breakout_disp_thresh=6.0,
            breakout_velocity_thresh=28.0,
            breakout_duration_ms=20.0
        )
        self.acceleration = AccelerationEngine(sensitivity=1.0, deadzone_speed=0.0, g_max=2.0)
        self.workspace_gain = 1.35 * float(sensitivity)
        self.mouse = Win32MouseController(enable_mock=enable_mock_mouse)

        # Detect actual primary screen resolution dynamically
        real_w, real_h = self.mouse.get_screen_size()
        self._screen_w = float(real_w)
        self._screen_h = float(real_h)

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_index_pos: Optional[np.ndarray] = None
        self._last_dispatch_time: float = 0.0
        self._last_scroll_y: Optional[float] = None
        self._last_scroll_x: Optional[float] = None
        self._last_drag_time: float = 0.0
        self._last_autoscroll_time: float = 0.0

        # Telemetry metrics
        self.telemetry: Dict[str, Any] = {
            "fps": 0.0,
            "packets_received": 0,
            "gesture_name": "IDLE",
            "is_locked": False,
            "is_dragging": False,
            "mode": "MODE_B",
            "latency_ms": 0.0,
        }
        self.telemetry_callback: Optional[Callable[[Dict[str, Any]], None]] = None

    def set_sensitivity(self, sensitivity: float) -> None:
        self.workspace_gain = 1.35 * float(sensitivity)

    def start(self) -> bool:
        """Starts the receiver socket and coordinator loop."""
        if self._running:
            return True

        if not self.receiver.start():
            return False

        self._running = True
        self._thread = threading.Thread(target=self._coordinator_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        """Stops the coordinator and releases all mouse holds."""
        self._running = False
        self.receiver.stop()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self.mouse.release_all()

    def process_frame(self, landmarks: np.ndarray, timestamp_us: int, is_left_hand: bool = False) -> None:
        """
        Executes a single frame iteration through the complete pipeline.
        Can be driven by remote UDP packets (Mode B) or local camera inference (Mode A).
        """
        now = time.time()
        now_ms = now * 1000.0

        # 1. Biomechanical finger classification
        finger_res = self.finger_classifier.classify(landmarks, is_left_hand=is_left_hand)

        # 2. Gesture FSM evaluation
        event = self.gesture_fsm.evaluate(landmarks, finger_res, timestamp_us)
        self.telemetry["gesture_name"] = event.action_type

        # 3. Handle gesture actions
        # Blended tracking coordinate: 70% PIP joint + 30% Tip reduces involuntary tremor
        curr_track_pos = 0.7 * landmarks[LandmarkIndex.INDEX_PIP] + 0.3 * landmarks[LandmarkIndex.INDEX_TIP]

        if event.action_type in ["MOVE", "DRAG_MOVE"]:
            is_drag = (event.action_type == "DRAG_MOVE")
            self.telemetry["is_dragging"] = is_drag

            if is_drag:
                self.mouse.press_left()
                self._last_drag_time = now

                # Dynamic Edge Auto-Scroll:
                # When dragging/selecting text, if hand moves into upper or lower 22% of camera frame,
                # auto-scroll continuously so hand never needs to leave the camera window!
                hand_y = float(curr_track_pos[1])
                if now - self._last_autoscroll_time > 0.07:  # ~14 scroll pulses/sec
                    if hand_y > 0.78:
                        intensity = max(1, min(5, int(1 + (hand_y - 0.78) / 0.04)))
                        self.mouse.scroll_vertical(-intensity)
                        self._last_autoscroll_time = now
                    elif hand_y < 0.22:
                        intensity = max(1, min(5, int(1 + (0.22 - hand_y) / 0.04)))
                        self.mouse.scroll_vertical(intensity)
                        self._last_autoscroll_time = now

            if self._last_index_pos is not None and self._last_dispatch_time > 0.0:
                time_since_last = now - self._last_dispatch_time
                if time_since_last > 0.3:
                    # Re-anchoring after hand re-entered frame; avoid jump
                    self._last_index_pos = curr_track_pos.copy()
                    self._last_dispatch_time = now
                    return

                dt = max(1e-4, time_since_last)
                # Raw delta in normalized coordinates (Index X is inverted for mirror camera)
                # Scaled by workspace_gain (2.2x) so a compact, comfortable 4-5cm finger movement traverses full display
                raw_dx = -(curr_track_pos[0] - self._last_index_pos[0]) * self._screen_w * self.workspace_gain
                raw_dy = (curr_track_pos[1] - self._last_index_pos[1]) * self._screen_h * self.workspace_gain

                # 4. Filter through 1€ filter for jitter-free stability
                filt_dx = float(self.filter_x.filter(raw_dx, now))
                filt_dy = float(self.filter_y.filter(raw_dy, now))

                # 5. Adaptive cursor stillness lock update (telemetry)
                speed = np.sqrt(filt_dx * filt_dx + filt_dy * filt_dy) / dt
                abs_pos = np.array([curr_track_pos[0] * self._screen_w, curr_track_pos[1] * self._screen_h])
                _, is_locked = self.cursor_lock.update(abs_pos, velocity=speed, timestamp_ms=now_ms)
                self.telemetry["is_locked"] = is_locked

                # 6. Apply non-linear ballistic acceleration (smooth 1:1 precision at slow speeds, gentle curve up to 2x)
                accel_dx, accel_dy = self.acceleration.accelerate(filt_dx, filt_dy, dt=dt)

                # 7. Win32 DirectInput dispatch with sub-pixel precision accumulator
                self.mouse.move_relative(accel_dx, accel_dy)

            self._last_index_pos = curr_track_pos.copy()
            self._last_dispatch_time = now

        elif event.action_type in ["TAP_LATCH", "PINCH_LATCH"]:
            # Coordinate freeze during active click tap or pinch hold to guarantee zero drift
            self._last_index_pos = None
            self.mouse.reset_subpixel()

        elif event.action_type == "CLICK":
            self.mouse.click_left()
            self._last_index_pos = None
            self.mouse.reset_subpixel()

        elif event.action_type == "DOUBLE_CLICK":
            self.mouse.double_click()
            self._last_index_pos = None
            self.mouse.reset_subpixel()

        elif event.action_type == "RIGHT_CLICK":
            self.mouse.click_right()
            self._last_index_pos = None
            self.mouse.reset_subpixel()

        elif event.action_type == "DRAG_END":
            self.mouse.release_left()
            self.telemetry["is_dragging"] = False
            self._last_index_pos = None
            self.mouse.reset_subpixel()

        elif event.action_type in ["SCROLL", "SCROLL_FAST"]:
            is_fast = (event.action_type == "SCROLL_FAST")
            mid_pt = landmarks[LandmarkIndex.MIDDLE_TIP]
            curr_y = mid_pt[1]
            curr_x = mid_pt[0]

            if self._last_scroll_y is not None and self._last_scroll_x is not None:
                delta_y = curr_y - self._last_scroll_y
                delta_x = curr_x - self._last_scroll_x

                # Suppress scrolling if movement is primarily horizontal repositioning
                if abs(delta_x) <= 0.45 * abs(delta_y):
                    deadzone = 0.010 if is_fast else 0.014
                    if abs(delta_y) > deadzone:
                        direction = 1 if delta_y < 0 else -1
                        gain = 6 if is_fast else 1
                        self.mouse.scroll_vertical(direction * gain)

            self._last_scroll_y = curr_y
            self._last_scroll_x = curr_x
            self._last_index_pos = None

        elif event.action_type == "STOP":
            self._last_index_pos = None
            self._last_scroll_y = None
            self._last_scroll_x = None
            if self.telemetry["is_dragging"]:
                self.mouse.release_left()
                self.telemetry["is_dragging"] = False

    def _coordinator_loop(self) -> None:
        frame_count = 0
        fps_timer = time.time()

        while self._running:
            packet = self.receiver.get_latest_packet()
            if packet and packet.landmarks is not None and packet.hand_present:
                self.process_frame(packet.landmarks, packet.timestamp_us, packet.is_left_hand)
                frame_count += 1

                # Calculate latency (approximate relative to packet timestamp)
                now_us = int(time.time() * 1e6)
                if now_us > packet.timestamp_us:
                    self.telemetry["latency_ms"] = (now_us - packet.timestamp_us) / 1000.0
            else:
                # Camera Edge Boundary Persistence:
                # If hand is temporarily clipped at frame edge during an active drag,
                # do NOT release the left mouse button immediately! Latch for 450ms.
                now = time.time()
                if self.telemetry.get("is_dragging", False):
                    if now - self._last_drag_time > 0.45:
                        self.mouse.release_left()
                        self.telemetry["is_dragging"] = False

            # Update FPS every 500ms
            now = time.time()
            if now - fps_timer >= 0.5:
                elapsed = now - fps_timer
                self.telemetry["fps"] = round(frame_count / elapsed, 1)
                self.telemetry["packets_received"] = self.receiver.handler.packets_received
                frame_count = 0
                fps_timer = now

                if self.telemetry_callback:
                    try:
                        self.telemetry_callback(self.telemetry)
                    except Exception:
                        pass

            time.sleep(0.008)  # 120 Hz check cadence
