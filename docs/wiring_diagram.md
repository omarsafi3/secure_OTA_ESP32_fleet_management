# Schéma de câblage — ESP32-S3-DevKitC-1 N8R2

## 1. Mode Zéro-Câblage (Recommandé pour la flotte de 3 ESP32-S3)

La carte **ESP32-S3-DevKitC-1 N8R2** intègre nativement tout le matériel nécessaire au prototype :

| Broche / Périphérique | Fonction dans le firmware | Code couleur / Rôle |
|---|---|---|
| **USB-C (`UART` ou `USB`)** | Alimentation 5 V + Console série (`115200 bps`) | Connexion vers Hub USB du PC |
| **`GPIO48` (LED RGB WS2812 intégrée)** | État visuel de la mise à jour OTA | **Bleu** = Démarrage · **Vert** = Sain · **Ambre** = OTA en cours · **Rouge** = Attaque bloquée · **Magenta** = Rollback |
| **`GPIO0` (Bouton `BOOT` intégré)** | Simulation physique de panne applicative | Maintenir `BOOT` enfoncé au redémarrage `PENDING_VERIFY` déclenche le rollback matériel |
| **Capteur thermique interne SoC** | Télémétrie santé en temps réel | Température interne ESP32-S3 (°C) envoyée via MQTT TLS |

```text
  [PC Portable / Hotspot Wi-Fi + Fleet Server Docker]
          │  (USB Hub 4 ports — câbles DATA USB-C)
          ├──► [ESP32-S3 #1 : Canary]  ── GPIO48 (LED RGB) / GPIO0 (BOOT)
          ├──► [ESP32-S3 #2 : Prod 1]  ── GPIO48 (LED RGB) / GPIO0 (BOOT)
          └──► [ESP32-S3 #3 : Prod 2]  ── GPIO48 (LED RGB) / GPIO0 (BOOT)
```

> **Note :** Sur certaines révisions clone de l'ESP32-S3-DevKitC-1, la LED RGB intégrée est câblée sur `GPIO38` au lieu de `GPIO48`. Configurable via `CONFIG_FLEET_RGB_LED_GPIO` dans `Kconfig.projbuild`.

## 2. Câblage optionnel sur Breadboard (LEDs externes)

Si vous souhaitez des voyants déportés bien visibles devant le jury :

```text
ESP32-S3 N8R2                     Breadboard
  GPIO4  ────[ 220 Ω ]────► (+) LED Verte  (-) ────┐
  GPIO5  ────[ 220 Ω ]────► (+) LED Jaune  (-) ────┼──► GND
  GPIO6  ────[ 220 Ω ]────► (+) LED Rouge  (-) ────┘
  GPIO0  ──── Bouton poussoir (pull-up interne) ──────► GND
```
