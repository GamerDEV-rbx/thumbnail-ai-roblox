"""Any local server with an OpenAI-compatible /v1/chat/completions (Ollama, LM Studio, llama-server).

Installed and started by the user; nothing here downloads models. Streams with SSE.
"""

from __future__ import annotations

import base64
import io
import json
import urllib.error
import urllib.request
from typing import Any, Callable

from PIL import Image

from .base import Provider, ProviderError


def _data_url(img: Image.Image, side: int = 768) -> str:
    im = img.convert("RGB")
    w, h = im.size
    if max(w, h) > side:
        s = side / max(w, h)
        im = im.resize((int(w * s), int(h * s)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


class OpenAICompat(Provider):
    name = "openai_compat"
    vision = True

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.base = cfg.get("base_url", "http://127.0.0.1:11434/v1").rstrip("/")

    def load(self) -> None:
        try:
            with urllib.request.urlopen(self.base + "/models", timeout=5) as r:
                r.read()
        except Exception as e:
            raise ProviderError(f"servidor local não respondeu em {self.base}: {e}") from e

    def chat(self, system, messages, images=None, max_tokens=1024, on_delta: Callable[[str], None] | None = None,
             web_search=False, task="answer", context=None) -> str:
        msgs: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for i, m in enumerate(messages):
            if i == len(messages) - 1 and m["role"] == "user" and images:
                content = [{"type": "image_url", "image_url": {"url": _data_url(img)}} for img in images]
                content.append({"type": "text", "text": m["content"]})
                msgs.append({"role": "user", "content": content})
            else:
                msgs.append({"role": m["role"], "content": m["content"]})
        body = json.dumps({"model": self.cfg.get("model"), "messages": msgs, "max_tokens": max_tokens,
                           "temperature": 0.3, "stream": True}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.cfg.get("api_key"):
            headers["Authorization"] = f"Bearer {self.cfg['api_key']}"
        req = urllib.request.Request(self.base + "/chat/completions", data=body, headers=headers)
        parts: list[str] = []
        try:
            with urllib.request.urlopen(req, timeout=float(self.cfg.get("timeout_s", 300))) as r:
                for raw in r:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        chunk = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    piece = ((chunk.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""
                    if piece:
                        parts.append(piece)
                        if on_delta:
                            on_delta(piece)
        except urllib.error.URLError as e:
            raise ProviderError(f"falha no servidor local: {e}") from e
        return "".join(parts).strip()
