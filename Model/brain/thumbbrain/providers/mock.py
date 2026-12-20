"""Mock provider: no model at all. The brain falls back to its deterministic planner and
templates, and this provider only streams the prepared text (context["fallback_text"])
in small pieces so the app sees the same events as with a real model."""

from __future__ import annotations

import re
import time
from typing import Callable

from .base import Provider


class MockProvider(Provider):
    name = "mock"
    vision = False

    def __init__(self, delay_s: float = 0.02):
        self.delay_s = delay_s

    def chat(self, system, messages, images=None, max_tokens=1024, on_delta: Callable[[str], None] | None = None,
             web_search=False, task="answer", context=None) -> str:
        text = (context or {}).get("fallback_text", "")
        if on_delta:
            for piece in re.findall(r"\S+\s*|\s+", text):
                on_delta(piece)
                if self.delay_s:
                    time.sleep(self.delay_s)
        return text
