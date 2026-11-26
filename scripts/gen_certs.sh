#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CERTS_DIR="$ROOT/certs"
EXTRA_HOST="${1:-}"

mkdir -p "$CERTS_DIR" "$ROOT/firmware/certs" "$ROOT/simulation/certs" "$ROOT/fleet-server/mosquitto"

if [[ ! -f "$CERTS_DIR/ca.key" || ! -f "$CERTS_DIR/ca.crt" ]]; then
  echo "[PKI] Génération de l'autorité de certification (Root CA)..."
  openssl genrsa -out "$CERTS_DIR/ca.key" 2048
  openssl req -x509 -new -nodes -key "$CERTS_DIR/ca.key" -sha256 -days 3650 \
    -subj "/C=TN/ST=Sfax/O=ISIMS-IoT/CN=ISIMS-IoT-OTA-Root-CA" \
    -out "$CERTS_DIR/ca.crt"
fi

SAN="DNS:localhost,DNS:fleet.local,DNS:mosquitto,IP:127.0.0.1,IP:192.168.43.1,IP:10.42.0.1"
if [[ -n "$EXTRA_HOST" ]]; then
  if [[ "$EXTRA_HOST" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    SAN="$SAN,IP:$EXTRA_HOST"
  else
    SAN="$SAN,DNS:$EXTRA_HOST"
  fi
fi

EXT_CFG="$(mktemp)"
trap 'rm -f "$EXT_CFG"' EXIT
cat > "$EXT_CFG" <<EOF
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=$SAN
EOF

echo "[PKI] Génération du certificat serveur TLS (SAN: $SAN)..."
openssl genrsa -out "$CERTS_DIR/server.key" 2048
openssl req -new -key "$CERTS_DIR/server.key" \
  -subj "/C=TN/ST=Sfax/O=ISIMS-IoT/CN=fleet.local" \
  -out "$CERTS_DIR/server.csr"
openssl x509 -req -in "$CERTS_DIR/server.csr" \
  -CA "$CERTS_DIR/ca.crt" -CAkey "$CERTS_DIR/ca.key" -CAcreateserial \
  -out "$CERTS_DIR/server.crt" -days 825 -sha256 -extfile "$EXT_CFG"
rm -f "$CERTS_DIR/server.csr"

cp "$CERTS_DIR/ca.crt" "$ROOT/firmware/certs/ca_cert.pem"
cp "$CERTS_DIR/ca.crt" "$ROOT/simulation/certs/ca_cert.pem"

# Charger .env si présent, sinon valeurs par défaut
DEVICE_USER="${MQTT_DEVICE_USER:-esp32_fleet}"
DEVICE_PASS="${MQTT_DEVICE_PASS:-iot_ota_device_2026}"
SERVER_USER="${MQTT_SERVER_USER:-fleet_server}"
SERVER_PASS="${MQTT_SERVER_PASS:-iot_ota_server_2026}"

echo "[MQTT] Génération du fichier de mots de passe Mosquitto..."
PASSWD_FILE="$ROOT/fleet-server/mosquitto/passwd"
rm -f "$PASSWD_FILE"
docker run --rm -u "$(id -u):$(id -g)" -v "$ROOT/fleet-server/mosquitto:/out" eclipse-mosquitto:2 \
  sh -c "mosquitto_passwd -b -c /out/passwd '$DEVICE_USER' '$DEVICE_PASS' && mosquitto_passwd -b /out/passwd '$SERVER_USER' '$SERVER_PASS'"

chmod 600 "$CERTS_DIR/ca.key"
# shortcut: world-readable dev key for Mosquitto container UID 1883, tighten with Docker secrets in production
chmod 644 "$CERTS_DIR/ca.crt" "$CERTS_DIR/server.crt" "$CERTS_DIR/server.key" "$PASSWD_FILE"

echo "[PKI] Vérification chaîne TLS :"
openssl verify -CAfile "$CERTS_DIR/ca.crt" "$CERTS_DIR/server.crt"
