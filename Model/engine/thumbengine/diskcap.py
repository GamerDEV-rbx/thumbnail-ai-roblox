"""Disk cap for generated images (user rule: at most 1 or 2 GB, then delete).

Counted: everything under Outputs\\ plus the brain's cache (ThumbAI\\cache\\brain) and the
engine previews. When the total passes `disk_cap_gb` (config.json, default 2), files are
deleted oldest first in this order, until the total is under the cap:

1. cache and previews (request files, downloaded place thumbnails, search cache);
2. MOCK images (Outputs\\mock);
3. final outputs in Outputs\\ (the PNG and its .json together).

Never touched: folders listed in `disk_cap_protect` (e.g. Outputs\\first_real), anything
outside these folders (images the user saved elsewhere with "Save as"), model weights,
datasets and LoRAs.
"""

from __future__ import annotations

from pathlib import Path

from .config import EngineConfig


def _files(root: Path, skip: set[Path]) -> list[Path]:
    if not root.is_dir():
        return []
    out = []
    for f in root.rglob("*"):
        if f.is_file() and not any(s in f.parents for s in skip):
            out.append(f)
    return out


def enforce(cfg: EngineConfig) -> dict:
    cap = float(cfg.runtime.get("disk_cap_gb", 2.0)) * 1e9
    outputs = cfg.paths.outputs_dir
    protect = {outputs / name for name in cfg.runtime.get("disk_cap_protect", [])}
    cache_roots = [cfg.paths.cache_dir / "brain", cfg.paths.cache_dir / "previews"]
    tiers: list[list[Path]] = [
        sum((_files(r, protect) for r in cache_roots), []),
        _files(outputs / "mock", protect),
        [f for f in _files(outputs, protect | {outputs / "mock"})],
    ]
    protected_size = sum(f.stat().st_size for p in protect for f in _files(p, set()))
    total = protected_size + sum(f.stat().st_size for t in tiers for f in t)
    deleted = 0
    freed = 0
    for tier in tiers:
        if total <= cap:
            break
        for f in sorted(tier, key=lambda p: p.stat().st_mtime):
            if total <= cap:
                break
            if not f.exists():
                continue
            group = [f]
            if f.suffix.lower() == ".png" and f.with_suffix(".json").is_file():
                group.append(f.with_suffix(".json"))
            for g in group:
                try:
                    size = g.stat().st_size
                    g.unlink()
                    total -= size
                    freed += size
                    deleted += 1
                except OSError:
                    pass
    return {"total_bytes": int(total), "cap_bytes": int(cap), "deleted_files": deleted, "freed_bytes": int(freed)}
