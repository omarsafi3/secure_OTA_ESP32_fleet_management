# Projet 11 : Mise à jour à distance sécurisée (OTA) et gestion d'une flotte d'objets (IoT DevOps)

**Établissement :** ISIMS — Module Internet des Objets (IoT)  
**Équipe :** Anas Kammoun · Omar Safi · Mohamed Yassine Maalej  
**Encadrante :** Prof. Lamia Fourati Chaari  
**Cible matérielle :** 3× ESP32-S3-DevKitC-1 N8R2 (8 Mo Flash QIO, 2 Mo PSRAM Quad, Wi-Fi / BLE 5.0)

---

## Architecture globale

Le projet implémente une chaîne DevOps IoT complète de bout en bout :

1. **Firmware ESP32-S3 (`firmware/`, ESP-IDF v5.3.2)** :
   - Table de partitions A/B (`ota_0` 2 Mo / `ota_1` 2 Mo + `otadata` + `nvs`) décalée à `0x10000`.
   - **Secure Boot v2 (RSA-3072)** et **Flash Encryption** (`sdkconfig.defaults.secure_dev` pour la phase de test, `secure_prod` documenté pour la mise en production).
   - Téléchargement **HTTPS** vérifié par certificat racine CA, vérification **SHA-256** et **signature RSA-3072** avant basculement de partition.
   - **Rollback automatique** (`CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`) si la phase `PENDING_VERIFY` échoue (perte réseau, panne logicielle, mémoire critique ou maintien du bouton `BOOT`).
2. **Pipeline CI/CD (`.github/workflows/firmware-ci-cd.yml`)** :
   - Exécution automatique de `pytest`, compilation Docker `espressif/idf:v5.3.2`, signature Secure Boot v2 (`espsecure.py`) + manifest RSA-3072 (`scripts/sign_firmware.py`), publication GitHub Release et push optionnel vers le serveur de flotte.
3. **Serveur de flotte & Dashboard (`fleet-server/`)** :
   - Broker **Eclipse Mosquitto** (MQTT sur TLS 8883, authentification par mot de passe) + API **FastAPI** (HTTPS 8443, SQLite WAL) + Interface web temps réel.
   - Inventaire complet, télémétrie santé (température SoC, RSSI, heap, compteurs boot/rollback), **déploiement progressif Canary (10 % → validation → 100 %)** et **arrêt automatique** (`halted_rollback`) dès qu'un nœud Canary échoue.
4. **Simulateur séparé (`simulation/`)** :
   - Flotte virtuelle indépendante de 3+ ESP32-S3 dialoguant exclusivement via MQTT TLS & HTTPS avec partitions A/B persistantes sur disque et suite automatisée des 6 scénarios d'attaque/robustesse.

---

## Prérequis & Matériel

- Voir [docs/hardware_bom.md](docs/hardware_bom.md) pour la liste complète des composants à acheter (3+1 ESP32-S3 N8R2, câbles USB-C DATA, hub USB).
- Voir [docs/wiring_diagram.md](docs/wiring_diagram.md) pour le schéma de câblage (mode zéro-câblage via LED RGB `GPIO48` + bouton `BOOT` `GPIO0`, et câblage breadboard optionnel).

---

## Démarrage rapide (Serveur + Simulation séparée)

### 1. Générer les clés RSA-3072 et certificats TLS

```bash
./scripts/gen_signing_keys.sh
./scripts/gen_certs.sh
```

### 2. Créer l'environnement Python & compiler le firmware ESP32-S3 via Docker

```bash
python3 -m venv .venv
.venv/bin/pip install -r fleet-server/requirements.txt -r simulation/requirements.txt pytest pyyaml
./scripts/build_firmware_docker.sh
```

Les binaires compilés et signés sont produits dans `firmware/releases/` (`v1.0.0`, `v1.1.0`, `v1.2.0-faulty`).

### 3. Lancer le serveur de flotte (Mosquitto TLS + FastAPI HTTPS)

```bash
cp .env.example .env
cd fleet-server && docker compose up -d --build
```

Accéder au dashboard : `https://127.0.0.1:8443` (clé API par défaut : `isims-ota-admin-key-2026`).

### 4. Lancer la flotte virtuelle séparée et exécuter les tests d'attaque

```bash
# Terminal 1 : 3 ESP32-S3 virtuels
.venv/bin/python simulation/run_fleet.py --count 3 --clean

# Terminal 2 : Suite automatisée (Canary + 4 attaques + coupure + rollback)
.venv/bin/python simulation/attack_demo.py
```

---

## Flashage des 3 cartes physiques ESP32-S3 N8R2

> **Sécurité eFuses :** Toujours valider d'abord avec le mode `dev`, puis `secure_dev` sur la 4ᵉ carte de test. Ne jamais utiliser `sdkconfig.defaults.secure_prod` durant les essais.

```bash
# Carte 1 (Canary) en mode développement
./scripts/flash_esp32s3.sh /dev/ttyACM0 dev

# Ou avec Secure Boot v2 + Flash Encryption Development Mode
./scripts/flash_esp32s3.sh /dev/ttyACM0 secure_dev
```

Voir [docs/demo_runbook_and_video.md](docs/demo_runbook_and_video.md) pour la configuration du hotspot Wi-Fi lors de la soutenance.

---

## Tests & Livrables académiques

- Tests unitaires & API : `.venv/bin/pytest tests/ -v`
- Rapport PDF : [docs/report/Rapport_Projet11_OTA_Securise_ESP32S3.pdf](docs/report/Rapport_Projet11_OTA_Securise_ESP32S3.pdf)
- Présentation orale : [docs/presentation/Soutenance_Projet11_OTA_Securise_ESP32S3.pptx](docs/presentation/Soutenance_Projet11_OTA_Securise_ESP32S3.pptx)

---

## Pour aller plus loin (Option)

- **Mises à jour différentielles (Delta OTA)** : transmission uniquement du patch binaire (`bsdiff` / `esp_delta_ota`) pour réduire de 60 à 85 % la bande passante sur réseaux cellulaires/LPWAN (détaillé dans le rapport et les slides).
- **Authentification mutuelle mTLS** : certificat X.509 unique par objet stocké en NVS chiffrée.
