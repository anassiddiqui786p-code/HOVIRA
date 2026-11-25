"""
HOVIRA Mode B Desktop Daemon
Runs the high-speed touchless interaction coordinator and moves the Windows cursor.
"""
import sys
import os
import time

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from hovira.desktop.coordinator import HoviraCoordinator

if __name__ == "__main__":
    print("[HOVIRA ENGINE] Initializing Precision Touchless Coordinator on Port 54321...", flush=True)
    coord = HoviraCoordinator(port=54321, sensitivity=1.0)
    success = coord.start()
    if not success:
        print("[HOVIRA ENGINE] Failed to bind to port 54321. Check if another instance is already running.", flush=True)
        sys.exit(1)

    print(f"[HOVIRA ENGINE] ONLINE! Detected Display: {int(coord._screen_w)}x{int(coord._screen_h)}", flush=True)
    print("[HOVIRA ENGINE] Sub-pixel precision enabled | Zero-tremor 1€ filter active.", flush=True)
    print("[HOVIRA ENGINE] Awaiting hand tracking frames from phone...", flush=True)

    last_pkts = 0
    ticks_waiting = 0
    try:
        while True:
            time.sleep(1.0)
            t = coord.telemetry
            curr_pkts = t.get("packets_received", 0)
            if curr_pkts != last_pkts or curr_pkts > 0:
                pos = coord.mouse.get_cursor_position()
                print(
                    f"[HOVIRA LIVE] Pkts: {curr_pkts} (+{curr_pkts - last_pkts}/s) | "
                    f"FPS: {t.get('fps', 0.0)} | Gesture: {t.get('gesture_name', 'IDLE')} | "
                    f"Cursor: {pos}",
                    flush=True
                )
                last_pkts = curr_pkts
                ticks_waiting = 0
            else:
                ticks_waiting += 1
                if ticks_waiting % 4 == 0:
                    print("[HOVIRA ENGINE] Waiting for phone frames... (Open HOVIRA on phone and tap 'Start Tracking')", flush=True)
    except (KeyboardInterrupt, SystemExit):
        print("[HOVIRA ENGINE] Stopping...", flush=True)
        coord.stop()
