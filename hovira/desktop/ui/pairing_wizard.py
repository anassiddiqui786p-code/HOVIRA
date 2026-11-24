"""
HOVIRA Pairing Wizard
Displays 6-digit visual SAS confirmation code for secure Android-to-PC pairing.
"""
from typing import Optional, Callable
from hovira.core.protocols.crypto import CryptoEngine


class PairingWizard:
    """Manages the visual SAS pairing handshake on the desktop side."""

    def __init__(self, crypto: Optional[CryptoEngine] = None):
        self.crypto = crypto or CryptoEngine()
        self.sas_code: Optional[str] = None
        self.is_paired: bool = False

    def initiate_pairing(self) -> bytes:
        """Generates desktop public key and returns 32 bytes to display as QR / share."""
        return self.crypto.generate_keypair()

    def confirm_peer_key(self, peer_public_bytes: bytes) -> str:
        """Derives 6-digit SAS code from peer public key."""
        sas, _ = self.crypto.derive_session(peer_public_bytes)
        self.sas_code = sas
        self.is_paired = True
        return sas
