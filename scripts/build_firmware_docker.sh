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

build_variant() {
  local version="$1"
  local out_name="$2"
  local extra_cfg="$3"

  echo "=== Compilation ESP32-S3 N8R2 v${version} (${out_name}) via Docker espressif/idf:v5.3.2 ==="
  docker run --rm \
    -u "$(id -u):$(id -g)" \
    -e HOME=/tmp \
    -v "$ROOT:/work" \
    -w /work/firmware \
    espressif/idf:v5.3.2 \
    bash -c "
      set -e
      rm -rf build sdkconfig
      cp sdkconfig.defaults sdkconfig.tmp
      ${extra_cfg}
      idf.py -DSDKCONFIG_DEFAULTS='sdkconfig.tmp' -DPROJECT_VER='${version}' set-target esp32s3
      idf.py -DSDKCONFIG_DEFAULTS='sdkconfig.tmp' -DPROJECT_VER='${version}' build
      cp build/secure_ota_fleet.bin '/work/firmware/releases/${out_name}.bin'
      rm -f sdkconfig.tmp
    "

  "$ROOT/.venv/bin/python" "$ROOT/scripts/sign_firmware.py" \
    --binary "$REL_DIR/${out_name}.bin" \
    --version "$version" \
    --key "$PRIV_KEY" \
    --out-manifest "$REL_DIR/manifest_${out_name}.json"
}

build_variant "1.0.0" "firmware_v1.0.0" ""
build_variant "1.1.0" "firmware_v1.1.0" ""
build_variant "1.2.0" "firmware_v1.2.0-faulty" "echo 'CONFIG_FLEET_DEMO_SIMULATE_FAULT=y' >> sdkconfig.tmp"

echo "=== Artefacts générés dans $REL_DIR ==="
ls -lh "$REL_DIR"
