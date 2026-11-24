"""
HOVIRA Protocol v2.0 Packet Schema & Binary Struct Serialization
Strictly adheres to canonical 166-byte wire format (24B Header + 126B Payload + 16B MAC).
Explicit Little-Endian (<) packing with strict 4-byte alignment.
"""
import struct
from enum import IntEnum
from dataclasses import dataclass
from typing import Tuple, Optional
import numpy as np


class PacketType(IntEnum):
    HEARTBEAT = 0x00
    FULL_LANDMARKS = 0x01
    COMPACT_LANDMARKS = 0x02
    PAIR_INIT = 0x03
    PAIR_CONFIRM = 0x04
    ERROR = 0xFF


class PacketFlags(IntEnum):
    HAND_PRESENT = 1 << 0
    IS_LEFT_HAND = 1 << 1
    IS_DRAGGING = 1 << 2
    IS_LOCKED = 1 << 3


@dataclass
class HoviraPacket:
    version: int
    packet_type: PacketType
    flags: int
    sequence_id: int
    timestamp_us: int
    tracking_conf: int
    gesture_id: int
    payload_len: int
    landmarks: Optional[np.ndarray] = None  # Shape: (21, 3) float32
    auth_tag: bytes = b"\x00" * 16

    @property
    def hand_present(self) -> bool:
        return bool(self.flags & PacketFlags.HAND_PRESENT)

    @property
    def is_left_hand(self) -> bool:
        return bool(self.flags & PacketFlags.IS_LEFT_HAND)

    @property
    def is_dragging(self) -> bool:
        return bool(self.flags & PacketFlags.IS_DRAGGING)

    @property
    def is_locked(self) -> bool:
        return bool(self.flags & PacketFlags.IS_LOCKED)


class PacketSerializer:
    """
    Serializes and deserializes HOVIRA Protocol v2.0 packets.
    Header Format (24 bytes):
      magic: char[4]          -> 4s ("HOVR")
      version: uint8          -> B  (0x02)
      packet_type: uint8      -> B
      flags: uint8            -> B
      reserved: uint8         -> B  (0x00)
      sequence_id: uint32     -> I
      timestamp_us: uint64    -> Q
      tracking_conf: uint8    -> B
      gesture_id: uint8       -> B
      payload_len: uint16     -> H
    Total Header: 4 + 1 + 1 + 1 + 1 + 4 + 8 + 1 + 1 + 2 = 24 bytes (<4sBBBBIBBH)
    Full Payload (126 bytes): 21 * 3 = 63 * float16 (<63e)
    Auth Tag (16 bytes): 16s
    Total Wire Size: 166 bytes.
    """

    MAGIC = b"HOVR"
    CURRENT_VERSION = 0x02
    HEADER_FORMAT = "<4sBBBBIQBBH"
    HEADER_SIZE = struct.calcsize(HEADER_FORMAT)  # Exactly 24 bytes

    FULL_PAYLOAD_SIZE = 21 * 3 * 2  # 126 bytes (float16)
    AUTH_TAG_SIZE = 16
    FULL_PACKET_WIRE_SIZE = HEADER_SIZE + FULL_PAYLOAD_SIZE + AUTH_TAG_SIZE  # 166 bytes

    @classmethod
    def pack(cls, packet: HoviraPacket) -> bytes:
        """Serializes a HoviraPacket into Little-Endian bytes."""
        payload_bytes = b""
        if packet.packet_type == PacketType.FULL_LANDMARKS and packet.landmarks is not None:
            # Flatten 21x3 landmarks and convert to float16
            flat = packet.landmarks.astype(np.float16).flatten()
            payload_bytes = struct.pack("<63e", *flat)
            packet.payload_len = len(payload_bytes)

        header_bytes = struct.pack(
            cls.HEADER_FORMAT,
            cls.MAGIC,
            packet.version,
            int(packet.packet_type),
            packet.flags,
            0,  # reserved
            packet.sequence_id,
            packet.timestamp_us,
            packet.tracking_conf,
            packet.gesture_id,
            packet.payload_len,
        )

        auth_tag = packet.auth_tag if len(packet.auth_tag) == cls.AUTH_TAG_SIZE else b"\x00" * cls.AUTH_TAG_SIZE
        return header_bytes + payload_bytes + auth_tag

    @classmethod
    def unpack(cls, data: bytes) -> Optional[HoviraPacket]:
        """Deserializes bytes into a HoviraPacket. Returns None if invalid or corrupt."""
        if len(data) < cls.HEADER_SIZE + cls.AUTH_TAG_SIZE:
            return None

        # Unpack header
        magic, ver, p_type, flags, _, seq, ts_us, conf, gest_id, p_len = struct.unpack_from(
            cls.HEADER_FORMAT, data, 0
        )

        if magic != cls.MAGIC:
            return None
        if ver != cls.CURRENT_VERSION:
            return None

        offset = cls.HEADER_SIZE
        landmarks = None

        if p_type == PacketType.FULL_LANDMARKS:
            if len(data) < cls.FULL_PACKET_WIRE_SIZE:
                return None
            coords = struct.unpack_from("<63e", data, offset)
            landmarks = np.array(coords, dtype=np.float32).reshape((21, 3))
            offset += cls.FULL_PAYLOAD_SIZE

        # Extract auth tag (last 16 bytes)
        auth_tag = data[offset : offset + cls.AUTH_TAG_SIZE]
        if len(auth_tag) < cls.AUTH_TAG_SIZE:
            auth_tag = b"\x00" * cls.AUTH_TAG_SIZE

        return HoviraPacket(
            version=ver,
            packet_type=PacketType(p_type),
            flags=flags,
            sequence_id=seq,
            timestamp_us=ts_us,
            tracking_conf=conf,
            gesture_id=gest_id,
            payload_len=p_len,
            landmarks=landmarks,
            auth_tag=auth_tag,
        )
