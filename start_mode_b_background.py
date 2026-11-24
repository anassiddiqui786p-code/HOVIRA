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
    print("[HOVIRA ENGINE] Starting Master Touchless Coordinator on Port 54321...", flush=True)
    coord = HoviraCoordinator(port=54321, sensitivity=1.2)
    success = coord.start()
    if not success:
        print("[HOVIRA ENGINE] Failed to bind to port 54321", flush=True)
        sys.exit(1)

    print("[HOVIRA ENGINE] ONLINE! Dual UDP + TCP listener active.", flush=True)
    print("[HOVIRA ENGINE] Awaiting hand tracking frames from phone...", flush=True)

    last_pkts = 0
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
                    f"Locked: {t.get('is_locked', False)} | Cursor: {pos}",
                    flush=True
                )
                last_pkts = curr_pkts
    except (KeyboardInterrupt, SystemExit):
        print("[HOVIRA ENGINE] Stopping...", flush=True)
        coord.stop()
