"""
Cross-Platform Protocol Compatibility Test
Verifies that the byte stream produced by the Android Kotlin UdpStreamService
is parsed byte-for-byte identically by the Windows Python PacketSerializer.
"""
import struct
import pytest
import numpy as np
from hovira.core.protocols.packet_schema import (
    PacketSerializer,
    PacketType,
    PacketFlags,
)


def test_android_kotlin_byte_buffer_compatibility():
    """
    Constructs a byte buffer using the exact byte layout, offsets, and types
    as implemented in UdpStreamService.kt.
    """
    # 1. 24-byte Header (Little-Endian)
    # putInt(0x52564F48) -> "HOVR" in ASCII
    # put(0x02) -> Version 2
    # put(0x01) -> Full landmarks
    # put(0x01) -> Hand present
    # put(0x00) -> Reserved
    # putInt(12345) -> Sequence ID
    # putLong(9876543210) -> Timestamp US
    # put(92) -> Confidence
    # put(1) -> Gesture ID (Cursor move)
    # putShort(126) -> Payload length
    header = struct.pack(
        "<4sBBBBIQBBH",
        b"HOVR",
        2,
        1,
        1,
        0,
        12345,
        9876543210,
        92,
        1,
        126
    )
    assert len(header) == 24

    # 2. 126-byte Payload: 63 float16 values
    np.random.seed(123)
    original_coords = np.random.uniform(0.1, 0.9, size=63).astype(np.float32)
    payload = struct.pack("<63e", *original_coords)
    assert len(payload) == 126

    # 3. 16-byte Auth Tag
    auth_tag = b"\xAA" * 16
    assert len(auth_tag) == 16

    wire_bytes = header + payload + auth_tag
    assert len(wire_bytes) == 166

    # 4. Deserialization via Windows Python PacketSerializer
    packet = PacketSerializer.unpack(wire_bytes)
    assert packet is not None
    assert packet.version == 2
    assert packet.packet_type == PacketType.FULL_LANDMARKS
    assert packet.hand_present is True
    assert packet.sequence_id == 12345
    assert packet.timestamp_us == 9876543210
    assert packet.tracking_conf == 92
    assert packet.gesture_id == 1
    assert packet.auth_tag == auth_tag
    assert packet.landmarks is not None
    assert np.allclose(packet.landmarks.flatten(), original_coords, atol=2e-3)
