# Liste du matériel (BOM) — Projet 11 : OTA Sécurisé & Flotte ESP32-S3 N8R2

## Matériel requis (Flotte de 3 objets + 1 carte de sécurité)

| Référence | Quantité | Rôle | Remarques essentielles |
|---|---|---|---|
| **ESP32-S3-DevKitC-1 N8R2** (8 Mo Flash QIO, 2 Mo PSRAM Quad) | **4** *(3 min.)* | 1 nœud **Canary (10 %)** + 2 nœuds **Production** + **1 carte de test** | Indispensable d'avoir 1 carte de test avant de programmer les eFuses Secure Boot / Flash Encryption. |
| **Câbles USB-C DATA** | **3 à 4** | Flashage UART/USB-JTAG, moniteur série et alimentation | Vérifier qu'il s'agit bien de câbles **DATA** (et non charge uniquement). |
| **Hub USB alimenté (4 ports)** | **1** *(si < 3 ports USB sur PC)* | Alimenter et superviser les 3 ESP32-S3 simultanément en soutenance | Facilite le test physique de **coupure d'alimentation pendant l'OTA** (débrancher 1 port). |
| **Breadboard + 3× LED + 3× Résistances 220 Ω + Fils Dupont** | **Optionnel** | Indicateurs d'état externes | Les cartes ESP32-S3-DevKitC-1 intègrent déjà une **LED RGB WS2812 (`GPIO48`)**, le **bouton `BOOT` (`GPIO0`)** et un **capteur de température interne** : **aucun câblage externe n'est obligatoire**. |

## Règle critique sur les eFuses ESP32-S3

- **Développement & Soutenance (`sdkconfig.defaults.secure_dev`) :** Active Secure Boot v2 et Flash Encryption en **Development Mode** (UART conservé jusqu'à 3 réinitialisations de compteur de développement).
- **Production (`sdkconfig.defaults.secure_prod`) :** Mode **Release** irréversible — désactive définitivement UART/JTAG. **Ne jamais flasher en mode Release avant la fin des tests.**
