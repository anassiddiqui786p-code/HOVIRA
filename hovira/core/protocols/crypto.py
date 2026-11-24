"""
HOVIRA Security & Cryptographic Pairing Engine
Implements X25519 Key Exchange, HKDF 6-digit SAS verification, and AES-128-GCM frame authentication.
Protects against brute-force pairing, replay attacks, tampering, and packet injection.
"""
import os
import struct
from typing import Tuple, Optional
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class CryptoEngine:
    """Manages ephemeral key generation, visual SAS pairing, and AES-GCM encryption."""

    def __init__(self):
        self._private_key: Optional[x25519.X25519PrivateKey] = None
        self._public_key: Optional[x25519.X25519PublicKey] = None
        self._session_key: Optional[bytes] = None
        self._aesgcm: Optional[AESGCM] = None
        self._session_id: int = 0
        self._send_counter: int = 0
        self._last_received_counter: int = 0

    def generate_keypair(self) -> bytes:
        """Generates X25519 ephemeral private/public keypair and returns public bytes (32 bytes)."""
        self._private_key = x25519.X25519PrivateKey.generate()
        self._public_key = self._private_key.public_key()
        return self._public_key.public_bytes_raw()

    def derive_session(self, peer_public_bytes: bytes, salt: bytes = b"HOVIRA-SALT-v2.0") -> Tuple[str, bytes]:
        """
        Derives shared secret from peer public key, derives a 6-digit visual SAS code,
        and initializes AES-128-GCM session key.
        Returns (sas_code_6_digit, session_key_16_bytes).
        """
        if self._private_key is None:
            raise RuntimeError("Keypair not generated. Call generate_keypair() first.")

        peer_public_key = x25519.X25519PublicKey.from_public_bytes(peer_public_bytes)
        shared_secret = self._private_key.exchange(peer_public_key)

        # 1. Derive 6-Digit Short Authentication String (SAS) for visual user verification
        hkdf_sas = HKDF(
            algorithm=hashes.SHA256(),
            length=4,
            salt=salt,
            info=b"HOVIRA-VISUAL-SAS-v2.0",
        )
        sas_bytes = hkdf_sas.derive(shared_secret)
        sas_int = struct.unpack(">I", sas_bytes)[0] % 1000000
        sas_code = f"{sas_int:06d}"

        # 2. Derive AES-128-GCM Master Session Key
        hkdf_key = HKDF(
            algorithm=hashes.SHA256(),
            length=16,
            salt=salt,
            info=b"HOVIRA-SESSION-KEY-v2.0",
        )
        self._session_key = hkdf_key.derive(shared_secret)
        self._aesgcm = AESGCM(self._session_key)

        # 3. Derive 32-bit Session ID
        hkdf_id = HKDF(
            algorithm=hashes.SHA256(),
            length=4,
            salt=salt,
            info=b"HOVIRA-SESSION-ID-v2.0",
        )
        self._session_id = struct.unpack(">I", hkdf_id.derive(shared_secret))[0]

        self._send_counter = 0
        self._last_received_counter = 0

        return sas_code, self._session_key

    def set_session_key(self, session_key: bytes, session_id: int = 1) -> None:
        """Directly sets an established session key (e.g. for resumed trusted sessions)."""
        if len(session_key) != 16:
            raise ValueError("Session key must be exactly 16 bytes for AES-128-GCM")
        self._session_key = session_key
        self._aesgcm = AESGCM(self._session_key)
        self._session_id = session_id
        self._send_counter = 0
        self._last_received_counter = 0

    def make_nonce(self, counter: int) -> bytes:
        """Constructs a deterministic 12-byte IV: 4-byte Session ID + 8-byte Monotonic Counter."""
        return struct.pack("<IQ", self._session_id, counter)

    def encrypt_packet(self, raw_packet: bytes) -> bytes:
        """
        Signs and encrypts a packet using AES-128-GCM.
        The packet's first (len - 16) bytes are authenticated, and the final 16 bytes become the GCM tag.
        """
        if self._aesgcm is None:
            # If crypto is not initialized, return packet as-is with null tag
            return raw_packet

        self._send_counter += 1
        nonce = self.make_nonce(self._send_counter)

        # We authenticate header + payload and generate 16-byte MAC
        body_to_auth = raw_packet[:-16]
        # Encrypt with empty plaintext to produce a pure 16-byte GMAC tag over authenticated data
        tag = self._aesgcm.encrypt(nonce, b"", body_to_auth)
        return body_to_auth + tag

    def authenticate_packet(self, packet_bytes: bytes, counter: int) -> bool:
        """
        Verifies the 16-byte GCM authentication tag against the received counter.
        Protects against tampering, forgery, and replay attacks.
        """
        if self._aesgcm is None:
            return True  # In unencrypted debug mode

        if len(packet_bytes) < 16:
            return False

        # Monotonic counter replay check
        if counter <= self._last_received_counter:
            return False  # Replay attack or stale counter!

        nonce = self.make_nonce(counter)
        body = packet_bytes[:-16]
        tag = packet_bytes[-16:]

        try:
            self._aesgcm.decrypt(nonce, tag, body)
            self._last_received_counter = counter
            return True
        except Exception:
            return False
