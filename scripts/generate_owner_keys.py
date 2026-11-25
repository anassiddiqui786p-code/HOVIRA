"""
Generates the Owner Master Keypair (ECDSA P-256 / secp256r1) for HOVIRA Device Authorization.
The private key stays strictly with the owner.
The public key is embedded in the Android app to verify owner-signed activation tokens.
"""
import os
import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

KEY_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "security"))
os.makedirs(KEY_DIR, exist_ok=True)

PRIV_KEY_PATH = os.path.join(KEY_DIR, "owner_master_private_key.pem")
PUB_KEY_PATH = os.path.join(KEY_DIR, "owner_master_public_key.pem")

def main():
    if not os.path.exists(PRIV_KEY_PATH):
        print(f"Generating new ECDSA P-256 Owner Master Keypair in {KEY_DIR}...")
        priv_key = ec.generate_private_key(ec.SECP256R1())
        pub_key = priv_key.public_key()

        # Save private key PEM
        with open(PRIV_KEY_PATH, "wb") as f:
            f.write(priv_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ))

        # Save public key PEM
        with open(PUB_KEY_PATH, "wb") as f:
            f.write(pub_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            ))
        print("Generated owner master keys successfully.")
    else:
        print(f"Owner Master Keypair already exists at {PRIV_KEY_PATH}.")
        with open(PUB_KEY_PATH, "rb") as f:
            pub_bytes = f.read()

    with open(PUB_KEY_PATH, "rb") as f:
        pub_pem = f.read().decode("utf-8")

    # Also compute clean Base64 DER string for embedding in Kotlin
    with open(PRIV_KEY_PATH, "rb") as f:
        priv_key = serialization.load_pem_private_key(f.read(), password=None)
    pub_der = priv_key.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    b64_pub_der = base64.b64encode(pub_der).decode("utf-8")
    print(f"MASTER_PUBLIC_KEY_BASE64={b64_pub_der}")

if __name__ == "__main__":
    main()
