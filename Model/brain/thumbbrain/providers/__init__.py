"""Pluggable language-model providers for the brain: local (default), openai_compat, claude, mock."""

from __future__ import annotations

from typing import Any

from .base import Provider, ProviderError, extract_json
from .mock import MockProvider

PROVIDERS = ("local", "openai_compat", "claude", "mock")


def get_provider(name: str, cfg: dict[str, Any], effort: str) -> Provider:
    if name == "mock":
        return MockProvider()
    if name == "local":
        from .local_qwen import LocalQwen

        return LocalQwen(cfg.get("local", {}))
    if name == "openai_compat":
        from .openai_compat import OpenAICompat

        return OpenAICompat(cfg.get("openai_compat", {}))
    if name == "claude":
        if not cfg.get("claude", {}).get("enabled", False):
            raise ProviderError("O modo API do Claude está desligado (config.json, claude.enabled).")
        from .claude import ClaudeProvider

        return ClaudeProvider(cfg.get("claude", {}), effort)
    raise ProviderError(f"Provedor desconhecido: {name}")


__all__ = ["Provider", "ProviderError", "extract_json", "get_provider", "PROVIDERS", "MockProvider"]
