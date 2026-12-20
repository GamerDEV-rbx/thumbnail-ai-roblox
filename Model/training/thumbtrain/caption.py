"""`caption-library`: detailed English training captions and AI-look flags for the training set,
written by the local Qwen3-VL-4B (vision from the mmproj GGUF), resumable.

Selection = what build-dataset uses by default: kinds thumbnail, icon, character; tiers alto and
user (characters at any tier); not already excluded.

For every image the model writes:
- a training caption (composition, subjects, actions, characters, colors, camera, text present);
- an AI-look verdict against References/rules/avoid_ai_look.md: clear / maybe / no.

Records are updated through References/tools/library.py (save_record, then one write_index):
- caption -> the new caption, caption_source "qwen3vl-local" (old caption kept in caption_previous);
  records captioned by the user or by Claude's visual review keep their caption, ours goes to
  caption_qwen;
- AI-look: defects the model names are stored as ai_look_suspect (clear = 2+ defects, maybe = 1) with
  ai_look_reasons, and listed in the report. Nothing is excluded automatically: the 4B model proved
  unreliable at this (see apply_results).
Progress is kept in C:\\Users\\YOUR_USER\\ThumbAI\\cache\\captions\\results.jsonl, so a stopped run resumes.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

KEEP_SOURCES = {"user", "claude-visual-review"}

PROMPT = """You write training captions for an image model that learns the look of top Roblox game {kind_name}s.
Look at the image and answer in exactly this format, in English:
CAPTION: one paragraph of 60 to 130 words: medium and render style, composition and camera angle, every character (Roblox avatar type such as Bacon Hair, Bacon Girl or Noob when recognizable, outfit, pose, expression), what each one is doing, key objects, background, main colors and lighting. If there is text in the image, quote it exactly and say where it is.
TEXT: the exact text visible in the image, or none.
DEFECTS: which of these you can clearly see, comma separated, or none: gibberish text, extra or fused fingers, melted or merged objects, warped geometry, waxy over-smoothed surfaces, non-Roblox body proportions, inconsistent lighting, nonsense decorative shapes."""

DEFAULT_SIGNS = ("melted or merged shapes, extra or fused fingers on blocky hands, warped geometry, gibberish "
                 "letters, waxy over-smoothed plastic, inconsistent lighting, decorative swirls that make no sense, "
                 "non-Roblox proportions")


def _library(references_dir: Path):
    tools = references_dir / "tools"
    if str(tools) not in sys.path:
        sys.path.insert(0, str(tools))
    return importlib.import_module("library")


def ai_signs(references_dir: Path) -> str:
    path = references_dir / "rules" / "avoid_ai_look.md"
    if not path.is_file():
        return DEFAULT_SIGNS
    titles = re.findall(r"^\*\*V\d+\.\s*(.+?)\*\*", path.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)
    return (DEFAULT_SIGNS + "; owner rules: " + "; ".join(t.rstrip(".") for t in titles))[:900] if titles else DEFAULT_SIGNS


def parse_answer(text: str) -> dict[str, Any]:
    out = {"caption": "", "text": "", "ai_look": "no", "ai_reasons": ""}
    for key, field in (("CAPTION", "caption"), ("TEXT", "text"), ("DEFECTS", "ai_reasons")):
        m = re.search(rf"^{key}\s*:\s*(.+?)(?=^\s*[A-Z_]+\s*:|\Z)", text, re.MULTILINE | re.DOTALL)
        if m:
            out[field] = re.sub(r"\s+", " ", m.group(1)).strip()
    known = ("gibberish", "finger", "melted", "merged", "warped", "waxy", "proportion", "lighting", "nonsense")
    defects = [d.strip() for d in re.split(r"[,;]", out["ai_reasons"]) if any(k in d.lower() for k in known)]
    out["ai_reasons"] = ", ".join(defects)
    out["ai_look"] = "clear" if len(defects) >= 2 else ("maybe" if len(defects) == 1 else "no")
    if out["text"].lower() in ("none", "none.", "no text", "n/a"):
        out["text"] = ""
    return out


def select(records: list[dict], kinds=("thumbnail", "icon", "character"), tiers=("alto", "user")) -> list[dict]:
    sel = []
    for r in records:
        if r.get("kind") not in kinds or r.get("exclude_from_training"):
            continue
        if r.get("kind") != "character" and r.get("tier") not in tiers:
            continue
        sel.append(r)
    return sel


def run(references_dir: Path, gguf: Path, mmproj: Path, config_dir: Path, cache_dir: Path,
        limit: int | None, progress: Callable[[int, int], None], status: Callable[[str], None],
        apply: bool = True) -> dict[str, Any]:
    from PIL import Image

    from thumbengine.textllm import VisionLLM

    lib = _library(references_dir)
    records = select(lib.load_records(kinds=tuple(getattr(lib, "KINDS", ("thumbnail", "icon", "character")))))
    cache_dir.mkdir(parents=True, exist_ok=True)
    results_path = cache_dir / "results.jsonl"
    done: dict[str, dict] = {}
    if results_path.is_file():
        for line in results_path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                done[r["id"]] = r
            except (ValueError, KeyError):
                continue
    todo = [r for r in records if r["id"] not in done]
    if limit:
        todo = todo[:limit]
    total = len(todo)
    status(f"{len(records)} imagens no conjunto de treino, {len(done)} já legendadas, {total} nesta rodada")
    t0 = time.time()
    if todo:
        status("Carregando o Qwen3-VL com visão")
        llm = VisionLLM(gguf, mmproj, config_dir)
        signs = ai_signs(references_dir)
        with open(results_path, "a", encoding="utf-8") as out:
            for i, rec in enumerate(todo, 1):
                path = lib.abs_path(rec["path"])
                try:
                    img = Image.open(path).convert("RGB")
                    kind_name = "game character render" if rec["kind"] == "character" else f"game {rec['kind']}"
                    answer = llm.chat("You are a careful image captioner.", [{"role": "user", "content": PROMPT.format(
                        kind_name=kind_name, ai_signs=signs)}], images=[img], max_tokens=260)
                    res = parse_answer(answer)
                except Exception as e:  # unreadable image, generation failure: record and go on
                    res = {"caption": "", "text": "", "ai_look": "no", "ai_reasons": "", "error": str(e)[:200]}
                res.update({"id": rec["id"], "kind": rec["kind"], "path": rec["path"],
                            "old_caption_source": rec.get("caption_source")})
                out.write(json.dumps(res, ensure_ascii=False) + "\n")
                out.flush()
                done[rec["id"]] = res
                progress(i, total)
        llm.close()
    summary = apply_results(lib, done) if apply else {}
    summary.update({"seconds": round(time.time() - t0, 1), "captioned_this_run": total, "results": str(results_path)})
    return summary


def apply_results(lib, results: dict[str, dict]) -> dict[str, Any]:
    by_id = {r["id"]: r for r in lib.load_records(kinds=tuple(getattr(lib, "KINDS", ("thumbnail", "icon", "character"))))}
    flagged, maybe, updated, kept = [], [], 0, 0
    for rid, res in results.items():
        rec = by_id.get(rid)
        if rec is None or res.get("error") or not res.get("caption"):
            continue
        if rec.get("caption_source") in KEEP_SOURCES and rec.get("caption"):
            rec["caption_qwen"] = res["caption"]
            kept += 1
        elif rec.get("caption_source") != "qwen3vl-local":
            rec["caption_previous"] = rec.get("caption", "")
            rec["caption"] = res["caption"]
            rec["caption_source"] = "qwen3vl-local"
            updated += 1
        if res.get("text"):
            rec["text_in_image"] = res["text"]
        # The 4B model cannot tell AI-made thumbnails from human GFX reliably (calibration on 19/12/2026:
        # ClearlyAI images and the user's own references got the same scores). So it never excludes an
        # image by itself: it only marks suspects for a human (or a stronger model) to confirm.
        rec["ai_look_suspect"] = res["ai_look"]
        if res["ai_look"] in ("clear", "maybe"):
            rec["ai_look_reasons"] = res.get("ai_reasons", "")
            (flagged if res["ai_look"] == "clear" else maybe).append(
                {"id": rid, "path": rec["path"], "reasons": res.get("ai_reasons", ""), "verdict": res["ai_look"]})
        lib.save_record(rec)
    lib.write_index(lib.load_records(kinds=tuple(getattr(lib, "KINDS", ("thumbnail", "icon", "character")))))
    report = Path(__file__).resolve().parents[1] / "reports" / "ai_look_suspects.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"clear": flagged, "maybe": maybe}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"updated_captions": updated, "kept_user_captions": kept, "suspects_clear": len(flagged),
            "suspects_maybe": len(maybe), "suspects_report": str(report)}
