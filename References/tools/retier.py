"""Apply the v2 focus (recent "slop" games) to the records already in the library.

    python retier.py                 # fills game.created/updated, sets focus, tier and exclusions
    python retier.py --second-thumbs # also downloads the 2nd thumbnail of focus games now in tier alto
    python retier.py --dry-run       # only prints what would change

Rules (library.py): created >= FOCUS_CUTOFF (2025-01-01) is "recent"; genre Simulation or
Obby & Platformer, subgenre Tycoon/Incremental/Idle/Clicker or a slop name ("Steal a", "Grow a",
"+1"...) is "slop". Recent slop games get tier alto at >= 2000 players (like ratio >= 0.70);
old games are kept on disk with exclude_from_training = "old-game"; recent games of other
genres with "off-focus-genre". Files are never deleted.

Importable: retier(second_thumbs=False, dry_run=False) -> report dict.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library as lib  # noqa: E402
import roblox_api as api  # noqa: E402


def retier(second_thumbs: bool = False, dry_run: bool = False, log=print) -> dict:
    records = lib.load_records()
    universes = sorted({r["game"]["universe_id"] for r in records
                        if r.get("source") in ("roblox-top", "roblox-low") and r["game"].get("universe_id")
                        and not r["game"].get("created")})
    info: dict[int, dict] = {}
    if universes:
        log(f"Buscando datas de criação de {len(universes)} jogos...")
        info = api.get_games(universes)
    report = {"changed": 0, "focus": Counter(), "tier_focus": Counter(), "excluded": Counter(),
              "second_thumbs": 0}
    for rec in records:
        if rec.get("source") not in ("roblox-top", "roblox-low"):
            continue
        before = json.dumps(rec, sort_keys=True, ensure_ascii=False)
        raw = info.get(rec["game"].get("universe_id"))
        if raw:
            rec["game"]["created"] = (raw.get("created") or "")[:10]
            rec["game"]["updated"] = (raw.get("updated") or "")[:10]
        if rec.get("exclude_reason") == "contador temporario de atualizacao cobre a arte":
            rec["exclude_reason"] = lib.EXCLUDE_COUNTDOWN  # normalise the old free-text reason
        m = rec.get("metrics", {})
        lib.apply_focus(rec, m.get("playing"), m.get("like_ratio"))
        report["focus"][rec["focus"]] += 1
        if rec["focus"] == "recent-slop" and rec["source"] == "roblox-top":
            report["tier_focus"][rec["tier"]] += 1
        if rec.get("exclude_from_training"):
            report["excluded"][rec["exclude_reason"]] += 1
        if json.dumps(rec, sort_keys=True, ensure_ascii=False) != before:
            report["changed"] += 1
            if not dry_run:
                lib.save_record(rec)

    if second_thumbs and not dry_run:
        import collect_top
        have = {r["id"] for r in records}
        wanted = {}
        for rec in records:
            if (rec.get("source") == "roblox-top" and rec.get("focus") == "recent-slop" and rec["tier"] == "alto"
                    and f"u{rec['game']['universe_id']}-thumb-1" not in have):
                wanted[rec["game"]["universe_id"]] = rec
        log(f"Baixando a 2a thumbnail de {len(wanted)} jogos do foco...")
        urls = api.get_thumbnail_urls(list(wanted), count=2) if wanted else {}
        budget = {"limit": 10 ** 12, "used": 0}
        for uid, rec in wanted.items():
            thumbs = urls.get(uid, [])
            if len(thumbs) < 2:
                continue
            game = dict(rec["game"])
            game.update(playing=rec["metrics"].get("playing"), like_ratio=rec["metrics"].get("like_ratio"))
            try:
                new = collect_top.save_image("thumbnail", f"u{uid}-thumb-1", thumbs[1]["url"], source="roblox-top",
                                             game=game, metrics=rec["metrics"], tier=rec["tier"], slot=1,
                                             budget=budget, dry_run=False)
            except api.RobloxApiError as exc:
                log(f"  falha u{uid}: {exc.message}")
                continue
            if new:
                report["second_thumbs"] += 1
    if not dry_run:
        lib.write_index(lib.load_records())
    report = {k: (dict(v) if isinstance(v, Counter) else v) for k, v in report.items()}
    return report


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Aplica o foco v2 (jogos slop recentes) à biblioteca.")
    p.add_argument("--second-thumbs", action="store_true", help="baixa a 2a thumbnail dos jogos do foco em tier alto")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    print(json.dumps(retier(second_thumbs=a.second_thumbs, dry_run=a.dry_run), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
