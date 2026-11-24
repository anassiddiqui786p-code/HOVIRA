"""
HOVIRA Decoupled Latest-Frame-Only Camera Grabber (Mode A Host)
DirectShow thread reader with circular single-slot frame dropping to eliminate frame backlog latency.
"""
import threading
import time
from typing import Optional, Tuple
import numpy as np


class CameraGrabber:
    """Non-blocking camera grabber that guarantees the vision engine receives the freshest optical frame."""

    def __init__(self, camera_index: int = 0, target_fps: int = 30):
        self.camera_index = camera_index
        self.target_fps = target_fps
        self._cap = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._latest_frame: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._frame_timestamp: float = 0.0

    def start(self) -> bool:
        """Starts the camera grabber thread."""
        if self._running:
            return True

        try:
            import cv2
            import sys
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
            self._cap = cv2.VideoCapture(self.camera_index, backend)
            if not self._cap.isOpened():
                self._cap = None
                return False

            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self._cap.set(cv2.CAP_PROP_FPS, self.target_fps)
        except Exception:
            return False

        self._running = True
        self._thread = threading.Thread(target=self._grab_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        """Stops the grabber thread and releases the hardware device."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def get_latest_frame(self) -> Tuple[Optional[np.ndarray], float]:
        """Returns (latest_frame_bgr, timestamp_sec). Discards stale frames."""
        with self._lock:
            return self._latest_frame, self._frame_timestamp

    def _grab_loop(self) -> None:
        while self._running:
            if not self._cap:
                break
            ret, frame = self._cap.read()
            if ret and frame is not None:
                with self._lock:
                    self._latest_frame = frame
                    self._frame_timestamp = time.time()
            else:
                time.sleep(0.01)
