"""Collect icons and thumbnails of the most played Roblox games into library\\.

Sources (public): Rolimons game list (current players per game), Roblox explore
sorts (Top Playing Now, Top Trending, Up-and-Coming...), games/votes/thumbnails APIs.

    python collect_top.py                    # default: 900 top games + 100 low performers
    python collect_top.py --top 300 --low 0  # smaller run
    python collect_top.py --dry-run          # list what would be collected, download nothing

Tiers are a POPULARITY PROXY, not CTR (thresholds documented in References\\README.md):
    alto  : playing >= --alto-ccu (default 5000) and like ratio >= --min-like (0.70);
            for recent slop games (v2 focus, see library.classify_focus) the bar is 2000 players
    medio : the rest of the top set (playing >= about 1000 on the collection day)
    baixo : contrast set, actively updated games that did not take off
            (--low-min..--low-max players, updated in the last --low-updated-days,
            created in the last --low-created-days)

Re-running is safe: images already on disk with the same source URL are not downloaded again.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library as lib  # noqa: E402
import roblox_api as api  # noqa: E402

PLACE_CACHE = lib.DATA_DIR / "place_universe_cache.json"


def _log(msg: str) -> None:
    print(msg, flush=True)


# --------------------------------------------------------------------------- universe resolution

def _load_cache() -> dict[str, int]:
    if PLACE_CACHE.exists():
        try:
            return {k: int(v) for k, v in json.loads(PLACE_CACHE.read_text(encoding="utf-8")).items()}
        except (OSError, ValueError):
            return {}
    return {}


def _save_cache(cache: dict[str, int]) -> None:
    PLACE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    PLACE_CACHE.write_text(json.dumps(cache, indent=0), encoding="utf-8")


def resolve_universes(place_ids: list[int], cache: dict[str, int], log=_log) -> dict[int, int]:
    out = {}
    missing = [p for p in place_ids if str(p) not in cache]
    for i, pid in enumerate(missing, 1):
        try:
            # this endpoint rate-limits at about 1 request per second: pace it there
            cache[str(pid)] = api.place_to_universe(pid, min_interval=0.9)
        except api.RobloxApiError as exc:
            if exc.code in ("not_found", "api"):
                cache[str(pid)] = 0  # really gone or private: do not ask again
            # network / rate_limited: leave it out of the cache so a later run retries
        if i % 100 == 0:
            log(f"  universos resolvidos: {i}/{len(missing)}")
            _save_cache(cache)
    _save_cache(cache)
    for pid in place_ids:
        uid = cache.get(str(pid), 0)
        if uid:
            out[pid] = uid
    return out


# --------------------------------------------------------------------------- tiers

def assign_tier(game: dict, alto_ccu: int, min_like: float) -> str:
    """Popularity tier. Recent slop games (v2 focus) use the lower lib.FOCUS_ALTO_CCU bar."""
    like = game.get("like_ratio")
    if lib.classify_focus(game) == "recent-slop":
        alto_ccu = min(alto_ccu, lib.FOCUS_ALTO_CCU)
        min_like = lib.FOCUS_MIN_LIKE
    if game["playing"] >= alto_ccu and (like is None or like >= min_like):
        return "alto"
    return "medio"


# --------------------------------------------------------------------------- image saving

def _image_record(kind: str, image_id: str, rel: str, img: Image.Image, data: bytes, *,
                  source: str, game: dict, metrics: dict, tier: str, url: str, slot: int | None) -> dict:
    stats = lib.visual_stats(img)
    game_block = {
        "name": game["name"], "universe_id": game["universe_id"], "place_id": game["place_id"],
        "genre": game.get("genre", ""), "genre_l2": game.get("genre_l2", ""),
        "creator": game.get("creator", ""), "url": game.get("url", ""),
        "created": (game.get("created") or "")[:10], "updated": (game.get("updated") or "")[:10],
    }
    tags = ["roblox-top" if source == "roblox-top" else "roblox-baixo"] + lib.genre_tags(game_block) + lib.visual_tags(stats)
    record = {
        "id": image_id,
        "kind": kind,
        "path": rel,
        "width": img.width,
        "height": img.height,
        "source": source,
        "game": game_block,
        "metrics": metrics,
        "tier": tier,
        "caption": lib.metadata_caption(kind, game_block),
        "caption_source": "metadata",
        "tags": list(dict.fromkeys(tags)),
        "notes": "",
        "added": lib.now_iso(),
        "image_url": url,
        "slot": slot,
        "sha256": lib.pixel_sha256(img),
        "dhash": lib.dhash(img),
        "bytes": len(data),
        "visual": stats,
    }
    return record


def save_image(kind: str, image_id: str, url: str, *, source: str, game: dict, metrics: dict,
               tier: str, slot: int | None, budget: dict, dry_run: bool) -> dict | None:
    """Download (unless already present) and write <id>.png + <id>.json. Returns the record."""
    folder = lib.KIND_DIRS[kind]
    png = folder / f"{image_id}.png"
    js = png.with_suffix(".json")
    old = None
    if js.exists() and png.exists():
        try:
            old = json.loads(js.read_text(encoding="utf-8"))
        except ValueError:
            old = None
    if dry_run:
        return None
    if old and old.get("image_url") == url:
        data = png.read_bytes()
        fresh = False
    else:
        if budget["used"] >= budget["limit"]:
            return None
        data = api.download_bytes(url)
        fresh = True
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:  # corrupt download
        return None
    if fresh:
        folder.mkdir(parents=True, exist_ok=True)
        tmp = png.with_suffix(".png.part")
        tmp.write_bytes(data)
        tmp.replace(png)
        budget["used"] += len(data) - (old.get("bytes", 0) if old else 0)
    record = _image_record(kind, image_id, lib.rel_path(png), img, data, source=source, game=game,
                           metrics=metrics, tier=tier, url=url, slot=slot)
    if old:  # keep work done by hand or by a captioning pass
        for key in ("notes",):
            if old.get(key):
                record[key] = old[key]
        if old.get("exclude_from_training") and old.get("sha256") == record["sha256"]:
            record["exclude_from_training"] = True
            record["exclude_reason"] = old.get("exclude_reason", "")
        if old.get("caption_source") not in (None, "metadata") and old.get("sha256") == record["sha256"]:
            record["caption"] = old["caption"]
            record["caption_source"] = old["caption_source"]
            extra = [t for t in old.get("tags", []) if t not in record["tags"]]
            record["tags"] += extra
    lib.apply_focus(record, metrics.get("playing"), metrics.get("like_ratio"))
    lib.save_record(record)
    return record


def _folder_bytes() -> int:
    total = 0
    for folder in lib.KIND_DIRS.values():
        if folder.exists():
            total += sum(p.stat().st_size for p in folder.glob("*.png"))
    return total


# --------------------------------------------------------------------------- main flow

def collect(top: int = 900, low: int = 100, alto_ccu: int = 5000, min_like: float = 0.70,
            second_thumb_tiers: tuple[str, ...] = ("alto",), budget_mb: int = 980,
            low_min: int = 15, low_max: int = 150, low_updated_days: int = 120,
            low_created_days: int = 730, seed: int = 20261218, dry_run: bool = False,
            log=_log) -> dict:
    date = lib.today()
    lib.DATA_DIR.mkdir(parents=True, exist_ok=True)
    budget = {"limit": budget_mb * 1024 * 1024, "used": _folder_bytes()}
    log(f"Biblioteca atual: {budget['used'] / 1e6:.1f} MB; limite {budget_mb} MB")

    log("Lendo a lista de jogos do Rolimons...")
    roli = api.fetch_rolimons_gamelist()
    with (lib.DATA_DIR / f"rolimons_{date}.csv").open("w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["rank", "place_id", "name", "playing"])
        for i, g in enumerate(roli, 1):
            wr.writerow([i, g["place_id"], g["name"], g["playing"]])
    log(f"  {len(roli)} jogos no Rolimons")

    log("Lendo os sorts do Roblox (Top Playing Now, Trending...)...")
    try:
        sorts = api.fetch_explore_sorts()
    except api.RobloxApiError as exc:
        log(f"  aviso: sorts indisponíveis ({exc.message})")
        sorts = {}
    (lib.DATA_DIR / f"explore_sorts_{date}.json").write_text(json.dumps(sorts, ensure_ascii=False, indent=1), encoding="utf-8")
    sort_membership: dict[int, list[str]] = {}
    cache = _load_cache()
    for sort_id, rows in sorts.items():
        for row in rows:
            if row.get("universe_id"):
                sort_membership.setdefault(int(row["universe_id"]), []).append(f"{sort_id}#{row['position']}")
                if row.get("place_id"):
                    cache[str(row["place_id"])] = int(row["universe_id"])

    # ---- top set
    candidates = roli[: int(top * 1.12) + 20]
    log(f"Resolvendo universos de {len(candidates)} candidatos...")
    p2u = resolve_universes([g["place_id"] for g in candidates], cache, log)
    universe_ids = list(dict.fromkeys(p2u[g["place_id"]] for g in candidates if g["place_id"] in p2u))
    log(f"Buscando dados de {len(universe_ids)} jogos...")
    raw = api.get_games(universe_ids)
    votes = api.get_votes(universe_ids)
    games = [api.summarize_game(raw[u], votes.get(u)) for u in universe_ids if u in raw]
    games.sort(key=lambda g: -g["playing"])
    games = games[:top]
    icons = api.get_icon_urls([g["universe_id"] for g in games])
    thumbs = api.get_thumbnail_urls([g["universe_id"] for g in games], count=2)

    summary = {"date": date, "top_games": 0, "low_games": 0, "images": 0, "by_tier": {}, "skipped": []}
    table = []
    for rank, game in enumerate(games, 1):
        uid = game["universe_id"]
        tier = assign_tier(game, alto_ccu, min_like)
        metrics = {
            "playing": game["playing"], "visits": game["visits"], "rank": rank, "collected_at": date,
            "favorites": game["favorites"], "up_votes": game["up_votes"], "down_votes": game["down_votes"],
            "like_ratio": game["like_ratio"], "sorts": sort_membership.get(uid, []),
        }
        jobs = []
        if icons.get(uid):
            jobs.append(("icon", f"u{uid}-icon", icons[uid], None))
        for slot, t in enumerate(thumbs.get(uid, [])[:2]):
            if slot == 1 and (tier not in second_thumb_tiers or lib.classify_focus(game) in ("old", "recent-other")):
                break  # second thumbnail only for games that go into training
            jobs.append(("thumbnail", f"u{uid}-thumb-{slot}", t["url"], slot))
        if not jobs:
            summary["skipped"].append({"universe_id": uid, "name": game["name"], "reason": "sem imagens"})
            continue
        saved = 0
        for kind, image_id, url, slot in jobs:
            try:
                rec = save_image(kind, image_id, url, source="roblox-top", game=game, metrics=metrics,
                                 tier=tier, slot=slot, budget=budget, dry_run=dry_run)
            except api.RobloxApiError as exc:
                log(f"  falha {image_id}: {exc.message}")
                rec = None
            if rec:
                saved += 1
        summary["images"] += saved
        summary["top_games"] += 1
        summary["by_tier"][tier] = summary["by_tier"].get(tier, 0) + 1
        table.append({"rank": rank, **{k: game[k] for k in ("universe_id", "place_id", "name", "genre", "genre_l2",
                      "playing", "visits", "favorites", "up_votes", "down_votes", "like_ratio", "created", "updated")},
                      "tier": tier, "sorts": " ".join(sort_membership.get(uid, [])), "images": saved})
        if rank % 25 == 0:
            log(f"  top {rank}/{len(games)}  imagens: {summary['images']}  disco: {budget['used'] / 1e6:.0f} MB")

    # ---- low performers (contrast set)
    if low > 0:
        top_universes = {g["universe_id"] for g in games}
        pool = [g for g in roli if low_min <= g["playing"] <= low_max]
        random.Random(seed).shuffle(pool)
        picked: list[dict] = []
        now = datetime.now(timezone.utc)
        log(f"Conjunto de contraste: {len(pool)} jogos entre {low_min} e {low_max} jogadores; sorteando...")
        for start in range(0, len(pool), 50):
            if len(picked) >= low or start >= low * 8:
                break
            batch = pool[start:start + 50]
            p2u_low = resolve_universes([g["place_id"] for g in batch], cache, log)
            uids = [u for u in dict.fromkeys(p2u_low.values()) if u not in top_universes]
            raw_low = api.get_games(uids)
            votes_low = api.get_votes(uids)
            for u in uids:
                if u not in raw_low or len(picked) >= low:
                    continue
                g = api.summarize_game(raw_low[u], votes_low.get(u))
                try:
                    updated = datetime.fromisoformat(g["updated"].replace("Z", "+00:00"))
                    created = datetime.fromisoformat(g["created"].replace("Z", "+00:00"))
                except (AttributeError, ValueError):
                    continue
                if (now - updated).days <= low_updated_days and (now - created).days <= low_created_days:
                    picked.append(g)
        icons_low = api.get_icon_urls([g["universe_id"] for g in picked])
        thumbs_low = api.get_thumbnail_urls([g["universe_id"] for g in picked], count=1)
        for i, game in enumerate(picked, 1):
            uid = game["universe_id"]
            metrics = {"playing": game["playing"], "visits": game["visits"], "rank": None, "collected_at": date,
                       "favorites": game["favorites"], "up_votes": game["up_votes"],
                       "down_votes": game["down_votes"], "like_ratio": game["like_ratio"], "sorts": []}
            saved = 0
            jobs = []
            if icons_low.get(uid):
                jobs.append(("icon", f"u{uid}-icon", icons_low[uid], None))
            if thumbs_low.get(uid):
                jobs.append(("thumbnail", f"u{uid}-thumb-0", thumbs_low[uid][0]["url"], 0))
            for kind, image_id, url, slot in jobs:
                try:
                    rec = save_image(kind, image_id, url, source="roblox-low", game=game, metrics=metrics,
                                     tier="baixo", slot=slot, budget=budget, dry_run=dry_run)
                except api.RobloxApiError as exc:
                    log(f"  falha {image_id}: {exc.message}")
                    rec = None
                if rec:
                    saved += 1
            summary["images"] += saved
            summary["low_games"] += 1
            summary["by_tier"]["baixo"] = summary["by_tier"].get("baixo", 0) + 1
            table.append({"rank": "", **{k: game[k] for k in ("universe_id", "place_id", "name", "genre", "genre_l2",
                          "playing", "visits", "favorites", "up_votes", "down_votes", "like_ratio", "created", "updated")},
                          "tier": "baixo", "sorts": "", "images": saved})
        log(f"  contraste: {len(picked)} jogos")

    _save_cache(cache)
    with (lib.DATA_DIR / f"games_{date}.csv").open("w", encoding="utf-8", newline="") as fh:
        if table:
            wr = csv.DictWriter(fh, fieldnames=list(table[0].keys()))
            wr.writeheader()
            wr.writerows(table)
    if not dry_run:
        lib.write_index(lib.load_records())
    summary["library_mb"] = round(_folder_bytes() / 1e6, 1)
    (lib.DATA_DIR / f"collect_summary_{date}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Pronto: {summary['top_games']} jogos do topo, {summary['low_games']} de contraste, "
        f"{summary['images']} imagens, {summary['library_mb']} MB")
    return summary


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Coleta ícones e thumbnails dos jogos mais jogados do Roblox.")
    p.add_argument("--top", type=int, default=900, help="quantos jogos do topo (padrão 900)")
    p.add_argument("--low", type=int, default=100, help="quantos jogos de contraste, tier baixo (padrão 100)")
    p.add_argument("--alto-ccu", type=int, default=5000, help="jogadores simultâneos mínimos para tier alto")
    p.add_argument("--min-like", type=float, default=0.70, help="aprovação mínima (likes/votos) para tier alto")
    p.add_argument("--budget-mb", type=int, default=980, help="limite de disco da biblioteca em MB")
    p.add_argument("--dry-run", action="store_true", help="não baixa nada")
    a = p.parse_args(argv)
    collect(top=a.top, low=a.low, alto_ccu=a.alto_ccu, min_like=a.min_like, budget_mb=a.budget_mb, dry_run=a.dry_run)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
