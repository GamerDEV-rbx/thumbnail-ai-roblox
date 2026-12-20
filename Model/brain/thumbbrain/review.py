"""Review pass: objective checks at the size players see (384x216 thumbnails, 150 px icons),
plus an optional look by the vision-language model against the user's checklist and the
avoid-AI-look rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image

from .providers import Provider, extract_json

ISSUE_TEXT = {
    "dark": {"pt": "escura demais para um jogo que não é de terror", "en": "too dark for a non-horror game"},
    "flat": {"pt": "pouco contraste", "en": "low contrast"},
    "dull": {"pt": "cores pouco saturadas", "en": "dull, low-saturation colors"},
    "mono": {"pt": "pouca variedade de cor", "en": "low colorfulness"},
    "mushy": {"pt": "pouco nítida em tamanho pequeno", "en": "not crisp at small size"},
    "corner": {"pt": "o canto livre para o logo está ocupado", "en": "the corner meant for the logo is busy"},
    "icon_center": {"pt": "o sujeito do ícone não se destaca do fundo", "en": "the icon subject does not stand out"},
    "things_seen": {"pt": "a revisão visual viu menos de 3 coisas do jogo na imagem", "en": "the visual review saw fewer than 3 game activities in the image"},
    "things": {"pt": "o plano tem menos de 3 coisas que se faz no jogo (regra mínima)", "en": "the plan shows fewer than 3 things you do in the game (minimum rule)"},
}
FIXES = {
    "dark": "bright high-key lighting, clear saturated blue sky, everything well lit",
    "flat": "strong contrast between the bright subject and a darker, simpler background",
    "dull": "vivid, highly saturated colors on the subject",
    "mono": "complementary colors: a warm orange and red subject against a cool blue background",
    "mushy": "crisp sharp details and clean bold silhouettes",
    "corner": "the free top corner is completely empty open sky",
    "icon_center": "the centered subject pops from a simple contrasting background with a bright rim light",
    "things_seen": "three different player activities are clearly visible in separate zones of the frame: foreground, middle ground and background",
}


@dataclass
class Review:
    metrics: dict[str, float]
    issues: list[str] = field(default_factory=list)
    score: float = 100.0
    vlm: dict[str, Any] | None = None

    @property
    def passed(self) -> bool:
        vlm_bad = bool(self.vlm and (self.vlm.get("score", 10) < 6 or self.vlm.get("ai_defects")))
        return not self.issues and not vlm_bad

    def fix_text(self) -> str:
        parts = [FIXES[i] for i in self.issues if i in FIXES]
        if self.vlm and self.vlm.get("fix"):
            parts.append(str(self.vlm["fix"]))
        return ". ".join(parts)

    def describe(self, lang: str) -> list[str]:
        out = [ISSUE_TEXT[i].get(lang, ISSUE_TEXT[i]["en"]) for i in self.issues if i in ISSUE_TEXT]
        if self.vlm:
            for i in self.vlm.get("issues", [])[:3]:
                out.append(str(i))
        return out

    def as_dict(self) -> dict[str, Any]:
        return {"metrics": self.metrics, "issues": self.issues, "score": round(self.score, 1), "vlm": self.vlm,
                "passed": self.passed}


def _corner_box(corner: str, w: int, h: int) -> tuple[int, int, int, int]:
    cw, ch = int(w * 0.22), int(h * 0.26)
    mx, my = int(w * 0.03), int(h * 0.04)
    if "left" in corner:
        return mx, my, mx + cw, my + ch
    return w - mx - cw, my, w - mx, my + ch


def compute_metrics(img: Image.Image, mode: str, corner: str | None) -> dict[str, float]:
    size = (384, 216) if mode == "thumbnail" else (150, 150)
    small = img.convert("RGB").resize(size, Image.LANCZOS)
    a = np.asarray(small).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    mx, mn = a.max(axis=2), a.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    rg, yb = r - g, 0.5 * (r + g) - b
    colorfulness = float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))
    lap = np.abs(4 * luma[1:-1, 1:-1] - luma[:-2, 1:-1] - luma[2:, 1:-1] - luma[1:-1, :-2] - luma[1:-1, 2:])
    m = {
        "luma_mean": float(luma.mean()),
        "luma_std": float(luma.std()),
        "saturation": float(sat.mean()),
        "colorfulness": colorfulness,
        "detail": float(lap.mean()),
    }
    h, w = luma.shape
    if mode == "thumbnail" and corner:
        x0, y0, x1, y1 = _corner_box(corner, w, h)
        patch = luma[y0:y1, x0:x1]
        lap_patch = lap[max(0, y0 - 1):max(0, y1 - 1), max(0, x0 - 1):max(0, x1 - 1)]
        m["corner_detail_ratio"] = float(lap_patch.mean() / max(m["detail"], 1e-6)) if lap_patch.size else 0.0
        m["corner_std"] = float(patch.std())
    if mode == "icon":
        cy0, cy1, cx0, cx1 = int(h * 0.25), int(h * 0.75), int(w * 0.25), int(w * 0.75)
        center = luma[cy0:cy1, cx0:cx1]
        border = np.concatenate([luma[: int(h * 0.12)].ravel(), luma[-int(h * 0.12):].ravel(),
                                 luma[:, : int(w * 0.12)].ravel(), luma[:, -int(w * 0.12):].ravel()])
        csat = sat[cy0:cy1, cx0:cx1].mean()
        bsat = np.concatenate([sat[: int(h * 0.12)].ravel(), sat[-int(h * 0.12):].ravel()]).mean()
        m["center_contrast"] = float(abs(center.mean() - border.mean()) + 60 * abs(csat - bsat))
    return {k: round(v, 3) for k, v in m.items()}


def evaluate(img: Image.Image, mode: str, cfg: dict[str, Any], corner: str | None, horror: bool) -> Review:
    m = compute_metrics(img, mode, corner)
    issues = []
    if m["luma_mean"] < (cfg.get("min_luma_horror", 45) if horror else cfg.get("min_luma", 100)):
        issues.append("dark")
    if m["luma_std"] < cfg.get("min_contrast", 42):
        issues.append("flat")
    if m["saturation"] < cfg.get("min_saturation", 0.30) and not horror:
        issues.append("dull")
    if m["colorfulness"] < cfg.get("min_colorfulness", 32) and not horror:
        issues.append("mono")
    if m["detail"] < cfg.get("min_detail", 9.0):
        issues.append("mushy")
    if "corner_detail_ratio" in m and m["corner_detail_ratio"] > cfg.get("corner_calm_ratio", 0.9):
        issues.append("corner")
    if "center_contrast" in m and m["center_contrast"] < cfg.get("icon_min_center_contrast", 18):
        issues.append("icon_center")
    score = max(0.0, 100.0 - 15.0 * len(issues))
    return Review(metrics=m, issues=issues, score=score)


REVIEW_SYSTEM = """You review Roblox game thumbnails and icons before they go live. The first image is the result at full size, the second is how players see it on the Roblox home page ({small}).
Check, strictly:
1. Readable at small size: in one second you can tell who does what.
2. At least three different things the player does in the game are visible{things_line}.
3. It looks like a polished Roblox render, not generic AI art. AI defects to catch: {ai_rules}
4. No unwanted text, letters, numbers, logos or watermarks (unless the request asked for text).
5. One clear subject; the free top corner is empty.
Answer with one JSON object only:
{{"score": 1-10, "readable_small": true/false, "things_visible": ["..."], "ai_defects": ["..."], "unwanted_text": true/false, "issues": ["short issue in {lang_name}"], "fix": "one short English instruction to fix the worst problem, or empty"}}"""

LANG_NAME = {"pt": "Portuguese", "en": "English", "es": "Spanish"}


def vlm_review(provider: Provider, img: Image.Image, mode: str, things: list[str], ai_rules: str,
               lang: str) -> dict[str, Any] | None:
    small_size = (384, 216) if mode == "thumbnail" else (150, 150)
    small = img.convert("RGB").resize(small_size, Image.LANCZOS)
    things_line = f" (expected: {', '.join(things)})" if things else ""
    system = REVIEW_SYSTEM.format(small=f"{small_size[0]}x{small_size[1]}", things_line=things_line,
                                  ai_rules=ai_rules or "extra or merged fingers and limbs, melted faces, warped "
                                  "geometry, gibberish symbols, waxy over-smoothed surfaces, inconsistent lighting",
                                  lang_name=LANG_NAME.get(lang, "English"))
    text = provider.chat(system, [{"role": "user", "content": "Review this image. JSON only."}],
                         images=[img, small.resize((small_size[0] * 2, small_size[1] * 2), Image.NEAREST)],
                         max_tokens=400, task="review")
    data = extract_json(text)
    if not data:
        return None
    try:
        data["score"] = float(data.get("score", 5))
    except (TypeError, ValueError):
        data["score"] = 5.0
    if not isinstance(data.get("ai_defects"), list):
        data["ai_defects"] = []
    if not isinstance(data.get("issues"), list):
        data["issues"] = []
    return data
