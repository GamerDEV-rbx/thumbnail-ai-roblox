"""Textos da interface. A fonte única é ui/strings.en.json (lida aqui e no JavaScript)."""
from __future__ import annotations

import json
from functools import lru_cache

from . import paths


@lru_cache(maxsize=1)
def _strings() -> dict:
    return json.loads((paths.ui_dir() / "strings.en.json").read_text(encoding="utf-8"))


def S(key: str, **kw) -> str:
    node = _strings()
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return key
        node = node[part]
    text = str(node)
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text
