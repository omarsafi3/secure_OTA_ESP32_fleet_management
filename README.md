<div align="center">

# 🔐 Secure OTA & IoT Fleet Management — ESP32-S3 N8R2

**Chaîne IoT DevOps complète de mise à jour à distance sécurisée (OTA) pour une flotte d'ESP32-S3**  
*Secure Boot v2 (RSA-3072) · Flash Encryption (AES-XTS) · Partitions A/B & Rollback · CI/CD GitHub Actions · Déploiement Canary 10 % → 100 %*

[![CI/CD ESP32-S3](https://github.com/omarsafi3/secure_OTA_ESP32_fleet_management/actions/workflows/firmware-ci-cd.yml/badge.svg)](https://github.com/omarsafi3/secure_OTA_ESP32_fleet_management/actions/workflows/firmware-ci-cd.yml)
![Target](https://img.shields.io/badge/Hardware-ESP32--S3%20N8R2-0ea5e9?style=flat-square)
![SDK](https://img.shields.io/badge/ESP--IDF-v5.3.2-10b981?style=flat-square)
![Security](https://img.shields.io/badge/Crypto-RSA--3072%20%2B%20TLS%201.2-6366f1?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-slate?style=flat-square)

[Interface](#-interface-de-contrôle-apple-design) • [Architecture](#-architecture-de-bout-en-bout) • [Sécurité & Flash](#-sécurité-matérielle--partitions-ab-8-mo) • [Matériel & Câblage](#-matériel-requis-bom--schéma-de-câblage) • [Démarrage Rapide](#-installation--utilisation) • [Tests](#-tests-dattaque-robustesse--résultats) • [Livrables](#-livrables-académiques)

</div>

---

## 🎯 Problématique & Objectifs

Une entreprise déployant des milliers d'objets connectés ne peut ni intervenir physiquement sur chaque nœud, ni prendre le risque de **briquer la flotte** lors d'une coupure ou d'exécuter un **firmware piraté**.

Ce projet réalise une chaîne **IoT DevOps** industrielle complète appliquée à une flotte de **3× ESP32-S3-DevKitC-1 N8R2** (8 Mo Flash QIO, 2 Mo PSRAM Quad, 3 LEDs discrètes R/B/V par carte, câbles USB-C DATA sans Hub) :

1. **Firmware durci (`ESP-IDF v5.3.2`) :** partitions OTA A/B, **Secure Boot v2 (RSA-3072)**, **Flash Encryption (AES-XTS)**, vérification cryptographique avant installation, anti-downgrade SemVer et **rollback automatique** (`PENDING_VERIFY`).
2. **Pipeline CI/CD (`GitHub Actions`) :** tests automatisés, compilation dans le conteneur officiel `espressif/idf:v5.3.2`, double signature RSA-3072 et publication des releases.
3. **Serveur de flotte & Dashboard Web :** broker **Mosquitto MQTT TLS (:8883)** + API **FastAPI HTTPS (:8443)** + base SQLite WAL, inventaire temps réel, télémétrie santé et **déploiement progressif Canary (10 % → validation → 100 %)** avec **arrêt automatique** en cas de panne.
4. **Simulateur séparé & Tests d'attaque :** flotte virtuelle indépendante validant 6 scénarios (Canary, firmware non signé, binaire altéré d'un octet, coupure réseau/courant à 45 %, rollback automatique et rétrogradation).

---

## 🖥️ Interface de contrôle (Apple Design)

L'interface web (`fleet-server/static/`) adopte une ergonomie inspirée d'Apple (*matériaux translucides*, thèmes **Clair / Sombre** adaptatifs, contrôles segmentés et feuilles inspecteur animées par ressorts physiques `requestAnimationFrame` sans dépendance front-end) :

| Mode Clair (Vue principale & Arrêt Canary) | Mode Sombre (Inspecteur matériel ESP32-S3) |
| :---: | :---: |
| ![Dashboard Clair](docs/assets/dashboard_light.png) | ![Inspecteur Sombre](docs/assets/dashboard_dark_inspector.png) |

---

## 🏗 Architecture de bout en bout

<div align="center">
  <img src="docs/report/figures/fig_architecture.png" alt="Architecture globale IoT DevOps" width="90%"/>
</div>

| Couche | Technologies | Rôle |
|---|---|---|
| **CI/CD** | GitHub Actions, `espressif/idf:v5.3.2`, `espsecure.py`, `sign_firmware.py` | Compilation, tests `pytest`, double signature RSA-3072, publication Release |
| **Serveur de flotte** | FastAPI, Uvicorn HTTPS (`:8443`), SQLite WAL, Vanilla HTML/CSS/JS | Catalogue signé, API REST (`X-API-Key`), orchestration Canary, dashboard temps réel |
| **Messagerie** | Eclipse Mosquitto 2 (`:8883`, TLS 1.2+, auth par mot de passe, LWT) | Télémétrie santé, événements sécurité, dispatch des commandes OTA |
| **Objets (Flotte)** | 3× ESP32-S3 N8R2 (`ESP-IDF v5.3.2`, `mbedTLS 3.x`), 3 LEDs (R/B/V) par carte | Vérification HTTPS CA + SHA-256 + RSA-3072, flash A/B, auto-test & rollback, indication visuelle par LEDs discrètes |
| **Simulation** | `VirtualESP32S3` (`paho-mqtt`, `httpx`, `cryptography`, `rich`) | Émulation strictement découplée via MQTT TLS & HTTPS + partitions sur disque |

---

## 🛡 Sécurité matérielle & Partitions A/B (8 Mo)

<div align="center">
  <img src="docs/report/figures/fig_flash_layout.png" alt="Cartographie Flash 8 Mo et machine à états Rollback" width="90%"/>
</div>

### Table des partitions (`firmware/partitions.csv`, offset `0x10000`)

| Partition | Type / Sous-type | Offset | Taille | Rôle |
|---|---|---|---|---|
| `nvs` | `data / nvs` | `0x11000` | 24 Ko | Paramètres persistants (`boot_count`, `rollback_count`) |
| `otadata` | `data / ota` | `0x17000` | 8 Ko | Sélecteur actif (`ota_0` / `ota_1`) et état `PENDING_VERIFY` |
| `phy_init` | `data / phy` | `0x19000` | 4 Ko | Calibration radio Wi-Fi |
| `nvs_keys` | `data / nvs_keys` | `0x1A000` | 4 Ko | Clés de chiffrement NVS (chiffré) |
| **`ota_0`** | `app / ota_0` | `0x20000` | **2 Mo** | Slot applicatif **A** (~958 Ko utilisés, 53 % libre) |
| **`ota_1`** | `app / ota_1` | `0x220000` | **2 Mo** | Slot applicatif **B** |

> **Sécurité eFuses :** [sdkconfig.defaults.secure_dev](firmware/sdkconfig.defaults.secure_dev) active Secure Boot v2 et Flash Encryption en **Development Mode** (UART conservé pour la soutenance). [sdkconfig.defaults.secure_prod](firmware/sdkconfig.defaults.secure_prod) documente le mode **Release** (verrouillage eFuse permanent — à ne jamais flasher durant les essais).

---

## 🚀 Déploiement progressif Canary (10 % → 100 %)

<div align="center">
  <img src="docs/report/figures/fig_canary_flow.png" alt="Déploiement progressif Canary" width="90%"/>
</div>

- **Vague 1 (`canary_percent`, défaut 10 %) :** cible prioritairement le nœud marqué `is_canary` (`esp32s3-01`, LED bleue pendant le transfert puis LED verte si validé).
- **Garde-fou automatique :** tant que tous les nœuds Canary n'ont pas renvoyé `OTA_VALIDATED`, la promotion est refusée (`HTTP 409`).
- **Arrêt immédiat (`halted_rollback`) :** si un nœud Canary remonte `OTA_ROLLBACK` ou un rejet cryptographique (`SECURITY_REJECT_*`), le serveur bloque définitivement le déploiement pour préserver les 90 % restants en production.

---

## 🧪 Tests d'attaque, robustesse & résultats

<div align="center">
  <img src="docs/report/figures/fig_test_results.png" alt="Résultats mesurés des 6 scénarios" width="88%"/>
</div>

- **Tests unitaires & intégration (`pytest tests/ -v`) :** **9/9 PASS** (signature RSA-3072, altération 1 bit, mauvaise clé, SemVer, sélection Canary, arrêt auto sur rollback, préservation flag Canary après LWT, authentification `X-API-Key`).
- **Campagne bout en bout contre serveur Docker + 3 ESP32-S3 virtuels ([attack_results.json](tests/security/attack_results.json)) :**

| # | Scénario testé | Durée | Statut | Preuve observée |
|---|---|---:|:---:|---|
| 1 | Déploiement Canary 10 % puis Promotion 100 % (`v1.0.0 → v1.1.0`) | 1.43 s | **PASS** | 3/3 ESP32-S3 basculés sur `ota_1 v1.1.0` |
| 2 | Injection d'un firmware non signé | 0.43 s | **PASS** | Rejet pré-téléchargement (`SECURITY_REJECT_UNSIGNED`) |
| 3 | Altération binaire (1 octet modifié) | 0.43 s | **PASS** | Signature RSA-3072 rejetée (`SECURITY_REJECT_SIGNATURE`) |
| 4 | Coupure réseau/alimentation à 45 % du transfert HTTPS | 0.43 s | **PASS** | `OTA_ABORTED_NETWORK` — partition active intacte, 0 briquage |
| 5 | Firmware défectueux signé (`v1.2.0-faulty`) | 0.52 s | **PASS** | Rollback auto sur `esp32s3-01` + `halted_rollback` (flotte prod intacte) |
| 6 | Tentative de rétrogradation (`v1.1.0 → v1.0.0`) | 0.43 s | **PASS** | Bloqué par anti-downgrade SemVer (`SECURITY_REJECT_DOWNGRADE`) |

---

## 🔌 Matériel requis (BOM) & Schéma de câblage

| Composant | Qté | Rôle |
|---|---:|---|
| **ESP32-S3-DevKitC-1 N8R2** (8 Mo Flash QIO, 2 Mo PSRAM Quad) | **3** | 1 Canary + 2 Production |
| **Câbles USB-C DATA** (sans Hub USB) | **3** | Flashage UART & console série — branchement direct sur les ports USB du PC |
| **LED 5 mm Rouge** | **3** | 1 par carte — indicateur d'attaque / rollback |
| **LED 5 mm Bleue** | **3** | 1 par carte — indicateur de démarrage / OTA |
| **LED 5 mm Verte** | **3** | 1 par carte — indicateur de santé |
| **Résistances 220 Ω** | **9** | 1 par LED (limitation de courant) |
| **Fils Dupont + Mini Breadboard** | **3 sets** | Câblage des 3 LEDs par carte |

### Câblage des LEDs (3 par carte, breadboard)

```text
  [PC Portable / Hotspot Wi-Fi + Fleet Server Docker]
          │  (3 câbles DATA USB-C — branchement direct, sans Hub)
          ├── USB-C ──► [ESP32-S3 #1 : Canary]  ── 3 LEDs (R/B/V) + GPIO0 (BOOT)
          ├── USB-C ──► [ESP32-S3 #2 : Prod 1]  ── 3 LEDs (R/B/V) + GPIO0 (BOOT)
          └── USB-C ──► [ESP32-S3 #3 : Prod 2]  ── 3 LEDs (R/B/V) + GPIO0 (BOOT)

  Par carte :
    GPIO4  ────[ 220 Ω ]────► (+) LED Rouge (-) ────┐
    GPIO5  ────[ 220 Ω ]────► (+) LED Bleue (-) ────┼──► GND
    GPIO6  ────[ 220 Ω ]────► (+) LED Verte (-) ────┘
```

| Broche | Usage dans le firmware | Indication visuelle / Action |
|---|---|---|
| **`GPIO4`** (LED Rouge) | Alerte sécurité & rollback | **Rouge seul** = Attaque rejetée · **Rouge + Bleu** = Rollback |
| **`GPIO5`** (LED Bleue) | Démarrage & OTA & rollback | **Bleu seul** = Boot · **Bleu + Vert** = OTA en cours · **Rouge + Bleu** = Rollback |
| **`GPIO6`** (LED Verte) | Santé & OTA | **Vert seul** = Sain · **Bleu + Vert** = OTA en cours |
| **`GPIO0`** (Bouton `BOOT`) | Test physique de panne | Maintenir enfoncé au reboot `PENDING_VERIFY` déclenche un rollback matériel |
| **Capteur thermique SoC** | Télémétrie santé | Température interne envoyée en MQTT TLS toutes les 10 s |

> Détails complets, BOM et câblage : [docs/hardware_bom.md](docs/hardware_bom.md) et [docs/wiring_diagram.md](docs/wiring_diagram.md).

---

## ⚡ Installation & Utilisation

### Prérequis
- Docker & Docker Compose v2
- Python 3.12+, OpenSSL, Git

### 1. Cloner, générer la PKI et installer l'environnement Python

```bash
git clone https://github.com/omarsafi3/secure_OTA_ESP32_fleet_management.git
cd secure_OTA_ESP32_fleet_management

cp .env.example .env
./scripts/gen_signing_keys.sh
./scripts/gen_certs.sh

python3 -m venv .venv
.venv/bin/pip install -r fleet-server/requirements.txt -r simulation/requirements.txt pytest pyyaml
```

### 2. Compiler & signer les firmwares ESP32-S3 via Docker

```bash
./scripts/build_firmware_docker.sh
```

Génère et signe dans `firmware/releases/` les versions `v1.0.0`, `v1.1.0`, `v1.2.0-faulty`, `v1.3.0`, `v1.4.0`, `v1.5.0` et `v1.6.0-faulty`.

### 3. Démarrer le serveur de flotte (Mosquitto TLS + FastAPI HTTPS)

```bash
cd fleet-server && docker compose up -d --build
```

Ouvrir **`https://127.0.0.1:8443`** dans le navigateur (accepter le certificat CA local [certs/ca.crt](certs/ca.crt) ; clé API par défaut : `isims-ota-admin-key-2026`).

### 4. Lancer la simulation séparée & la suite d'attaques

```bash
# Terminal 1 : 3 ESP32-S3 virtuels indépendants
.venv/bin/python simulation/run_fleet.py --count 3 --clean

# Terminal 2 : Scénarios automatisés (Canary + attaques + coupure + rollback)
.venv/bin/python simulation/attack_demo.py

# Tests unitaires et API
.venv/bin/pytest tests/ -v
```

### 5. Flasher les cartes physiques ESP32-S3 N8R2

```bash
# Adapter le certificat TLS à l'IP du hotspot Wi-Fi (ex: 192.168.43.1)
./scripts/gen_certs.sh 192.168.43.1

# Flasher en mode développement (recommandé d'abord) ou Secure Boot Dev Mode
./scripts/flash_esp32s3.sh /dev/ttyACM0 dev
# ./scripts/flash_esp32s3.sh /dev/ttyACM0 secure_dev
```

---

## ⚙️ Configuration CI/CD GitHub Actions

Le workflow [.github/workflows/firmware-ci-cd.yml](.github/workflows/firmware-ci-cd.yml) exécute :
1. `python-tests` : validation `pytest` (cryptographie, moteur Canary, API).
2. `firmware-build-and-sign` : compilation ESP-IDF v5.3.2 dans Docker, signature Secure Boot v2 (`espsecure.py`) + manifest RSA-3072 (`sign_firmware.py`), upload d'artefacts.
3. `publish-release` : sur tout tag `v*` (ex. `git tag v1.1.0 && git push origin v1.1.0`), crée la GitHub Release et pousse optionnellement le firmware vers le serveur de flotte.

| Secret GitHub (optionnel) | Description |
|---|---|
| `OTA_SIGNING_KEY_B64` | Clé privée RSA-3072 encodée en Base64 (sinon clé éphémère en CI) |
| `FLEET_CA_CERT_B64` | Certificat racine `certs/ca.crt` en Base64 |
| `FLEET_SERVER_URL` & `FLEET_API_KEY` | URL HTTPS et clé d'administration pour publication auto depuis les tags |

---

## 📁 Arborescence du dépôt

```text
├── .github/workflows/firmware-ci-cd.yml   # Pipeline CI/CD GitHub Actions
├── firmware/                              # Firmware ESP-IDF v5.3.2 (ESP32-S3 N8R2)
│   ├── main/                              # main.c, ota_manager.c, mqtt_fleet.c, hardware_ui.c
│   ├── partitions.csv                     # Table Flash 8 Mo A/B (offset 0x10000)
│   └── sdkconfig.defaults*                # Configs N8R2, Secure Dev & Secure Prod
├── fleet-server/                          # Serveur de gestion de flotte (Docker Compose)
│   ├── app/                               # FastAPI, SQLite WAL, pont MQTT TLS, moteur Canary
│   ├── mosquitto/                         # Configuration broker TLS (:8883)
│   └── static/                            # Dashboard Web Apple-Design (HTML/CSS/JS vanilla)
├── simulation/                            # Flotte virtuelle séparée (VirtualESP32S3 + démo)
├── scripts/                               # PKI, clés RSA-3072, signature, build Docker, flash USB
├── tests/                                 # Suite pytest + scénarios sécurité & robustesse
└── docs/                                  # Rapport PDF, slides PPTX, schémas, BOM, runbook vidéo
```

---

## 📚 Livrables académiques

- 📄 **Rapport technique PDF (8 pages) :** [docs/report/Rapport_Projet11_OTA_Securise_ESP32S3.pdf](docs/report/Rapport_Projet11_OTA_Securise_ESP32S3.pdf)
- 📽 **Présentation orale (14 slides 16:9) :** [docs/presentation/Soutenance_Projet11_OTA_Securise_ESP32S3.pptx](docs/presentation/Soutenance_Projet11_OTA_Securise_ESP32S3.pptx)
- 🎬 **Guide soutenance hotspot & storyboard vidéo (2–3 min) :** [docs/demo_runbook_and_video.md](docs/demo_runbook_and_video.md)
- 🧰 **Liste du matériel (BOM) :** [docs/hardware_bom.md](docs/hardware_bom.md)
- 🔌 **Schémas de câblage :** [docs/wiring_diagram.md](docs/wiring_diagram.md)

---

## 🔭 Pour aller plus loin (Option & Perspectives)

- **Mises à jour différentielles (Delta OTA) :** calcul d'un patch binaire (`bsdiff` / `esp_delta_ota`) entre la version $N$ et $N+1$ pour réduire la bande passante de **60 à 85 %** sur réseaux contraints (NB-IoT / LTE-M).
- **Authentification mutuelle mTLS :** certificat client X.509 unique par objet stocké en partition `nvs` chiffrée.

---

## 👥 Équipe & Encadrement

- **Établissement :** Institut Supérieur d'Informatique et de Multimédia de Sfax (**ISIMS**) — Module Internet des Objets (IoT)
- **Réalisé par :** **Anas Kammoun** · **Omar Safi** · **Mohamed Yassine Maalej**
- **Encadré par :** **Prof. Lamia Fourati Chaari**
- **Licence :** [MIT](LICENSE)
