"""
HOVIRA Desktop Application Entrypoint
"Control Beyond Touch."
Launches the capability audit, initializes the coordinator, and runs the desktop dashboard.
"""
import sys
import os

# Ensure package root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from hovira.core.utils.hardware_profiler import HardwareProfiler
from hovira.desktop.coordinator import HoviraCoordinator
from hovira.desktop.ui.dashboard import HoviraDashboard


def main():
    print("=" * 65)
    print("   HOVIRA — CONTROL BEYOND TOUCH   [System Release Candidate]")
    print("=" * 65)

    # 1. Run platform capability profiler
    profile = HardwareProfiler.analyze(probe_camera=False)
    print(f"Platform       : {profile.os_name} {profile.architecture} (Python {profile.python_version})")
    print(f"Memory         : {profile.free_ram_mb} MB Free / {profile.total_ram_mb} MB Total")
    print(f"AVX Extensions : {'YES' if profile.has_avx else 'NO (Optimized SSE4.2 Active)'}")
    print(f"Recommended    : {profile.recommended_mode}")
    print("=" * 65)

    # 2. Instantiate Coordinator & Dashboard
    coordinator = HoviraCoordinator(port=54321)
    dashboard = HoviraDashboard(coordinator)

    print("Launching HOVIRA Desktop UI...")
    dashboard.run()


if __name__ == "__main__":
    main()
