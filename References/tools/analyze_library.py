"""Visual statistics of the library and contact sheets at real display sizes.

    python analyze_library.py                       # writes research\\metricas_visuais.md + contact sheets
    python analyze_library.py --sheets-only --out C:\\temp\\sheets --top 150

Contact sheets show thumbnails at 384x216 and icons at 150x150: the sizes a
player actually sees on the Roblox home page. Use them for the small-size test.
Importable: aggregate(records) -> dict, contact_sheet(records, kind, path, ...).
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library as lib  # noqa: E402

SHEETS_DIR = lib.RESEARCH_DIR / "contact_sheets"
METRICS = ("luma_mean", "luma_std", "pct_bright", "pct_dark", "sat_mean", "colorfulness",
           "saturated_share", "warm_share", "cool_share", "edge_density", "center_edge_ratio", "center_luma_delta")


def _font(size: int):
    for name in ("arialbd.ttf", "arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 2) if values else None


def aggregate(records: list[dict]) -> dict:
    """Median of every visual metric, grouped by (kind, tier)."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in records:
        if r.get("visual"):
            groups.setdefault((r["kind"], r["tier"]), []).append(r)
    out = {}
    for key, recs in sorted(groups.items()):
        row = {"n": len(recs)}
        for m in METRICS:
            row[m] = _median([x["visual"].get(m) for x in recs])
        hues: dict[str, int] = {}
        for x in recs:
            for h in x["visual"].get("top_hues", [])[:1]:
                hues[h["hue"]] = hues.get(h["hue"], 0) + 1
        row["main_hue"] = sorted(hues.items(), key=lambda kv: -kv[1])[:4]
        out[key] = row
    return out


def aggregate_by_genre(records: list[dict], kind: str, tiers=("alto", "medio")) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for r in records:
        if r["kind"] == kind and r["tier"] in tiers and r.get("visual"):
            groups.setdefault(r["game"].get("genre") or "?", []).append(r)
    rows = []
    for genre, recs in groups.items():
        if len(recs) < 8:
            continue
        hues: dict[str, int] = {}
        for x in recs:
            for h in x["visual"].get("top_hues", [])[:1]:
                hues[h["hue"]] = hues.get(h["hue"], 0) + 1
        rows.append({"genre": genre, "n": len(recs),
                     **{m: _median([x["visual"].get(m) for x in recs]) for m in ("luma_mean", "colorfulness", "luma_std", "edge_density", "warm_share")},
                     "main_hue": sorted(hues.items(), key=lambda kv: -kv[1])[:3]})
    return sorted(rows, key=lambda r: -r["n"])


