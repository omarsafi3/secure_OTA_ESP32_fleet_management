# Schéma de câblage — ESP32-S3-DevKitC-1 N8R2

## 1. Vue d'ensemble (3 cartes, sans Hub USB)

Les 3 cartes ESP32-S3-DevKitC-1 N8R2 sont connectées **directement** aux ports USB du PC via des **câbles USB-C DATA** (sans Hub USB alimenté). Chaque carte dispose de **3 LEDs externes** (rouge, bleue, verte) câblées sur **une seule breadboard** partagée pour l'indication visuelle de l'état OTA.

```text
  [PC Portable / Hotspot Wi-Fi + Fleet Server Docker]
          │
          ├── USB-C DATA ──► [ESP32-S3 #1 : Canary]  ── 3 LEDs (R/B/V) ─┐
          │                                                              ├── [1 Breadboard partagée]
          ├── USB-C DATA ──► [ESP32-S3 #2 : Prod 1]  ── 3 LEDs (R/B/V) ─┤
          │                                                              │
          └── USB-C DATA ──► [ESP32-S3 #3 : Prod 2]  ── 3 LEDs (R/B/V) ─┘
```

## 2. Câblage des 3 LEDs par carte (1 Breadboard partagée)

Chaque carte ESP32-S3 N8R2 est câblée de la même manière sur la breadboard unique :

```text
ESP32-S3 N8R2                     Breadboard unique
  GPIO4  ────► (+) LED Rouge (-) ────[ 220 Ω ]────┐
  GPIO5  ────► (+) LED Bleue (-) ────[ 220 Ω ]────┼──► GND
  GPIO6  ────► (+) LED Verte (-) ────[ 220 Ω ]────┘
```

> **Note :** Les GPIOs par défaut (4, 5, 6) sont configurables via `idf.py menuconfig` → *Secure OTA Fleet Configuration* → `GPIO LED Rouge/Bleue/Verte`.

## 3. Tableau des connexions

| Broche ESP32-S3 | Direction | Composant | Fonction firmware |
|---|---|---|---|
| **`GPIO4`** | Sortie | LED Rouge → 220 Ω → GND | Attaque rejetée (`LED_SECURITY_ALERT`) / Rollback (`LED_ROLLBACK`) |
| **`GPIO5`** | Sortie | LED Bleue → 220 Ω → GND | Démarrage (`LED_BOOTING`) / OTA en cours (`LED_OTA_PROGRESS`) / Rollback (`LED_ROLLBACK`) |
| **`GPIO6`** | Sortie | LED Verte → 220 Ω → GND | Sain (`LED_HEALTHY`) / OTA en cours (`LED_OTA_PROGRESS`) |
| **USB-C** | — | Câble DATA vers PC | Alimentation 5 V + Console série (115200 bps) |

## 4. Code couleur visuel des LEDs

| État OTA | 🔴 Rouge | 🔵 Bleu | 🟢 Vert | Effet visuel |
|---|:---:|:---:|:---:|---|
| **Démarrage** | OFF | **ON** | OFF | Bleu seul |
| **Sain** | OFF | OFF | **ON** | Vert seul |
| **OTA en cours** | OFF | **ON** | **ON** | Bleu + Vert (effet cyan) |
| **Attaque bloquée** | **ON** | OFF | OFF | Rouge seul |
| **Rollback** | **ON** | **ON** | OFF | Rouge + Bleu (effet magenta) |

## 5. Capteur de température interne

Le **capteur thermique intégré au SoC ESP32-S3** fournit la télémétrie santé en temps réel. Aucun composant externe nécessaire.

| Périphérique | Protocole | Intervalle | Usage |
|---|---|---|---|
| Capteur temp. SoC | Registre interne | Toutes les 10 s (configurable) | Température °C envoyée via MQTT TLS |

## 6. Conseils de montage

1. **Vérifier les câbles USB-C :** utiliser impérativement des câbles **DATA** (pas charge uniquement). Pour le vérifier : brancher la carte et lancer `idf.py monitor` — si aucun port série n'apparaît, le câble est en charge seule.
2. **Résistances 220 Ω :** valeur standard pour limiter le courant à ~15 mA sous 3.3 V. Des valeurs de 150 Ω à 330 Ω fonctionnent aussi.
3. **GND commun :** les cathodes des 3 LEDs d'une même carte se rejoignent sur un seul pin `GND` de l'ESP32-S3.
4. **Identification des cartes :** étiqueter physiquement chaque carte (`CANARY`, `PROD-1`, `PROD-2`) pour la soutenance.
