# Liste du matériel (BOM) — Projet 11 : OTA Sécurisé & Flotte ESP32-S3 N8R2

## Matériel requis (Flotte de 3 objets)

| Référence | Quantité | Rôle | Remarques essentielles |
|---|---|---|---|
| **ESP32-S3-DevKitC-1 N8R2** (8 Mo Flash QIO, 2 Mo PSRAM Quad) | **3** | 1 nœud **Canary (10 %)** + 2 nœuds **Production** | Cartes strictement identiques — même révision N8R2. |
| **Câbles USB-C DATA** | **3** | Flashage UART/USB-JTAG, moniteur série et alimentation | Câbles **DATA** obligatoires (et non charge uniquement). Branchement direct sur les ports USB du PC, **sans Hub USB alimenté**. |
| **LED 5 mm Rouge** | **3** *(1 par carte)* | Indicateur d'état : **Attaque rejetée** / **Rollback** | Anode (+) vers GPIO, cathode (-) via résistance 220 Ω vers GND. |
| **LED 5 mm Bleue** | **3** *(1 par carte)* | Indicateur d'état : **Démarrage** / **OTA en cours** / **Rollback** | Idem. |
| **LED 5 mm Verte** | **3** *(1 par carte)* | Indicateur d'état : **Sain** / **OTA en cours** | Idem. |
| **Résistances 220 Ω** | **9** *(3 par carte)* | Limitation de courant pour chaque LED | 1 résistance en série par LED (côté cathode vers GND). |
| **Fils Dupont mâle-mâle** | **12** *(4 par carte)* | Connexions GPIO → LED et 220 Ω → GND | 3 fils signal + 1 fil GND commun par carte. |
| **Breadboard** | **1** *(partagée)* | Support de câblage des 9 LEDs et 9 résistances | Une seule breadboard commune aux 3 cartes. |

## Code couleur des LEDs (3 LEDs discrètes par carte)

| État OTA | LED Rouge | LED Bleue | LED Verte | Indication visuelle |
|---|:---:|:---:|:---:|---|
| **Démarrage** | ○ | ● | ○ | Bleu seul |
| **Sain (Healthy)** | ○ | ○ | ● | Vert seul |
| **OTA en cours** | ○ | ● | ● | Bleu + Vert (cyan) |
| **Attaque rejetée** | ● | ○ | ○ | Rouge seul |
| **Rollback automatique** | ● | ● | ○ | Rouge + Bleu (magenta) |

## Câblage par carte (GPIOs par défaut)

| Signal | GPIO | Composant |
|---|---|---|
| LED Rouge | `GPIO4` | GPIO4 → LED Rouge → 220 Ω → GND |
| LED Bleue | `GPIO5` | GPIO5 → LED Bleue → 220 Ω → GND |
| LED Verte | `GPIO6` | GPIO6 → LED Verte → 220 Ω → GND |
| GND commun | `GND` | Rail GND commun (après résistances 220 Ω) |

> Les GPIOs sont configurables via `Kconfig.projbuild` (`CONFIG_FLEET_LED_RED_GPIO`, `CONFIG_FLEET_LED_BLUE_GPIO`, `CONFIG_FLEET_LED_GREEN_GPIO`).

## Connexion USB (sans Hub)

Les 3 cartes ESP32-S3 sont connectées **directement** aux ports USB du PC portable via **3 câbles USB-C DATA** :

- **Port USB #1** → ESP32-S3 #1 (Canary)
- **Port USB #2** → ESP32-S3 #2 (Production 1)
- **Port USB #3** → ESP32-S3 #3 (Production 2)

> **Important :** Vérifier que le PC dispose de **3 ports USB** disponibles (USB-A ou USB-C). Si nécessaire, utiliser un adaptateur USB-A vers USB-C.

## Règle critique sur les eFuses ESP32-S3

- **Développement & Soutenance (`sdkconfig.defaults.secure_dev`) :** Active Secure Boot v2 et Flash Encryption en **Development Mode** (UART conservé jusqu'à 3 réinitialisations de compteur de développement).
- **Production (`sdkconfig.defaults.secure_prod`) :** Mode **Release** irréversible — désactive définitivement UART/JTAG. **Ne jamais flasher en mode Release avant la fin des tests.**
