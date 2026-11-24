"""
Unit tests for HOVIRA Cryptographic Engine & Pairing (Phase 3)
"""
import pytest
from hovira.core.protocols.crypto import CryptoEngine


def test_keypair_generation():
    engine = CryptoEngine()
    pub_bytes = engine.generate_keypair()
    assert len(pub_bytes) == 32


def test_spake2_sas_derivation():
    # Peer A (Android Phone)
    phone = CryptoEngine()
    pub_phone = phone.generate_keypair()

    # Peer B (Windows Laptop)
    pc = CryptoEngine()
    pub_pc = pc.generate_keypair()

    # Phone derives shared secret from PC public key
    sas_phone, key_phone = phone.derive_session(pub_pc)

    # PC derives shared secret from Phone public key
    sas_pc, key_pc = pc.derive_session(pub_phone)

    # SAS visual codes and AES session keys MUST match exactly
    assert sas_phone == sas_pc
    assert len(sas_phone) == 6
    assert sas_phone.isdigit()
    assert key_phone == key_pc
    assert len(key_phone) == 16


def test_aes_gcm_packet_encryption_and_authentication():
    sender = CryptoEngine()
    receiver = CryptoEngine()

    pub_s = sender.generate_keypair()
    pub_r = receiver.generate_keypair()

    sender.derive_session(pub_r)
    receiver.derive_session(pub_s)

    # Synthetic raw packet: 150 bytes body + 16 bytes dummy tag
    raw_packet = b"HOVR" + b"\x01" * 146 + b"\x00" * 16
    assert len(raw_packet) == 166

    # Encrypt
    encrypted_packet = sender.encrypt_packet(raw_packet)
    assert len(encrypted_packet) == 166
    assert encrypted_packet[-16:] != b"\x00" * 16  # Tag is populated

    # Authenticate on receiver
    counter = 1
    assert receiver.authenticate_packet(encrypted_packet, counter=counter) is True

    # Replay attack attempt with same counter MUST fail
    assert receiver.authenticate_packet(encrypted_packet, counter=counter) is False

    # Tampered body MUST fail authentication
    tampered = b"HOVR" + b"\xFF" * 146 + encrypted_packet[-16:]
    assert receiver.authenticate_packet(tampered, counter=counter + 1) is False
