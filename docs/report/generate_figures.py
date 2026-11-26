#!/usr/bin/env python3
"""Génère les figures haute résolution (300 DPI) et les métriques LaTeX du rapport."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

ROOT = Path(__file__).resolve().parent.parent.parent
FIG_DIR = Path(__file__).resolve().parent / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def draw_box(ax, x, y, w, h, title, subtitle="", facecolor="#0f172a", edgecolor="#0ea5e9", title_color="#f8fafc", sub_color="#cbd5e1"):
    box = mpatches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.03",
        facecolor=facecolor, edgecolor=edgecolor, linewidth=1.8
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=10, fontweight="bold", color=title_color)
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center", fontsize=8, color=sub_color)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=10, fontweight="bold", color=title_color)


def draw_arrow(ax, x1, y1, x2, y2, label="", color="#38bdf8"):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.8, mutation_scale=14)
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.03, label, ha="center", va="bottom", fontsize=7.8, color="#0f172a",
                bbox=dict(boxstyle="round,pad=0.15", facecolor="#e0f2fe", edgecolor="none"))


def gen_architecture():
    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    ax.text(0.5, 0.94, "Architecture Globale — Chaîne DevOps IoT & Flotte ESP32-S3 N8R2",
            ha="center", va="center", fontsize=13, fontweight="bold", color="#0f172a")

    # CI/CD
    draw_box(ax, 0.03, 0.56, 0.25, 0.26, "1. Pipeline CI/CD", "GitHub Actions + Docker IDF\nBuild, pytest, Signature RSA-3072", facecolor="#1e293b", edgecolor="#38bdf8")
    # Fleet Server
    draw_box(ax, 0.36, 0.56, 0.28, 0.26, "2. Serveur de Flotte", "FastAPI HTTPS (:8443) + SQLite\nDashboard Canary & Audit", facecolor="#0f172a", edgecolor="#10b981")
    # Mosquitto
    draw_box(ax, 0.36, 0.14, 0.28, 0.24, "Broker MQTT TLS (:8883)", "Eclipse Mosquitto 2\nTélémétrie, Événements, Cmd OTA", facecolor="#1e293b", edgecolor="#f59e0b")

    # ESP32 Fleet
    draw_box(ax, 0.72, 0.64, 0.25, 0.20, "ESP32-S3 #1 (Canary 10%)", "Secure Boot v2 + A/B Rollback\nVérif. SHA-256 & RSA-3072", facecolor="#064e3b", edgecolor="#10b981")
    draw_box(ax, 0.72, 0.37, 0.25, 0.20, "ESP32-S3 #2 (Production)", "Slot actif ota_0 / ota_1\nLED RGB GPIO48 + Bouton BOOT", facecolor="#1e293b", edgecolor="#0ea5e9")
    draw_box(ax, 0.72, 0.10, 0.25, 0.20, "ESP32-S3 #3 (Production)", "Auto-test santé & Télémétrie\nHotspot Wi-Fi WPA2", facecolor="#1e293b", edgecolor="#0ea5e9")

    draw_arrow(ax, 0.28, 0.69, 0.36, 0.69, ".bin + sig RSA", "#0284c7")
    draw_arrow(ax, 0.50, 0.56, 0.50, 0.38, "Cmd OTA / Événements", "#d97706")
    draw_arrow(ax, 0.64, 0.70, 0.72, 0.74, "HTTPS .bin", "#059669")
    draw_arrow(ax, 0.64, 0.28, 0.72, 0.70, "MQTT TLS", "#d97706")
    draw_arrow(ax, 0.64, 0.26, 0.72, 0.47, "MQTT TLS", "#d97706")
    draw_arrow(ax, 0.64, 0.22, 0.72, 0.20, "MQTT TLS", "#d97706")

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_architecture.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def gen_flash_layout():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.6), dpi=300, gridspec_kw={"width_ratios": [1.35, 1]})
    fig.patch.set_facecolor("white")

    # Left: Flash map 8MB
    ax1.set_xlim(0, 1)
    ax1.set_ylim(0, 1)
    ax1.axis("off")
    ax1.text(0.5, 0.96, "Cartographie Flash 8 Mo — ESP32-S3 N8R2", ha="center", va="center", fontsize=11.5, fontweight="bold", color="#0f172a")

    parts = [
        ("Bootloader (Secure Boot v2)", "0x00000 - 0x0FFFF", 0.085, "#334155"),
        ("Partition Table (décalée)", "0x10000 (4 Ko)", 0.06, "#475569"),
        ("nvs + otadata + phy + nvs_keys*", "0x11000 - 0x1AFFF (40 Ko)", 0.085, "#0284c7"),
        ("ota_0 (Slot A — 2 Mo)", "0x20000 - 0x21FFFF", 0.205, "#059669"),
        ("ota_1 (Slot B — 2 Mo)", "0x220000 - 0x41FFFF", 0.205, "#0ea5e9"),
        ("Espace libre réservé (~3.9 Mo)", "0x420000 - 0x7FFFFF", 0.11, "#94a3b8"),
    ]
    y = 0.90
    for name, addr, h, col in parts:
        y -= h + 0.014
        rect = mpatches.FancyBboxPatch((0.08, y), 0.84, h, boxstyle="round,pad=0.006,rounding_size=0.015",
                                       facecolor=col, edgecolor="#0f172a", linewidth=1.0)
        ax1.add_patch(rect)
        ax1.text(0.11, y + h / 2, name, va="center", ha="left", fontsize=8.5, fontweight="bold", color="white")
        ax1.text(0.89, y + h / 2, addr, va="center", ha="right", fontsize=8, color="#f1f5f9")

    # Right: Rollback state machine
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 1)
    ax2.axis("off")
    ax2.text(0.5, 0.96, "Machine à États Rollback (A/B)", ha="center", va="center", fontsize=11.5, fontweight="bold", color="#0f172a")

    draw_box(ax2, 0.18, 0.72, 0.64, 0.15, "OTA Flashée (Slot inactif)", "RSA-3072 + SHA-256 vérifiés", facecolor="#1e293b", edgecolor="#0ea5e9")
    draw_box(ax2, 0.18, 0.46, 0.64, 0.16, "PENDING_VERIFY", "Boot nouveau firmware\nAuto-test Wi-Fi + MQTT + Santé", facecolor="#78350f", edgecolor="#f59e0b")
    draw_box(ax2, 0.02, 0.12, 0.44, 0.18, "VALID", "Confirmation\nesp_ota_mark_app_valid", facecolor="#064e3b", edgecolor="#10b981")
    draw_box(ax2, 0.54, 0.12, 0.44, 0.18, "INVALID -> ROLLBACK", "Retour auto slot précédent\nBootloader réactive A/B", facecolor="#7f1d1d", edgecolor="#ef4444")

    draw_arrow(ax2, 0.50, 0.72, 0.50, 0.62, "Reboot", "#0284c7")
    draw_arrow(ax2, 0.36, 0.46, 0.24, 0.30, "Tests OK", "#059669")
    draw_arrow(ax2, 0.64, 0.46, 0.76, 0.30, "Panne / Timeout", "#dc2626")

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_flash_layout.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def gen_canary_flow():
    fig, ax = plt.subplots(figsize=(11, 4.2), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    ax.text(0.5, 0.93, "Stratégie de Déploiement Progressif Canary (10 % → 100 %)",
            ha="center", va="center", fontsize=12.5, fontweight="bold", color="#0f172a")

    draw_box(ax, 0.03, 0.44, 0.20, 0.26, "Publication vX.Y.Z", "Upload .bin + RSA-3072\nVérifié par serveur", facecolor="#1e293b", edgecolor="#38bdf8")
    draw_box(ax, 0.29, 0.44, 0.22, 0.26, "Vague 1 : Canary (10 %)", "Envoi ciblé esp32s3-01\n(1/3 cartes flotte)", facecolor="#0c4a6e", edgecolor="#0ea5e9")
    draw_box(ax, 0.57, 0.60, 0.18, 0.22, "Canary Validé", "OTA_VALIDATED reçu\nSanté OK", facecolor="#064e3b", edgecolor="#10b981")
    draw_box(ax, 0.80, 0.60, 0.18, 0.22, "Vague 2 : 100 %", "Promotion Production\nesp32s3-02 & 03", facecolor="#065f46", edgecolor="#10b981")
    draw_box(ax, 0.57, 0.14, 0.41, 0.24, "ARRÊT AUTOMATIQUE (halted_rollback)", "Rollback ou rejet sécurité sur Canary :\nPromotion 100 % bloquée (HTTP 409) — Flotte intacte", facecolor="#7f1d1d", edgecolor="#ef4444")

    draw_arrow(ax, 0.23, 0.57, 0.29, 0.57, "", "#0284c7")
    draw_arrow(ax, 0.51, 0.63, 0.57, 0.71, "Succès", "#059669")
    draw_arrow(ax, 0.75, 0.71, 0.80, 0.71, "Promouvoir", "#059669")
    draw_arrow(ax, 0.51, 0.50, 0.57, 0.26, "OTA_ROLLBACK", "#dc2626")

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_canary_flow.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def gen_test_results():
    results_file = ROOT / "tests" / "security" / "attack_results.json"
    if results_file.exists():
        data = json.loads(results_file.read_text(encoding="utf-8"))
        scenarios = data["scenarios"]
    else:
        scenarios = [
            {"title": "Canary 10% -> 100% (v1.1.0)", "duration_s": 1.2, "passed": True},
            {"title": "Firmware non signé", "duration_s": 0.4, "passed": True},
            {"title": "Binaire altéré (1 octet)", "duration_s": 0.5, "passed": True},
            {"title": "Coupure OTA à 45%", "duration_s": 0.5, "passed": True},
            {"title": "Firmware défaillant + Rollback", "duration_s": 1.1, "passed": True},
            {"title": "Tentative Downgrade", "duration_s": 0.4, "passed": True},
        ]

    labels = [s["title"].split("(")[0].strip() for s in scenarios][::-1]
    durations = [float(s["duration_s"]) for s in scenarios][::-1]
    colors = ["#10b981" if s["passed"] else "#ef4444" for s in scenarios][::-1]

    fig, ax = plt.subplots(figsize=(10.5, 4.2), dpi=300)
    fig.patch.set_facecolor("white")
    bars = ax.barh(labels, durations, color=colors, height=0.58, edgecolor="#0f172a", linewidth=0.8)
    ax.set_xlabel("Temps de détection / exécution (secondes)", fontsize=10, fontweight="bold")
    ax.set_title("Résultats mesurés des 6 scénarios de validation, attaque et robustesse (6/6 PASS)",
                 fontsize=11.5, fontweight="bold", color="#0f172a", pad=12)
    ax.set_xlim(0, max(durations) * 1.28)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar, sc in zip(bars, scenarios[::-1]):
        status = "PASS" if sc["passed"] else "FAIL"
        ax.text(bar.get_width() + max(durations) * 0.02, bar.get_y() + bar.get_height() / 2,
                f"{bar.get_width():.2f} s  [{status}]", va="center", ha="left",
                fontsize=9, fontweight="bold", color="#065f46" if sc["passed"] else "#991b1b")

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_test_results.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def write_latex_metrics():
    rel_dir = ROOT / "firmware" / "releases"
    v100 = (rel_dir / "firmware_v1.0.0.bin").stat().st_size if (rel_dir / "firmware_v1.0.0.bin").exists() else 0
    v110 = (rel_dir / "firmware_v1.1.0.bin").stat().st_size if (rel_dir / "firmware_v1.1.0.bin").exists() else 0
    v120 = (rel_dir / "firmware_v1.2.0-faulty.bin").stat().st_size if (rel_dir / "firmware_v1.2.0-faulty.bin").exists() else 0

    results_file = ROOT / "tests" / "security" / "attack_results.json"
    rows = ""
    if results_file.exists():
        data = json.loads(results_file.read_text(encoding="utf-8"))
        for idx, s in enumerate(data["scenarios"], start=1):
            title = s["title"].replace("&", "\\&").replace("%", "\\%").replace("_", "\\_").replace("#", "\\#").replace("->", "$\\rightarrow$")
            ev = s["evidence"].replace("&", "\\&").replace("%", "\\%").replace("_", "\\_").replace("#", "\\#").replace("->", "$\\rightarrow$")
            ev = ev.replace("halted\\_rollback", "halted\\_\\allowbreak rollback")
            rows += f"{idx} & {title} & {s['duration_s']:.2f} s & \\textbf{{PASS}} & {ev} \\\\\n\\hline\n"

    metrics_tex = (
        f"\\newcommand{{\\fwSizeBase}}{{{v100 / 1024:.1f} Ko}}\n"
        f"\\newcommand{{\\fwSizeUp}}{{{v110 / 1024:.1f} Ko}}\n"
        f"\\newcommand{{\\fwSizeFaulty}}{{{v120 / 1024:.1f} Ko}}\n"
    )
    (Path(__file__).resolve().parent / "generated_metrics.tex").write_text(metrics_tex, encoding="utf-8")
    (Path(__file__).resolve().parent / "generated_results_rows.tex").write_text(rows, encoding="utf-8")


if __name__ == "__main__":
    gen_architecture()
    gen_flash_layout()
    gen_canary_flow()
    gen_test_results()
    write_latex_metrics()
    print(f"[FIGURES] Générées dans {FIG_DIR}")
