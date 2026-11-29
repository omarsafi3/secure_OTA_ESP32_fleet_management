# Guide de soutenance en direct, photos & storyboard vidéo (2–3 min)

## 1. Préparation réseau pour la soutenance (Hotspot PC)

1. Activer le **Point d'accès Wi-Fi (Hotspot)** sur le PC portable :
   - SSID : `ISIMS_OTA_DEMO` · Mot de passe : `ota2026demo`
2. Récupérer l'IP du PC sur l'interface hotspot (`ip addr` — souvent `192.168.43.1` ou `10.42.0.1`).
3. Régénérer le certificat serveur TLS en incluant cette IP si différente :
   ```bash
   ./scripts/gen_certs.sh <IP_HOTSPOT>
   ```
4. Copier `.env.example` vers `.env`, renseigner `FLEET_HOST=<IP_HOTSPOT>` et démarrer le serveur :
   ```bash
   cd fleet-server && docker compose up -d --build
   ```
5. Ouvrir le dashboard dans le navigateur : `https://<IP_HOTSPOT>:8443` (accepter le certificat CA `certs/ca.crt` ou importer `ca.crt` dans le navigateur).

## 2. Préparation matérielle

1. **Brancher les 3 câbles USB-C DATA** directement sur les ports USB du PC (sans Hub USB).
2. Vérifier que chaque carte est reconnue (`ls /dev/ttyACM*` ou `ls /dev/ttyUSB*`).
3. Vérifier que les **3 LEDs** (rouge, bleue, verte) sont bien câblées sur chaque carte :
   - GPIO4 → LED Rouge (via 220 Ω)
   - GPIO5 → LED Bleue (via 220 Ω)
   - GPIO6 → LED Verte (via 220 Ω)
4. Étiqueter les cartes : `CANARY`, `PROD-1`, `PROD-2`.

## 3. Séquence de démonstration en direct (5 minutes)

1. **Inventaire temps réel (T+0:00) :** Montrer les 3 ESP32-S3 en ligne (`v1.0.0`, `ota_0`, LED verte allumée sur chaque carte).
2. **Déploiement progressif Canary (T+0:45) :** Publier `v1.1.0`, cliquer **Lancer Canary (10 %)** → seul `esp32s3-01` bascule en `ota_1` (`v1.1.0`), LED bleue+verte pendant le transfert puis LED verte ; cliquer **Promouvoir à 100 %** → les 2 autres basculent à leur tour.
3. **Test d'attaque — Firmware altéré / non signé (T+2:15) :** Déclencher `unsigned` puis `tampered` → **LED rouge** sur la carte cible + alerte `SECURITY_REJECT_SIGNATURE` dans le journal, version inchangée.
4. **Coupure réseau pendant l'OTA (T+3:15) :** Déclencher `Coupure 45 %` sur `esp32s3-02` → la carte interrompt le transfert (`OTA_ABORTED_NETWORK`) et reste intacte sur `v1.1.0` (LED verte).
5. **Rollback automatique (T+4:00) :** Lancer un Canary avec `v1.2.0-faulty` (ou maintenir `BOOT` `GPIO0` au redémarrage) → `esp32s3-01` annule la mise à jour (**LED rouge+bleue** = rollback), revient sur `v1.1.0` (LED verte), et le serveur passe en **`ARRÊT AUTO (Rollback)`** protégeant les 2 autres cartes.

## 4. Storyboard vidéo (2 min 45 s)

| Temps | Plan visuel | Commentaire / Action |
|---|---|---|
| `0:00 – 0:25` | Plan large des 3 ESP32-S3 avec LEDs vertes + écran dashboard | Présentation du Projet 11 (ISIMS), problématique des 10 000 objets sans briquage. |
| `0:25 – 0:55` | Capture écran GitHub Actions + terminal signature | Commit/tag -> compilation `espressif/idf`, signature RSA-3072 et publication artifact. |
| `0:55 – 1:35` | Split-screen Dashboard + 3 cartes (LEDs bleue+verte → verte seule) | Déploiement Canary 10 % sur `esp32s3-01`, validation santé puis promotion à 100 %. |
| `1:35 – 2:10` | Gros plan moniteur série + LED rouge | Attaque firmware non signé / altéré (rejet RSA-3072) + coupure flux HTTPS à 45 % sans briquage. |
| `2:10 – 2:45` | Canary `v1.2.0-faulty` + LED rouge+bleue + bannière rouge `halted_rollback` | Auto-rollback matériel sur `esp32s3-01`, les 2 autres cartes restent protégées en `v1.1.0`. |

## 5. Checklist des photos à inclure dans le dossier de rendu

1. Photo d'ensemble du montage : PC portable (dashboard ouvert) + 3 câbles USB-C + 3 ESP32-S3 N8R2 avec LEDs vertes allumées.
2. Gros plan sur une carte ESP32-S3-DevKitC-1 N8R2 avec breadboard, 3 LEDs câblées et étiquette `CANARY`.
3. Capture d'écran du dashboard web montrant les 3 cartes connectées et un arrêt automatique Canary.
