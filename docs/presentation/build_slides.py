#!/usr/bin/env python3
"""Génère la présentation PowerPoint (14 slides 16:9 en français) pour la soutenance."""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent.parent
FIG_DIR = ROOT / "docs" / "report" / "figures"
OUT_PPTX = Path(__file__).resolve().parent / "Soutenance_Projet11_OTA_Securise_ESP32S3.pptx"

NAVY = RGBColor(0x0F, 0x17, 0x2A)
DARK_CARD = RGBColor(0x1E, 0x29, 0x3B)
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)
TEXT_MUTED = RGBColor(0x47, 0x55, 0x69)
TEAL = RGBColor(0x0E, 0xA5, 0xE9)
EMERALD = RGBColor(0x10, 0xB9, 0x81)
AMBER = RGBColor(0xF5, 0x9E, 0x0B)
RED = RGBColor(0xEF, 0x44, 0x44)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)

FONT_NAME = "DejaVu Sans"


def load_metrics() -> dict:
    rel_dir = ROOT / "firmware" / "releases"
    v100 = (rel_dir / "firmware_v1.0.0.bin").stat().st_size if (rel_dir / "firmware_v1.0.0.bin").exists() else 0
    v110 = (rel_dir / "firmware_v1.1.0.bin").stat().st_size if (rel_dir / "firmware_v1.1.0.bin").exists() else 0
    v120 = (rel_dir / "firmware_v1.2.0-faulty.bin").stat().st_size if (rel_dir / "firmware_v1.2.0-faulty.bin").exists() else 0
    res_file = ROOT / "tests" / "security" / "attack_results.json"
    scenarios = json.loads(res_file.read_text(encoding="utf-8"))["scenarios"] if res_file.exists() else []
    return {
        "v100_kb": f"{v100 / 1024:.1f} Ko",
        "v110_kb": f"{v110 / 1024:.1f} Ko",
        "v120_kb": f"{v120 / 1024:.1f} Ko",
        "scenarios": scenarios,
    }


def set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def add_header(slide, title: str, tag: str, page_num: int) -> None:
    set_bg(slide, BG_LIGHT)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(1.05), Inches(13.333), Inches(0.06))
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL
    accent.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.22), Inches(9.8), Inches(0.7))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = FONT_NAME
    p.font.size = Pt(20.5)
    p.font.bold = True
    p.font.color.rgb = WHITE

    tb_tag = slide.shapes.add_textbox(Inches(10.2), Inches(0.25), Inches(2.6), Inches(0.5))
    p_tag = tb_tag.text_frame.paragraphs[0]
    p_tag.text = tag
    p_tag.alignment = PP_ALIGN.RIGHT
    p_tag.font.name = FONT_NAME
    p_tag.font.size = Pt(12)
    p_tag.font.bold = True
    p_tag.font.color.rgb = TEAL

    # Footer
    ft = slide.shapes.add_textbox(Inches(0.6), Inches(7.08), Inches(12.1), Inches(0.32))
    pf = ft.text_frame.paragraphs[0]
    pf.text = f"ISIMS • Module IoT • Projet 11 — Secure OTA & IoT Fleet Management (ESP32-S3 N8R2)        {page_num} / 14"
    pf.font.name = FONT_NAME
    pf.font.size = Pt(10)
    pf.font.color.rgb = TEXT_MUTED


def add_card(slide, x: float, y: float, w: float, h: float, title: str, bullets: list[str],
             accent_color: RGBColor = TEAL, bg_color: RGBColor = WHITE, title_color: RGBColor = TEXT_DARK, body_color: RGBColor = TEXT_DARK, body_pt: float = 13.5):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = bg_color
    card.line.color.rgb = BORDER if bg_color == WHITE else accent_color
    card.line.width = Pt(1.2)

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.09), Inches(h))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent_color
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(x + 0.22), Inches(y + 0.14), Inches(w - 0.36), Inches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.name = FONT_NAME
    p0.font.size = Pt(16)
    p0.font.bold = True
    p0.font.color.rgb = title_color
    p0.space_after = Pt(8)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"• {b}"
        p.font.name = FONT_NAME
        p.font.size = Pt(body_pt)
        p.font.color.rgb = body_color
        p.space_after = Pt(5)


