"""Descobre se o motor (thumbengine) e o treino (thumbtrain) estão instalados e monta os comandos.

Contrato 2: python -m thumbengine generate --request pedido.json
Contrato 3: python -m thumbtrain build-dataset ... | train --profile ...
Sem o motor, o app usa os mocks deste pacote, que falam o mesmo formato de eventos.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import paths, settings
from .texts import S


def _python() -> Path:
    custom = settings.load().get("engine_python")
    return Path(custom) if custom else paths.engine_python()


def find_package(name: str, base: Path) -> Path | None:
    """Procura o pacote `name` em `base` (até 2 níveis). Retorna a pasta que vai no PYTHONPATH.

    Só conta como instalado quando tem __main__.py: sem ele, `python -m name` não roda
    (os outros agentes criam o pacote aos poucos).
    """
    if not base.exists():
        return None
    candidates = [base, base / "src"]
    for c in candidates:
        if (c / name / "__main__.py").exists():
            return c
    try:
        for child in base.iterdir():
            if child.is_dir() and not child.name.startswith((".", "_")) and child.name not in ("venv", ".venv", "node_modules"):
                if (child / name / "__main__.py").exists():
                    return child
    except OSError:
        pass
    return None


def installed_in_venv(name: str, py: Path) -> bool:
    """Pacote instalado com pip (normal ou editável) no venv do motor."""
    site = py.parent.parent / "Lib" / "site-packages"
    if not site.exists():
        return False
    if (site / name).is_dir():
        return True
    for p in site.glob(f"*{name}*"):
        if p.suffix in (".pth", ".dist-info", ".egg-link") or p.name.endswith(".dist-info"):
            return True
    return False


def _model_file() -> tuple[bool, str]:
    """Arquivo principal do modelo: lido de Model/engine/config.json, senão Model/*.gguf."""
    cfg = paths.engine_dir() / "config.json"
    found: list[str] = []
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))

            def walk(v):
                if isinstance(v, dict):
                    for x in v.values():
                        walk(x)
                elif isinstance(v, list):
                    for x in v:
                        walk(x)
                elif isinstance(v, str) and v.lower().endswith((".gguf", ".safetensors")) and ("/" in v or "\\" in v or v.lower().endswith(".gguf")):
                    found.append(v)
            walk(data)
        except Exception:
            pass
    for v in found:
        p = Path(os.path.expandvars(os.path.expanduser(v)))
        for cand in (p, paths.engine_dir() / p, paths.project_root() / p, paths.model_dir() / p):
            if cand.exists() and cand.suffix.lower() == ".gguf":
                return True, str(cand.resolve())
    ggufs = sorted(paths.model_dir().glob("*.gguf")) if paths.model_dir().exists() else []
    if ggufs:
        return True, str(ggufs[0])
    return False, str(paths.model_dir() / "flux-3-image-klein-Q8_0.gguf")


def brain_dir() -> Path:
    return paths.model_dir() / "brain"


def _weights() -> tuple[bool, list[str]]:
    """Pesos que o motor precisa além do GGUF (codificador de texto e VAE), lidos de Model/engine/config.json."""
    cfg = paths.engine_dir() / "config.json"
    missing: list[str] = []
    try:
        data = json.loads(cfg.read_text(encoding="utf-8-sig")).get("paths", {})
    except Exception:
        return True, []
    def resolve(v):
        d = Path(os.path.expandvars(v))
        return d if d.is_absolute() else (paths.engine_dir() / d)

    te_gguf = data.get("text_encoder_gguf")
    for key in ("text_encoder_dir", "vae_dir"):
        v = data.get(key)
        if not v:
            continue
        if key == "text_encoder_dir" and te_gguf and resolve(te_gguf).exists():
            continue  # codificador de texto em GGUF: a pasta só guarda config e tokenizer
        d = Path(os.path.expandvars(v))
        d = d if d.is_absolute() else (paths.engine_dir() / d)
        if not (d.is_dir() and (any(d.glob("*.safetensors")) or any(d.glob("*/*.safetensors")))):
            missing.append(str(d.resolve()))
    return not missing, missing


