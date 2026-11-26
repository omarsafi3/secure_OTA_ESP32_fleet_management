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

# Liste : "version|nom_sortie|extra_kconfig"
VARIANTS=(
  "1.0.0|firmware_v1.0.0|"
  "1.1.0|firmware_v1.1.0|"
  "1.2.0|firmware_v1.2.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
  "1.3.0|firmware_v1.3.0|"
  "1.4.0|firmware_v1.4.0|"
  "1.5.0|firmware_v1.5.0|"
  "1.6.0|firmware_v1.6.0-faulty|CONFIG_FLEET_DEMO_SIMULATE_FAULT=y"
)

echo "=== Compilation batch ESP32-S3 N8R2 (ccache partagé) via Docker espressif/idf:v5.3.2 ==="
docker run --rm \
  -u "$(id -u):$(id -g)" \
  -e HOME=/tmp \
  -e CCACHE_DIR=/tmp/.ccache \
  -v "$ROOT:/work" \
  -w /work/firmware \
  espressif/idf:v5.3.2 \
  bash -c '
    set -e
    build_one() {
      local ver="$1" name="$2" extra="$3"
      echo "--- Build ${name}.bin (v${ver}) ---"
      rm -rf build sdkconfig sdkconfig.tmp
      cp sdkconfig.defaults sdkconfig.tmp
      [ -n "$extra" ] && echo "$extra" >> sdkconfig.tmp
      idf.py -DSDKCONFIG_DEFAULTS="sdkconfig.tmp" -DPROJECT_VER="$ver" set-target esp32s3
      idf.py -DSDKCONFIG_DEFAULTS="sdkconfig.tmp" -DPROJECT_VER="$ver" build
      cp build/secure_ota_fleet.bin "/work/firmware/releases/${name}.bin"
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
