"""Place analysis: public game info (References/tools/roblox_api.py) and the .rbxl analyzer
(References/tools/rbxl, written by the References agent). Both are optional."""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from typing import Any


def _tools_on_path(references_dir: Path) -> Path:
    tools = references_dir / "tools"
    if tools.is_dir() and str(tools) not in sys.path:
        sys.path.insert(0, str(tools))
    return tools


def game_info(references_dir: Path, place: str, images_dir: Path) -> dict[str, Any]:
    """get_game_info + the game's current icon and thumbnails downloaded locally."""
    _tools_on_path(references_dir)
    roblox_api = importlib.import_module("roblox_api")
    info = roblox_api.get_game_info(place)
    try:
        files = roblox_api.download_game_images(info, images_dir, max_thumbnails=3)
    except Exception:
        files = {"icon": None, "thumbnails": []}
    info["local_icon"] = files.get("icon")
    info["local_thumbnails"] = files.get("thumbnails") or []
    return info


def analyze_rbxl(references_dir: Path, rbxl: Path, out_dir: Path) -> dict[str, Any] | None:
    """Calls References/tools/rbxl analyze_place. Returns the game brief dict, or None when the
    analyzer is not installed yet. Tolerates a dict, a path to game_brief.json, or (dict, path)."""
    _tools_on_path(references_dir)
    try:
        mod = importlib.import_module("rbxl")
    except ImportError:
        return None
    fn = getattr(mod, "analyze_place", None)
    if fn is None:
        try:
            mod = importlib.import_module("rbxl.analyze")
            fn = getattr(mod, "analyze_place", None)
        except ImportError:
            fn = None
    if fn is None:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        result = fn(str(rbxl), str(out_dir))
    except TypeError:
        result = fn(str(rbxl))
    if isinstance(result, tuple):
        result = next((r for r in result if isinstance(r, dict)), result[0])
    if isinstance(result, (str, Path)) and Path(result).is_file():
        result = json.loads(Path(result).read_text(encoding="utf-8"))
    if isinstance(result, dict) and "game_brief" in result and isinstance(result["game_brief"], dict):
        result = result["game_brief"]
    return result if isinstance(result, dict) else None


def brief_things(brief: dict[str, Any] | None) -> list[str]:
    """The in-game actions a brief lists (field names vary while the analyzer evolves)."""
    if not brief:
        return []
    for key in ("things_to_show", "mechanics", "top_mechanics", "core_actions", "actions"):
        val = brief.get(key)
        if isinstance(val, list) and val:
            out = []
            for v in val:
                if isinstance(v, str):
                    out.append(v)
                elif isinstance(v, dict):
                    out.append(str(v.get("name") or v.get("action") or v.get("title") or ""))
            return [o for o in out if o][:6]
    loop = brief.get("core_loop") or brief.get("loop")
    if isinstance(loop, list):
        return [str(x) for x in loop if x][:6]
    if isinstance(loop, str):
        return [s.strip() for s in loop.replace("->", ",").split(",") if s.strip()][:6]
    return []


def brief_images(brief: dict[str, Any] | None) -> list[str]:
    if not brief:
        return []
    out = []
    for key in ("images", "model_images", "thumbnails", "renders"):
        val = brief.get(key)
        if isinstance(val, list):
            for v in val:
                p = v if isinstance(v, str) else (v.get("path") if isinstance(v, dict) else None)
                if p and Path(p).is_file():
                    out.append(p)
    return out[:4]
