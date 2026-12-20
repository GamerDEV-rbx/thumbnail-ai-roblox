"""`python -m thumbbrain doctor`: which providers and tools the brain can use right now."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any

from .brain import load_brain_config
from .providers.local_qwen import _has_weights


def run_doctor() -> dict[str, Any]:
    cfg = load_brain_config()
    p = cfg["_paths"]
    refs: Path = p["references"]
    local_models = {k: _has_weights(Path(v)) for k, v in cfg.get("local", {}).get("models", {}).items()}
    report: dict[str, Any] = {
        "provider_default": cfg.get("provider"),
        "providers": {
            "mock": True,
            "local": any(local_models.values()) and importlib.util.find_spec("bitsandbytes") is not None,
            "openai_compat": "não verificado (precisa de um servidor local rodando)",
            "claude": bool(cfg.get("claude", {}).get("enabled")) and importlib.util.find_spec("anthropic") is not None,
        },
        "local_models": local_models,
        "claude_credentials_env": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "references": {
            "index": (refs / "index.jsonl").is_file(),
            "rules": sorted(f.name for f in (refs / "rules").glob("*.md")) if (refs / "rules").is_dir() else [],
            "knowledge": sorted(f.name for f in (refs / "knowledge").glob("*.md")) if (refs / "knowledge").is_dir() else [],
            "avatars": len(list((refs / "knowledge" / "avatars").glob("*.png"))) if (refs / "knowledge" / "avatars").is_dir() else 0,
            "roblox_api": (refs / "tools" / "roblox_api.py").is_file(),
            "rbxl_analyzer": (refs / "tools" / "rbxl").exists() or (refs / "tools" / "rbxl.py").is_file(),
        },
        "engine_dir": str(p.get("engine_dir")),
        "web_search": cfg.get("web_search", {}).get("enabled", True),
    }
    return report


def format_text(r: dict[str, Any]) -> str:
    yes = lambda b: "sim" if b is True else ("não" if b is False else str(b))  # noqa: E731
    lines = ["Diagnóstico do thumbbrain", ""]
    lines.append(f"Provedor padrão: {r['provider_default']}")
    for k, v in r["providers"].items():
        lines.append(f"  {k}: {yes(v)}")
    lines.append("Modelos locais: " + ", ".join(f"{k} {yes(v)}" for k, v in r["local_models"].items()))
    refs = r["references"]
    lines.append(f"References: índice {yes(refs['index'])}, regras {len(refs['rules'])}, conhecimento {len(refs['knowledge'])}, "
                 f"avatares {refs['avatars']}, roblox_api {yes(refs['roblox_api'])}, analisador .rbxl {yes(refs['rbxl_analyzer'])}")
    lines.append(f"Pesquisa na internet: {yes(r['web_search'])}")
    return "\n".join(lines)
