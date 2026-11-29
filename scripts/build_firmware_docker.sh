#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FW_DIR="$ROOT/firmware"
REL_DIR="$FW_DIR/releases"
PRIV_KEY="$ROOT/keys/secure_boot_signing_key.pem"

if [[ ! -f "$PRIV_KEY" ]]; then
  echo "Clé privée absente, génération automatique..."
  "$ROOT/scripts/gen_signing_keys.sh"
fi
if [[ ! -f "$FW_DIR/certs/ca_cert.pem" ]]; then
  echo "Certificat CA absent, génération automatique..."
  "$ROOT/scripts/gen_certs.sh"
fi

mkdir -p "$REL_DIR"

# Charger FLEET_HOST depuis .env si présent pour que les binaires OTA ciblent le bon broker MQTT
FLEET_HOST_VAL="192.168.43.1"
if [[ -f "$ROOT/.env" ]]; then
  env_host="$(grep -E '^FLEET_HOST=' "$ROOT/.env" | tail -n1 | cut -d= -f2- | tr -d '\r\"')"
  [[ -n "$env_host" && "$env_host" != "127.0.0.1" ]] && FLEET_HOST_VAL="$env_host"
fi
MQTT_URI_VAL="mqtts://${FLEET_HOST_VAL}:8883"
echo "=== Cible MQTT embarquée dans les binaires OTA : ${MQTT_URI_VAL} ==="

# Liste : "version|nom_sortie|extra_kconfig"
VARIANTS=(
  "1.0.0|firmware_v1.0.0|"
  "1.1.0|firmware_v1.1.0|"
  "1.2.0|firmware_v1.2.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.3.0|firmware_v1.3.0|"
  "1.4.0|firmware_v1.4.0|"
  "1.5.0|firmware_v1.5.0|"
  "1.6.0|firmware_v1.6.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.7.0|firmware_v1.7.0|"
  "1.8.0|firmware_v1.8.0|"
  "1.9.0|firmware_v1.9.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.10.0|firmware_v1.10.0|"
  "1.11.0|firmware_v1.11.0|"
  "1.12.0|firmware_v1.12.0|"
  "1.13.0|firmware_v1.13.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.14.0|firmware_v1.14.0|"
  "1.15.0|firmware_v1.15.0|"
  "1.16.0|firmware_v1.16.0|"
  "1.17.0|firmware_v1.17.0|"
  "1.18.0|firmware_v1.18.0|"
  "1.19.0|firmware_v1.19.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.20.0|firmware_v1.20.0|"
  "1.21.0|firmware_v1.21.0|"
  "1.22.0|firmware_v1.22.0|"
  "1.23.0|firmware_v1.23.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.24.0|firmware_v1.24.0|"
  "1.25.0|firmware_v1.25.0|"
  "1.26.0|firmware_v1.26.0|"
  "1.27.0|firmware_v1.27.0|"
  "1.28.0|firmware_v1.28.0|"
  "1.29.0|firmware_v1.29.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.30.0|firmware_v1.30.0|"
  "1.31.0|firmware_v1.31.0|"
  "1.32.0|firmware_v1.32.0|"
  "1.33.0|firmware_v1.33.0|"
  "1.34.0|firmware_v1.34.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.35.0|firmware_v1.35.0|"
)

echo "=== Compilation batch ESP32-S3 N8R2 (ccache partagé) via Docker espressif/idf:v5.3.2 ==="
docker run --rm \
  -u "$(id -u):$(id -g)" \
  -e HOME=/tmp \
  -e CCACHE_DIR=/tmp/.ccache \
  -e FLEET_MQTT_URI_OVERRIDE="${MQTT_URI_VAL}" \
  -v "$ROOT:/work" \
  -w /work/firmware \
  espressif/idf:v5.3.2 \
  bash -c '
    set -e
    build_one() {
      local ver="$1" name="$2" extra="$3"
      echo "--- Build ${name}.bin (v${ver}) ---"
      rm -rf /tmp/idf_build sdkconfig sdkconfig.tmp
      cp sdkconfig.defaults sdkconfig.tmp
      echo "CONFIG_FLEET_MQTT_URI=\"${FLEET_MQTT_URI_OVERRIDE}\"" >> sdkconfig.tmp
      [ -n "$extra" ] && echo "$extra" >> sdkconfig.tmp
      idf.py -B /tmp/idf_build -DSDKCONFIG_DEFAULTS="sdkconfig.tmp" -DPROJECT_VER="$ver" set-target esp32s3
      idf.py -B /tmp/idf_build -DSDKCONFIG_DEFAULTS="sdkconfig.tmp" -DPROJECT_VER="$ver" build
      cp /tmp/idf_build/secure_ota_fleet.bin "/work/firmware/releases/${name}.bin"
      rm -f sdkconfig.tmp
    }
    for entry in "$@"; do
      IFS="|" read -r ver name extra <<< "$entry"
      build_one "$ver" "$name" "$extra"
    done
  ' -- "${VARIANTS[@]}"

for entry in "${VARIANTS[@]}"; do
  IFS="|" read -r version out_name _ <<< "$entry"
  "$ROOT/.venv/bin/python" "$ROOT/scripts/sign_firmware.py" \
    --binary "$REL_DIR/${out_name}.bin" \
    --version "$version" \
    --key "$PRIV_KEY" \
    --out-manifest "$REL_DIR/manifest_${out_name}.json"
done

echo "=== Artefacts générés dans $REL_DIR ==="
ls -lh "$REL_DIR"
