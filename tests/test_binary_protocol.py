"""
Unit tests for HOVIRA Binary Protocol Handler & Sequence Supervisor (Phase 3)
"""
import pytest
import numpy as np
from hovira.core.protocols.packet_schema import (
    HoviraPacket,
    PacketType,
    PacketFlags,
    PacketSerializer,
)
from hovira.core.protocols.binary_protocol import BinaryProtocolHandler, ProtocolState
from hovira.core.protocols.crypto import CryptoEngine


def test_sequence_wrapping_logic():
    # Normal sequential increase
    assert BinaryProtocolHandler.is_newer_sequence(101, 100) is True
    assert BinaryProtocolHandler.is_newer_sequence(100, 101) is False
    assert BinaryProtocolHandler.is_newer_sequence(100, 100) is False

    # 32-bit integer overflow wrapping (e.g. from 4,294,967,295 to 0)
    max_uint32 = 0xFFFFFFFF
    assert BinaryProtocolHandler.is_newer_sequence(0, max_uint32) is True
    assert BinaryProtocolHandler.is_newer_sequence(5, max_uint32 - 1) is True
    assert BinaryProtocolHandler.is_newer_sequence(max_uint32, 0) is False


def test_protocol_handler_drops_stale_packets():
    handler = BinaryProtocolHandler()
    lm = np.zeros((21, 3), dtype=np.float32)

    p1 = HoviraPacket(
        version=PacketSerializer.CURRENT_VERSION,
        packet_type=PacketType.FULL_LANDMARKS,
        flags=PacketFlags.HAND_PRESENT,
        sequence_id=10,
        timestamp_us=1000,
        tracking_conf=90,
        gesture_id=1,
        payload_len=126,
        landmarks=lm,
    )
    b1 = PacketSerializer.pack(p1)

    p2_stale = HoviraPacket(
        version=PacketSerializer.CURRENT_VERSION,
        packet_type=PacketType.FULL_LANDMARKS,
        flags=PacketFlags.HAND_PRESENT,
        sequence_id=8,  # Stale!
        timestamp_us=900,
        tracking_conf=90,
        gesture_id=1,
        payload_len=126,
        landmarks=lm,
    )
    b2_stale = PacketSerializer.pack(p2_stale)

    # Process first packet
    res1 = handler.process_raw_bytes(b1)
    assert res1 is not None
    assert handler.packets_received == 1

    # Stale packet must be dropped
    res2 = handler.process_raw_bytes(b2_stale)
    assert res2 is None
    assert handler.packets_dropped == 1


def test_protocol_handler_heartbeat_timeout():
    handler = BinaryProtocolHandler()
    handler.state = ProtocolState.CONNECTED
    handler.last_packet_time = 100.0

    # Within threshold at t=101.0
    state1 = handler.check_heartbeat(current_time=101.0)
    assert state1 == ProtocolState.CONNECTED

    # Exceeds 2.0s threshold at t=103.5
    state2 = handler.check_heartbeat(current_time=103.5)
    assert state2 == ProtocolState.TIMEOUT
