"""Calls the image engine (thumbengine) in its own process and relays its events.

A separate process means the GPU is completely free again when it exits. In mock mode
no engine runs: placeholder images clearly marked MOCK are written instead, so the
app can be wired before the weights are downloaded.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from . import protocol


class EngineCallError(Exception):
    pass


def run_engine(request: dict[str, Any], python: str, engine_dir: Path, cache_dir: Path) -> dict[str, Any]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    req_path = cache_dir / f"engine-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.json"
    req_path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [python, "-m", "thumbengine", "generate", "--request", str(req_path)]
    proc = subprocess.Popen(cmd, cwd=str(engine_dir), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    done: dict[str, Any] | None = None
    error: str | None = None
    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        protocol.generation(ev)
        if ev.get("type") == "done":
            done = ev
        elif ev.get("type") == "error":
            error = ev.get("message") or "erro no motor"
    proc.wait()
    if done is not None:
        return done
    raise EngineCallError(error or f"o motor terminou sem resultado (código {proc.returncode})")


def run_mock(request: dict[str, Any], outputs_dir: Path, label: str = "") -> dict[str, Any]:
    """Placeholder output for UI wiring. Never presented as a real result: the image says MOCK."""
    w, h = request.get("size") or ([1920, 1080] if request.get("mode") == "thumbnail" else [1024, 1024])
    out_dir = outputs_dir / "mock"
    out_dir.mkdir(parents=True, exist_ok=True)
    seed = request.get("seed") if request.get("seed") is not None else int(time.time()) % 100000
    images = []
    count = int(request.get("count") or 1)
    total = 6
    for i in range(count):
        for step in range(1, total + 1):
            protocol.generation({"type": "progress", "step": i * total + step, "total": total * count, "preview": None})
            time.sleep(0.05)
        hue = (seed * 37 + i * 90) % 360
        img = Image.new("RGB", (w, h), _hsv(hue, 0.55, 0.85))
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arial.ttf", max(24, w // 12))
            small = ImageFont.truetype("arial.ttf", max(14, w // 40))
        except OSError:
            font = small = ImageFont.load_default()
        d.text((w // 2, h // 2 - h // 10), "MOCK", fill=(255, 255, 255), font=font, anchor="mm")
        sub = (label or request.get("prompt") or "")[:80]
        d.text((w // 2, h // 2 + h // 10), sub, fill=(255, 255, 255), font=small, anchor="mm")
        path = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}_mock_{seed + i}_{i}.png"
        img.save(path)
        images.append(str(path).replace("\\", "/"))
    ev = {"type": "done", "images": images, "seed": seed, "prompt_used": request.get("caption") or request.get("prompt", ""),
          "mock": True}
    protocol.generation(ev)
    return ev


def _hsv(h: float, s: float, v: float) -> tuple[int, int, int]:
    import colorsys

    r, g, b = colorsys.hsv_to_rgb(h / 360, s, v)
    return int(r * 255), int(g * 255), int(b * 255)
