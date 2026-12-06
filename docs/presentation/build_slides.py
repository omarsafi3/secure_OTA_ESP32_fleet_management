#!/usr/bin/env python3
"""Génère la présentation PowerPoint (14 slides 16:9 en français) — Editorial Light + Dark Hero."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
OUT_PPTX = Path(__file__).resolve().parent / "Soutenance_Projet11_OTA_Securise_ESP32S3.pptx"

# Typography
FONT_DISPLAY = "Inter Display"
FONT_BODY = "Inter"
FONT_MONO = "DejaVu Sans Mono"

# Dark Hero Palette (Slides 1 & 14)
HERO_BG = RGBColor(0x0B, 0x11, 0x20)
HERO_CARD = RGBColor(0x11, 0x18, 0x27)
HERO_CARD_ALT = RGBColor(0x1E, 0x29, 0x3B)
HERO_BORDER = RGBColor(0x33, 0x41, 0x55)

# Editorial Light Palette (Slides 2–13)
CANVAS = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x0F, 0x17, 0x2A)
BODY = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x64, 0x74, 0x8B)
HAIRLINE = RGBColor(0xE2, 0xE8, 0xF0)
ZEBRA = RGBColor(0xF1, 0xF5, 0xF9)

# Semantic Accents & Soft Tints
SKY = RGBColor(0x02, 0x84, 0xC7)
SKY_BRIGHT = RGBColor(0x38, 0xBD, 0xF8)
SKY_TINT = RGBColor(0xF0, 0xF9, 0xFF)
SKY_PILL = RGBColor(0xE0, 0xF2, 0xFE)
SKY_BORDER = RGBColor(0xBA, 0xE6, 0xFD)

EMERALD = RGBColor(0x05, 0x96, 0x69)
EMERALD_BRIGHT = RGBColor(0x10, 0xB9, 0x81)
EMERALD_TINT = RGBColor(0xEC, 0xFD, 0xF5)
EMERALD_BORDER = RGBColor(0xA7, 0xF3, 0xD0)

AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_BRIGHT = RGBColor(0xF5, 0x9E, 0x0B)
AMBER_TINT = RGBColor(0xFF, 0xFB, 0xEB)
AMBER_BORDER = RGBColor(0xFD, 0xE6, 0x8A)

ROSE = RGBColor(0xE1, 0x1D, 0x48)
ROSE_BRIGHT = RGBColor(0xF4, 0x3F, 0x5E)
ROSE_TINT = RGBColor(0xFF, 0xF1, 0xF2)
ROSE_BORDER = RGBColor(0xFE, 0xCD, 0xD3)

SLATE_TINT = RGBColor(0xF1, 0xF5, 0xF9)
SLATE_BORDER = RGBColor(0xCB, 0xD5, 0xE1)

BLUE_LED = RGBColor(0x25, 0x63, 0xEB)


def _kb(path: Path, fallback: str = "945.0 Ko") -> str:
    return f"{path.stat().st_size / 1024:.1f} Ko" if path.exists() else fallback


def load_metrics() -> dict:
    rel_dir = ROOT / "firmware" / "releases"
    return {
        "v100_kb": _kb(rel_dir / "firmware_v1.0.0.bin", "944.0 Ko"),
        "v132_kb": _kb(rel_dir / "firmware_v1.32.0.bin", "944.5 Ko"),
        "v133_kb": _kb(rel_dir / "firmware_v1.33.0.bin", "944.5 Ko"),
        "v134_kb": _kb(rel_dir / "firmware_v1.34.0-faulty.bin", "944.3 Ko"),
        "v135_kb": _kb(rel_dir / "firmware_v1.35.0.bin", "944.5 Ko"),
    }


def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def _no_shadow(shp) -> None:
    shp.shadow.inherit = False


def add_round_rect(slide, x: float, y: float, w: float, h: float,
                   fill_color: RGBColor, border_color: RGBColor | None = None,
                   border_pt: float = 1.0, radius: float = 0.04):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = radius
    _no_shadow(shp)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if border_color is not None:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    return shp


def add_rect(slide, x: float, y: float, w: float, h: float, fill_color: RGBColor, border_color: RGBColor | None = None, border_pt: float = 0.75):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_shadow(shp)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if border_color is not None:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    return shp


def add_pill(slide, x: float, y: float, w: float, h: float, text: str,
             fill_color: RGBColor, text_color: RGBColor, border_color: RGBColor | None = None,
             font_name: str = FONT_BODY, font_pt: float = 9.5, bold: bool = True, align=PP_ALIGN.CENTER):
    shp = add_round_rect(slide, x, y, w, h, fill_color, border_color, border_pt=0.75, radius=0.5)
    tf = shp.text_frame
    tf.word_wrap = False
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.font.name = font_name
    p.font.size = Pt(font_pt)
    p.font.bold = bold
    p.font.color.rgb = text_color
    return shp


def add_text(slide, x: float, y: float, w: float, h: float, text: str,
             font_name: str = FONT_BODY, font_pt: float = 12, bold: bool = False,
             color: RGBColor = BODY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0)
    tf.margin_right = Inches(0)
    tf.margin_top = Inches(0)
    tf.margin_bottom = Inches(0)
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.font.name = font_name
    p.font.size = Pt(font_pt)
    p.font.bold = bold
    p.font.color.rgb = color
    return tb


def add_arrow(slide, x1: float, y1: float, x2: float, y2: float, color: RGBColor = SKY, width_pt: float = 2.0):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(width_pt)
    # Use clean small arrowhead via triangle at tip if horizontal/vertical
    if abs(y2 - y1) < 0.02 and x2 > x1:
        tri = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Inches(x2 - 0.11), Inches(y2 - 0.065), Inches(0.13), Inches(0.13))
        tri.rotation = 90
        tri.fill.solid()
        tri.fill.fore_color.rgb = color
        tri.line.fill.background()
    elif abs(x2 - x1) < 0.02 and y2 > y1:
        tri = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Inches(x2 - 0.065), Inches(y2 - 0.11), Inches(0.13), Inches(0.13))
        tri.rotation = 180
        tri.fill.solid()
        tri.fill.fore_color.rgb = color
        tri.line.fill.background()


def add_header(slide, title: str, tag: str, page_num: int, subtitle_pill: str | None = None) -> None:
    set_bg(slide, CANVAS)
    # Top tag pill
    add_pill(slide, 0.65, 0.34, 2.05, 0.28, tag, SKY_PILL, SKY, border_color=SKY_BORDER, font_pt=9.0)
    if subtitle_pill:
        add_pill(slide, 9.65, 0.34, 3.03, 0.28, subtitle_pill, SLATE_TINT, BODY, border_color=SLATE_BORDER, font_pt=9.0, bold=False)

    # Display title
    add_text(slide, 0.65, 0.68, 12.03, 0.46, title, font_name=FONT_DISPLAY, font_pt=22.5, bold=True, color=INK)

    # Hairline divider
    add_rect(slide, 0.65, 1.22, 12.03, 0.015, HAIRLINE)

    # Clean footer
    add_rect(slide, 0.65, 6.98, 12.03, 0.012, HAIRLINE)
    add_text(slide, 0.65, 7.06, 9.6, 0.28,
             "ISIMS • Projet 11 — OTA Sécurisée & Gestion d'une Flotte d'Objets (ESP32-S3 N8R2)",
             font_name=FONT_BODY, font_pt=9.5, color=MUTED)
    add_pill(slide, 11.78, 7.04, 0.90, 0.28, f"{page_num:02d} / 14", SLATE_TINT, INK, border_color=SLATE_BORDER, font_name=FONT_MONO, font_pt=9.0)


def add_editorial_card(slide, x: float, y: float, w: float, h: float, title: str, bullets: list[tuple[str, str] | str],
                       accent: RGBColor = SKY, bg: RGBColor = WHITE, border: RGBColor = HAIRLINE,
                       badge_text: str | None = None, body_pt: float = 12.5, space_after: float = 6.0):
    add_round_rect(slide, x, y, w, h, bg, border, border_pt=1.0, radius=0.03)

    title_x = x + 0.24
    title_y = y + 0.20
    if badge_text:
        add_pill(slide, x + 0.24, y + 0.20, 0.40, 0.34, badge_text, accent, WHITE, font_name=FONT_MONO, font_pt=10.5)
        title_x = x + 0.74
        title_y = y + 0.22
    else:
        # Clean inset top accent pill bar (never pokes outside rounded corners)
        add_round_rect(slide, x + 0.24, y + 0.18, 0.54, 0.06, accent, radius=0.5)
        title_y = y + 0.34

    add_text(slide, title_x, title_y, w - (title_x - x) - 0.22, 0.38, title,
             font_name=FONT_DISPLAY, font_pt=15.0, bold=True, color=INK)

    body_top = title_y + 0.42
    tb = slide.shapes.add_textbox(Inches(x + 0.24), Inches(body_top), Inches(w - 0.46), Inches(h - (body_top - y) - 0.16))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0)
    tf.margin_right = Inches(0)
    tf.margin_top = Inches(0)
    tf.margin_bottom = Inches(0)

    for idx, item in enumerate(bullets):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
        if isinstance(item, tuple):
            lead, rest = item
            r0 = p.add_run()
            r0.text = "▪  "
            r0.font.name = FONT_BODY
            r0.font.size = Pt(body_pt)
            r0.font.bold = True
            r0.font.color.rgb = accent
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT_BODY
            r1.font.size = Pt(body_pt)
            r1.font.bold = True
            r1.font.color.rgb = INK
            r2 = p.add_run()
            r2.text = rest
            r2.font.name = FONT_BODY
            r2.font.size = Pt(body_pt)
            r2.font.color.rgb = BODY
        else:
            r0 = p.add_run()
            r0.text = "▪  "
            r0.font.name = FONT_BODY
            r0.font.size = Pt(body_pt)
            r0.font.bold = True
            r0.font.color.rgb = accent
            r1 = p.add_run()
            r1.text = item
            r1.font.name = FONT_BODY
            r1.font.size = Pt(body_pt)
            r1.font.color.rgb = BODY


def add_kpi_card(slide, x: float, y: float, w: float, h: float, value: str, label: str, sub: str,
                 accent: RGBColor = SKY, tint: RGBColor = WHITE, border: RGBColor = HAIRLINE):
    add_round_rect(slide, x, y, w, h, tint, border, border_pt=1.0, radius=0.05)
    add_round_rect(slide, x + 0.20, y + 0.16, 0.44, 0.055, accent, radius=0.5)
    add_text(slide, x + 0.20, y + 0.28, w - 0.36, 0.42, value, font_name=FONT_DISPLAY, font_pt=21.0, bold=True, color=accent)
    add_text(slide, x + 0.20, y + 0.72, w - 0.36, 0.26, label, font_name=FONT_BODY, font_pt=11.0, bold=True, color=INK)
    add_text(slide, x + 0.20, y + 0.96, w - 0.36, 0.26, sub, font_name=FONT_BODY, font_pt=9.5, color=MUTED)


def add_picture_fit(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float,
                    bezel_fill: RGBColor | None = WHITE, bezel_border: RGBColor | None = HAIRLINE, pad: float = 0.08):
    with Image.open(img_path) as im:
        iw, ih = im.size
    inner_w = max_w - 2 * pad
    inner_h = max_h - 2 * pad
    scale = min(inner_w / iw, inner_h / ih)
    disp_w = iw * scale
    disp_h = ih * scale
    px = x + (max_w - disp_w) / 2
    py = y + (max_h - disp_h) / 2
    if bezel_fill is not None:
        add_round_rect(slide, x, y, max_w, max_h, bezel_fill, bezel_border, border_pt=1.0, radius=0.03)
    slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(disp_w))


def add_styled_table(slide, x: float, y: float, w: float, h: float, headers: list[str], rows: list[list[str]],
                     col_widths: list[float], font_pt: float = 10.5, mono_cols: tuple[int, ...] = ()):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    table = shape.table
    for i, cw in enumerate(col_widths):
        table.columns[i].width = Inches(cw)

    for j, h_text in enumerate(headers):
        cell = table.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.12)
        cell.margin_right = Inches(0.10)
        p = cell.text_frame.paragraphs[0]
        p.text = h_text
        p.font.name = FONT_BODY
        p.font.size = Pt(font_pt + 0.5)
        p.font.bold = True
        p.font.color.rgb = WHITE

    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = WHITE if i % 2 == 0 else ZEBRA
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.12)
            cell.margin_right = Inches(0.10)
            p = cell.text_frame.paragraphs[0]
            p.text = val
            is_status = val in ("PASS", "BLOQUÉ", "VALIDÉ", "PROTÉGÉ")
            p.font.name = FONT_MONO if (j in mono_cols or is_status) else FONT_BODY
            p.font.size = Pt(font_pt - 0.5 if j in mono_cols else font_pt)
            if is_status:
                p.font.bold = True
                p.font.color.rgb = EMERALD
                p.alignment = PP_ALIGN.CENTER
            else:
                p.font.bold = (j == 0)
                p.font.color.rgb = INK if j == 0 else BODY


def build() -> None:
    m = load_metrics()
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1 — DARK HERO COVER
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, HERO_BG)
    # Subtle top glow accent bar + decorative ambient frames on right
    add_rect(s1, 0, 0, 13.333, 0.06, SKY_BRIGHT)
    add_pill(s1, 0.70, 0.55, 3.85, 0.34, "ISIMS • MODULE INTERNET DES OBJETS", HERO_CARD_ALT, SKY_BRIGHT, border_color=HERO_BORDER, font_pt=10.0)

    add_text(s1, 0.70, 1.15, 6.75, 1.55,
             "Mise à jour OTA sécurisée &\ngestion d'une flotte ESP32-S3",
             font_name=FONT_DISPLAY, font_pt=32.0, bold=True, color=WHITE)

    add_text(s1, 0.70, 2.75, 6.75, 0.55,
             "RSA-3072  •  MQTT TLS & HTTPS  •  Dual-Slot A/B  •  Canary 10 % → 100 %  •  Jumeau 3D",
             font_name=FONT_BODY, font_pt=13.5, bold=True, color=EMERALD_BRIGHT)

    # Quick Hero Stat Pills
    add_pill(s1, 0.70, 3.48, 2.05, 0.38, "3× ESP32-S3 N8R2", HERO_CARD_ALT, WHITE, border_color=HERO_BORDER, font_pt=10.5)
    add_pill(s1, 2.88, 3.48, 2.15, 0.38, "Zero-Trust RSA-3072", HERO_CARD_ALT, SKY_BRIGHT, border_color=HERO_BORDER, font_pt=10.5)
    add_pill(s1, 5.16, 3.48, 2.05, 0.38, "6/6 Attaques PASS", HERO_CARD_ALT, EMERALD_BRIGHT, border_color=HERO_BORDER, font_pt=10.5)

    # Dark Slate Metadata Card
    add_round_rect(s1, 0.70, 4.18, 6.55, 2.65, HERO_CARD, HERO_BORDER, border_pt=1.0, radius=0.04)
    meta_rows = [
        ("Équipe", "Anas Kammoun  •  Omar Safi  •  Mohamed Yassine Maalej"),
        ("Encadrante", "Prof. Lamia Fourati Chaari"),
        ("Architecture", "ESP-IDF v5.3.2 (C)  +  FastAPI HTTPS  +  Mosquitto TLS"),
        ("Soutenance", "ISIMS — Décembre 2026"),
    ]
    for idx, (k, v) in enumerate(meta_rows):
        ry = 4.42 + idx * 0.56
        add_text(s1, 0.98, ry, 1.45, 0.34, k.upper(), font_name=FONT_MONO, font_pt=10.0, bold=True, color=SKY_BRIGHT)
        add_text(s1, 2.48, ry - 0.02, 4.55, 0.40, v, font_name=FONT_BODY, font_pt=12.5, bold=(idx == 0), color=WHITE if idx == 0 else RGBColor(0xCB, 0xD5, 0xE1))
        if idx < 3:
            add_rect(s1, 0.98, ry + 0.40, 6.00, 0.01, HERO_BORDER)

    # Right Visual Showcase: 3D Digital Twin (top) + Physical Bench (bottom)
    add_picture_fit(s1, ASSETS_DIR / "twin_3d_crop.png", 7.60, 0.60, 5.05, 2.85, bezel_fill=HERO_CARD, bezel_border=HERO_BORDER, pad=0.10)
    add_pill(s1, 7.80, 0.72, 2.55, 0.28, "Jumeau Numérique 3D Temps Réel", HERO_BG, SKY_BRIGHT, border_color=HERO_BORDER, font_pt=8.5)

    add_picture_fit(s1, ASSETS_DIR / "bench_irl_healthy.png", 7.60, 3.70, 5.05, 3.13, bezel_fill=HERO_CARD, bezel_border=HERO_BORDER, pad=0.10)
    add_pill(s1, 7.80, 3.82, 2.75, 0.28, "Banc Matériel Réel (3× ESP32-S3)", HERO_BG, EMERALD_BRIGHT, border_color=HERO_BORDER, font_pt=8.5)
    add_notes(s1, "Présentation de l'équipe ISIMS, du sujet Projet 11 (IoT DevOps) et de la démonstration matérielle réelle sur 3 ESP32-S3 N8R2.")

    # =========================================================================
    # SLIDE 2 — PROBLÉMATIQUE & OBJECTIFS
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "Contexte industriel et objectifs du projet", "01 • PROBLÉMATIQUE", 2, "Défense en profondeur & zéro briquage")

    add_kpi_card(s2, 0.65, 1.42, 2.82, 1.32, "100 % Distant", "Zéro accès physique", "Sur parc > 10 000 objets", SKY, WHITE, HAIRLINE)
    add_kpi_card(s2, 3.72, 1.42, 2.82, 1.32, "RSA-3072", "Intégrité Zero-Trust", "Rejet immédiat avant écriture Flash", EMERALD, WHITE, HAIRLINE)
    add_kpi_card(s2, 6.79, 1.42, 2.82, 1.32, "Dual-Slot A/B", "Rollback automatique", "Zéro briquage sur panne ou coupure", AMBER, WHITE, HAIRLINE)
    add_kpi_card(s2, 9.86, 1.42, 2.82, 1.32, "10 % → 100 %", "Orchestration Canary", "Validation d'un nœud pilote avant flotte", ROSE, WHITE, HAIRLINE)

    add_editorial_card(
        s2, 0.65, 2.96, 5.85, 3.82,
        "Risques d'une mise à jour OTA naïve",
        [
            ("Intrusion & spoofing :", "exécution d'un firmware malveillant non authentifié ou altéré en transit."),
            ("Briquage irréversible :", "une coupure Wi-Fi/alimentation en cours d'écriture corrompt l'image active."),
            ("Panne de flotte globale :", "diffuser un binaire bogué à 100 % des objets paralyse tout le parc."),
            ("Rétrogradation silencieuse :", "réinstallation d'une ancienne version vulnérable (downgrade)."),
        ],
        accent=ROSE, bg=ROSE_TINT, border=ROSE_BORDER, badge_text="!", body_pt=12.5, space_after=8.5
    )

    add_editorial_card(
        s2, 6.83, 2.96, 5.85, 3.82,
        "Architecture et périmètre livré de bout en bout",
        [
            ("Firmware ESP-IDF v5.3.2 (C) :", "OTA HTTPS streamée, SHA-256 + RSA-3072, LEDs GPIO4/5/6 et auto-test santé."),
            ("Serveur de flotte Docker :", "FastAPI (:8443), SQLite WAL, Mosquitto TLS (:8883) & Dashboard 3D Three.js."),
            ("Chaîne DevOps CI/CD :", "tests Python 11/11, compilation Docker, double signature et GitHub Release."),
            ("Validation matérielle réelle :", "3× ESP32-S3-DevKitC-1 physiques validés sur 6/6 scénarios d'attaque et robustesse."),
        ],
        accent=EMERALD, bg=WHITE, border=HAIRLINE, badge_text="✓", body_pt=12.5, space_after=8.5
    )
    add_notes(s2, "Expliquer les 4 risques majeurs de l'OTA IoT et comment chaque mécanisme livré y répond.")

    # =========================================================================
    # SLIDE 3 — ARCHITECTURE GLOBALE (Native Vector Diagram)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "Architecture système de bout en bout", "02 • ARCHITECTURE", 3, "Plan de contrôle TLS & Plan de données")

    # Zone 1: CI/CD
    add_editorial_card(
        s3, 0.65, 1.48, 2.95, 4.18,
        "Pipeline CI/CD",
        [
            ("Tests auto :", "pytest 11/11 (crypto, SemVer, Canary)."),
            ("Build IDF :", "conteneur officiel espressif/idf:v5.3.2."),
            ("Double sig. :", "Secure Boot v2 + manifest RSA-3072."),
            ("Publication :", "GitHub Release + upload API HTTPS."),
        ],
        accent=SKY, bg=SKY_TINT, border=SKY_BORDER, badge_text="01", body_pt=11.5, space_after=8.0
    )

    # Connector CI/CD -> Fleet Server
    add_arrow(s3, 3.62, 2.65, 4.42, 2.65, SKY, 2.2)
    add_pill(s3, 3.55, 2.22, 0.96, 0.30, ".bin + RSA", WHITE, SKY, border_color=SKY_BORDER, font_name=FONT_MONO, font_pt=8.0)

    # Zone 2: Serveur + Broker (stacked with extra breathing room for Broker bullets)
    add_editorial_card(
        s3, 4.45, 1.46, 3.35, 1.98,
        "Serveur de Flotte",
        [
            ("API & UI :", "FastAPI HTTPS (:8443) + Jumeau 3D."),
            ("Persistance :", "SQLite WAL, télémétrie & audit."),
            ("Sécurité :", "clôture auto si rollback / rejet (409)."),
        ],
        accent=EMERALD, bg=WHITE, border=EMERALD_BORDER, badge_text="02", body_pt=10.5, space_after=3.5
    )

    # Connector Serveur <-> Broker
    add_arrow(s3, 6.12, 3.45, 6.12, 3.75, AMBER, 2.0)
    add_pill(s3, 6.26, 3.47, 1.38, 0.24, "Cmd / Évents", AMBER_TINT, AMBER, border_color=AMBER_BORDER, font_name=FONT_MONO, font_pt=8.0)

    add_editorial_card(
        s3, 4.45, 3.77, 3.35, 1.92,
        "Broker MQTT TLS",
        [
            ("Transport :", "Mosquitto 2 sur TLS 1.2+ (:8883)."),
            ("Accès :", "authentification comptes + Root CA."),
            ("Flux :", "télémétrie 10 s, OTA & abort."),
        ],
        accent=AMBER, bg=AMBER_TINT, border=AMBER_BORDER, badge_text="03", body_pt=10.5, space_after=3.5
    )

    # Dual connectors -> Flotte ESP32-S3
    add_arrow(s3, 7.82, 2.15, 8.70, 2.15, EMERALD, 2.2)
    add_pill(s3, 7.78, 1.76, 1.00, 0.28, "HTTPS .bin", EMERALD_TINT, EMERALD, border_color=EMERALD_BORDER, font_name=FONT_MONO, font_pt=8.0)

    add_arrow(s3, 7.82, 4.75, 8.70, 4.75, AMBER, 2.2)
    add_pill(s3, 7.78, 4.36, 1.00, 0.28, "MQTT TLS", AMBER_TINT, AMBER, border_color=AMBER_BORDER, font_name=FONT_MONO, font_pt=8.0)

    # Zone 3: 3 Physical ESP32-S3 cards
    nodes = [
        (1.48, "esp32s3-ce12ec  •  CANARY (10 %)", "Pilote de vague • RSA-3072 + A/B Rollback • LEDs GPIO4/5/6", EMERALD, EMERALD_TINT, EMERALD_BORDER),
        (2.94, "esp32s3-d1dd30  •  PRODUCTION #1", "Promotion post-validation Canary • Auto-test santé & télémétrie", SKY, WHITE, SKY_BORDER),
        (4.40, "esp32s3-d2e5b0  •  PRODUCTION #2", "Réseau local Hotspot WPA2 (10.42.0.1) • Capteur thermique SoC", SKY, WHITE, SKY_BORDER),
    ]
    for ny, ntitle, nsub, nacc, nbg, nbdr in nodes:
        add_round_rect(s3, 8.75, ny, 3.93, 1.26, nbg, nbdr, border_pt=1.2, radius=0.05)
        add_round_rect(s3, 8.95, ny + 0.16, 0.45, 0.055, nacc, radius=0.5)
        add_text(s3, 8.95, ny + 0.28, 3.55, 0.30, ntitle, font_name=FONT_MONO, font_pt=10.5, bold=True, color=INK)
        add_text(s3, 8.95, ny + 0.62, 3.55, 0.50, nsub, font_name=FONT_BODY, font_pt=10.5, color=BODY)

    # Bottom Justification Strip
    justifs = [
        (0.65, "SDK C / ESP-IDF v5.3.2", "Contrôle bas niveau esp_ota_ops, mbedTLS & Secure Boot v2."),
        (4.75, "Séparation TLS / HTTPS", "MQTT asynchrone léger (:8883) ; binaires 1 Mo streamés en HTTPS (:8443)."),
        (8.85, "Déploiement Docker local", "Pile reproductible sur PC + Hotspot Wi-Fi sans dépendance cloud."),
    ]
    for jx, jtitle, jdesc in justifs:
        add_round_rect(s3, jx, 5.88, 3.83, 0.92, SLATE_TINT, SLATE_BORDER, border_pt=0.75, radius=0.05)
        add_text(s3, jx + 0.18, 5.98, 3.48, 0.26, jtitle, font_name=FONT_DISPLAY, font_pt=11.5, bold=True, color=INK)
        add_text(s3, jx + 0.18, 6.26, 3.48, 0.46, jdesc, font_name=FONT_BODY, font_pt=10.0, color=BODY)
    add_notes(s3, "Parcourir l'architecture vectorielle de gauche à droite : CI/CD signe, FastAPI orchestre via Mosquitto TLS et sert les binaires en HTTPS aux 3 ESP32-S3.")

    # =========================================================================
    # SLIDE 4 — MATÉRIEL & CÂBLAGE RÉEL
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "Matériel retenu & câblage réel de la flotte", "03 • MATÉRIEL", 4, "3× ESP32-S3 N8R2 • 1 Breadboard")

    # Left: Real hardware bench photo + concise BOM table
    add_picture_fit(s4, ASSETS_DIR / "bench_irl_healthy.png", 0.65, 1.42, 6.35, 2.75, bezel_fill=WHITE, bezel_border=HAIRLINE, pad=0.08)
    add_styled_table(
        s4, 0.65, 4.30, 6.35, 2.48,
        ["Composant matériel", "Qté", "Rôle & Câblage réel"],
        [
            ["ESP32-S3-DevKitC-1 N8R2", "3", "1 Canary + 2 Prod (8 Mo Flash / 2 Mo PSRAM)"],
            ["Câbles USB-C DATA", "3", "Branchement direct PC sans Hub (5 V + UART 115200 bps)"],
            ["LEDs R/B/V + 220 Ω", "9 + 9", "GPIO4/5/6 → (+) LED (-) → 220 Ω → GND (1 breadboard unique)"],
            ["Capteur thermique SoC", "Intégré", "Télémétrie température °C envoyée toutes les 10 s"],
        ],
        [2.20, 0.95, 3.20], font_pt=9.5, mono_cols=(1,)
    )

    # Right top: Discrete GPIO4/5/6 LED legend with real colored indicator dots
    add_round_rect(s4, 7.25, 1.42, 5.43, 3.55, WHITE, HAIRLINE, border_pt=1.0, radius=0.03)
    add_round_rect(s4, 7.49, 1.58, 0.54, 0.06, SKY, radius=0.5)
    add_text(s4, 7.49, 1.72, 4.95, 0.34, "Signalisation par 3 LEDs discrètes (GPIO4 / 5 / 6)", font_name=FONT_DISPLAY, font_pt=14.0, bold=True, color=INK)

    led_rows = [
        ([BLUE_LED], "Bleue seule (GPIO5)", "Démarrage Wi-Fi / MQTT TLS ou reboot PENDING_VERIFY"),
        ([EMERALD_BRIGHT], "Verte seule (GPIO6)", "Firmware validé (VALID) & carte saine en ligne"),
        ([BLUE_LED, EMERALD_BRIGHT], "Bleue + Verte (GPIO5 + GPIO6)", "Téléchargement OTA HTTPS chiffré en cours"),
        ([ROSE_BRIGHT], "Rouge clignotant 5 s (GPIO4)", "Attaque rejetée (non signé, altéré, downgrade) puis retour Vert"),
        ([ROSE_BRIGHT, BLUE_LED], "Rouge + Bleue (GPIO4 + GPIO5)", "Échec auto-test applicatif → rollback matériel déclenché"),
    ]
    for i, (dots, lbl, desc) in enumerate(led_rows):
        ry = 2.18 + i * 0.52
        for di, dot_col in enumerate(dots):
            dot = s4.shapes.add_shape(MSO_SHAPE.OVAL, Inches(7.52 + di * 0.24), Inches(ry + 0.05), Inches(0.19), Inches(0.19))
            _no_shadow(dot)
            dot.fill.solid()
            dot.fill.fore_color.rgb = dot_col
            dot.line.fill.background()
        text_x = 7.82 + (0.24 if len(dots) > 1 else 0.0)
        add_text(s4, text_x, ry - 0.01, 12.48 - text_x, 0.22, lbl, font_name=FONT_BODY, font_pt=11.0, bold=True, color=INK)
        add_text(s4, text_x, ry + 0.20, 12.48 - text_x, 0.22, desc, font_name=FONT_BODY, font_pt=9.5, color=MUTED)

    # Right bottom: eFuse Security Box
    add_editorial_card(
        s4, 7.25, 5.12, 5.43, 1.66,
        "Sécurité matérielle eFuses (préparée)",
        [
            ("Profils prêts :", "sdkconfig.defaults.secure_dev (Dev) & secure_prod (Release)."),
            ("Choix démo :", "eFuses non brûlés sur nos 3 cartes pour garder le flash USB réversible."),
        ],
        accent=AMBER, bg=AMBER_TINT, border=AMBER_BORDER, badge_text="eF", body_pt=10.5, space_after=4.0
    )
    add_notes(s4, "Présenter le montage réel sur une seule breadboard avec les 3 LEDs discrètes (GPIO4/5/6 -> LED -> 220 ohms -> GND) et les 3 câbles USB-C DATA directs.")

    # =========================================================================
    # SLIDE 5 — FLASH & ROLLBACK A/B (Native Proportional Memory Map + FSM)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "Partitionnement Flash 8 Mo & mécanisme de rollback A/B", "04 • FIRMWARE", 5, "partitions.csv • offset 0x10000")

    # Left: Flash Memory Map
    add_round_rect(s5, 0.65, 1.42, 5.65, 5.36, WHITE, HAIRLINE, border_pt=1.0, radius=0.03)
    add_text(s5, 0.90, 1.60, 5.15, 0.34, "Cartographie mémoire Flash QIO (8 Mo)", font_name=FONT_DISPLAY, font_pt=15.0, bold=True, color=INK)

    mem_blocks = [
        ("0x000000", "Bootloader (prêt Secure Boot v2)", "64 Ko", 0.52, HERO_CARD_ALT, WHITE),
        ("0x010000", "Table de partitions + nvs (0x11000, 24 Ko)", "36 Ko", 0.44, SLATE_TINT, INK),
        ("0x017000", "otadata (8 Ko) + phy_init (4 Ko) + nvs_keys (4 Ko)", "16 Ko", 0.44, AMBER_TINT, AMBER),
        ("0x020000", "ota_0 — Slot A (Actif • v1.33.0 VALID)", "2 Mo", 1.18, EMERALD_TINT, EMERALD),
        ("0x220000", "ota_1 — Slot B (Cible OTA / Rollback)", "2 Mo", 1.18, SKY_TINT, SKY),
        ("0x420000", "Espace Flash disponible (Flash QIO 8 Mo)", "3.8 Mo", 0.56, SLATE_TINT, MUTED),
    ]
    my = 2.08
    for addr, label, sz, bh, fill_c, txt_c in mem_blocks:
        add_round_rect(s5, 0.90, my, 5.15, bh, fill_c, HAIRLINE if fill_c != HERO_CARD_ALT else HERO_BORDER, border_pt=1.0, radius=0.06)
        add_text(s5, 1.05, my + (bh - 0.24) / 2, 1.05, 0.24, addr, font_name=FONT_MONO, font_pt=9.5, bold=True, color=txt_c)
        add_text(s5, 2.15, my + (bh - 0.26) / 2, 3.05, 0.26, label, font_name=FONT_BODY, font_pt=10.5, bold=True, color=txt_c if fill_c == HERO_CARD_ALT else INK)
        add_text(s5, 5.15, my + (bh - 0.24) / 2, 0.78, 0.24, sz, font_name=FONT_MONO, font_pt=9.5, bold=True, color=txt_c, align=PP_ALIGN.RIGHT)
        my += bh + 0.08

    # Right: 4-Step Boot/Rollback State Machine
    add_round_rect(s5, 6.55, 1.42, 6.13, 5.36, WHITE, HAIRLINE, border_pt=1.0, radius=0.03)
    add_text(s5, 6.80, 1.60, 5.60, 0.34, "Automate anti-briquage A/B (APP_ROLLBACK)", font_name=FONT_DISPLAY, font_pt=15.0, bold=True, color=INK)

    steps_fsm = [
        ("01", "Écriture isolée sur le slot inactif", "La partition active (Slot A) reste intacte : une coupure réseau ou électrique laisse l'objet opérationnel.", SKY, SKY_TINT, SKY_BORDER),
        ("02", "Vérification SHA-256 + RSA-3072 + SemVer", "Contrôle cryptographique en fin de flux avant esp_ota_set_boot_partition() → rejet immédiat si invalide.", SKY, WHITE, HAIRLINE),
        ("03", "Redémarrage en état transitoire PENDING_VERIFY", "Le nouveau firmware doit prouver sa connectivité Wi-Fi / MQTT TLS et sa santé mémoire/thermique (≤ 20 s).", AMBER, AMBER_TINT, AMBER_BORDER),
    ]
    sy = 2.08
    for num, stitle, sdesc, sacc, sbg, sbdr in steps_fsm:
        add_round_rect(s5, 6.80, sy, 5.63, 0.98, sbg, sbdr, border_pt=1.0, radius=0.05)
        add_pill(s5, 6.96, sy + 0.16, 0.38, 0.32, num, sacc, WHITE, font_name=FONT_MONO, font_pt=10.0)
        add_text(s5, 7.46, sy + 0.14, 4.82, 0.26, stitle, font_name=FONT_DISPLAY, font_pt=12.0, bold=True, color=INK)
        add_text(s5, 7.46, sy + 0.42, 4.82, 0.48, sdesc, font_name=FONT_BODY, font_pt=10.0, color=BODY)
        add_arrow(s5, 9.61, sy + 0.99, 9.61, sy + 1.18, sacc, 1.8)
        sy += 1.20

    # Branching outcomes at bottom right
    add_round_rect(s5, 6.80, 5.68, 2.72, 0.90, EMERALD_TINT, EMERALD_BORDER, border_pt=1.2, radius=0.05)
    add_text(s5, 6.96, 5.78, 2.40, 0.24, "✓  Auto-test OK → VALID", font_name=FONT_DISPLAY, font_pt=11.0, bold=True, color=EMERALD)
    add_text(s5, 6.96, 6.04, 2.40, 0.44, "esp_ota_mark_app_valid()\nLED Verte • Promotion autorisée", font_name=FONT_BODY, font_pt=9.5, color=BODY)

    add_round_rect(s5, 9.71, 5.68, 2.72, 0.90, ROSE_TINT, ROSE_BORDER, border_pt=1.2, radius=0.05)
    add_text(s5, 9.87, 5.78, 2.40, 0.24, "✕  Panne / Timeout → ROLLBACK", font_name=FONT_DISPLAY, font_pt=11.0, bold=True, color=ROSE)
    add_text(s5, 9.87, 6.04, 2.40, 0.44, "Bascule auto vers Slot A\nLEDs Rouge + Bleue • Arrêt Canary", font_name=FONT_BODY, font_pt=9.5, color=BODY)
    add_notes(s5, "Détailler le décalage à 0x10000 pour Secure Boot v2, les deux partitions symétriques de 2 Mo et le mécanisme PENDING_VERIFY.")

    # =========================================================================
    # SLIDE 6 — CHAÎNE DE CONFIANCE CRYPTOGRAPHIQUE (ZERO-TRUST)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "Chaîne de confiance cryptographique (Zero-Trust)", "05 • SÉCURITÉ", 6, "3 barrières indépendantes")

    pillars = [
        (
            0.65, "01", "Transport chiffré", SKY, SKY_TINT, SKY_BORDER,
            [
                ("MQTT TLS 1.2+ (:8883) :", "échanges commandes et télémétrie entièrement chiffrés."),
                ("Authentification broker :", "comptes dédiés esp32_fleet & fleet_server."),
                ("HTTPS exclusif (:8443) :", "téléchargement binaire vérifié par Root CA (ca_cert.pem)."),
                ("HTTP en clair bloqué :", "refus strict côté client esp_http_client."),
            ],
            "Bloque : écoute passive, injection réseau & MitM"
        ),
        (
            4.75, "02", "Contrôle applicatif", EMERALD, EMERALD_TINT, EMERALD_BORDER,
            [
                ("Anti-downgrade SemVer :", "rejet avant téléchargement si v_cible ≤ v_active."),
                ("Condensat SHA-256 :", "calculé en streaming durant la réception OTA."),
                ("Signature RSA-3072 :", "PKCS#1 v1.5 vérifiée via clé publique embarquée."),
                ("Rejet pré-bascule :", "blocage avant esp_ota_end() — aucun reboot inutile."),
            ],
            "Bloque : binaire non signé, altération 1 octet, downgrade"
        ),
        (
            8.85, "03", "Racine matérielle (eFuses)", AMBER, AMBER_TINT, AMBER_BORDER,
            [
                ("Secure Boot v2 (RSA-3072) :", "vérification ROM/bootloader configurée pour usine."),
                ("Flash Encryption AES-XTS :", "chiffrement Flash & nvs_keys (Wi-Fi / MQTT)."),
                ("Profils prêts :", "secure_dev & secure_prod (non brûlés sur nos 3 cartes démo)."),
                ("eFuses durcis (prod) :", "désactivation UART / JTAG & anti-rollback matériel."),
            ],
            "Bloque : dump SPI physique & exécution de code non signé"
        ),
    ]
    for px, pnum, ptitle, pacc, ptint, pbdr, pbullets, pfoot in pillars:
        add_editorial_card(s6, px, 1.44, 3.83, 4.52, ptitle, pbullets, accent=pacc, bg=WHITE, border=HAIRLINE, badge_text=pnum, body_pt=11.5, space_after=8.0)
        add_round_rect(s6, px, 6.08, 3.83, 0.70, ptint, pbdr, border_pt=1.0, radius=0.06)
        add_text(s6, px + 0.18, 6.18, 3.48, 0.48, pfoot, font_name=FONT_BODY, font_pt=10.5, bold=True, color=pacc, anchor=MSO_ANCHOR.MIDDLE)
    add_notes(s6, "Souligner la défense en profondeur : même si le serveur était compromis, l'ESP32 vérifie RSA-3072 localement grâce à sa clé publique en Flash.")

    # =========================================================================
    # SLIDE 7 — PIPELINE CI/CD GITHUB ACTIONS
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "Pipeline CI/CD automatisé & artefacts vérifiés", "06 • DEVOPS", 7, ".github/workflows/firmware-ci-cd.yml")

    jobs = [
        (0.65, "01", "Tests Python (11/11)", SKY, [
            ("Déclenchement :", "push, PR ou tag Git vX.Y.Z."),
            ("Couverture :", "crypto RSA-3072, SemVer, API & Canary."),
            ("Garde-fou :", "bloque le build si moindre régression."),
        ]),
        (4.75, "02", "Build Docker & Signature", EMERALD, [
            ("Image :", "espressif/idf:v5.3.2 reproductible."),
            ("Cible :", "esp32s3 (8 Mo Flash / 2 Mo PSRAM)."),
            ("Double sig. :", "espsecure.py + sign_firmware.py (JSON)."),
        ]),
        (8.85, "03", "GitHub Release & Flotte", AMBER, [
            ("Artefacts :", ".bin signés + manifest + SHA-256."),
            ("Distribution :", "publication auto sur GitHub Releases."),
            ("Déploiement :", "enregistrement API POST /api/firmwares."),
        ]),
    ]
    for jx, jnum, jtitle, jacc, jbul in jobs:
        add_editorial_card(s7, jx, 1.44, 3.70, 2.55, jtitle, jbul, accent=jacc, bg=WHITE, border=HAIRLINE, badge_text=jnum, body_pt=11.0, space_after=5.5)
    add_arrow(s7, 4.38, 2.70, 4.72, 2.70, SKY, 2.0)
    add_arrow(s7, 8.48, 2.70, 8.82, 2.70, EMERALD, 2.0)

    add_styled_table(
        s7, 0.65, 4.24, 12.03, 2.52,
        ["Artefact compilé (ESP-IDF v5.3.2)", "Version", "Taille réelle", "Usage validé en démonstration"],
        [
            ["firmware_v1.0.0.bin", "1.0.0", m["v100_kb"], "Base initiale & cible de test anti-downgrade SemVer"],
            ["firmware_v1.32.0.bin", "1.32.0", m["v132_kb"], "Version de départ unifiée des 3 cartes ESP32-S3"],
            ["firmware_v1.33.0.bin", "1.33.0", m["v133_kb"], "Mise à jour saine déployée Canary (10 %) puis Flotte (100 %)"],
            ["firmware_v1.34.0-faulty.bin", "1.34.0", m["v134_kb"], "Panne applicative injectée (SIMULATE_FAULT) → Rollback auto & arrêt Canary"],
            ["firmware_v1.35.0.bin", "1.35.0", m["v135_kb"], "Test d'interruption manuelle OTA à distance via MQTT"],
        ],
        [3.35, 1.15, 1.45, 6.08], font_pt=10.0, mono_cols=(0, 1, 2)
    )
    add_notes(s7, "Présenter les 3 jobs GitHub Actions (11/11 pytest, compilation Docker ESP-IDF, signature RSA-3072) et les binaires réels déployés en démonstration.")

    # =========================================================================
    # SLIDE 8 — ORCHESTRATION CANARY & SERVEUR DE FLOTTE
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "Orchestration Canary & protection de la flotte", "07 • ORCHESTRATION", 8, "FastAPI HTTPS + SQLite WAL")

    # Left: Native Vector Canary Gate Diagram
    add_round_rect(s8, 0.65, 1.42, 6.25, 5.36, WHITE, HAIRLINE, border_pt=1.0, radius=0.03)
    add_text(s8, 0.90, 1.60, 5.75, 0.34, "Machine à états du déploiement progressif", font_name=FONT_DISPLAY, font_pt=15.0, bold=True, color=INK)

    # Step 1 box
    add_round_rect(s8, 0.90, 2.08, 5.75, 0.78, SKY_TINT, SKY_BORDER, border_pt=1.0, radius=0.06)
    add_text(s8, 1.08, 2.16, 5.40, 0.24, "VAGUE 1  •  Canary 10 % (esp32s3-ce12ec uniquement)", font_name=FONT_DISPLAY, font_pt=11.5, bold=True, color=SKY)
    add_text(s8, 1.08, 2.44, 5.40, 0.28, "Les 2 cartes de production restent sur la version stable (standby).", font_name=FONT_BODY, font_pt=10.0, color=BODY)
    add_arrow(s8, 3.77, 2.88, 3.77, 3.12, SKY, 2.0)

    # Gate box
    add_round_rect(s8, 0.90, 3.14, 5.75, 0.74, AMBER_TINT, AMBER_BORDER, border_pt=1.2, radius=0.06)
    add_text(s8, 1.08, 3.22, 5.40, 0.24, "PORTE DE VALIDATION TEMPS RÉEL (MQTT TLS)", font_name=FONT_DISPLAY, font_pt=11.5, bold=True, color=AMBER)
    add_text(s8, 1.08, 3.48, 5.40, 0.28, "Surveillance des événements pendant le téléchargement et PENDING_VERIFY.", font_name=FONT_BODY, font_pt=10.0, color=BODY)

    # Branches
    add_round_rect(s8, 0.90, 4.12, 2.75, 1.38, EMERALD_TINT, EMERALD_BORDER, border_pt=1.2, radius=0.05)
    add_text(s8, 1.04, 4.22, 2.48, 0.24, "✓  OTA_VALIDATED", font_name=FONT_MONO, font_pt=10.5, bold=True, color=EMERALD)
    add_text(s8, 1.04, 4.50, 2.48, 0.88, "État → canary_passed\nPromotion 100 % débloquée vers esp32s3-d1dd30 & d2e5b0.", font_name=FONT_BODY, font_pt=10.0, color=BODY)

    add_round_rect(s8, 3.90, 4.12, 2.75, 1.38, ROSE_TINT, ROSE_BORDER, border_pt=1.2, radius=0.05)
    add_text(s8, 4.04, 4.22, 2.48, 0.24, "✕  ROLLBACK / REJET", font_name=FONT_MONO, font_pt=10.5, bold=True, color=ROSE)
    add_text(s8, 4.04, 4.50, 2.48, 0.88, "État → halted_rollback\nTéléchargement refusé (HTTP 409) & prod 100 % préservée.", font_name=FONT_BODY, font_pt=10.0, color=BODY)

    # Audit footer inside card
    add_round_rect(s8, 0.90, 5.70, 5.75, 0.88, SLATE_TINT, SLATE_BORDER, border_pt=0.75, radius=0.05)
    add_text(s8, 1.08, 5.80, 5.40, 0.24, "Audit & Télémétrie SQLite WAL", font_name=FONT_DISPLAY, font_pt=11.0, bold=True, color=INK)
    add_text(s8, 1.08, 6.06, 5.40, 0.44, "Version, slot ota_0/1, temp SoC, RSSI, heap, boots/rollbacks et clé API X-API-Key.", font_name=FONT_BODY, font_pt=10.0, color=BODY)

    # Right: Real hardware Canary dashboard screenshot + caption card
    add_picture_fit(s8, ASSETS_DIR / "dashboard_canary_real.png", 7.12, 1.42, 5.56, 3.65, bezel_fill=WHITE, bezel_border=HAIRLINE, pad=0.08)
    add_editorial_card(
        s8, 7.12, 5.24, 5.56, 1.54,
        "Interface de supervision & tests ciblés",
        [
            ("Pilotage Canary :", "sélection binaire, curseur vague & promotion."),
            ("Inspecteur nœud :", "partitions A/B et injection de 4 attaques."),
        ],
        accent=SKY, bg=SKY_TINT, border=SKY_BORDER, body_pt=10.5, space_after=4.0
    )
    add_notes(s8, "Expliquer la règle critique : les 2 cartes de production ne reçoivent jamais l'image tant que le Canary n'a pas envoyé OTA_VALIDATED ; un échec déclenche HTTP 409 et halted_rollback.")

    # =========================================================================
    # SLIDE 9 — JUMEAU NUMÉRIQUE 3D & SYNCHRONISATION TEMPS RÉEL
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "Jumeau numérique 3D (Three.js) & synchronisation temps réel", "08 • JUMEAU 3D", 9, "Synchronisation LED temps réel")

    # Top: Real synchronized rollback split showcase
    add_picture_fit(s9, ASSETS_DIR / "sync_rollback_split.png", 0.65, 1.40, 12.03, 3.30, bezel_fill=HERO_CARD, bezel_border=HERO_BORDER, pad=0.08)
    add_pill(s9, 0.85, 4.30, 6.10, 0.28, "Capturé en temps réel : rollback (LEDs Rouge + Bleue) synchronisé sur le Jumeau 3D et le banc physique", HERO_BG, WHITE, border_color=HERO_BORDER, font_pt=8.5)

    add_editorial_card(
        s9, 0.65, 4.84, 5.85, 1.98,
        "Jumeau Numérique 3D (Three.js WebGL)",
        [
            ("Modèles CAD réels :", "cartes YD-ESP32-S3 (.glb) et LEDs 5 mm auto-hébergées."),
            ("Miroir fidèle GPIO4/5/6 :", "Rouge clignotant 5 s, Bleue+Verte OTA, Rouge+Bleue rollback."),
            ("Journal HUD intégré :", "flux d'événements MQTT en incrustation directe."),
        ],
        accent=SKY, bg=WHITE, border=HAIRLINE, badge_text="3D", body_pt=10.5, space_after=3.5
    )

    add_editorial_card(
        s9, 6.83, 4.84, 5.85, 1.98,
        "Synchronisation & Inspecteur Matériel",
        [
            ("Boucle temps réel :", "MQTT TLS → FastAPI SQLite WAL → rendu WebGL (900 ms)."),
            ("Inspecteur par carte :", "slots ota_0 / ota_1, RSSI, heap et température SoC."),
            ("Banc d'attaque intégré :", "déclenchement ciblé des 4 tests Zero-Trust par carte."),
        ],
        accent=EMERALD, bg=EMERALD_TINT, border=EMERALD_BORDER, badge_text="RT", body_pt=10.5, space_after=3.5
    )
    add_notes(s9, "Montrer la capture réelle où le Jumeau Numérique 3D WebGL reproduit à l'identique l'état Rouge + Bleue (rollback) des LEDs physiques, grâce à la boucle MQTT TLS → FastAPI → Three.js.")

    # =========================================================================
    # SLIDE 10 — RÉSULTATS DE VALIDATION & PERFORMANCES
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(s10, "Résultats de validation & mesures de performance", "09 • RÉSULTATS", 10, "Tests unitaires & banc matériel réel")

    add_kpi_card(s10, 0.65, 1.40, 2.82, 1.24, "11 / 11", "Tests pytest PASS", "Crypto, API REST, Canary & abort", EMERALD, EMERALD_TINT, EMERALD_BORDER)
    add_kpi_card(s10, 3.72, 1.40, 2.82, 1.24, "6 / 6", "Scénarios Cyber & Panne", "Validés sur 3× ESP32-S3 réels", SKY, WHITE, HAIRLINE)
    add_kpi_card(s10, 6.79, 1.40, 2.82, 1.24, "< 0.3 s", "Rejet & Arrêt d'urgence", "Non signé, downgrade & abort MQTT", AMBER, WHITE, HAIRLINE)
    add_kpi_card(s10, 9.86, 1.40, 2.82, 1.24, "0", "Briquage matériel", "3× ESP32-S3 intacts après pannes", EMERALD, WHITE, HAIRLINE)

    # Native Horizontal Benchmark Bars Card
    add_round_rect(s10, 0.65, 2.82, 12.03, 3.96, WHITE, HAIRLINE, border_pt=1.0, radius=0.03)
    add_text(s10, 0.90, 2.98, 11.50, 0.32, "Comportement et temps mesurés sur la flotte physique (3× ESP32-S3 N8R2)",
             font_name=FONT_DISPLAY, font_pt=13.5, bold=True, color=INK)

    bars = [
        ("Déploiement Canary 10 % → 100 % (v1.33.0)", 28.8, "28.8 s Canary | 29.7 s Prod 2/2", EMERALD),
        ("Firmware défaillant (v1.34.0-faulty)", 27.5, "27.5 s total | Rollback + halt", AMBER),
        ("Altération binaire 1 octet (tampered)", 16.8, "16.8 s vérif RSA | 0 reboot", SKY),
        ("Coupure réseau 45 % / Abort MQTT", 0.3, "0.3 s abort | Slot actif intact", EMERALD),
        ("Injection firmware non signé (unsigned)", 0.2, "< 0.2 s rejet pré-OTA | Rouge 5 s", SKY),
        ("Rétrogradation SemVer (downgrade v1.0.0)", 0.2, "< 0.2 s blocage | Rouge 5 s", ROSE),
    ]
    max_bar_w = 4.20
    max_val = 30.0
    for idx, (lbl, val, detail, col) in enumerate(bars):
        by = 3.44 + idx * 0.54
        add_text(s10, 0.90, by + 0.04, 4.30, 0.28, lbl, font_name=FONT_BODY, font_pt=10.5, bold=True, color=INK)
        # Track background
        add_round_rect(s10, 5.25, by + 0.05, max_bar_w, 0.24, SLATE_TINT, radius=0.5)
        # Filled bar
        bw = max(0.30, (val / max_val) * max_bar_w)
        add_round_rect(s10, 5.25, by + 0.05, bw, 0.24, col, radius=0.5)
        add_text(s10, 9.55, by + 0.04, 2.36, 0.26, detail, font_name=FONT_MONO, font_pt=8.5, color=BODY)
        add_pill(s10, 11.96, by + 0.02, 0.56, 0.28, "PASS", EMERALD_TINT, EMERALD, border_color=EMERALD_BORDER, font_name=FONT_MONO, font_pt=8.0)
    add_notes(s10, "Commenter les résultats 11/11 pytest et les temps réels mesurés sur la flotte physique de 3 ESP32-S3 N8R2 (OTA Canary 28,8 s, Promotion 29,7 s, rejet pré-OTA < 0,2 s).")

    # =========================================================================
    # SLIDE 11 — MATRICE DES MENACES STRIDE
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(s11, "Matrice des menaces couvertes (STRIDE)", "10 • MENACES", 11, "Preuves cryptographiques & LEDs")

    add_styled_table(
        s11, 0.65, 1.44, 12.03, 5.28,
        ["Menace / Défaillance", "Catégorie STRIDE", "Contre-mesure implémentée", "Preuve observée & LED", "Statut"],
        [
            ["Firmware non signé", "Spoofing / Tampering", "Rejet pré-téléchargement si signature absente", "SECURITY_REJECT_UNSIGNED (Rouge 5 s)", "BLOQUÉ"],
            ["Binaire altéré (1 octet)", "Tampering", "SHA-256 + RSA-3072 PKCS#1 v1.5 + Secure Boot v2", "SECURITY_REJECT_SIGNATURE (Rouge 5 s)", "BLOQUÉ"],
            ["Écoute ou usurpation réseau", "Info Disclosure", "MQTT TLS 1.2+ (:8883) & HTTPS (:8443) + Root CA", "Chiffrement bout en bout vérifié", "PROTÉGÉ"],
            ["Coupure réseau à 45 % / Abort", "Denial of Service", "Écriture isolée slot B + arrêt OTA_ABORTED_NETWORK", "Partition active intacte (0 briquage)", "VALIDÉ"],
            ["Firmware défaillant au boot", "Availability", "PENDING_VERIFY + rollback matériel + arrêt Canary", "OTA_ROLLBACK (Rouge+Bleue) + 409", "VALIDÉ"],
            ["Rétrogradation (Downgrade)", "Elevation of Privilege", "Comparaison SemVer stricte (+ eFuses en prod)", "SECURITY_REJECT_DOWNGRADE (Rouge 5 s)", "BLOQUÉ"],
        ],
        [2.45, 1.85, 3.65, 3.03, 1.05], font_pt=10.5, mono_cols=(3, 4)
    )
    add_notes(s11, "Passer en revue les 6 menaces STRIDE testées en conditions réelles et leurs traces d'audit associées.")

    # =========================================================================
    # SLIDE 12 — SÉCURITÉ DES SECRETS & VIE PRIVÉE
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(s12, "Sécurité des secrets et protection de la vie privée", "11 • VIE PRIVÉE", 12, "Privacy-by-Design & Conformité")

    add_editorial_card(
        s12, 0.65, 1.46, 5.85, 2.55,
        "Gestion stricte des clés privées",
        [
            ("Clé RSA-3072 isolée :", "exclue du dépôt Git via .gitignore, jamais embarquée."),
            ("Signature CI/CD :", "injectée uniquement via GitHub Secrets lors des releases."),
            ("Principe asymétrique :", "seule la clé publique fw_sign_pub.pem réside en Flash."),
        ],
        accent=AMBER, bg=WHITE, border=HAIRLINE, badge_text="01", body_pt=11.5, space_after=7.0
    )

    add_editorial_card(
        s12, 6.83, 1.46, 5.85, 2.55,
        "Minimisation & pseudonymisation",
        [
            ("Identifiant matériel :", "ID dérivé des 3 derniers octets MAC (esp32s3-ce12ec)."),
            ("Données strictement IoT :", "température SoC, RSSI, heap libre, compteurs boot."),
            ("Zéro donnée personnelle :", "aucun nom, IP client externe ou géolocalisation."),
        ],
        accent=SKY, bg=SKY_TINT, border=SKY_BORDER, badge_text="02", body_pt=11.5, space_after=7.0
    )

    add_editorial_card(
        s12, 0.65, 4.24, 12.03, 2.52,
        "Confidentialité au repos, contrôle d'accès & traçabilité",
        [
            ("Profils AES-XTS (préparés) :", "sdkconfig secure_dev/prod prêts pour chiffrer les secrets Wi-Fi/MQTT stockés en NVS contre toute extraction SPI."),
            ("API d'administration sécurisée :", "authentification obligatoire par clé X-API-Key pour publier un binaire ou orchestrer un rollout."),
            ("Journal d'audit horodaté :", "traçabilité complète de chaque signature, téléchargement, alerte de sécurité et rollback en base SQLite WAL."),
        ],
        accent=EMERALD, bg=EMERALD_TINT, border=EMERALD_BORDER, badge_text="03", body_pt=12.0, space_after=7.5
    )
    add_notes(s12, "Répondre explicitement au volet 'sécurité et vie privée' exigé par le cahier des charges : séparation des clés, minimisation des données et protection NVS.")

    # =========================================================================
    # SLIDE 13 — PERSPECTIVES : DELTA OTA & PASSAGE À L'ÉCHELLE
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_header(s13, "Pour aller plus loin : Delta OTA & passage à l'échelle", "12 • PERSPECTIVES", 13, "Optimisation bande passante & 10 000+ nœuds")

    # Left: Delta OTA Card + Visual Bandwidth Bar Comparison
    add_round_rect(s13, 0.65, 1.44, 5.85, 5.34, WHITE, HAIRLINE, border_pt=1.0, radius=0.03)
    add_pill(s13, 0.89, 1.64, 0.48, 0.34, "Δ", SKY, WHITE, font_name=FONT_DISPLAY, font_pt=12.0)
    add_text(s13, 1.48, 1.66, 4.80, 0.34, "Mises à jour différentielles (Delta OTA)", font_name=FONT_DISPLAY, font_pt=15.0, bold=True, color=INK)

    delta_pts = [
        ("Principe bsdiff :", "calcul d'un patch binaire entre vN et vN+1 sur le serveur CI/CD."),
        ("Côté ESP32-S3 :", "reconstruction dans le slot inactif via esp_delta_ota."),
        ("Sécurité intacte :", "signature RSA-3072 vérifiée sur l'image complète reconstruite."),
    ]
    tb13 = s13.shapes.add_textbox(Inches(0.89), Inches(2.14), Inches(5.35), Inches(1.75))
    tf13 = tb13.text_frame
    tf13.word_wrap = True
    for i, (lead, rest) in enumerate(delta_pts):
        p = tf13.paragraphs[0] if i == 0 else tf13.add_paragraph()
        p.space_after = Pt(7)
        r0 = p.add_run(); r0.text = "▪  "; r0.font.name = FONT_BODY; r0.font.size = Pt(11.5); r0.font.bold = True; r0.font.color.rgb = SKY
        r1 = p.add_run(); r1.text = lead + " "; r1.font.name = FONT_BODY; r1.font.size = Pt(11.5); r1.font.bold = True; r1.font.color.rgb = INK
        r2 = p.add_run(); r2.text = rest; r2.font.name = FONT_BODY; r2.font.size = Pt(11.5); r2.font.color.rgb = BODY

    # Bandwidth Comparison Visual Box
    add_round_rect(s13, 0.89, 4.08, 5.37, 2.45, SKY_TINT, SKY_BORDER, border_pt=1.0, radius=0.05)
    add_text(s13, 1.08, 4.22, 5.00, 0.28, "Gain bande passante estimé (LTE-M / NB-IoT)", font_name=FONT_DISPLAY, font_pt=12.0, bold=True, color=INK)

    add_text(s13, 1.08, 4.64, 2.80, 0.24, f"OTA complète actuelle ({m['v133_kb']})", font_name=FONT_BODY, font_pt=10.5, bold=True, color=BODY)
    add_round_rect(s13, 1.08, 4.92, 4.95, 0.30, SLATE_BORDER, radius=0.5)
    add_text(s13, 5.10, 4.95, 0.85, 0.24, "100 %", font_name=FONT_MONO, font_pt=9.5, bold=True, color=INK, align=PP_ALIGN.RIGHT)

    add_text(s13, 1.08, 5.38, 3.20, 0.24, "Patch Delta OTA (~180 Ko typique)", font_name=FONT_BODY, font_pt=10.5, bold=True, color=EMERALD)
    add_round_rect(s13, 1.08, 5.66, 4.95, 0.30, WHITE, radius=0.5)
    add_round_rect(s13, 1.08, 5.66, 1.05, 0.30, EMERALD_BRIGHT, radius=0.5)
    add_pill(s13, 4.50, 5.64, 1.50, 0.32, "-60 à -85 % data", EMERALD_TINT, EMERALD, border_color=EMERALD_BORDER, font_name=FONT_MONO, font_pt=8.5)

    # Right: Industrial Scale Roadmap (4 clean step cards)
    add_round_rect(s13, 6.83, 1.44, 5.85, 5.34, WHITE, HAIRLINE, border_pt=1.0, radius=0.03)
    add_text(s13, 7.07, 1.64, 5.35, 0.34, "Passage à l'échelle industrielle (10 000+ objets)", font_name=FONT_DISPLAY, font_pt=15.0, bold=True, color=INK)

    roadmap = [
        ("01", "Authentification mutuelle mTLS", "Certificat X.509 unique par objet provisionné en usine (zéro identifiant partagé).", EMERALD),
        ("02", "Clé de signature sur HSM matériel", "La clé privée RSA-3072 ne quitte jamais le module de sécurité matériel.", AMBER),
        ("03", "Déploiement multi-vagues progressif", "Anneaux automatisés 1 % → 10 % → 50 % → 100 % avec seuils d'erreur.", SKY),
        ("04", "Observabilité Prometheus & Grafana", "Export des métriques temps réel, alertes PagerDuty et suivi SLA flotte.", EMERALD),
    ]
    for i, (rnum, rtitle, rdesc, racc) in enumerate(roadmap):
        ry = 2.16 + i * 1.12
        add_round_rect(s13, 7.07, ry, 5.37, 0.96, ZEBRA, HAIRLINE, border_pt=0.75, radius=0.05)
        add_pill(s13, 7.23, ry + 0.16, 0.40, 0.34, rnum, racc, WHITE, font_name=FONT_MONO, font_pt=10.0)
        add_text(s13, 7.75, ry + 0.14, 4.52, 0.26, rtitle, font_name=FONT_DISPLAY, font_pt=12.0, bold=True, color=INK)
        add_text(s13, 7.75, ry + 0.42, 4.52, 0.46, rdesc, font_name=FONT_BODY, font_pt=10.0, color=BODY)
    add_notes(s13, "Expliquer l'option Delta OTA pour réduire de 60 à 85 % la consommation data tout en conservant la vérification RSA-3072, et les perspectives industrielles.")

    # =========================================================================
    # SLIDE 14 — DARK HERO CONCLUSION & DÉMONSTRATION LIVE
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    set_bg(s14, HERO_BG)
    add_rect(s14, 0, 0, 13.333, 0.06, EMERALD_BRIGHT)

    add_pill(s14, 0.70, 0.55, 2.85, 0.34, "13 • BILAN & DÉMONSTRATION", HERO_CARD_ALT, EMERALD_BRIGHT, border_color=HERO_BORDER, font_pt=10.0)
    add_text(s14, 0.70, 1.08, 6.45, 0.90, "Conclusion & Démonstration", font_name=FONT_DISPLAY, font_pt=32.0, bold=True, color=WHITE)

    conclusions = [
        ("Flotte ESP32-S3 bout en bout", "3 cartes gérées en temps réel : CI/CD GitHub → FastAPI/Mosquitto TLS → OTA HTTPS."),
        ("Défense Zero-Trust vérifiée", "Signature RSA-3072 + MQTT TLS/HTTPS actifs en démo ; profils Secure Boot & AES-XTS prêts."),
        ("Zéro briquage garanti", "Partitions A/B, arrêt d'urgence MQTT, rollback PENDING_VERIFY et blocage Canary."),
        ("Validation complète", "11/11 tests pytest, 6/6 scénarios d'attaque PASS et jumeau 3D synchronisé."),
    ]
    for i, (ctitle, cdesc) in enumerate(conclusions):
        cy = 2.02 + i * 1.04
        add_round_rect(s14, 0.70, cy, 6.45, 0.88, HERO_CARD, HERO_BORDER, border_pt=1.0, radius=0.05)
        add_pill(s14, 0.88, cy + 0.20, 0.36, 0.36, "✓", EMERALD_BRIGHT, HERO_BG, font_name=FONT_BODY, font_pt=12.0)
        add_text(s14, 1.38, cy + 0.14, 5.58, 0.26, ctitle, font_name=FONT_DISPLAY, font_pt=12.5, bold=True, color=WHITE)
        add_text(s14, 1.38, cy + 0.42, 5.58, 0.38, cdesc, font_name=FONT_BODY, font_pt=10.5, color=RGBColor(0x94, 0xA3, 0xB8))

    add_text(s14, 0.70, 6.40, 6.45, 0.45, "Place à la démonstration en direct & aux questions du jury.", font_name=FONT_DISPLAY, font_pt=16.5, bold=True, color=SKY_BRIGHT)

    # Right: Live Demo Sequence Card
    add_round_rect(s14, 7.50, 1.08, 5.13, 5.72, HERO_CARD_ALT, HERO_BORDER, border_pt=1.0, radius=0.04)
    add_text(s14, 7.80, 1.32, 4.55, 0.34, "Séquence de démonstration live", font_name=FONT_DISPLAY, font_pt=16.0, bold=True, color=WHITE)
    add_text(s14, 7.80, 1.68, 4.55, 0.28, "Synchronisation Dashboard 3D + 3× ESP32-S3 physiques", font_name=FONT_BODY, font_pt=10.5, color=SKY_BRIGHT)

    demo_steps = [
        ("01", "Canary v1.33.0 → Flotte 100 %", "Transfert HTTPS (Bleue+Verte), boot (Bleue), validation (Verte) sur Canary puis Prod.", SKY_BRIGHT),
        ("02", "Arrêt d'urgence OTA par MQTT", "Interruption instantanée v1.35.0 sans altérer la partition active.", EMERALD_BRIGHT),
        ("03", "4 attaques Zero-Trust ciblées", "Non signé, 1 octet altéré, coupure 45 %, downgrade → alerte Rouge 5 s.", ROSE_BRIGHT),
        ("04", "Firmware défaillant v1.34.0-faulty", "Échec PENDING_VERIFY → LEDs Rouge + Bleue, rollback et arrêt Canary.", AMBER_BRIGHT),
    ]
    for i, (dnum, dtitle, ddesc, dacc) in enumerate(demo_steps):
        dy = 2.18 + i * 1.12
        add_round_rect(s14, 7.80, dy, 4.53, 0.94, HERO_BG, HERO_BORDER, border_pt=0.75, radius=0.05)
        add_pill(s14, 7.98, dy + 0.16, 0.38, 0.32, dnum, dacc, HERO_BG, font_name=FONT_MONO, font_pt=10.0)
        add_text(s14, 8.48, dy + 0.14, 3.68, 0.26, dtitle, font_name=FONT_DISPLAY, font_pt=11.5, bold=True, color=WHITE)
        add_text(s14, 8.48, dy + 0.42, 3.68, 0.44, ddesc, font_name=FONT_BODY, font_pt=9.5, color=RGBColor(0x94, 0xA3, 0xB8))
    add_notes(s14, "Récapituler les résultats vérifiés et dérouler la séquence de démonstration en direct face au jury.")

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"[PPTX] Présentation générée : {OUT_PPTX} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
