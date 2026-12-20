"""Shared helpers for the reference library (contract 1 of ARCHITECTURE.md).

Paths, the per-image record format, hashing, visual measurements and the
index.jsonl writer. Used by collect_top.py, add_reference.py, build_index.py
and by the Studio app (import this module, call its functions).
"""

from __future__ import annotations

import colorsys
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

REFERENCES_DIR = Path(__file__).resolve().parent.parent
LIBRARY_DIR = REFERENCES_DIR / "library"
INBOX_DIR = REFERENCES_DIR / "inbox"
RULES_DIR = REFERENCES_DIR / "rules"
RESEARCH_DIR = REFERENCES_DIR / "research"
DATA_DIR = RESEARCH_DIR / "data"
INDEX_PATH = REFERENCES_DIR / "index.jsonl"

KINDS = ("thumbnail", "icon", "character")
KIND_DIRS = {"thumbnail": LIBRARY_DIR / "thumbnails", "icon": LIBRARY_DIR / "icons",
             "character": LIBRARY_DIR / "characters"}
TIERS = ("alto", "medio", "baixo", "user")
SOURCES = ("roblox-top", "roblox-low", "user", "ai-negative", "studio-render", "roblox-official")
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tga"}

# Fields every record must have (contract 1). Extra fields are allowed.
REQUIRED_FIELDS = ("id", "kind", "path", "width", "height", "source", "game", "metrics",
                   "tier", "caption", "tags", "notes", "added")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def rel_path(path: Path) -> str:
    """Path relative to References\\, with forward slashes (as stored in records)."""
    return Path(path).resolve().relative_to(REFERENCES_DIR).as_posix()


def abs_path(record_path: str) -> Path:
    return REFERENCES_DIR / Path(record_path)


# --------------------------------------------------------------------------- hashing

def pixel_sha256(img: Image.Image) -> str:
    """Hash of the decoded pixels: the same picture saved as PNG or JPG-lossless matches."""
    rgba = img.convert("RGBA")
    h = hashlib.sha256()
    h.update(f"{rgba.width}x{rgba.height}".encode())
    h.update(rgba.tobytes())
    return h.hexdigest()


