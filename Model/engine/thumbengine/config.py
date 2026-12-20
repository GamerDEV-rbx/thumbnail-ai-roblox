"""Loads config.json, quality.json and resolves paths.

Relative paths in config.json are relative to the `Model/engine` folder, so the
project keeps working if the Desktop folder is moved. Both files are re-read on
every request, so edits take effect without restarting `serve`.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent.parent  # .../Model/engine
PACKAGE_DIR = Path(__file__).resolve().parent  # .../Model/engine/thumbengine
MODEL_DIR = ENGINE_DIR.parent  # .../Model
PROJECT_DIR = MODEL_DIR.parent  # .../Thumbnail

CONFIG_ENV = "THUMBENGINE_CONFIG"


class ConfigError(Exception):
    """Configuration problem with a message the user can read (pt-BR)."""


def _read_json(path: Path) -> dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        raise ConfigError(f"Arquivo de configuração não encontrado: {path}") from e
    except json.JSONDecodeError as e:
        raise ConfigError(f"O arquivo {path.name} tem um erro de formato na linha {e.lineno}: {e.msg}") from e


def resolve_path(value: str | None, base: Path = ENGINE_DIR) -> Path | None:
    if not value:
        return None
    expanded = os.path.expandvars(os.path.expanduser(value))
    p = Path(expanded)
    if not p.is_absolute():
        p = (base / p).resolve()
    return p


@dataclass
class Paths:
    transformer_gguf: Path
    text_encoder_dir: Path
    text_encoder_gguf: Path | None
    vae_dir: Path
    hf_config_dir: Path
    loras_dir: Path
    outputs_dir: Path
    rules_dir: Path
    references_dir: Path
    cache_dir: Path
    prompt_template: Path
    quality: Path


@dataclass
class EngineConfig:
    raw: dict[str, Any]
    paths: Paths
    runtime: dict[str, Any] = field(default_factory=dict)
    llm: dict[str, Any] = field(default_factory=dict)
    lora: dict[str, Any] = field(default_factory=dict)
    quality: dict[str, Any] = field(default_factory=dict)

    def level(self, name: str) -> dict[str, Any]:
        levels = self.quality.get("levels", {})
        if name not in levels:
            raise ConfigError(f"Qualidade desconhecida: {name}. Use low, medium, high ou xhigh.")
        return levels[name]


def config_path() -> Path:
    env = os.environ.get(CONFIG_ENV)
    return Path(env) if env else ENGINE_DIR / "config.json"


def load_config() -> EngineConfig:
    path = config_path()
    raw = _read_json(path)
    base = path.parent
    p = raw.get("paths", {})

    def need(key: str) -> Path:
        value = resolve_path(p.get(key), base)
        if value is None:
            raise ConfigError(f"config.json: falta o caminho '{key}' em 'paths'.")
        return value

    paths = Paths(
        transformer_gguf=need("transformer_gguf"),
        text_encoder_dir=need("text_encoder_dir"),
        text_encoder_gguf=resolve_path(p.get("text_encoder_gguf"), base),
        vae_dir=need("vae_dir"),
        hf_config_dir=need("hf_config_dir"),
        loras_dir=need("loras_dir"),
        outputs_dir=need("outputs_dir"),
        rules_dir=need("rules_dir"),
        references_dir=need("references_dir"),
        cache_dir=need("cache_dir"),
        prompt_template=need("prompt_template"),
        quality=need("quality"),
    )
    quality = _read_json(paths.quality)
    return EngineConfig(
        raw=raw,
        paths=paths,
        runtime=raw.get("runtime", {}),
        llm=raw.get("llm_upsampler", {}),
        lora=raw.get("lora", {}),
        quality=quality,
    )


def load_template(cfg: EngineConfig) -> dict[str, Any]:
    return _read_json(cfg.paths.prompt_template)
