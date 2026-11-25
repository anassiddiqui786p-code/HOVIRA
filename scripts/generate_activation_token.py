"""
HOVIRA Owner Activation Token Generator
Signs an authorized hardware activation token for a specific Android device registration code.
Usage:
    python scripts/generate_activation_token.py --device HOV-XXXX-XXXX-XXXX [--days 365] [--modes B,C]
"""
import os
import sys
import json
import time
import base64
import argparse
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization, hashes

KEY_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "security"))
PRIV_KEY_PATH = os.path.join(KEY_DIR, "owner_master_private_key.pem")

def generate_token(device_code: str, days: int = 365, modes: str = "B,C") -> str:
    if not os.path.exists(PRIV_KEY_PATH):
        raise FileNotFoundError(f"Owner private key not found at {PRIV_KEY_PATH}. Run scripts/generate_owner_keys.py first.")

    with open(PRIV_KEY_PATH, "rb") as f:
        priv_key = serialization.load_pem_private_key(f.read(), password=None)

    clean_code = device_code.strip().upper().replace("-", "")
    expires_at_ms = int((time.time() + (days * 86400)) * 1000)

    payload_dict = {
        "dev": clean_code,
        "exp": expires_at_ms,
        "mod": modes.strip(),
        "ts": int(time.time() * 1000)
    }

    # Canonical compact JSON
    payload_json = json.dumps(payload_dict, separators=(',', ':'), sort_keys=True).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_json).decode("utf-8").rstrip("=")

    # Sign with ECDSA SHA-256
    signature = priv_key.sign(payload_json, ec.ECDSA(hashes.SHA256()))
    sig_b64 = base64.urlsafe_b64encode(signature).decode("utf-8").rstrip("=")

    token = f"{payload_b64}.{sig_b64}"
    return token

def main():
    parser = argparse.ArgumentParser(description="Generate HOVIRA Activation Token for Device")
    parser.add_argument("--device", "-d", required=True, help="Device Registration Code (e.g. HOV-7F2A-99B1-4C10)")
    parser.add_argument("--days", type=int, default=365, help="Validity period in days (default: 365)")
    parser.add_argument("--modes", default="B,C", help="Allowed operating modes (default: B,C)")

    args = parser.parse_args()

    token = generate_token(args.device, days=args.days, modes=args.modes)
    print("=" * 65)
    print("   HOVIRA — SECURE DEVICE ACTIVATION TOKEN")
    print("=" * 65)
    print(f"Target Device Code : {args.device}")
    print(f"Validity Period    : {args.days} days")
    print(f"Allowed Modes      : {args.modes}")
    print("-" * 65)
    print("ACTIVATION TOKEN:")
    print(token)
    print("-" * 65)
    print("Instructions:")
    print("Copy and paste this token into the HOVIRA app on the target device.")
    print("=" * 65)

if __name__ == "__main__":
    main()
