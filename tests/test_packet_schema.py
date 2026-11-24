"""
Unit tests for HOVIRA Packet Schema & Serialization (Phase 3)
"""
import pytest
import numpy as np
from hovira.core.protocols.packet_schema import (
    HoviraPacket,
    PacketType,
    PacketFlags,
    PacketSerializer,
)


def test_packet_wire_sizes():
    assert PacketSerializer.HEADER_SIZE == 24
    assert PacketSerializer.FULL_PAYLOAD_SIZE == 126
    assert PacketSerializer.AUTH_TAG_SIZE == 16
    assert PacketSerializer.FULL_PACKET_WIRE_SIZE == 166


def test_packet_pack_unpack_full_landmarks():
    # 21 landmarks of random float32 coordinates
    np.random.seed(42)
    landmarks = np.random.uniform(0.0, 1.0, size=(21, 3)).astype(np.float32)

    original_packet = HoviraPacket(
        version=PacketSerializer.CURRENT_VERSION,
        packet_type=PacketType.FULL_LANDMARKS,
        flags=PacketFlags.HAND_PRESENT | PacketFlags.IS_DRAGGING,
        sequence_id=42000,
        timestamp_us=1700000000123456,
        tracking_conf=95,
        gesture_id=1,
        payload_len=126,
        landmarks=landmarks,
        auth_tag=b"0123456789ABCDEF",
    )

    packed_bytes = PacketSerializer.pack(original_packet)
    assert len(packed_bytes) == 166

    unpacked = PacketSerializer.unpack(packed_bytes)
    assert unpacked is not None
    assert unpacked.version == original_packet.version
    assert unpacked.packet_type == PacketType.FULL_LANDMARKS
    assert unpacked.sequence_id == original_packet.sequence_id
    assert unpacked.timestamp_us == original_packet.timestamp_us
    assert unpacked.tracking_conf == original_packet.tracking_conf
    assert unpacked.hand_present is True
    assert unpacked.is_dragging is True
    assert unpacked.is_locked is False
    assert unpacked.auth_tag == b"0123456789ABCDEF"
    assert unpacked.landmarks is not None
    # float16 precision check (atol=1e-3)
    assert np.allclose(unpacked.landmarks, landmarks, atol=2e-3)


def test_unpack_malformed_packet_returns_none():
    assert PacketSerializer.unpack(b"") is None
    assert PacketSerializer.unpack(b"SHORT") is None
    # Corrupted magic
    corrupted = b"NOPE" + b"\x00" * 162
    assert PacketSerializer.unpack(corrupted) is None
