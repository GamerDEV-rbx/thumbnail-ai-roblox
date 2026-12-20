"""Rebuild and validate References\\index.jsonl from the per-image JSON files.

    python build_index.py            # validate + rewrite index.jsonl
    python build_index.py --check    # validate only (exit 1 if there are errors)
    python build_index.py --fix      # also repair what can be repaired:
                                     #   missing width/height/sha256/dhash/visual,
                                     #   wrong path, and PNGs without JSON (become source "user")
    python build_index.py --json     # report as JSON

Importable: build_index(write=True, fix=False) -> report dict.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library as lib  # noqa: E402


def validate_record(rec: dict, json_path: Path) -> list[str]:
    errors = []
    for field in lib.REQUIRED_FIELDS:
        if field not in rec:
            errors.append(f"campo ausente: {field}")
    if rec.get("kind") not in lib.KINDS:
        errors.append(f"kind inválido: {rec.get('kind')}")
    if rec.get("tier") not in lib.TIERS:
        errors.append(f"tier inválido: {rec.get('tier')}")
    if rec.get("source") not in lib.SOURCES:
        errors.append(f"source inválido: {rec.get('source')}")
    if rec.get("id") != json_path.stem:
        errors.append(f"id '{rec.get('id')}' diferente do nome do arquivo '{json_path.stem}'")
    if not isinstance(rec.get("tags", []), list):
        errors.append("tags precisa ser uma lista")
    game = rec.get("game")
    if not isinstance(game, dict) or not {"name", "universe_id", "place_id", "genre"} <= set(game):
        errors.append("game precisa ter name, universe_id, place_id e genre")
    metrics = rec.get("metrics")
    if not isinstance(metrics, dict) or not {"playing", "visits", "rank", "collected_at"} <= set(metrics):
        errors.append("metrics precisa ter playing, visits, rank e collected_at")
    return errors


def _repair(rec: dict, png: Path) -> list[str]:
    changes = []
    with Image.open(png) as img:
        img.load()
        if rec.get("width") != img.width or rec.get("height") != img.height:
            rec["width"], rec["height"] = img.width, img.height
            changes.append("tamanho")
        if not rec.get("sha256"):
            rec["sha256"] = lib.pixel_sha256(img)
            changes.append("sha256")
        if not rec.get("dhash"):
            rec["dhash"] = lib.dhash(img)
            changes.append("dhash")
        if not rec.get("visual"):
            rec["visual"] = lib.visual_stats(img)
            changes.append("visual")
    expected = lib.rel_path(png)
    if rec.get("path") != expected:
        rec["path"] = expected
        changes.append("path")
    rec.setdefault("caption_source", "metadata" if rec.get("caption") else "none")
    rec.setdefault("notes", "")
    rec.setdefault("tags", [])
    return changes


def _orphan_record(png: Path, kind: str) -> dict:
    with Image.open(png) as img:
        img.load()
        stats = lib.visual_stats(img)
        return {
            "id": png.stem, "kind": kind, "path": lib.rel_path(png), "width": img.width, "height": img.height,
            "source": "user", "game": {"name": "", "universe_id": 0, "place_id": 0, "genre": ""},
            "metrics": {"playing": None, "visits": None, "rank": None, "collected_at": lib.today()},
            "tier": "user", "caption": "", "caption_source": "none",
            "tags": ["referencia-usuario"] + lib.visual_tags(stats), "notes": "", "added": lib.now_iso(),
            "sha256": lib.pixel_sha256(img), "dhash": lib.dhash(img), "visual": stats,
        }


def build_index(write: bool = True, fix: bool = False) -> dict:
    report = {"records": 0, "errors": [], "fixed": [], "orphans": [], "missing_images": [],
              "duplicate_hashes": [], "by_kind": {}, "by_tier": {}, "by_source": {},
              "by_caption_source": {}, "library_mb": 0.0, "index": str(lib.INDEX_PATH)}
    records: list[dict] = []
    seen_ids: set[str] = set()
    seen_hash: dict[str, str] = {}
    total_bytes = 0

    for kind in lib.KINDS:
        folder = lib.KIND_DIRS[kind]
        if not folder.exists():
            continue
        jsons = {p.stem: p for p in folder.glob("*.json")}
        pngs = {p.stem: p for p in folder.glob("*.png")}
        total_bytes += sum(p.stat().st_size for p in pngs.values())

        for stem in sorted(set(pngs) - set(jsons)):
            report["orphans"].append(str(pngs[stem]))
            if fix:
                rec = _orphan_record(pngs[stem], kind)
                lib.save_record(rec)
                jsons[stem] = lib.record_json_path(rec)
                report["fixed"].append(f"{stem}: registro criado")

        for stem, js in sorted(jsons.items()):
            try:
                rec = json.loads(js.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                report["errors"].append(f"{js.name}: JSON ilegível ({exc})")
                continue
            png = pngs.get(stem) or folder / f"{stem}.png"
            if not png.exists():
                report["missing_images"].append(str(js))
                continue
            if fix:
                changes = _repair(rec, png)
                if rec.get("kind") != kind:
                    rec["kind"] = kind
                    changes.append("kind")
                if changes:
                    lib.save_record(rec)
                    report["fixed"].append(f"{stem}: " + ", ".join(changes))
            errs = validate_record(rec, js)
            if rec.get("kind") != kind:
                errs.append(f"kind '{rec.get('kind')}' na pasta errada ({folder.name})")
            if rec.get("id") in seen_ids:
                errs.append("id duplicado")
            seen_ids.add(rec.get("id"))
            if rec.get("sha256"):
                if rec["sha256"] in seen_hash:
                    report["duplicate_hashes"].append([seen_hash[rec["sha256"]], rec["id"]])
                else:
                    seen_hash[rec["sha256"]] = rec["id"]
            if errs:
                report["errors"].append(f"{js.name}: " + "; ".join(errs))
                continue
            records.append(rec)
            for key, field in (("by_kind", "kind"), ("by_tier", "tier"), ("by_source", "source"),
                               ("by_caption_source", "caption_source")):
                value = rec.get(field, "none")
                report[key][value] = report[key].get(value, 0) + 1

    report["records"] = len(records)
    report["library_mb"] = round(total_bytes / 1e6, 1)
    if write:
        lib.write_index(records)
    return report


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Reconstrói e valida o index.jsonl.")
    p.add_argument("--check", action="store_true", help="só valida, não escreve")
    p.add_argument("--fix", action="store_true", help="corrige o que der para corrigir")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    report = build_index(write=not a.check, fix=a.fix)
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Registros válidos: {report['records']}  ({report['library_mb']} MB de imagens)")
        print(f"Por tipo: {report['by_kind']}")
        print(f"Por tier: {report['by_tier']}")
        print(f"Por origem: {report['by_source']}")
        print(f"Por caption_source: {report['by_caption_source']}")
        for label, key in (("Erros", "errors"), ("PNG sem JSON", "orphans"), ("JSON sem PNG", "missing_images"),
                           ("Duplicadas", "duplicate_hashes"), ("Corrigido", "fixed")):
            if report[key]:
                print(f"{label}: {len(report[key])}")
                for item in report[key][:20]:
                    print(f"   {item}")
        if not a.check:
            print(f"Índice escrito em {report['index']}")
    bad = report["errors"] or report["missing_images"] or (report["orphans"] and not a.fix)
    return 1 if bad else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
