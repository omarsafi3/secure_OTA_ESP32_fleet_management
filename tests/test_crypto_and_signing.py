"""Tests unitaires pour la signature RSA-3072, détection d'altération et anti-downgrade."""

from __future__ import annotations

import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "fleet-server"))

from sign_firmware import sign_bytes, verify_bytes
from app.crypto import compare_semver


def test_rsa3072_sign_and_verify():
    priv_path = ROOT / "keys" / "secure_boot_signing_key.pem"
    pub_path = ROOT / "keys" / "fw_sign_pub.pem"
    payload = b"ESP32-S3-TEST-FIRMWARE-PAYLOAD-123456"

    sha_hex, sig_b64 = sign_bytes(payload, priv_path.read_bytes())
    assert len(sha_hex) == 64
    assert verify_bytes(payload, sig_b64, pub_path.read_bytes()) is True


def test_tamper_single_bit_rejected():
    priv_path = ROOT / "keys" / "secure_boot_signing_key.pem"
    pub_path = ROOT / "keys" / "fw_sign_pub.pem"
    payload = bytearray(b"ESP32-S3-ORIGINAL-IMAGE")
    _, sig_b64 = sign_bytes(bytes(payload), priv_path.read_bytes())

    payload[5] ^= 0x01
    assert verify_bytes(bytes(payload), sig_b64, pub_path.read_bytes()) is False


def test_wrong_key_and_unsigned_rejected():
    priv_path = ROOT / "keys" / "secure_boot_signing_key.pem"
    payload = b"ESP32-S3-FIRMWARE"
    _, sig_b64 = sign_bytes(payload, priv_path.read_bytes())

    rogue_priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    rogue_pub_pem = rogue_priv.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    assert verify_bytes(payload, sig_b64, rogue_pub_pem) is False
    assert verify_bytes(payload, "", (ROOT / "keys" / "fw_sign_pub.pem").read_bytes()) is False


def test_semver_anti_downgrade():
    assert compare_semver("1.1.0", "1.0.0") == 1
    assert compare_semver("1.0.0", "1.0.0") == 0
    assert compare_semver("1.0.0", "1.1.0") == -1
    assert compare_semver("v2.0.1", "1.9.9") == 1
