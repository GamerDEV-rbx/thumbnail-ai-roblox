"""Add the user's own reference images to the library (contract 1).

Drop images in References\\inbox\\ (png, jpg, webp, bmp). A .txt with the same
name (e.g. minha_thumb.png + minha_thumb.txt) becomes the image's note.

    python add_reference.py                                  # imports everything in inbox\\ (kind auto, tier user)
    python add_reference.py --tier alto --tags "anime,boss"  # same, marking all as CTR alto
    python add_reference.py --kind thumbnail --tier baixo    # force kind
    python add_reference.py --file C:\\pasta\\img.png --note "CTR 9% no teste"
    python add_reference.py --game https://www.roblox.com/games/123/Nome   # attach the game's public data
    python add_reference.py --list                           # what is waiting in inbox\\
    python add_reference.py --set user-ab12cd34ef56-thumb --tier alto --tags "x,y"
    python add_reference.py --remove user-ab12cd34ef56-thumb # moves to library\\_lixeira\\ (not deleted)
    add --json to any command for machine-readable output.

Importable API (used by the Studio app): list_inbox(), add_image(), ingest_inbox(),
update_record(), remove_record(). Every function returns plain dicts.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library as lib  # noqa: E402

IMPORTED_DIR = lib.INBOX_DIR / "_importados"
TRASH_DIR = lib.LIBRARY_DIR / "_lixeira"
USER_TIERS = ("alto", "medio", "baixo", "user")


def detect_kind(width: int, height: int) -> str | None:
    """icon for ~1:1, thumbnail for ~16:9, None if neither."""
    ratio = width / height if height else 0
    if 0.9 <= ratio <= 1.1:
        return "icon"
    if 1.6 <= ratio <= 1.95:
        return "thumbnail"
    return None


def _read_note(image_path: Path) -> str:
    txt = image_path.with_suffix(".txt")
    if not txt.exists():
        return ""
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return txt.read_text(encoding=enc).strip()
        except UnicodeDecodeError:
            continue
    return ""


def _normalize_tags(tags) -> list[str]:
    if tags is None:
        return []
    if isinstance(tags, str):
        tags = tags.split(",")
    return [t.strip().lower() for t in tags if t and t.strip()]


def list_inbox(inbox: Path = lib.INBOX_DIR) -> list[dict]:
    """Images waiting in inbox\\, with detected kind and note."""
    out = []
    if not inbox.exists():
        return out
    for path in sorted(inbox.iterdir()):
        if not path.is_file() or path.suffix.lower() not in lib.IMAGE_EXTENSIONS:
            continue
        item = {"file": str(path), "name": path.name, "note": _read_note(path)}
        try:
            with Image.open(path) as img:
                item.update(width=img.width, height=img.height, kind=detect_kind(img.width, img.height))
        except Exception as exc:  # unreadable file
            item.update(error=f"imagem ilegível: {exc}")
        out.append(item)
    return out


def _game_block(game) -> tuple[dict, dict]:
    """Accepts None, a dict (get_game_info result or partial) or a place ID / URL string."""
    if not game:
        return {"name": "", "universe_id": 0, "place_id": 0, "genre": ""}, {}
    if isinstance(game, (str, int)):
        import roblox_api as api
        game = api.get_game_info(game, thumbnail_count=0)
    block = {
        "name": game.get("name", ""), "universe_id": int(game.get("universe_id") or 0),
        "place_id": int(game.get("place_id") or 0), "genre": game.get("genre", ""),
    }
    for key in ("genre_l2", "creator", "url"):
        if game.get(key):
            block[key] = game[key]
    metrics = {k: game.get(k) for k in ("playing", "visits", "favorites", "up_votes", "down_votes", "like_ratio") if k in game}
    return block, metrics


def add_image(path: str | Path, *, kind: str = "auto", tier: str = "user", tags=None,
              notes: str | None = None, caption: str | None = None, game=None,
              move: bool | None = None, dry_run: bool = False,
              records: list[dict] | None = None, clean: bool = False,
              caption_source: str | None = None, source: str = "user",
              exclude_reason: str | None = None) -> dict:
    """Add one image file to the library.

    kind: "auto" | "icon" | "thumbnail". tier: alto | medio | baixo | user.
    notes: text note (default: same-name .txt next to the image).
    game: None, a roblox_api.get_game_info() dict, or a place ID / roblox.com URL.
    move: move the original to inbox\\_importados\\ (default: only when the file is in inbox\\).
    records: already loaded library records (speeds up batch imports; updated in place).
    clean: screenshot cleanup (trim the web-page border, rounded corners, crop to exact 16:9).
    caption_source: how the caption was written (default "user" when caption is given).
    source: "user" (default) or "ai-negative" (example of what NOT to do).
    exclude_reason: if set, the image stays in the library but is skipped by training.
    Returns {"status": "added"|"duplicate"|"error"|"dry-run", ...}.
    """
    path = Path(path)
    result = {"file": str(path), "status": "error", "warnings": []}
    if tier not in USER_TIERS:
        result["message"] = f"tier inválido: {tier} (use alto, medio, baixo ou user)"
        return result
    try:
        img = Image.open(path)
        img.load()
    except Exception as exc:
        result["message"] = f"não consegui abrir a imagem: {exc}"
        return result
    clean_info = None
    if clean:
        img, clean_info = lib.clean_screenshot(img)
        if clean_info["trimmed"] != [0, 0, 0, 0] or clean_info["cropped_to_16x9"]:
            result["warnings"].append(f"print limpo: bordas {clean_info['trimmed']}, 16:9 {clean_info['cropped_to_16x9']}")

    detected = detect_kind(img.width, img.height)
    if kind == "auto":
        if detected is None:
            result["message"] = (f"proporção {img.width}x{img.height} não é quadrada nem 16:9; "
                                 "use --kind icon ou --kind thumbnail")
            return result
        kind = detected
    elif kind not in lib.KINDS:
        result["message"] = f"tipo inválido: {kind}"
        return result
    elif detected != kind:
        result["warnings"].append(f"a proporção {img.width}x{img.height} não combina com {kind}; o treino vai recortar")
    if kind == "thumbnail" and img.width < 768:
        result["warnings"].append("thumbnail menor que 768 px de largura: qualidade baixa para treino")
    if kind == "icon" and img.width < 512:
        result["warnings"].append("ícone menor que 512 px: qualidade baixa para treino")

    sha = lib.pixel_sha256(img)
    if records is None:
        records = lib.load_records()
    existing = {r["sha256"]: r["id"] for r in records if r.get("sha256")}
    if sha in existing:
        result.update(status="duplicate", duplicate_of=existing[sha],
                      message=f"imagem já está na biblioteca ({existing[sha]})")
        if move is None:
            move = path.parent.resolve() == lib.INBOX_DIR.resolve()
        if move and not dry_run:
            _move_original(path)
        return result

    image_id = f"user-{sha[:12]}-{'thumb' if kind == 'thumbnail' else 'icon'}"
    dest = lib.KIND_DIRS[kind] / f"{image_id}.png"
    note = notes if notes is not None else _read_note(path)
    try:
        game_block, game_metrics = _game_block(game)
    except Exception as exc:  # RobloxApiError or network
        result["warnings"].append(f"não consegui buscar o jogo: {getattr(exc, 'message', exc)}")
        game_block, game_metrics = _game_block(None)

    stats = lib.visual_stats(img)
    dh = lib.dhash(img)
    similar = [r["id"] for r in records if r.get("dhash") and lib.hamming(r["dhash"], dh) <= 4]
    if similar:
        result["similar_to"] = similar[:5]
        result["warnings"].append("parecida com imagens já existentes: " + ", ".join(similar[:5]))

    if caption:
        cap, cap_src = caption.strip(), caption_source or "user"
    elif game_block["name"]:
        cap, cap_src = lib.metadata_caption(kind, game_block), "metadata"
    else:
        cap, cap_src = "", "none"

    record = {
        "id": image_id,
        "kind": kind,
        "path": lib.rel_path(dest) if dest.parent.exists() else f"library/{dest.parent.name}/{dest.name}",
        "width": img.width,
        "height": img.height,
        "source": source,
        "game": game_block,
        "metrics": {"playing": game_metrics.get("playing"), "visits": game_metrics.get("visits"),
                    "rank": None, "collected_at": lib.today(),
                    **{k: v for k, v in game_metrics.items() if k not in ("playing", "visits")}},
        "tier": tier,
        "caption": cap,
        "caption_source": cap_src,
        "tags": list(dict.fromkeys(["referencia-usuario" if source == "user" else source] + _normalize_tags(tags) + lib.genre_tags(game_block)
                                   + lib.visual_tags(stats))),
        "notes": note,
        "added": lib.now_iso(),
        "original_name": path.name,
        "sha256": sha,
        "dhash": dh,
        "visual": stats,
    }
    if clean_info is not None:
        record["cleanup"] = clean_info
    if exclude_reason:
        record["exclude_from_training"] = True
        record["exclude_reason"] = exclude_reason
    if dry_run:
        result.update(status="dry-run", id=image_id, kind=kind, record=record)
        return result

    dest.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".png" and clean_info is None:
        shutil.copyfile(path, dest)
    else:
        out = img if img.mode in ("RGB", "RGBA") else img.convert("RGBA" if "A" in img.getbands() else "RGB")
        out.save(dest, "PNG")
    record["path"] = lib.rel_path(dest)
    record["bytes"] = dest.stat().st_size
    lib.save_record(record)
    lib.append_index(record)
    records.append(record)

    if move is None:
        move = path.parent.resolve() == lib.INBOX_DIR.resolve()
    if move:
        _move_original(path)
    result.update(status="added", id=image_id, kind=kind, tier=tier, path=record["path"],
                  message=f"adicionada como {kind} ({tier})")
    return result


def _move_original(path: Path) -> None:
    """Move an imported original (and its .txt) to <its folder>\\_importados\\."""
    dest_dir = path.parent / IMPORTED_DIR.name
    dest_dir.mkdir(parents=True, exist_ok=True)
    for src in (path, path.with_suffix(".txt")):
        if src.exists():
            target = dest_dir / src.name
            n = 1
            while target.exists():
                target = dest_dir / f"{src.stem}_{n}{src.suffix}"
                n += 1
            shutil.move(str(src), str(target))


def ingest_inbox(*, kind: str = "auto", tier: str = "user", tags=None, game=None,
                 dry_run: bool = False, inbox: Path = lib.INBOX_DIR, clean: bool = False) -> list[dict]:
    """Import every image in inbox\\. Returns one result dict per file."""
    results = []
    game_info = None
    if game and isinstance(game, (str, int)):
        try:
            import roblox_api as api
            game_info = api.get_game_info(game, thumbnail_count=0)
        except Exception as exc:
            results.append({"status": "error", "message": f"jogo não encontrado: {getattr(exc, 'message', exc)}"})
            return results
    elif isinstance(game, dict):
        game_info = game
    records = lib.load_records()
    for item in list_inbox(inbox):
        results.append(add_image(item["file"], kind=kind, tier=tier, tags=tags, game=game_info,
                                 move=True, dry_run=dry_run, records=records, clean=clean))
    return results


def ingest_folder(folder: str | Path, *, kind: str = "auto", tier: str = "user", tags=None,
                  clean: bool = False, captions: dict | None = None, caption_source: str | None = None,
                  exclude: dict | None = None, dry_run: bool = False) -> list[dict]:
    """Import every image of any folder WITHOUT moving the originals (they are copied).

    captions: optional {file name: (caption, "tags")}; exclude: optional {file name: reason}.
    """
    folder = Path(folder)
    records = lib.load_records()
    results = []
    for item in list_inbox(folder):
        name = item["name"]
        cap, extra = (captions or {}).get(name, (None, ""))
        reason = (exclude or {}).get(name)
        k = kind if kind != "auto" or item.get("kind") else "thumbnail"
        results.append(add_image(item["file"], kind=k, tier=tier,
                                 tags=_normalize_tags(tags) + _normalize_tags(extra), caption=cap,
                                 caption_source=caption_source, move=False, dry_run=dry_run,
                                 records=records, clean=clean, exclude_reason=reason))
    return results


def _find_record(image_id: str) -> tuple[dict, Path] | tuple[None, None]:
    for kind in lib.KINDS:
        js = lib.KIND_DIRS[kind] / f"{image_id}.json"
        if js.exists():
            return json.loads(js.read_text(encoding="utf-8")), js
    return None, None


def update_record(image_id: str, *, tier: str | None = None, tags=None, add_tags=None,
                  notes: str | None = None, caption: str | None = None) -> dict:
    """Edit tier/tags/notes/caption of any record, then rewrite index.jsonl."""
    rec, js = _find_record(image_id)
    if rec is None:
        return {"status": "error", "message": f"id não encontrado: {image_id}"}
    if tier is not None:
        if tier not in lib.TIERS:
            return {"status": "error", "message": f"tier inválido: {tier}"}
        rec["tier"] = tier
    if tags is not None:
        rec["tags"] = _normalize_tags(tags)
    if add_tags:
        rec["tags"] = list(dict.fromkeys(rec.get("tags", []) + _normalize_tags(add_tags)))
    if notes is not None:
        rec["notes"] = notes
    if caption is not None:
        rec["caption"] = caption.strip()
        rec["caption_source"] = "user"
    lib.save_record(rec)
    lib.write_index(lib.load_records())
    return {"status": "updated", "id": image_id, "record": rec}


def remove_record(image_id: str) -> dict:
    """Move an image and its JSON to library\\_lixeira\\ (recoverable) and rewrite the index."""
    rec, js = _find_record(image_id)
    if rec is None:
        return {"status": "error", "message": f"id não encontrado: {image_id}"}
    TRASH_DIR.mkdir(parents=True, exist_ok=True)
    png = lib.abs_path(rec["path"])
    for src in (png, js):
        if src.exists():
            shutil.move(str(src), str(TRASH_DIR / src.name))
    lib.write_index(lib.load_records())
    return {"status": "removed", "id": image_id, "trash": str(TRASH_DIR)}


# --------------------------------------------------------------------------- CLI

def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Adiciona referências próprias à biblioteca.")
    p.add_argument("--file", help="uma imagem específica (em vez de toda a inbox)")
    p.add_argument("--folder", help="importa uma pasta qualquer, COPIANDO (os originais ficam onde estão)")
    p.add_argument("--clean", action="store_true", help="limpa prints: tira a borda da página e corta em 16:9")
    p.add_argument("--kind", default="auto", choices=("auto", "icon", "thumbnail"))
    p.add_argument("--tier", default=None, choices=USER_TIERS, help="alto, medio, baixo ou user (padrão user)")
    p.add_argument("--tags", help="tags separadas por vírgula")
    p.add_argument("--note", help="nota (substitui o .txt)")
    p.add_argument("--caption", help="descrição da imagem para o modelo (inglês de preferência)")
    p.add_argument("--game", help="ID da place ou link do jogo para anexar os dados públicos")
    p.add_argument("--list", action="store_true", help="lista o que está na inbox")
    p.add_argument("--set", metavar="ID", help="edita um registro existente (tier, tags, nota, caption)")
    p.add_argument("--remove", metavar="ID", help="move um registro para library\\_lixeira")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true", help="saída em JSON")
    a = p.parse_args(argv)

    if a.list:
        out = list_inbox()
    elif a.set:
        out = update_record(a.set, tier=a.tier, tags=a.tags, notes=a.note, caption=a.caption)
    elif a.remove:
        out = remove_record(a.remove)
    elif a.file:
        out = [add_image(a.file, kind=a.kind, tier=a.tier or "user", tags=a.tags, notes=a.note,
                         caption=a.caption, game=a.game, dry_run=a.dry_run, clean=a.clean)]
    elif a.folder:
        out = ingest_folder(a.folder, kind=a.kind, tier=a.tier or "user", tags=a.tags, clean=a.clean,
                            dry_run=a.dry_run)
    else:
        out = ingest_inbox(kind=a.kind, tier=a.tier or "user", tags=a.tags, game=a.game, dry_run=a.dry_run,
                           clean=a.clean)

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    items = out if isinstance(out, list) else [out]
    if not items:
        print("Nada na inbox.")
    for item in items:
        if a.list:
            print(f"{item['name']}: {item.get('kind') or 'proporção desconhecida'} "
                  f"{item.get('width', '?')}x{item.get('height', '?')}" + (f"  nota: {item['note'][:60]}" if item.get("note") else ""))
            continue
        line = f"[{item.get('status')}] {Path(item.get('file', '')).name or item.get('id', '')}: {item.get('message', '')}"
        print(line.strip())
        for w in item.get("warnings", []):
            print(f"   aviso: {w}")
    return 0 if all(i.get("status") != "error" for i in items) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
