"""
Unit tests for HOVIRA Remote UDP Receiver (Phase 3)
"""
import pytest
import socket
import time
import numpy as np
from hovira.core.protocols.packet_schema import (
    HoviraPacket,
    PacketType,
    PacketFlags,
    PacketSerializer,
)
from hovira.desktop.capture.remote_udp_receiver import RemoteUdpReceiver


def test_udp_receiver_live_network_loopback():
    test_port = 59876
    receiver = RemoteUdpReceiver(port=test_port)
    assert receiver.start(host="127.0.0.1") is True

    time.sleep(0.05)  # Allow socket to bind

    # Send synthetic packet over localhost UDP
    client_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    lm = np.ones((21, 3), dtype=np.float32) * 0.5
    packet = HoviraPacket(
        version=PacketSerializer.CURRENT_VERSION,
        packet_type=PacketType.FULL_LANDMARKS,
        flags=PacketFlags.HAND_PRESENT,
        sequence_id=1,
        timestamp_us=1000000,
        tracking_conf=99,
        gesture_id=1,
        payload_len=126,
        landmarks=lm,
    )
    raw_bytes = PacketSerializer.pack(packet)

    client_sock.sendto(raw_bytes, ("127.0.0.1", test_port))
    client_sock.close()

    time.sleep(0.1)  # Allow receiver thread to process

    latest = receiver.get_latest_packet()
    assert latest is not None
    assert latest.sequence_id == 1
    assert latest.tracking_conf == 99
    assert latest.landmarks is not None
    assert np.allclose(latest.landmarks, lm, atol=1e-3)

    receiver.stop()
