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

DEFAULT_HOST="192.168.43.1"
if [[ -f "$ROOT/.env" ]]; then
  env_host="$(grep -E '^FLEET_HOST=' "$ROOT/.env" | tail -n1 | cut -d= -f2- | tr -d '\r\"')"
  [[ -n "$env_host" && "$env_host" != "127.0.0.1" ]] && DEFAULT_HOST="$env_host"
fi
DEFAULT_MQTT_URI="mqtts://${DEFAULT_HOST}:8883"

read -r -p "SSID Wi-Fi [ISIMS_OTA_DEMO] : " WIFI_SSID
WIFI_SSID="${WIFI_SSID:-ISIMS_OTA_DEMO}"
read -r -p "Mot de passe Wi-Fi [ota2026demo] : " WIFI_PASS
WIFI_PASS="${WIFI_PASS:-ota2026demo}"
read -r -p "URI Broker MQTT [${DEFAULT_MQTT_URI}] : " MQTT_URI
MQTT_URI="${MQTT_URI:-${DEFAULT_MQTT_URI}}"
read -r -p "ID appareil (vide = auto MAC) : " DEV_ID
read -r -p "Noeud Canary ? (y/n) [n] : " IS_CANARY
IS_CANARY="${IS_CANARY:-n}"

CANARY_CFG="CONFIG_FLEET_IS_CANARY=n"
[[ "$IS_CANARY" == "y" || "$IS_CANARY" == "Y" ]] && CANARY_CFG="CONFIG_FLEET_IS_CANARY=y"

# Libère tout conteneur ESP-IDF précédent qui tiendrait encore le port série
OLD_CIDS="$(docker ps --filter "ancestor=espressif/idf:v5.3.2" -q || true)"
if [[ -n "$OLD_CIDS" ]]; then
  echo "[INFO] Arrêt de l'ancien moniteur série Docker..."
  docker stop $OLD_CIDS >/dev/null || true
fi

docker run --rm -it --init \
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
    idf.py -DSDKCONFIG_DEFAULTS='${SDK_DEFAULTS};sdkconfig.flash' -DPROJECT_VER='1.0.0' -p '${PORT}' -b 115200 flash monitor
  "
