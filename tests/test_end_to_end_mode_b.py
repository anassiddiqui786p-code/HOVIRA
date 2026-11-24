"""
End-to-End System Integration Test for HOVIRA Mode B
Simulates a live Android phone (Vivo T4x) transmitting realistic 60 FPS hand kinematics
over UDP loopback into the desktop coordinator, verifying full end-to-end OS mouse control.
"""
import pytest
import time
import socket
import numpy as np
from hovira.core.kinematics.biomechanics import LandmarkIndex
from hovira.core.protocols.packet_schema import (
    HoviraPacket,
    PacketType,
    PacketFlags,
    PacketSerializer,
)
from hovira.desktop.coordinator import HoviraCoordinator


def _create_hand_frame(index_x: float, index_y: float, pinch: bool = False, two_finger: bool = False) -> np.ndarray:
    lm = np.zeros((21, 3), dtype=np.float32)
    lm[LandmarkIndex.WRIST] = [0.0, 0.0, 0.0]
    lm[LandmarkIndex.MIDDLE_MCP] = [0.0, 0.13, 0.0]

    # Index finger
    lm[LandmarkIndex.INDEX_MCP] = [-0.04, 0.12, 0.0]
    lm[LandmarkIndex.INDEX_PIP] = [-0.04, 0.18, 0.0]
    lm[LandmarkIndex.INDEX_DIP] = [-0.04, 0.23, 0.0]
    lm[LandmarkIndex.INDEX_TIP] = [index_x, index_y, 0.0]

    if pinch:
        # Thumb pinches to index tip
        lm[LandmarkIndex.THUMB_TIP] = [index_x, index_y - 0.01, 0.0]
    else:
        # Thumb curled on lateral side
        lm[LandmarkIndex.THUMB_TIP] = [-0.08, 0.09, 0.0]

    if two_finger:
        # Middle finger also extended (scroll gesture)
        lm[LandmarkIndex.MIDDLE_PIP] = [0.0, 0.20, 0.0]
        lm[LandmarkIndex.MIDDLE_DIP] = [0.0, 0.25, 0.0]
        lm[LandmarkIndex.MIDDLE_TIP] = [0.0, index_y, 0.0]
    else:
        # Middle finger curled
        lm[LandmarkIndex.MIDDLE_PIP] = [0.0, 0.08, -0.03]
        lm[LandmarkIndex.MIDDLE_TIP] = [0.0, 0.06, -0.05]

    # Ring and Pinky curled
    for tip in [LandmarkIndex.RING_TIP, LandmarkIndex.PINKY_TIP]:
        lm[tip] = [0.0, 0.06, -0.05]
    for pip in [LandmarkIndex.RING_PIP, LandmarkIndex.PINKY_PIP]:
        lm[pip] = [0.0, 0.08, -0.03]

    return lm


def test_full_mode_b_end_to_end_pipeline():
    test_port = 57432
    coordinator = HoviraCoordinator(port=test_port, enable_mock_mouse=True)
    assert coordinator.start() is True

    time.sleep(0.05)  # Allow receiver to bind
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        # 1. Stream 10 frames of index finger movement from [-0.04, 0.28] to [-0.01, 0.35]
        seq = 1
        t_us = int(time.time() * 1e6)

        for i in range(10):
            x = -0.04 + (i * 0.003)
            y = 0.28 + (i * 0.007)
            lm = _create_hand_frame(x, y, pinch=False, two_finger=False)

            packet = HoviraPacket(
                version=PacketSerializer.CURRENT_VERSION,
                packet_type=PacketType.FULL_LANDMARKS,
                flags=PacketFlags.HAND_PRESENT,
                sequence_id=seq,
                timestamp_us=t_us,
                tracking_conf=95,
                gesture_id=1,
                payload_len=126,
                landmarks=lm,
            )
            raw = PacketSerializer.pack(packet)
            sock.sendto(raw, ("127.0.0.1", test_port))

            seq += 1
            t_us += 16666  # 60 FPS (16.6ms)
            time.sleep(0.018)

        # Allow coordinator loop to dispatch
        time.sleep(0.1)

        # Verify mouse movements occurred
        move_events = [
            ev for ev in coordinator.mouse.mock_history
            if ev["flags"] & coordinator.mouse.MOUSEEVENTF_MOVE
        ]
        assert len(move_events) > 0

        # 2. Simulate Left Pinch Click
        # Send 3 pinched frames
        for _ in range(3):
            lm_pinch = _create_hand_frame(-0.01, 0.35, pinch=True)
            p_pinch = HoviraPacket(
                version=PacketSerializer.CURRENT_VERSION,
                packet_type=PacketType.FULL_LANDMARKS,
                flags=PacketFlags.HAND_PRESENT,
                sequence_id=seq,
                timestamp_us=t_us,
                tracking_conf=95,
                gesture_id=1,
                payload_len=126,
                landmarks=lm_pinch,
            )
            sock.sendto(PacketSerializer.pack(p_pinch), ("127.0.0.1", test_port))
            seq += 1
            t_us += 16666
            time.sleep(0.018)

        # Send release frame
        lm_release = _create_hand_frame(-0.01, 0.35, pinch=False)
        p_release = HoviraPacket(
            version=PacketSerializer.CURRENT_VERSION,
            packet_type=PacketType.FULL_LANDMARKS,
            flags=PacketFlags.HAND_PRESENT,
            sequence_id=seq,
            timestamp_us=t_us,
            tracking_conf=95,
            gesture_id=1,
            payload_len=126,
            landmarks=lm_release,
        )
        sock.sendto(PacketSerializer.pack(p_release), ("127.0.0.1", test_port))

        time.sleep(0.1)

        # Verify click was dispatched
        click_events = [
            ev for ev in coordinator.mouse.mock_history
            if ev["flags"] & coordinator.mouse.MOUSEEVENTF_LEFTDOWN
        ]
        assert len(click_events) > 0

    finally:
        sock.close()
        coordinator.stop()
