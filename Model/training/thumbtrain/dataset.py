"""`build-dataset`: References/index.jsonl -> image + caption dataset for LoRA training.

Output folder (default C:\\Users\\YOUR_USER\\ThumbAI\\datasets\\<name>):

    <id>.png + <id>.txt     image and caption (layout used by ai-toolkit, kohya, OneTrainer)
    metadata.jsonl          {"file_name", "text"} per image (Hugging Face imagefolder,
                            read by the diffusers trainer with --dataset_name <folder>)
    dataset.json            what went in and why the rest was skipped

Rules: only the requested kinds and tiers; never `exclude_from_training`; never the
low-CTR contrast set (tier "baixo" / source "roblox-low") nor ClearlyAI images;
references the user picked (source "user", e.g. OutsideImages) are kept whenever the
"user" tier is requested; character renders (kind "character", Bacon Hair, Noob...) are kept
whatever their tier; exact duplicates (sha256) are dropped.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from PIL import Image

DEFAULT_TRIGGER = "rbxthumb"
KIND_PHRASE = {"thumbnail": "Roblox game thumbnail, wide 16:9 key art", "icon": "Roblox game icon, square",
               "character": "Roblox avatar character render, full body"}
NEVER_TIERS = {"baixo"}
NEVER_SOURCES = {"roblox-low", "clearly-ai", "ai-bad"}


class DatasetError(Exception):
    pass


@dataclass
class BuildResult:
    out_dir: Path
    written: int = 0
    skipped: dict[str, int] = field(default_factory=dict)
    by_kind: dict[str, int] = field(default_factory=dict)
    by_tier: dict[str, int] = field(default_factory=dict)
    by_source: dict[str, int] = field(default_factory=dict)

    def skip(self, reason: str) -> None:
        self.skipped[reason] = self.skipped.get(reason, 0) + 1


def _clean_caption(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    # References captions start with "Roblox game icon (square):" or similar; the kind phrase is added by us
    text = re.sub(r"^Roblox game (thumbnail|icon)[^:]{0,40}:\s*", "", text, flags=re.IGNORECASE)
    return text


def make_caption(rec: dict[str, Any], trigger: str) -> str:
    kind = rec.get("kind", "thumbnail")
    parts = [trigger, KIND_PHRASE.get(kind, "Roblox game art")]
    caption = _clean_caption(rec.get("caption", ""))
    game = rec.get("game") or {}
    genre = " / ".join(g for g in (game.get("genre"), game.get("genre_l2")) if g and g.lower() != "all")
    if caption:
        body = caption.rstrip(". ")
    else:
        body = f"Roblox {genre} game art" if genre else "Roblox game art"
    body = body[:1].upper() + body[1:]
    if genre and genre.lower() not in body.lower():
        body += f". Genre: {genre}"
    return f"{parts[0]}, {parts[1]}. {body}."


def _read_index(index_path: Path) -> list[dict[str, Any]]:
    if not index_path.is_file():
        return []
    records = []
    with open(index_path, "r", encoding="utf-8-sig") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                records.append(rec)
    return records


def build_dataset(
    references_dir: Path,
    out_root: Path,
    name: str,
    kinds: list[str],
    tiers: list[str],
    trigger: str = DEFAULT_TRIGGER,
    max_images: int | None = None,
    min_side: int = 256,
    progress: Callable[[int, int], None] | None = None,
) -> BuildResult:
    index_path = references_dir / "index.jsonl"
    records = _read_index(index_path)
    if not records:
        raise DatasetError(f"Nenhuma referência encontrada em {index_path}. Adicione imagens pelo Estúdio primeiro.")
    bad_tiers = set(tiers) & NEVER_TIERS
    if bad_tiers:
        raise DatasetError("Referências de CTR baixo não entram no treino como exemplo positivo (tier 'baixo').")

    out_dir = out_root / name
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    result = BuildResult(out_dir=out_dir)
    seen_hash: set[str] = set()
    meta_lines: list[str] = []
    items: list[dict[str, Any]] = []

    selected = []
    for rec in records:
        kind = rec.get("kind")
        tier = rec.get("tier")
        source = rec.get("source")
        if kind not in kinds:
            result.skip("outro tipo")
            continue
        if tier not in tiers and kind != "character":  # character renders are references, not CTR examples
            result.skip("outro tier")
            continue
        if rec.get("exclude_from_training"):
            result.skip("exclude_from_training")
            continue
        if source in NEVER_SOURCES or tier in NEVER_TIERS:
            result.skip("conjunto de CTR baixo ou de IA ruim")
            continue
        selected.append(rec)
    # user references first, then by rank (better first)
    selected.sort(key=lambda r: (0 if r.get("source") == "user" else 1,
                                 (r.get("metrics") or {}).get("rank") or 10**9))
    if max_images:
        for _ in selected[max_images:]:
            result.skip("acima do limite de imagens")
        selected = selected[:max_images]

    total = len(selected)
    for i, rec in enumerate(selected):
        if progress:
            progress(i + 1, total)
        rel = rec.get("path") or ""
        src = (references_dir / rel) if rel else None
        if src is None or not src.is_file():
            result.skip("imagem não encontrada")
            continue
        try:
            with Image.open(src) as im:
                im.load()
                img = im.convert("RGB")
        except Exception:
            result.skip("imagem ilegível")
            continue
        if min(img.size) < min_side:
            result.skip("imagem pequena demais")
            continue
        digest = rec.get("sha256") or hashlib.sha256(img.tobytes()).hexdigest()
        if digest in seen_hash:
            result.skip("repetida")
            continue
        seen_hash.add(digest)
        rid = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(rec.get("id") or f"img{i}"))
        img_name = f"{rid}.png"
        img.save(out_dir / img_name, format="PNG")
        caption = make_caption(rec, trigger)
        (out_dir / f"{rid}.txt").write_text(caption, encoding="utf-8")
        meta_lines.append(json.dumps({"file_name": img_name, "text": caption}, ensure_ascii=False))
        items.append({"id": rec.get("id"), "file": img_name, "kind": rec.get("kind"), "tier": rec.get("tier"),
                      "source": rec.get("source"), "size": list(img.size)})
        result.written += 1
        for key, bucket in (("kind", result.by_kind), ("tier", result.by_tier), ("source", result.by_source)):
            v = str(rec.get(key))
            bucket[v] = bucket.get(v, 0) + 1

    if result.written == 0:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise DatasetError("Nenhuma imagem passou pelos filtros. Confira os tipos e tiers escolhidos.")
    (out_dir / "metadata.jsonl").write_text("\n".join(meta_lines) + "\n", encoding="utf-8")
    manifest = {
        "name": name,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "index": str(index_path),
        "kinds": kinds,
        "tiers": tiers,
        "trigger": trigger,
        "images": result.written,
        "by_kind": result.by_kind,
        "by_tier": result.by_tier,
        "by_source": result.by_source,
        "skipped": result.skipped,
        "items": items,
    }
    (out_dir / "dataset.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