def detect() -> dict:
    py = _python()
    eng_parent = find_package("thumbengine", paths.engine_dir())
    brn_parent = find_package("thumbbrain", brain_dir())
    trn_parent = find_package("thumbtrain", paths.training_dir())
    py_ok = py.exists()
    eng_ok = bool(eng_parent) or (py_ok and installed_in_venv("thumbengine", py))
    brn_ok = bool(brn_parent) or (py_ok and installed_in_venv("thumbbrain", py))
    trn_ok = bool(trn_parent) or (py_ok and installed_in_venv("thumbtrain", py))
    model_ok, model_path = _model_file()
    weights_ok, weights_missing = _weights()
    checks = {
        "python": {"ok": py_ok, "path": str(py)},
        "brain": {"ok": brn_ok, "path": str(brn_parent / "thumbbrain") if brn_parent else str(brain_dir() / "thumbbrain")},
        "engine": {"ok": eng_ok, "path": str(eng_parent / "thumbengine") if eng_parent else str(paths.engine_dir() / "thumbengine")},
        "model": {"ok": model_ok, "path": model_path},
        "weights": {"ok": weights_ok, "path": "; ".join(weights_missing) if weights_missing else "text encoder + VAE"},
        "trainer": {"ok": trn_ok, "path": str(trn_parent / "thumbtrain") if trn_parent else str(paths.training_dir() / "thumbtrain")},
    }
    if py_ok and (brn_ok or eng_ok):
        state = "ready" if (model_ok and weights_ok) else "model_missing"
    else:
        state = "missing"
    trainer = {"state": "ready" if (py_ok and trn_ok) else "missing"}
    return {"state": state, "checks": checks, "trainer": trainer, "brain": brn_ok and py_ok, "engine": eng_ok and py_ok,
            "images_ready": model_ok and weights_ok and eng_ok and py_ok,
            "engine_parent": str(eng_parent) if eng_parent else None,
            "brain_parent": str(brn_parent) if brn_parent else None,
            "trainer_parent": str(trn_parent) if trn_parent else None}


def resolve_modes(det: dict) -> tuple[str, str]:
    """(modo do Gerador, modo do treino).

    Gerador: 'real' (cérebro thumbbrain), 'engine' (só o motor thumbengine, sem conversa) ou 'demo'.
    Treino: 'real' ou 'demo'.
    """
    m = settings.load().get("engine_mode", "auto")
    if m == "demo" or os.environ.get("THUMBAPP_FORCE_DEMO") == "1":
        return "demo", "demo"
    gen = "real" if det.get("brain") else "engine" if (det.get("engine") and det.get("images_ready")) else ("real" if m == "real" else "demo")
    trn = "real" if (det["trainer"]["state"] == "ready" or m == "real") else "demo"
    return gen, trn


def _base_env(extra_path: str | None) -> dict:
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if extra_path:
        env["PYTHONPATH"] = extra_path + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


MOCKS = {"engine": "thumbapp.mock_engine", "train": "thumbapp.mock_train", "brain": "thumbapp.mock_brain"}


def _mock_cmd(kind: str, args: list[str]) -> tuple[list[str], str, dict]:
    if paths.FROZEN:
        return [sys.executable, "--run-mock", kind] + args, str(paths.appdata()), _base_env(None)
    env = _base_env(str(paths.APP_DIR))
    return [sys.executable, "-m", MOCKS[kind]] + args, str(paths.APP_DIR), env


def brain_command(request_file: Path, mode: str, det: dict) -> tuple[list[str], str, dict]:
    """Contrato v2: python -m thumbbrain chat --request turno.json.

    Modo 'engine' (cérebro ausente, motor presente): chama thumbengine direto com o pedido do contrato 2,
    que o app grava em <turno>.engine.json.
    """
    if mode == "demo":
        return _mock_cmd("brain", ["chat", "--request", str(request_file)])
    if mode == "engine":
        return engine_command(request_file.with_suffix(".engine.json"), "real", det)
    parent = det.get("brain_parent")
    cwd = parent or (str(brain_dir()) if brain_dir().exists() else str(paths.project_root()))
    extra = os.pathsep.join(x for x in (parent, det.get("engine_parent")) if x)  # o cérebro importa thumbengine
    cmd = [str(_python()), "-m", "thumbbrain", "chat", "--request", str(request_file)]
    if not det.get("images_ready"):
        cmd.append("--mock")  # pesos do motor ainda não baixados: cérebro real, imagens MOCK dele
    return cmd, cwd, _base_env(extra or None)


def engine_command(request_file: Path, mode: str, det: dict) -> tuple[list[str], str, dict]:
    args = ["generate", "--request", str(request_file)]
    if mode == "demo":
        return _mock_cmd("engine", args)
    parent = det.get("engine_parent")
    cwd = parent or (str(paths.engine_dir()) if paths.engine_dir().exists() else str(paths.project_root()))
    return [str(_python()), "-m", "thumbengine"] + args, cwd, _base_env(parent)


def trainer_command(args: list[str], mode: str, det: dict) -> tuple[list[str], str, dict]:
    if mode == "demo":
        return _mock_cmd("train", args)
    parent = det.get("trainer_parent")
    cwd = parent or (str(paths.training_dir()) if paths.training_dir().exists() else str(paths.project_root()))
    return [str(_python()), "-m", "thumbtrain"] + args, cwd, _base_env(parent)


def friendly_error(message: str | None, tail: str = "") -> str:
    """Traduz erros técnicos comuns para texto do usuário."""
    blob = ((message or "") + "\n" + tail).lower()
    if "out of memory" in blob or "outofmemory" in blob or "cuda error: out" in blob:
        return S("errors.vram")
    if "no module named 'thumbengine'" in blob or 'no module named "thumbengine"' in blob:
        return S("errors.engine_missing")
    return message or S("errors.engine_silent")
