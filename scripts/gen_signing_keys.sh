#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KEYS_DIR="$ROOT/keys"

mkdir -p "$KEYS_DIR" "$ROOT/firmware/certs" "$ROOT/fleet-server/certs" "$ROOT/simulation/certs"

if [[ ! -f "$KEYS_DIR/secure_boot_signing_key.pem" ]]; then
  echo "[KEYGEN] Génération de la clé privée RSA-3072 (Secure Boot v2 & OTA)..."
  openssl genrsa -out "$KEYS_DIR/secure_boot_signing_key.pem" 3072
  chmod 600 "$KEYS_DIR/secure_boot_signing_key.pem"
else
  echo "[KEYGEN] Clé privée existante conservée : $KEYS_DIR/secure_boot_signing_key.pem"
fi

echo "[KEYGEN] Extraction et distribution de la clé publique fw_sign_pub.pem..."
openssl rsa -in "$KEYS_DIR/secure_boot_signing_key.pem" -pubout -out "$KEYS_DIR/fw_sign_pub.pem"

cp "$KEYS_DIR/fw_sign_pub.pem" "$ROOT/firmware/certs/fw_sign_pub.pem"
cp "$KEYS_DIR/fw_sign_pub.pem" "$ROOT/fleet-server/certs/fw_sign_pub.pem"
cp "$KEYS_DIR/fw_sign_pub.pem" "$ROOT/simulation/certs/fw_sign_pub.pem"
chmod 644 "$KEYS_DIR/fw_sign_pub.pem" "$ROOT/firmware/certs/fw_sign_pub.pem" \
  "$ROOT/fleet-server/certs/fw_sign_pub.pem" "$ROOT/simulation/certs/fw_sign_pub.pem"

echo "[KEYGEN] Terminé."
