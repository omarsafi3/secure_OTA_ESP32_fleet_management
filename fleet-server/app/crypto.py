"""Utilitaires cryptographiques et comparaison SemVer pour le serveur de flotte."""

from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_firmware_signature(data: bytes, sig_b64: str, pub_key_path: Path) -> bool:
    """Vérifie une signature RSA-3072 PKCS#1 v1.5 + SHA-256 encodée en Base64."""
    if not sig_b64:
        return False
    try:
        sig_bytes = base64.b64decode(sig_b64.strip(), validate=True)
        pub_key = serialization.load_pem_public_key(pub_key_path.read_bytes())
        pub_key.verify(sig_bytes, data, padding.PKCS1v15(), hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def parse_semver(version: str) -> tuple[int, int, int]:
    match = SEMVER_RE.match(version.strip())
    if not match:
        raise ValueError(f"Version SemVer invalide : {version}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def compare_semver(a: str, b: str) -> int:
    va, vb = parse_semver(a), parse_semver(b)
    return (va > vb) - (va < vb)
