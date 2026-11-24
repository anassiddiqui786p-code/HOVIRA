"""
HOVIRA Protocol Supervisor & Sequence Wrapping Engine
Validates circular 32-bit sequence numbers, handles heartbeat timeouts, and enforces state lifecycles.
"""
from enum import IntEnum
from typing import Optional, Callable
import time
from .packet_schema import HoviraPacket, PacketType, PacketSerializer
from .crypto import CryptoEngine


class ProtocolState(IntEnum):
    DISCONNECTED = 0
    PAIRING = 1
    CONNECTED = 2
    TIMEOUT = 3


class BinaryProtocolHandler:
    """Manages packet validation, sequence order, and connection heartbeat supervision."""

    TIMEOUT_THRESHOLD_SEC = 2.0  # Enter TIMEOUT if no packet for 2 seconds

    def __init__(self, crypto: Optional[CryptoEngine] = None):
        self.crypto = crypto or CryptoEngine()
        self.state = ProtocolState.DISCONNECTED
        self.last_processed_seq: int = 0
        self.last_packet_time: float = 0.0
        self.packets_received: int = 0
        self.packets_dropped: int = 0

        # Callbacks
        self.on_packet: Optional[Callable[[HoviraPacket], None]] = None
        self.on_timeout: Optional[Callable[[], None]] = None
        self.on_connect: Optional[Callable[[], None]] = None

    @staticmethod
    def is_newer_sequence(incoming_seq: int, last_seq: int) -> bool:
        """
        Validates circular 32-bit sequence numbers.
        Returns True if incoming_seq is newer than last_seq, handling 2^32 wrapping.
        """
        if incoming_seq == last_seq:
            return False
        delta = (incoming_seq - last_seq) & 0xFFFFFFFF
        return 0 < delta < 0x80000000

    def process_raw_bytes(self, data: bytes) -> Optional[HoviraPacket]:
        """
        Processes an incoming raw UDP byte frame:
        1. Deserializes header.
        2. Validates sequence freshness (circular wrapping).
        3. Authenticates cryptographic tag via AES-GCM.
        4. Updates heartbeat watchdog.
        Returns valid HoviraPacket or None.
        """
        packet = PacketSerializer.unpack(data)
        if packet is None:
            self.packets_dropped += 1
            return None

        # Sequence validation (skip for pairing/handshake packets)
        if packet.packet_type in [PacketType.FULL_LANDMARKS, PacketType.COMPACT_LANDMARKS]:
            if self.packets_received > 0 and not self.is_newer_sequence(packet.sequence_id, self.last_processed_seq):
                # Handle phone stream restart / reconnect after pause/disconnect
                if (packet.sequence_id < 10 and self.last_processed_seq > 100) or (self.last_packet_time > 0 and time.time() - self.last_packet_time > 1.5):
                    self.last_processed_seq = packet.sequence_id
                else:
                    self.packets_dropped += 1
                    return None  # Stale or duplicate packet

        # Cryptographic verification
        if not self.crypto.authenticate_packet(data, packet.sequence_id):
            self.packets_dropped += 1
            return None  # Tampered or unauthenticated!

        # Valid packet accepted
        self.last_processed_seq = packet.sequence_id
        self.last_packet_time = time.time()
        self.packets_received += 1

        if self.state != ProtocolState.CONNECTED:
            self.state = ProtocolState.CONNECTED
            if self.on_connect:
                self.on_connect()

        if self.on_packet:
            self.on_packet(packet)

        return packet

    def check_heartbeat(self, current_time: Optional[float] = None) -> ProtocolState:
        """Supervises connection health; triggers on_timeout if packets cease."""
        now = current_time or time.time()
        if self.state == ProtocolState.CONNECTED:
            if now - self.last_packet_time > self.TIMEOUT_THRESHOLD_SEC:
                self.state = ProtocolState.TIMEOUT
                if self.on_timeout:
                    self.on_timeout()
        return self.state
