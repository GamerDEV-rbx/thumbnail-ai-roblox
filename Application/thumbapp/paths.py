"""Onde fica cada coisa. Tudo pode ser sobrescrito por variável de ambiente (útil para testes):

THUMBAI_PROJECT     raiz do projeto (pasta Thumbnail no Desktop)
THUMBAI_HOME        pasta pesada fora do OneDrive (padrão: ~/ThumbAI)
THUMBAI_APPDATA     estado do app (padrão: THUMBAI_HOME/app)
THUMBAI_REFERENCES  pasta References (padrão: PROJECT/References)
THUMBAI_OUTPUTS     pasta Outputs (padrão: PROJECT/Outputs)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(__file__).resolve().parent.parent  # Application/ (ou _internal quando empacotado)


def _env_path(name: str) -> Path | None:
    v = os.environ.get(name)
    return Path(v).expanduser() if v else None


def ui_dir() -> Path:
    if FROZEN:
        return Path(getattr(sys, "_MEIPASS", APP_DIR)) / "ui"
    return APP_DIR / "ui"


def _project_from_exe() -> Path | None:
    """No .exe, a raiz do projeto vem de app_paths.json gravado ao lado do executável."""
    exe_dir = Path(sys.executable).resolve().parent
    f = exe_dir / "app_paths.json"
    if f.exists():
        try:
            p = Path(json.loads(f.read_text(encoding="utf-8-sig"))["project_root"])
            if p.exists():
                return p
        except Exception:
            pass
    home = Path.home()
    for cand in (home / "OneDrive" / "Área de Trabalho" / "Thumbnail", home / "OneDrive" / "Desktop" / "Thumbnail",
                 home / "Desktop" / "Thumbnail", home / "Área de Trabalho" / "Thumbnail"):
        if (cand / "ARCHITECTURE.md").exists():
            return cand
    return None


def project_root() -> Path:
    p = _env_path("THUMBAI_PROJECT")
    if p:
        return p
    if FROZEN:
        return _project_from_exe() or Path.home() / "Desktop" / "Thumbnail"
    return APP_DIR.parent


def thumbai_home() -> Path:
    return _env_path("THUMBAI_HOME") or Path.home() / "ThumbAI"


def appdata() -> Path:
    p = _env_path("THUMBAI_APPDATA") or thumbai_home() / "app"
    p.mkdir(parents=True, exist_ok=True)
    return p


def sub(name: str) -> Path:
    p = appdata() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def references() -> Path:
    return _env_path("THUMBAI_REFERENCES") or project_root() / "References"


def outputs() -> Path:
    return _env_path("THUMBAI_OUTPUTS") or project_root() / "Outputs"


def model_dir() -> Path:
    return project_root() / "Model"


def engine_dir() -> Path:
    return model_dir() / "engine"


def training_dir() -> Path:
    return model_dir() / "training"


def engine_python() -> Path:
    return thumbai_home() / "venv" / "Scripts" / "python.exe"


def loras_dir() -> Path:
    return thumbai_home() / "loras"


def cache_dir() -> Path:
    p = thumbai_home() / "cache" / "app"
    p.mkdir(parents=True, exist_ok=True)
    return p


def demo_outputs() -> Path:
    return sub("demo-outputs")


def allowed_roots() -> list[Path]:
    """Pastas de onde o servidor local aceita servir ou abrir arquivos."""
    roots = [project_root(), thumbai_home(), appdata(), references(), outputs()]
    out: list[Path] = []
    for r in roots:
        try:
            out.append(r.resolve())
        except Exception:
            pass
    return out


def is_allowed(path: Path) -> bool:
    try:
        rp = path.resolve()
    except Exception:
        return False
    for root in allowed_roots():
        try:
            rp.relative_to(root)
            return True
        except ValueError:
            continue
    return False