def add_table(slide, x: float, y: float, w: float, h: float, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    table = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            table.columns[i].width = Inches(cw)

    for j, h_text in enumerate(headers):
        cell = table.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.text = h_text
        p.font.name = FONT_NAME
        p.font.size = Pt(12.5)
        p.font.bold = True
        p.font.color.rgb = WHITE

    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = WHITE if i % 2 == 0 else RGBColor(0xF1, 0xF5, 0xF9)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.font.name = FONT_NAME
            p.font.size = Pt(11.5)
            p.font.color.rgb = EMERALD if val == "PASS" else TEXT_DARK
            if val == "PASS":
                p.font.bold = True


def build():
    m = load_metrics()
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # SLIDE 1 — Couverture
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, NAVY)
    band = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    band.fill.solid()
    band.fill.fore_color.rgb = TEAL
    band.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.9), Inches(0.9), Inches(11.5), Inches(5.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "ISIMS — MODULE INTERNET DES OBJETS (IoT)"
    p.font.name = FONT_NAME
    p.font.size = Pt(15)
    p.font.bold = True
    p.font.color.rgb = TEAL
    p.space_after = Pt(16)

    p2 = tf.add_paragraph()
    p2.text = "Projet 11 : Mise à jour à distance sécurisée (OTA)\net gestion d'une flotte d'objets"
    p2.font.name = FONT_NAME
    p2.font.size = Pt(34)
    p2.font.bold = True
    p2.font.color.rgb = WHITE
    p2.space_after = Pt(14)

    p3 = tf.add_paragraph()
    p3.text = "Secure Boot v2 • Signature RSA-3072 • Rollback A/B • CI/CD GitHub Actions • Canary 10 % → 100 %"
    p3.font.name = FONT_NAME
    p3.font.size = Pt(16)
    p3.font.color.rgb = EMERALD
    p3.space_after = Pt(36)

    meta_lines = [
        "Équipe : Anas Kammoun  •  Omar Safi  •  Mohamed Yassine Maalej",
        "Encadrante : Prof. Lamia Fourati Chaari",
        "Cible matérielle : 3× ESP32-S3-DevKitC-1 N8R2 (Wi-Fi / BLE 5.0)",
        "Date de soutenance : [Date de soutenance]",
    ]
    for ml in meta_lines:
        pm = tf.add_paragraph()
        pm.text = ml
        pm.font.name = FONT_NAME
        pm.font.size = Pt(15)
        pm.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
        pm.space_after = Pt(6)
    add_notes(s1, "Présentation de l'équipe ISIMS, du sujet Projet 11 (IoT DevOps) et de la cible ESP32-S3 N8R2.")

    # SLIDE 2 — Problématique & Objectifs
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "Contexte industriel et objectifs du projet", "01 • PROBLÉMATIQUE", 2)
    add_card(s2, 0.6, 1.4, 5.9, 2.5, "Pourquoi l'OTA sécurisée est critique ?", [
        "10 000+ objets déployés : intervention physique impossible",
        "Risque d'intrusion via firmware non signé ou modifié",
        "Risque de briquage si coupure courant ou bug réseau",
        "Risque de panne globale si déploiement massif simultané",
    ], RED)
    add_card(s2, 6.8, 1.4, 5.9, 2.5, "Nos objectifs IoT DevOps", [
        "Chaîne automatisée : build, tests, signature, publication",
        "Vérification cryptographique RSA-3072 + Secure Boot v2",
        "Partitions A/B et rollback automatique sans briquage",
        "Déploiement progressif Canary (10 %) puis 100 %",
    ], EMERALD)
    add_card(s2, 0.6, 4.2, 12.1, 2.5, "Périmètre livré", [
        "Firmware ESP-IDF v5.3.2 compilé pour ESP32-S3 N8R2 (3 binaires réels générés)",
        "Serveur de flotte conteneurisé (Mosquitto MQTT TLS + FastAPI HTTPS + Dashboard)",
        "Simulateur séparé de 3 nœuds virtuels + campagne de 6 scénarios d'attaque/robustesse",
    ], TEAL)
    add_notes(s2, "Expliquer l'enjeu industriel et les 4 piliers : intégrité, anti-briquage, progressivité et automatisation.")

    # SLIDE 3 — Architecture globale
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "Architecture de bout en bout", "02 • ARCHITECTURE", 3)
    s3.shapes.add_picture(str(FIG_DIR / "fig_architecture.png"), Inches(0.85), Inches(1.25), width=Inches(11.6))
    add_notes(s3, "Parcourir le flux de gauche à droite : GitHub Actions signe le binaire, le serveur stocke et orchestre via MQTT TLS, les ESP32 téléchargent en HTTPS.")

    # SLIDE 4 — Matériel & Câblage
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "Matériel retenu : Flotte ESP32-S3-DevKitC-1 N8R2", "03 • MATÉRIEL", 4)
    add_table(s4, 0.6, 1.35, 7.3, 3.3,
              ["Composant", "Qté", "Rôle"],
              [
                  ["ESP32-S3-DevKitC-1 N8R2 (8 Mo / 2 Mo PSRAM)", "4 (3+1)", "1 Canary + 2 Prod + 1 test eFuses"],
                  ["Câbles USB-C DATA", "3–4", "Flashage UART & console série"],
                  ["Hub USB 4 ports alimenté", "1", "Alimentation & coupure physique"],
                  ["LED RGB GPIO48 + Bouton BOOT GPIO0", "Intégrés", "État visuel & panne physique"],
              ], [3.8, 1.0, 2.5])
    add_card(s4, 8.2, 1.35, 4.5, 5.4, "Code couleur LED RGB (GPIO48)", [
        "Bleu : Démarrage & connexion Wi-Fi/MQTT",
        "Vert : Firmware validé & sain",
        "Ambre : Téléchargement OTA en cours",
        "Rouge : Attaque / signature rejetée",
        "Magenta : Rollback matériel déclenché",
        "Réseau démo : Hotspot PC local (WPA2)",
    ], TEAL)
    add_card(s4, 0.6, 4.95, 7.3, 1.80, "Sécurité eFuses : Development vs Release Mode", [
        "Dev Mode (soutenance) : chiffrement + signature actifs, UART conservé",
        "Release Mode (prod) : verrouillage permanent (documenté, non flashé en test)",
    ], AMBER, body_pt=12.0)
    add_notes(s4, "Justifier la 4e carte de secours pour les eFuses et l'usage des périphériques embarqués GPIO48/GPIO0.")

    # SLIDE 5 — Flash & Rollback A/B
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "Mécanisme OTA A/B et Rollback automatique", "04 • FIRMWARE", 5)
    s5.shapes.add_picture(str(FIG_DIR / "fig_flash_layout.png"), Inches(0.7), Inches(1.3), width=Inches(11.9))
    add_notes(s5, "Montrer l'offset 0x10000 pour Secure Boot v2, les deux slots symétriques de 2 Mo et la transition PENDING_VERIFY -> VALID ou ROLLBACK.")

    # SLIDE 6 — Chaîne de confiance cryptographique
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "Chaîne de confiance cryptographique (Zero-Trust)", "05 • SÉCURITÉ", 6)
    add_card(s6, 0.6, 1.4, 3.8, 5.2, "1. Transport chiffré", [
        "MQTT sur TLS 1.2+ (port 8883)",
        "Authentification broker par compte",
        "HTTPS obligatoire (port 8443)",
        "Certificat CA embarqué (ca_cert.pem)",
        "HTTP en clair refusé par le firmware",
    ], TEAL)
    add_card(s6, 4.75, 1.4, 3.8, 5.2, "2. Contrôle applicatif", [
        "Anti-downgrade SemVer strict",
        "Calcul SHA-256 en streaming",
        "Vérification RSA-3072 PKCS#1 v1.5",
        "Clé publique embarquée en Flash",
        "Rejet immédiat avant esp_ota_end()",
    ], EMERALD)
    add_card(s6, 8.9, 1.4, 3.8, 5.2, "3. Sécurité matérielle", [
        "Secure Boot v2 (RSA-3072) au boot",
        "Flash Encryption AES-XTS",
        "Partition nvs_keys chiffrée",
        "JTAG & ROM BASIC désactivés",
        "Aucune exécution de code non signé",
    ], AMBER)
    add_notes(s6, "Insister sur la défense en profondeur : même si le serveur MQTT ou HTTPS était compromis, l'ESP32 vérifie RSA-3072 avec sa clé publique embarquée.")

    # SLIDE 7 — Pipeline CI/CD GitHub Actions
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "Pipeline CI/CD automatisé (GitHub Actions)", "06 • DEVOPS", 7)
    add_card(s7, 0.6, 1.4, 3.8, 3.2, "Job 1 : Tests Python", [
        "Déclenchement sur push / PR / tag",
        "Tests crypto RSA-3072 & SemVer",
        "Tests moteur Canary & API REST",
        "8/8 tests unitaires & intégration",
    ], TEAL)
    add_card(s7, 4.75, 1.4, 3.8, 3.2, "Job 2 : Build & Signature", [
        "Conteneur officiel espressif/idf:v5.3.2",
        "Compilation cible esp32s3",
        "Signature Secure Boot v2 (espsecure)",
        "Signature manifest JSON (sign_firmware)",
    ], EMERALD)
    add_card(s7, 8.9, 1.4, 3.8, 3.2, "Job 3 : Publication Release", [
        "Exécuté sur tag Git vX.Y.Z",
        "Création automatique GitHub Release",
        "Upload .bin + manifest + SHA-256",
        "Push optionnel vers Fleet Server",
    ], AMBER)
    add_table(s7, 0.6, 4.9, 12.1, 1.8,
              ["Artefact compilé (Docker ESP-IDF v5.3.2)", "Version", "Taille mesurée", "Rôle dans la validation"],
              [
                  ["firmware_v1.0.0.bin", "1.0.0", m["v100_kb"], "Image de référence initiale (slot ota_0)"],
                  ["firmware_v1.1.0.bin", "1.1.0", m["v110_kb"], "Mise à jour saine (Canary 10 % -> 100 %)"],
                  ["firmware_v1.2.0-faulty.bin", "1.2.0", m["v120_kb"], "Panne simulée en PENDING_VERIFY (test rollback)"],
              ], [4.0, 1.2, 1.8, 5.1])
    add_notes(s7, "Présenter les 3 jobs du workflow GitHub Actions et les 3 binaires réels compilés via Docker.")

    # SLIDE 8 — Serveur de flotte & Déploiement Canary
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "Serveur de flotte & Déploiement progressif Canary", "07 • ORCHESTRATION", 8)
    s8.shapes.add_picture(str(FIG_DIR / "fig_canary_flow.png"), Inches(1.2), Inches(1.22), width=Inches(10.9))
    add_card(s8, 0.8, 5.30, 11.7, 1.55, "Protection de la flotte en production", [
        "Le serveur surveille les événements MQTT : tout OTA_ROLLBACK ou rejet sécurité bloque immédiatement la promotion (HTTP 409)",
        "Télémétrie temps réel enregistrée en SQLite WAL : version, slot A/B, température SoC, RSSI, heap libre, boots/rollbacks",
    ], EMERALD, body_pt=12.0)
    add_notes(s8, "Expliquer la règle métier clé : les 90 % restants ne reçoivent jamais le firmware tant que le Canary n'a pas envoyé OTA_VALIDATED.")

    # SLIDE 9 — Simulateur séparé
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "Simulateur de flotte séparé (VirtualESP32S3)", "08 • SIMULATION", 9)
    add_card(s9, 0.6, 1.4, 5.9, 5.2, "Conception strictement découplée", [
        "Zéro import interne de fleet-server/",
        "Communication réelle via MQTT TLS (:8883) & HTTPS (:8443)",
        "Vérification cryptographique RSA-3072 + SHA-256 réelle",
        "Partitions physiques émulées sur disque (ota_0.bin, ota_1.bin, otadata.json)",
        "Détecte le marqueur réel dans firmware_v1.2.0-faulty.bin",
    ], TEAL)
    add_card(s9, 6.8, 1.4, 5.9, 5.2, "Utilité double pour le projet", [
        "Validation complète avant réception des cartes matérielles",
        "Démonstration reproductible à 100 % en soutenance",
        "Injection déterministe de pannes : coupure à 45 % du flux HTTPS",
        "Tableau de bord terminal temps réel (Rich TUI)",
        "Exécution automatisée via simulation/attack_demo.py",
    ], EMERALD)
    add_notes(s9, "Souligner que le simulateur se comporte exactement comme un ESP32-S3 vis-à-vis du serveur et du broker Mosquitto.")

    # SLIDE 10 — Résultats des tests d'attaque et robustesse
    s10 = prs.slides.add_slide(blank)
    add_header(s10, "Campagne de tests d'attaque et de robustesse (6/6 PASS)", "09 • RÉSULTATS", 10)
    s10.shapes.add_picture(str(FIG_DIR / "fig_test_results.png"), Inches(0.85), Inches(1.25), width=Inches(11.6))
    add_notes(s10, "Commenter les temps mesurés sur la stack Docker réelle et la flotte virtuelle de 3 nœuds.")

    # SLIDE 11 — Rapport sur les menaces couvertes
    s11 = prs.slides.add_slide(blank)
    add_header(s11, "Rapport sur les menaces couvertes (STRIDE)", "10 • MENACES", 11)
    add_table(s11, 0.6, 1.35, 12.1, 5.3,
              ["Menace / Panne", "Contre-mesure", "Résultat", "Preuve observée"],
              [
                  ["Firmware non signé", "Rejet pré-téléchargement si signature vide", "PASS", "SECURITY_REJECT_UNSIGNED"],
                  ["Binaire altéré (1 octet)", "SHA-256 + RSA-3072 + Secure Boot v2", "PASS", "SECURITY_REJECT_SIGNATURE"],
                  ["Écoute / usurpation réseau", "MQTT TLS (:8883) + HTTPS (:8443) + CA", "PASS", "Trafic chiffré vérifié"],
                  ["Coupure courant/réseau (45 %)", "Écriture slot inactif + check taille exacte", "PASS", "OTA_ABORTED_NETWORK (0 briquage)"],
                  ["Firmware buggé au boot", "PENDING_VERIFY + rollback + halt Canary", "PASS", "OTA_ROLLBACK + halted_rollback"],
                  ["Rétrogradation (Downgrade)", "Comparaison SemVer stricte (+ eFuse prod)", "PASS", "SECURITY_REJECT_DOWNGRADE"],
              ], [3.0, 4.3, 1.2, 3.6])
    add_notes(s11, "Présenter la matrice des menaces et souligner que toutes les attaques ont été testées en conditions réelles contre les conteneurs Docker.")

    # SLIDE 12 — Sécurité et vie privée
    s12 = prs.slides.add_slide(blank)
    add_header(s12, "Sécurité des secrets et protection de la vie privée", "11 • VIE PRIVÉE", 12)
    add_card(s12, 0.6, 1.5, 5.9, 2.4, "Gestion des clés privées", [
        "Clé RSA-3072 exclue du dépôt Git (.gitignore)",
        "Injectée uniquement via GitHub Secrets en CI/CD",
        "Seule la clé publique est embarquée sur les ESP32-S3",
    ], AMBER)
    add_card(s12, 6.8, 1.5, 5.9, 2.4, "Minimisation de la télémétrie", [
        "Identifiant pseudonyme basé sur les 3 derniers octets MAC",
        "Métriques strictement techniques (temp SoC, RSSI, heap)",
        "Aucune donnée personnelle ni géolocalisation collectée",
    ], TEAL)
    add_card(s12, 0.6, 4.2, 12.1, 2.4, "Confidentialité au repos et accès administratif", [
        "Flash Encryption AES-XTS protège les identifiants Wi-Fi/MQTT stockés en NVS contre l'extraction physique",
        "API d'administration protégée par clé X-API-Key et journalisation complète des événements d'audit",
    ], EMERALD)
    add_notes(s12, "Répondre explicitement au critère 'sécurité et vie privée' demandé par le module.")

    # SLIDE 13 — Pour aller plus loin (Delta OTA & Perspectives)
    s13 = prs.slides.add_slide(blank)
    add_header(s13, "Pour aller plus loin : Mises à jour différentielles & perspectives", "12 • PERSPECTIVES", 13)
    add_card(s13, 0.6, 1.5, 5.9, 4.8, "Option : Delta OTA (Bandes passantes réduites)", [
        f"Actuellement : transfert complet (~{m['v110_kb']})",
        "Principe : calculer un patch binaire (bsdiff) entre vN et vN+1",
        "Côté ESP32 : composant officiel esp_delta_ota applique le patch",
        "Gain attendu : 60 à 85 % d'économie de données (NB-IoT / LTE-M)",
        "Vérification RSA-3072 conservée sur l'image reconstruite",
    ], TEAL)
    add_card(s13, 6.8, 1.5, 5.9, 4.8, "Évolutions industrielles (10 000+ objets)", [
        "Authentification mutuelle mTLS (1 certificat X.509 par objet)",
        "Déploiement multi-vagues : 1 % → 10 % → 50 % → 100 %",
        "Stockage de la clé de signature sur HSM matériel",
        "Supervision Prometheus / Grafana pour les métriques flotte",
    ], EMERALD)
    add_notes(s13, "Expliquer l'option Delta OTA suggérée par l'énoncé et comment elle s'intègre naturellement sur notre architecture existante.")

    # SLIDE 14 — Conclusion & Démonstration
    s14 = prs.slides.add_slide(blank)
    set_bg(s14, NAVY)
    band2 = s14.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    band2.fill.solid()
    band2.fill.fore_color.rgb = EMERALD
    band2.line.fill.background()

    tb14 = s14.shapes.add_textbox(Inches(0.9), Inches(1.2), Inches(11.5), Inches(5.4))
    tf14 = tb14.text_frame
    tf14.word_wrap = True
    p = tf14.paragraphs[0]
    p.text = "Conclusion & Démonstration"
    p.font.name = FONT_NAME
    p.font.size = Pt(34)
    p.font.bold = True
    p.font.color.rgb = WHITE
    p.space_after = Pt(22)

    items = [
        "✓  Flotte de 3 ESP32-S3 N8R2 gérée de bout en bout (CI/CD → Serveur → OTA)",
        "✓  Double sécurité : RSA-3072 applicatif + Secure Boot v2 & Flash Encryption",
        "✓  Zéro briquage : Rollback automatique A/B & arrêt Canary (halted_rollback)",
        "✓  8/8 tests unitaires/API + 6/6 scénarios d'attaque et robustesse validés",
    ]
    for it in items:
        pi = tf14.add_paragraph()
        pi.text = it
        pi.font.name = FONT_NAME
        pi.font.size = Pt(18)
        pi.font.color.rgb = EMERALD
        pi.space_after = Pt(12)

    pq = tf14.add_paragraph()
    pq.text = "\nPlace à la démonstration en direct & aux questions du jury."
    pq.font.name = FONT_NAME
    pq.font.size = Pt(20)
    pq.font.bold = True
    pq.font.color.rgb = TEAL
    add_notes(s14, "Récapituler les acquis vérifiés et lancer la démonstration en direct sur le dashboard + cartes/simulateur.")

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"[PPTX] Présentation générée : {OUT_PPTX} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
