#!/usr/bin/env python3
"""Outil de signature et vérification RSA-3072 + SHA-256 pour firmware OTA ESP32-S3."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding


def sign_bytes(data: bytes, private_key_pem: bytes) -> tuple[str, str]:
    """Retourne (sha256_hex, signature_base64) pour un binaire donné."""
    sha256_hex = hashlib.sha256(data).hexdigest()
    private_key = serialization.load_pem_private_key(private_key_pem, password=None)
    signature = private_key.sign(data, padding.PKCS1v15(), hashes.SHA256())
    return sha256_hex, base64.b64encode(signature).decode("ascii")


def verify_bytes(data: bytes, sig_b64: str, public_key_pem: bytes) -> bool:
    """Vérifie la signature RSA PKCS#1 v1.5 + SHA-256 d'un binaire."""
    if not sig_b64:
        return False
    try:
        signature = base64.b64decode(sig_b64, validate=True)
        public_key = serialization.load_pem_public_key(public_key_pem)
        public_key.verify(signature, data, padding.PKCS1v15(), hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Signer un firmware ESP32-S3 (RSA-3072 + SHA-256)")
    parser.add_argument("--binary", required=True, type=Path, help="Chemin du fichier .bin")
    parser.add_argument("--version", required=True, help="Version SemVer (ex: 1.0.0)")
    parser.add_argument("--key", required=True, type=Path, help="Clé privée RSA-3072 PEM")
    parser.add_argument("--out-manifest", required=True, type=Path, help="Chemin manifest JSON de sortie")
    parser.add_argument("--out-sig", type=Path, default=None, help="Chemin optionnel fichier .sig base64")
    args = parser.parse_args()

    data = args.binary.read_bytes()
    priv_pem = args.key.read_bytes()
    sha256_hex, sig_b64 = sign_bytes(data, priv_pem)

    manifest = {
        "version": args.version,
        "filename": args.binary.name,
        "size": len(data),
        "sha256": sha256_hex,
        "signature": sig_b64,
        "algorithm": "RSA-3072-PKCS1v15-SHA256",
        "signed_at": datetime.now(timezone.utc).isoformat(),
    }

    args.out_manifest.parent.mkdir(parents=True, exist_ok=True)
    args.out_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if args.out_sig:
        args.out_sig.parent.mkdir(parents=True, exist_ok=True)
        args.out_sig.write_text(sig_b64 + "\n", encoding="utf-8")

    print(f"[SIGN] {args.binary.name} v{args.version} ({len(data)} octets) -> sha256={sha256_hex[:16]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
