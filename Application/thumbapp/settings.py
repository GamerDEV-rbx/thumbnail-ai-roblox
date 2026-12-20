"""Configurações do app (compartilhadas entre Gerador e Estúdio) em THUMBAI_APPDATA/settings.json."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from . import paths

DEFAULTS = {
    "engine_mode": "auto",     # auto | real | demo
    "active_lora": None,       # nome do LoRA (sem extensão) ou None
    "mode": "thumbnail",       # thumbnail | icon
    "icon_size": 1024,         # 512 | 1024
    "effort": "high",          # low | medium | high | xhigh
    "count": 1,                # 1 | 2 | 3 | 4
    "ab_test": False,          # teste A/B: variações quase iguais
    "web_search": True,        # o cérebro pode pesquisar na internet
    "notify": True,            # toast do Windows ao terminar (janela sem foco)
    "engine_python": None,     # caminho alternativo do Python do motor
}

VALID = {
    "engine_mode": {"auto", "real", "demo"},
    "mode": {"thumbnail", "icon"},
    "icon_size": {512, 1024},
    "effort": {"low", "medium", "high", "xhigh"},
    "count": {1, 2, 3, 4},
    "ab_test": {True, False},
    "web_search": {True, False},
    "notify": {True, False},
}

_lock = threading.Lock()


def _file() -> Path:
    return paths.appdata() / "settings.json"


def load() -> dict:
    data = dict(DEFAULTS)
    f = _file()
    if f.exists():
        try:
            saved = json.loads(f.read_text(encoding="utf-8"))
            for k, v in saved.items():
                if k in DEFAULTS and (k not in VALID or v in VALID[k]):
                    data[k] = v
        except Exception:
            pass
    return data


def update(patch: dict) -> dict:
    with _lock:
        data = load()
        for k, v in patch.items():
            if k not in DEFAULTS:
                continue
            if k in VALID and v not in VALID[k]:
                raise ValueError(f"Valor inválido para {k}")
            if k == "active_lora" and v is not None:
                v = str(v)
            data[k] = v
        tmp = _file().with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, _file())
        return data
