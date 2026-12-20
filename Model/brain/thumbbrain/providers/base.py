"""Provider interface for the brain's language model."""

from __future__ import annotations

import json
import re
from typing import Any, Callable

from PIL import Image


class ProviderError(Exception):
    pass


class Provider:
    name = "base"
    vision = False
    native_web_search = False
    uses_gpu = False

    def load(self) -> None:
        """Load weights or open the connection (may take a while for local models)."""

    def unload(self) -> None:
        """Free the GPU before the image model runs."""

    def chat(
        self,
        system: str,
        messages: list[dict[str, str]],
        images: list[Image.Image] | None = None,
        max_tokens: int = 1024,
        on_delta: Callable[[str], None] | None = None,
        web_search: bool = False,
        task: str = "answer",
        context: dict[str, Any] | None = None,
    ) -> str:
        raise NotImplementedError


def extract_json(text: str) -> dict[str, Any] | None:
    """First JSON object in a model reply (tolerates code fences and prose around it)."""
    if not text:
        return None
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[start:i + 1])
                        if isinstance(obj, dict):
                            return obj
                    except json.JSONDecodeError:
                        break
                    break
        start = text.find("{", start + 1)
    return None
