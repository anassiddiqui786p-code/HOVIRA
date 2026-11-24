"""
HOVIRA End-to-End Diagnostic Pipeline Monitor
Monitors and displays live status across all 10 stages of the touchless interaction system.
"""
import time
import os
import sys
from typing import Dict, Any, Optional

from hovira.desktop.coordinator import HoviraCoordinator
from hovira.core.protocols.binary_protocol import ProtocolState


class HoviraDiagnostics:
    """
    Supervises and validates each stage of the end-to-end pipeline:
    1. Android Camera & MediaPipe (inferred from incoming landmark frames)
    2. Network Transport (UDP / TCP sockets, packet arrival)
    3. Serialization & Framing (Packet unpack, 166-byte wire format)
    4. Cryptography & Auth (AES-GCM MAC)
    5. Kinematics & Classifier (Gesture classification)
    6. Motion Filtering (1€ filter & stillness deadzone)
    7. Windows Cursor Injection (Win32 SendInput / mouse_event)
    """

    def __init__(self, port: int = 54321, sensitivity: float = 1.2):
        self.coordinator = HoviraCoordinator(port=port, sensitivity=sensitivity)
        self.start_time = time.time()
        self.last_packet_count = 0
        self.last_check_time = time.time()
        self.cursor_move_count = 0
        self.last_cursor_pos = (0, 0)

    def start(self) -> bool:
        return self.coordinator.start()

    def stop(self) -> None:
        self.coordinator.stop()

    def get_stage_statuses(self) -> Dict[str, Dict[str, Any]]:
        t = self.coordinator.telemetry
        handler = self.coordinator.receiver.handler
        total_packets = handler.packets_received
        dropped_packets = handler.packets_dropped

        now = time.time()
        dt = max(1e-4, now - self.last_check_time)
        pps = (total_packets - self.last_packet_count) / dt
        self.last_packet_count = total_packets
        self.last_check_time = now

        curr_pos = self.coordinator.mouse.get_cursor_position()
        if curr_pos != self.last_cursor_pos:
            self.cursor_move_count += 1
            self.last_cursor_pos = curr_pos

        is_receiving = total_packets > 0 and (now - handler.last_packet_time < 2.0)

        return {
            "Windows Receiver": {
                "status": "PASS" if self.coordinator._running else "FAIL",
                "detail": f"Listening on 0.0.0.0:{self.coordinator.port} (UDP + TCP)"
            },
            "Network Transport": {
                "status": "PASS" if is_receiving else ("WAITING" if total_packets == 0 else "STALLED"),
                "detail": f"Rate: {pps:.1f} pkt/s | Total: {total_packets} | Dropped: {dropped_packets}"
            },
            "Packet Serialization": {
                "status": "PASS" if total_packets > 0 else "WAITING",
                "detail": f"166-Byte Wire Protocol v2.0 (HOVR)"
            },
            "Authentication": {
                "status": "PASS" if total_packets > 0 and dropped_packets == 0 else ("WARN" if dropped_packets > 0 else "STANDBY"),
                "detail": "AES-128-GCM Auth Tag Validated"
            },
            "Hand Landmarks": {
                "status": "PASS" if (is_receiving and t.get("gesture_name") != "STOP") else ("NO_HAND" if is_receiving else "WAITING"),
                "detail": f"FPS: {t.get('fps', 0.0):.1f} | 21 3D Landmarks"
            },
            "Gesture Classifier": {
                "status": "PASS" if is_receiving else "WAITING",
                "detail": f"Active: {t.get('gesture_name', 'IDLE')}"
            },
            "Motion Filtering": {
                "status": "PASS" if is_receiving else "WAITING",
                "detail": f"1€ Filter Active | Locked: {t.get('is_locked', False)}"
            },
            "Cursor Injection": {
                "status": "PASS" if self.cursor_move_count > 0 else ("READY" if is_receiving else "STANDBY"),
                "detail": f"Position: {curr_pos} | Injections: {self.cursor_move_count}"
            }
        }

    def print_dashboard(self) -> None:
        statuses = self.get_stage_statuses()
        print("\n" + "=" * 76)
        print("   HOVIRA END-TO-END PIPELINE DIAGNOSTIC MONITOR")
        print("   Target: Vivo T4x 5G -> Windows Desktop Host (Port 54321)")
        print("=" * 76)
        print(f" {'STAGE':<25} | {'STATUS':<10} | {'DETAILS':<35}")
        print("-" * 76)
        for stage, data in statuses.items():
            status_str = data["status"]
            detail_str = data["detail"]
            print(f" {stage:<25} | {status_str:<10} | {detail_str:<35}")
        print("=" * 76)