def contact_sheet(records: list[dict], kind: str, path: Path, *, cols: int | None = None,
                  label: bool = True) -> Path:
    """Grid at display size: thumbnails 384x216, icons 150x150, each with 'rank. name' below."""
    tile = (384, 216) if kind == "thumbnail" else (150, 150)
    cols = cols or (4 if kind == "thumbnail" else 8)
    bar = 18 if label else 0
    gap = 6
    rows = (len(records) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tile[0] + gap) + gap, rows * (tile[1] + bar + gap) + gap), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    font = _font(12 if kind == "thumbnail" else 10)
    for i, rec in enumerate(records):
        x = gap + (i % cols) * (tile[0] + gap)
        y = gap + (i // cols) * (tile[1] + bar + gap)
        try:
            with Image.open(lib.abs_path(rec["path"])) as im:
                im = im.convert("RGB").resize(tile, Image.Resampling.LANCZOS)
                sheet.paste(im, (x, y))
        except OSError:
            continue
        if label:
            rank = (rec.get("metrics") or {}).get("rank")
            text = f"{rank}. " if rank else f"[{rec['tier']}] "
            text += lib.clean_game_name(rec["game"].get("name", ""))
            max_chars = 52 if kind == "thumbnail" else 22
            draw.text((x + 2, y + tile[1] + 3), text[:max_chars], fill=(235, 235, 235), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path, "JPEG", quality=86)
    return path


def _ordered(records, kind, source, slot0_only=True):
    recs = [r for r in records if r["kind"] == kind and r["source"] == source
            and (not slot0_only or kind == "icon" or r.get("slot") in (0, None))]
    return sorted(recs, key=lambda r: ((r.get("metrics") or {}).get("rank") or 10 ** 9, r["id"]))


def make_sheets(records: list[dict], out_dir: Path, top: int = 48, per_sheet_thumb: int = 16,
                per_sheet_icon: int = 48) -> list[Path]:
    paths = []
    thumbs = _ordered(records, "thumbnail", "roblox-top")[:top]
    icons = _ordered(records, "icon", "roblox-top")[:top]
    for i in range(0, len(thumbs), per_sheet_thumb):
        chunk = thumbs[i:i + per_sheet_thumb]
        paths.append(contact_sheet(chunk, "thumbnail", out_dir / f"top_thumbs_{i + 1:03d}-{i + len(chunk):03d}.jpg"))
    for i in range(0, len(icons), per_sheet_icon):
        chunk = icons[i:i + per_sheet_icon]
        paths.append(contact_sheet(chunk, "icon", out_dir / f"top_icons_{i + 1:03d}-{i + len(chunk):03d}.jpg"))
    low_t = _ordered(records, "thumbnail", "roblox-low")[:per_sheet_thumb]
    low_i = _ordered(records, "icon", "roblox-low")[:per_sheet_icon]
    if low_t:
        paths.append(contact_sheet(low_t, "thumbnail", out_dir / "baixo_thumbs.jpg"))
    if low_i:
        paths.append(contact_sheet(low_i, "icon", out_dir / "baixo_icons.jpg"))
    return paths


def write_report(records: list[dict], path: Path) -> Path:
    agg = aggregate(records)
    lines = ["# Métricas visuais da biblioteca", "",
             "Gerado por `tools/analyze_library.py`. Medianas por tipo e tier. Medidas feitas sem modelo de visão,",
             "em uma cópia reduzida de cada imagem (160 px de largura).", "",
             "| Medida | O que é |", "|---|---|",
             "| luma | brilho médio, 0 a 255 |", "| contraste | desvio padrão do brilho |",
             "| claros / escuros | % de pixels com brilho > 200 / < 50 |",
             "| colorido | colorfulness de Hasler-Süsstrunk (acima de 80 é muito colorido) |",
             "| saturados | fração de pixels com saturação >= 0,35 |",
             "| quente / frio | fração dos pixels saturados em vermelho-amarelo / verde-ciano-azul-roxo |",
             "| detalhe | densidade de bordas (quanto maior, mais poluída) |",
             "| centro | detalhe no terço central dividido pelo detalhe da imagem toda |", "",
             "| Tipo | Tier | n | luma | contraste | claros % | escuros % | colorido | saturados | quente | frio | detalhe | centro | cor principal mais comum |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for (kind, tier), row in agg.items():
        hues = ", ".join(f"{h} ({n})" for h, n in row["main_hue"])
        lines.append(f"| {kind} | {tier} | {row['n']} | {row['luma_mean']} | {row['luma_std']} | {row['pct_bright']} | "
                     f"{row['pct_dark']} | {row['colorfulness']} | {row['saturated_share']} | {row['warm_share']} | "
                     f"{row['cool_share']} | {row['edge_density']} | {row['center_edge_ratio']} | {hues} |")
    for kind in ("thumbnail", "icon"):
        rows = aggregate_by_genre(records, kind)
        if not rows:
            continue
        lines += ["", f"## {kind}: por gênero (tiers alto e medio, gêneros com 8 ou mais imagens)", "",
                  "| Gênero | n | luma | colorido | contraste | detalhe | quente | cores principais |", "|---|---|---|---|---|---|---|---|"]
        for r in rows:
            hues = ", ".join(f"{h} ({n})" for h, n in r["main_hue"])
            lines.append(f"| {r['genre']} | {r['n']} | {r['luma_mean']} | {r['colorfulness']} | {r['luma_std']} | "
                         f"{r['edge_density']} | {r['warm_share']} | {hues} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_ranking(records: list[dict], path: Path, top: int = 150) -> Path:
    """Markdown table of the collected top games (one row per game, from the icon/thumbnail records)."""
    games: dict[int, dict] = {}
    for r in records:
        if r["source"] != "roblox-top":
            continue
        g = games.setdefault(r["game"]["universe_id"], {"game": r["game"], "metrics": r["metrics"], "tier": r["tier"]})
        g.setdefault("count", 0)
        g["count"] += 1
    rows = sorted(games.values(), key=lambda g: g["metrics"].get("rank") or 10 ** 9)
    date = rows[0]["metrics"].get("collected_at", "") if rows else ""
    lines = [f"# Ranking dos jogos coletados ({date})", "",
             "Ordem por jogadores simultâneos no momento da coleta (API do Roblox, lista do Rolimons como base).",
             "Aprovação = likes / (likes + dislikes). Sorts = posição nas listas da Home do Roblox para visitante.",
             f"Mostrando os {min(top, len(rows))} primeiros de {len(rows)}. A lista completa está em `research/data/games_{date}.csv`.", "",
             "| # | Jogo | Gênero | Jogando | Visitas | Aprovação | Tier | Sorts |", "|---|---|---|---|---|---|---|---|"]
    for g in rows[:top]:
        m, game = g["metrics"], g["game"]
        genre = " / ".join(x for x in (game.get("genre"), game.get("genre_l2")) if x)
        like = f"{100 * m['like_ratio']:.0f}%" if m.get("like_ratio") is not None else "?"
        sorts = ", ".join(s for s in m.get("sorts", []) if not s.startswith("top-playing-now"))
        name = lib.clean_game_name(game.get("name", "")).replace("|", "/")
        def num(v):
            return f"{v or 0:,}".replace(",", ".")
        lines.append(f"| {m.get('rank')} | [{name}]({game.get('url', '')}) | {genre} | {num(m.get('playing'))} | "
                     f"{num(m.get('visits'))} | {like} | {g['tier']} | {sorts} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Métricas visuais e folhas de contato da biblioteca.")
    p.add_argument("--out", help="pasta das folhas de contato (padrão research\\contact_sheets)")
    p.add_argument("--top", type=int, default=48, help="quantos jogos do topo nas folhas")
    p.add_argument("--sheets-only", action="store_true")
    a = p.parse_args(argv)
    records = lib.load_records()
    out = Path(a.out) if a.out else SHEETS_DIR
    for path in make_sheets(records, out, top=a.top):
        print(path)
    if not a.sheets_only:
        print(write_report(records, lib.RESEARCH_DIR / "metricas_visuais.md"))
        print(write_ranking(records, lib.RESEARCH_DIR / "ranking.md"))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
