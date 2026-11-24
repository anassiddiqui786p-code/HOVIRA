"""
HOVIRA Diagnostic Dashboard Runner
Launches live diagnostic supervisor.
"""
import sys
import os
import time

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from hovira.desktop.diagnostics import HoviraDiagnostics

if __name__ == "__main__":
    diag = HoviraDiagnostics(port=54321, sensitivity=1.2)
    print("[DIAGNOSTICS] Initializing HOVIRA receiver on port 54321...", flush=True)
    if not diag.start():
        print("[ERROR] Could not bind to port 54321. Is another instance running?", flush=True)
        sys.exit(1)

    print("[DIAGNOSTICS] Running live monitor. Press Ctrl+C to exit.\n", flush=True)
    try:
        while True:
            diag.print_dashboard()
            time.sleep(1.0)
    except (KeyboardInterrupt, SystemExit):
        diag.stop()
        print("\n[DIAGNOSTICS] Monitor stopped.")