def dhash(img: Image.Image, size: int = 8) -> str:
    """64-bit difference hash, for near-duplicate detection (hex string)."""
    gray = ImageOps.grayscale(img.convert("RGB")).resize((size + 1, size), Image.Resampling.LANCZOS)
    px = list(gray.getdata())
    bits = 0
    for row in range(size):
        for col in range(size):
            left = px[row * (size + 1) + col]
            right = px[row * (size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return f"{bits:016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


# --------------------------------------------------------------------------- screenshot cleanup

def clean_screenshot(img: Image.Image, *, tolerance: int = 24, max_trim: float = 0.06,
                     corner_inset: float = 0.012) -> tuple[Image.Image, dict]:
    """Remove the web-page border around a screenshot of a thumbnail.

    1. Trims rows/columns that match the top-left corner colour (page background),
       at most max_trim of each side.
    2. If something was trimmed, shaves corner_inset more on every side so rounded
       corners of the page card disappear.
    3. If the result is close to 16:9 (1.6 to 1.95), centre-crops it to exactly 16:9.
    Returns (image, info) where info says what was done.
    """
    from PIL import ImageChops
    rgb = img.convert("RGB")
    w, h = rgb.size
    info = {"trimmed": [0, 0, 0, 0], "inset": 0, "cropped_to_16x9": False}
    corner = rgb.getpixel((0, 0))
    diff = ImageChops.difference(rgb, Image.new("RGB", rgb.size, corner)).convert("L")
    bbox = diff.point(lambda v: 255 if v > tolerance else 0).getbbox()
    box = [0, 0, w, h]
    if bbox:
        l, t, r, b = bbox
        trims = [l, t, w - r, h - b]
        limits = [int(w * max_trim), int(h * max_trim)] * 2
        if max(trims) > 3 and all(trims[i] <= limits[i] for i in range(4)):
            box = [l, t, r, b]
            info["trimmed"] = trims
            inset = int(round(min(r - l, b - t) * corner_inset))
            box = [box[0] + inset, box[1] + inset, box[2] - inset, box[3] - inset]
            info["inset"] = inset
    out = img.crop(tuple(box)) if box != [0, 0, w, h] else img
    ratio = out.width / out.height
    if 1.6 <= ratio <= 1.95 and abs(ratio - 16 / 9) > 0.002:
        if ratio > 16 / 9:
            nw = int(round(out.height * 16 / 9))
            x0 = (out.width - nw) // 2
            out = out.crop((x0, 0, x0 + nw, out.height))
        else:
            nh = int(round(out.width * 9 / 16))
            y0 = (out.height - nh) // 2
            out = out.crop((0, y0, out.width, y0 + nh))
        info["cropped_to_16x9"] = True
    return out, info


# --------------------------------------------------------------------------- visual measurements

_HUE_NAMES = (  # (upper bound in degrees, name in Portuguese)
    (15, "vermelho"), (40, "laranja"), (65, "amarelo"), (95, "verde-lima"), (150, "verde"),
    (190, "ciano"), (250, "azul"), (285, "roxo"), (330, "magenta"), (360, "vermelho"))


def hue_name(deg: float) -> str:
    for upper, name in _HUE_NAMES:
        if deg < upper:
            return name
    return "vermelho"


def visual_stats(img: Image.Image) -> dict:
    """Cheap, model-free measurements of an image (Pillow + pure Python).

    luma_mean/std (0-255), pct_bright (>200), pct_dark (<50), sat_mean (0-1),
    colorfulness (Hasler-Suesstrunk, ~0-150), warm_share / cool_share (share of
    saturated pixels that are warm / cool), top_hues, edge_density (0-255,
    detail/busyness), center_edge_ratio (detail in the centre vs whole image),
    center_luma_delta (centre brightness minus border brightness).
    """
    rgb = img.convert("RGB")
    w = 160 if rgb.width >= rgb.height else int(160 * rgb.width / rgb.height)
    h = max(1, int(w * rgb.height / rgb.width))
    small = rgb.resize((w, h), Image.Resampling.BILINEAR)
    pixels = list(small.getdata())
    n = len(pixels)

    lumas, sats = [], []
    rg_list, yb_list = [], []
    hue_bins: dict[str, int] = {}
    warm = cool = saturated = 0
    for r, g, b in pixels:
        y = 0.299 * r + 0.587 * g + 0.114 * b
        lumas.append(y)
        hh, ss, vv = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        sats.append(ss)
        rg_list.append(r - g)
        yb_list.append(0.5 * (r + g) - b)
        if ss >= 0.35 and vv >= 0.25:
            saturated += 1
            deg = hh * 360
            name = hue_name(deg)
            hue_bins[name] = hue_bins.get(name, 0) + 1
            if deg < 65 or deg >= 330:
                warm += 1
            elif 150 <= deg < 285:
                cool += 1

    def mean(v):
        return sum(v) / len(v)

    def std(v):
        m = mean(v)
        return math.sqrt(sum((x - m) ** 2 for x in v) / len(v))

    luma_mean = mean(lumas)
    colorfulness = math.sqrt(std(rg_list) ** 2 + std(yb_list) ** 2) + 0.3 * math.sqrt(mean(rg_list) ** 2 + mean(yb_list) ** 2)

    # centre vs border (centre = middle third in both axes)
    cx0, cx1, cy0, cy1 = w // 3, 2 * w // 3, h // 3, 2 * h // 3
    centre, border = [], []
    for idx, y in enumerate(lumas):
        px, py = idx % w, idx // w
        (centre if cx0 <= px < cx1 and cy0 <= py < cy1 else border).append(y)

    edges = ImageOps.grayscale(small).filter(ImageFilter.FIND_EDGES)
    edge_px = list(edges.getdata())
    edge_density = mean(edge_px)
    centre_edges = [edge_px[i] for i in range(n) if cx0 <= i % w < cx1 and cy0 <= i // w < cy1]

    top = sorted(hue_bins.items(), key=lambda kv: -kv[1])[:3]
    return {
        "luma_mean": round(luma_mean, 1),
        "luma_std": round(std(lumas), 1),
        "pct_bright": round(100 * sum(1 for y in lumas if y > 200) / n, 1),
        "pct_dark": round(100 * sum(1 for y in lumas if y < 50) / n, 1),
        "sat_mean": round(mean(sats), 3),
        "colorfulness": round(colorfulness, 1),
        "saturated_share": round(saturated / n, 3),
        "warm_share": round(warm / saturated, 3) if saturated else 0.0,
        "cool_share": round(cool / saturated, 3) if saturated else 0.0,
        "top_hues": [{"hue": k, "share": round(v / n, 3)} for k, v in top],
        "edge_density": round(edge_density, 1),
        "center_edge_ratio": round(mean(centre_edges) / edge_density, 2) if edge_density else 1.0,
        "center_luma_delta": round(mean(centre) - mean(border), 1) if centre and border else 0.0,
    }


def visual_tags(stats: dict) -> list[str]:
    """Portuguese tags derived from visual_stats (thresholds calibrated on the 2026-12 top games)."""
    tags = []
    if stats["luma_mean"] >= 140:
        tags.append("clara")
    elif stats["luma_mean"] < 85:
        tags.append("escura")
    if stats["colorfulness"] >= 75:
        tags.append("muito colorida")
    elif stats["colorfulness"] < 35:
        tags.append("pouco colorida")
    if stats["luma_std"] >= 70:
        tags.append("alto contraste")
    elif stats["luma_std"] < 40:
        tags.append("baixo contraste")
    if stats["saturated_share"] >= 0.2:
        if stats["warm_share"] >= 0.6:
            tags.append("paleta quente")
        elif stats["cool_share"] >= 0.6:
            tags.append("paleta fria")
        elif stats["warm_share"] >= 0.25 and stats["cool_share"] >= 0.25:
            tags.append("quente e frio")
    for hue in stats.get("top_hues", [])[:2]:
        if hue["share"] >= 0.08:
            tags.append(f"cor {hue['hue']}")
    if stats["edge_density"] >= 40:
        tags.append("muito detalhe")
    elif stats["edge_density"] < 18:
        tags.append("limpa")
    return tags


# --------------------------------------------------------------------------- captions

_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\u2B00-\u2BFF\uFE0F\u200D]")


def clean_game_name(name: str) -> str:
    """'[DAY 18 🎁] Adopt Me!' -> 'Adopt Me!'  (drops emoji and bracketed update tags)."""
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】", " ", name or "")
    text = _EMOJI_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip(" -|:")
    return text or (name or "").strip()


GENRE_TAGS_PT = {
    "Action": "acao", "Adventure": "aventura", "Entertainment": "entretenimento", "Obby & Platformer": "obby",
    "Party & Casual": "casual", "Puzzle": "puzzle", "RPG": "rpg", "Roleplay & Avatar Sim": "roleplay",
    "Shooter": "tiro", "Shopping": "loja", "Simulation": "simulador", "Social": "social",
    "Sports & Racing": "esporte e corrida", "Strategy": "estrategia", "Survival": "sobrevivencia",
    "Utility & Other": "utilidade",
}


def metadata_caption(kind: str, game: dict) -> str:
    """Caption built only from metadata (English, model-facing). caption_source = 'metadata'."""
    name = clean_game_name(game.get("name", ""))
    genre = " / ".join(x for x in (game.get("genre"), game.get("genre_l2")) if x)
    what = "game thumbnail (16:9 key art)" if kind == "thumbnail" else "game icon (square)"
    text = f'Roblox {what} for "{name}"'
    if genre:
        text += f", genre {genre}"
    return text + "."


def genre_tags(game: dict) -> list[str]:
    tags = []
    for key in ("genre", "genre_l2"):
        value = (game.get(key) or "").strip()
        if not value:
            continue
        tags.append(GENRE_TAGS_PT.get(value, value.lower()))
    return list(dict.fromkeys(tags))


# --------------------------------------------------------------------------- v2 focus (recent "slop" games)

# The user wants to learn from good RECENT simulator / tycoon / incremental / obby games
# (modern simulator and tycoon style), not from old classics (Adopt Me, Brookhaven...).
FOCUS_CUTOFF = "2025-01-01"        # universe created on or after this date = recent
FOCUS_ALTO_CCU = 2000              # tier alto inside the focus set (popularity proxy)
FOCUS_MIN_LIKE = 0.70
FOCUS_GENRES_L1 = {"Simulation", "Obby & Platformer"}
FOCUS_GENRES_L2 = {"Tycoon", "Incremental Simulator", "Idle", "Clicker", "Tower Obby", "Runner"}
_SLOP_NAME_RE = re.compile(
    r"(?i)\b(steal|grow|build|be a|chop|snipe|feed|clean|flip|destroy|lucky block|brainrot|egg|pet|"
    r"tycoon|simulator|incremental|obby|\+1|every second|merge|click|factory|farm|mine|dig|lift|"
    r"speed|race|car)\b")
# exclude_reason codes
EXCLUDE_OLD = "old-game"
EXCLUDE_OFF_FOCUS = "off-focus-genre"
EXCLUDE_COUNTDOWN = "countdown-overlay"
EXCLUDE_AI = "ai-negative"
FOCUS_REASONS = (EXCLUDE_OLD, EXCLUDE_OFF_FOCUS)


def is_slop_genre(game: dict) -> bool:
    if (game.get("genre") or game.get("genre_l1")) in FOCUS_GENRES_L1:
        return True
    if game.get("genre_l2") in FOCUS_GENRES_L2:
        return True
    return bool(_SLOP_NAME_RE.search(game.get("name") or ""))


def classify_focus(game: dict) -> str:
    """'recent-slop' | 'recent-other' | 'old' | 'unknown' (no creation date)."""
    created = (game.get("created") or "")[:10]
    if not created:
        return "unknown"
    if created < FOCUS_CUTOFF:
        return "old"
    return "recent-slop" if is_slop_genre(game) else "recent-other"


def apply_focus(record: dict, playing: int | None, like_ratio: float | None) -> dict:
    """Set record['focus'], tier and the focus exclusion for a roblox-top record (in place).

    Other exclusion reasons (countdown overlay, ai-negative) are never removed.
    """
    focus = classify_focus(record.get("game", {}))
    record["focus"] = focus
    if record.get("source") != "roblox-top":
        return record
    if focus == "recent-slop" and playing is not None:
        good_like = like_ratio is None or like_ratio >= FOCUS_MIN_LIKE
        record["tier"] = "alto" if playing >= FOCUS_ALTO_CCU and good_like else "medio"
    keep_other = record.get("exclude_from_training") and record.get("exclude_reason") not in FOCUS_REASONS
    if keep_other:
        return record
    reason = {"old": EXCLUDE_OLD, "recent-other": EXCLUDE_OFF_FOCUS}.get(focus)
    if reason:
        record["exclude_from_training"] = True
        record["exclude_reason"] = reason
    else:
        record.pop("exclude_from_training", None)
        record.pop("exclude_reason", None)
    return record


# --------------------------------------------------------------------------- records and index

def record_json_path(record: dict) -> Path:
    return abs_path(record["path"]).with_suffix(".json")


def save_record(record: dict) -> Path:
    path = record_json_path(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def load_records(kinds: tuple[str, ...] = KINDS) -> list[dict]:
    """Every per-image JSON in library\\ (does not read index.jsonl)."""
    records = []
    for kind in kinds:
        folder = KIND_DIRS[kind]
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*.json")):
            try:
                records.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
    return records


def read_index() -> list[dict]:
    """Rows of index.jsonl (empty list if missing)."""
    if not INDEX_PATH.exists():
        return []
    rows = []
    for line in INDEX_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def _sort_key(rec: dict):
    source_order = {"user": 0, "roblox-top": 1, "roblox-low": 2}
    rank = (rec.get("metrics") or {}).get("rank") or 10 ** 9
    return (rec.get("kind", ""), source_order.get(rec.get("source"), 9), rank, rec.get("id", ""))


def write_index(records: list[dict]) -> Path:
    records = sorted(records, key=_sort_key)
    tmp = INDEX_PATH.with_suffix(".jsonl.part")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    tmp.replace(INDEX_PATH)
    return INDEX_PATH


def append_index(record: dict) -> None:
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with INDEX_PATH.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def known_hashes() -> dict[str, str]:
    """sha256 -> record id, for every record in the library."""
    return {r["sha256"]: r["id"] for r in load_records() if r.get("sha256")}
