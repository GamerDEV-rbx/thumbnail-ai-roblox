"""Imagens de exemplo do modo demo: cores chapadas (sem gradiente), marcadas como demo."""
from __future__ import annotations

import random
from pathlib import Path

PALETTE = [
    ("#1F6F78", "#F2C14E", "#0E3B40"), ("#6C3FA0", "#F28F3B", "#2B1745"), ("#B23A48", "#FCDE9C", "#4A1520"),
    ("#2D6A4F", "#FFD166", "#10291F"), ("#1D3557", "#E63946", "#0B1626"), ("#E07A2E", "#1B1B1E", "#7A3A0B"),
    ("#3A86FF", "#FFBE0B", "#14305C"), ("#8E2C8A", "#7CF0B4", "#35103A"),
]
WORDS = ["NOVO", "UAU", "PULE", "RICO", "FUJA", "LENDA", "TOP", "VAI"]


def _font(size: int, bold: bool = True):
    from PIL import ImageFont

    for name in (("segoeuib.ttf", "arialbd.ttf") if bold else ("consola.ttf", "segoeui.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw(seed: int, w: int, h: int, label: str, variant: int = 0):
    """variant > 0 mantém a composição (mesma seed) e troca só as cores, como num teste A/B."""
    from PIL import Image, ImageDraw

    r = random.Random(seed * 7919 + 17)
    pal = r.randrange(len(PALETTE))
    bg, fg, dark = PALETTE[(pal + variant * 3) % len(PALETTE)]
    im = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(im, "RGBA")
    x0 = w * (0.55 + r.random() * 0.2)
    x1 = w * (0.35 + r.random() * 0.2)
    d.polygon([(x0, 0), (w, 0), (w, h), (x1, h)], fill=dark + "8C")
    square = abs(w - h) < 4
    cx = w * 0.5 if square else w * (0.3 + r.random() * 0.08)
    cy = h * (0.52 + r.random() * 0.06)
    rad = min(w, h) * (0.3 if square else 0.32)
    d.ellipse([cx - rad + rad * 0.08, cy - rad + rad * 0.1, cx + rad + rad * 0.08, cy + rad + rad * 0.1], fill=dark)
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=fg)
    e = rad * 0.13
    for ex in (cx - rad * 0.32, cx + rad * 0.32):
        d.ellipse([ex - e, cy - rad * 0.12 - e, ex + e, cy - rad * 0.12 + e], fill=dark)
    d.rectangle([cx - rad * 0.35, cy + rad * 0.3, cx + rad * 0.35, cy + rad * 0.42], fill=dark)
    if not square:
        word = WORDS[r.randrange(len(WORDS))]
        f = _font(int(h * 0.15))
        d.text((w * 0.68, h * 0.3), word, font=f, fill="#FFFFFF", anchor="mm", stroke_width=max(2, int(h * 0.018)), stroke_fill=dark)
    bar = max(18, int(h * 0.06))
    d.rectangle([0, h - bar, w, h], fill=(0, 0, 0, 115))
    d.text((max(8, int(w * 0.015)), h - bar / 2), label, font=_font(max(10, int(h * 0.03)), bold=False), fill="#ECEAE4", anchor="lm")
    return im


def save(seed: int, w: int, h: int, label: str, path: Path, small: bool = False, variant: int = 0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if small:
        im = draw(seed, max(64, w // 4), max(64, h // 4), "", variant)
        im.save(path, "JPEG", quality=80)
    else:
        draw(seed, w, h, label, variant).save(path, "PNG", optimize=False)
    return path
