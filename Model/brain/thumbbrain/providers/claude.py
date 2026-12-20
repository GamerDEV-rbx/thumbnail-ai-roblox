"""Optional API mode: Claude through the official Anthropic SDK. Off by default.

Credentials come from the environment (ANTHROPIC_API_KEY) or an `ant auth login`
profile; the zero-argument client picks them up. Requests (text, images, web search)
go to Anthropic and are billed to the user's Console organization.

Defaults follow the current API: model claude-opus-5-5, adaptive thinking (always on
for this model), effort from the user's effort level, streaming, the server-side web
search tool, and server-side refusal fallbacks ("default" routing) when enabled.
"""

from __future__ import annotations

import base64
import io
from typing import Any, Callable

from PIL import Image

from .base import Provider, ProviderError

WEB_SEARCH_TOOL = {"type": "web_search_20260318", "name": "web_search", "max_uses": 3}
EFFORT_MAP = {"low": "low", "medium": "medium", "high": "high", "xhigh": "xhigh"}


def _image_block(img: Image.Image, side: int = 1568) -> dict[str, Any]:
    im = img.convert("RGB")
    w, h = im.size
    if max(w, h) > side:
        s = side / max(w, h)
        im = im.resize((int(w * s), int(h * s)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                         "data": base64.standard_b64encode(buf.getvalue()).decode("utf-8")}}


class ClaudeProvider(Provider):
    name = "claude"
    vision = True
    native_web_search = True

    def __init__(self, cfg: dict[str, Any], effort: str = "high"):
        self.cfg = cfg
        self.effort = EFFORT_MAP.get(effort, "high")
        self.client = None

    def load(self) -> None:
        if self.client is not None:
            return
        try:
            import anthropic
        except ImportError as e:
            raise ProviderError("o pacote anthropic não está instalado (pip install anthropic)") from e
        self.client = anthropic.Anthropic()

    def chat(self, system, messages, images=None, max_tokens=None, on_delta: Callable[[str], None] | None = None,
             web_search=False, task="answer", context=None) -> str:
        import anthropic

        self.load()
        msgs: list[dict[str, Any]] = []
        for i, m in enumerate(messages):
            if i == len(messages) - 1 and m["role"] == "user" and images:
                content: list[dict[str, Any]] = [_image_block(img) for img in images]
                content.append({"type": "text", "text": m["content"]})
                msgs.append({"role": "user", "content": content})
            else:
                msgs.append({"role": m["role"], "content": m["content"]})
        params: dict[str, Any] = dict(
            model=self.cfg.get("model", "claude-opus-5-5"),
            max_tokens=int(max_tokens or self.cfg.get("max_tokens", 16000)),
            system=system,
            messages=msgs,
            output_config={"effort": self.effort},
        )
        if web_search and self.cfg.get("web_search", True):
            params["tools"] = [WEB_SEARCH_TOOL]
        parts: list[str] = []
        try:
            if self.cfg.get("fallbacks", True):
                stream_ctx = self.client.beta.messages.stream(betas=["server-side-fallback-2026-07-01"],
                                                              fallbacks="default", **params)
            else:
                stream_ctx = self.client.messages.stream(**params)
            with stream_ctx as stream:
                for text in stream.text_stream:
                    parts.append(text)
                    if on_delta:
                        on_delta(text)
                final = stream.get_final_message()
        except anthropic.AuthenticationError as e:
            raise ProviderError("credencial da API do Claude inválida ou ausente (ANTHROPIC_API_KEY ou 'ant auth login')") from e
        except anthropic.RateLimitError as e:
            raise ProviderError("limite de uso da API do Claude atingido; tente de novo em instantes") from e
        except anthropic.APIStatusError as e:
            raise ProviderError(f"a API do Claude respondeu {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise ProviderError("sem conexão com a API do Claude") from e
        if getattr(final, "stop_reason", None) == "refusal":
            raise ProviderError("o Claude recusou este pedido")
        return "".join(parts).strip()
