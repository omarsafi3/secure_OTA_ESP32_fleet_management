#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${1:-/dev/ttyACM0}"
MODE="${2:-dev}" # dev | secure_dev

if [[ ! -e "$PORT" ]]; then
  echo "Port série introuvable: $PORT (vérifier câble DATA USB-C branché directement sur le PC et groupe dialout)"
  exit 1
fi

SDK_DEFAULTS="sdkconfig.defaults"
if [[ "$MODE" == "secure_dev" ]]; then
  echo "=================================================================="
  echo "ATTENTION : Mode Secure Boot v2 + Flash Encryption (DEVELOPMENT)"
  echo "Ce flashage va programmer des eFuses sur l'ESP32-S3 ($PORT)."
  echo "Assurez-vous d'utiliser une carte de test ou le mode Dev uniquement."
  echo "=================================================================="
  read -r -p "Taper OUI pour continuer : " confirm
  [[ "$confirm" == "OUI" ]] || { echo "Annulé."; exit 1; }
  SDK_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.secure_dev"
fi

read -r -p "SSID Wi-Fi [ISIMS_OTA_DEMO] : " WIFI_SSID
WIFI_SSID="${WIFI_SSID:-ISIMS_OTA_DEMO}"
read -r -p "Mot de passe Wi-Fi [ota2026demo] : " WIFI_PASS
WIFI_PASS="${WIFI_PASS:-ota2026demo}"
read -r -p "URI Broker MQTT [mqtts://192.168.43.1:8883] : " MQTT_URI
MQTT_URI="${MQTT_URI:-mqtts://192.168.43.1:8883}"
read -r -p "ID appareil (vide = auto MAC) : " DEV_ID
read -r -p "Noeud Canary ? (y/n) [n] : " IS_CANARY
IS_CANARY="${IS_CANARY:-n}"

CANARY_CFG="CONFIG_FLEET_IS_CANARY=n"
[[ "$IS_CANARY" == "y" || "$IS_CANARY" == "Y" ]] && CANARY_CFG="CONFIG_FLEET_IS_CANARY=y"

docker run --rm -it \
  --device="$PORT:$PORT" \
  -v "$ROOT:/work" \
  -w /work/firmware \
  espressif/idf:v5.3.2 \
  bash -c "
    set -e
    rm -rf build sdkconfig
    cat <<EOF > sdkconfig.flash
CONFIG_FLEET_WIFI_SSID=\"${WIFI_SSID}\"
CONFIG_FLEET_WIFI_PASSWORD=\"${WIFI_PASS}\"
CONFIG_FLEET_MQTT_URI=\"${MQTT_URI}\"
CONFIG_FLEET_DEVICE_ID=\"${DEV_ID}\"
${CANARY_CFG}
EOF
    idf.py -DSDKCONFIG_DEFAULTS='${SDK_DEFAULTS};sdkconfig.flash' -DPROJECT_VER='1.0.0' set-target esp32s3
    idf.py -DSDKCONFIG_DEFAULTS='${SDK_DEFAULTS};sdkconfig.flash' -DPROJECT_VER='1.0.0' -p '${PORT}' flash monitor
  "
