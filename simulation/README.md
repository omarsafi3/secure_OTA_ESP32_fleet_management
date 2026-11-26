# Simulation Séparée — Flotte Virtuelle ESP32-S3 N8R2

Ce dossier est **totalement indépendant** de `fleet-server/` : il n'importe aucun module du serveur et communique uniquement via **MQTT TLS (port 8883)** et **HTTPS (port 8443)** en utilisant le certificat racine `simulation/certs/ca_cert.pem` et la clé publique RSA-3072 `simulation/certs/fw_sign_pub.pem`.

Chaque nœud virtuel stocke ses partitions physiques simulées dans `simulation/state/<device_id>/` (`ota_0.bin`, `ota_1.bin`, `otadata.json`).

## Lancement

1. Démarrer le serveur de flotte et le broker Mosquitto :
   ```bash
   cd fleet-server && docker compose up -d --build
   ```
2. Dans un autre terminal, lancer la flotte virtuelle de 3 ESP32-S3 :
   ```bash
   .venv/bin/python simulation/run_fleet.py --count 3 --clean
   ```
3. Exécuter la suite complète des 6 scénarios (Canary + attaques + coupure + rollback) :
   ```bash
   .venv/bin/python simulation/attack_demo.py
   ```
