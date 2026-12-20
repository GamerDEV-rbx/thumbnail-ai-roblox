"""Command line of the generation engine (contract 2 in ARCHITECTURE.md).

    python -m thumbengine generate --request pedido.json [--dry-run]
    python -m thumbengine doctor [--text]
    python -m thumbengine serve

Run it with the venv Python from the Model\\engine folder (or with Model\\engine on
PYTHONPATH). Events are JSON lines on stdout; logs and tracebacks go to stderr.
Exit code: 0 after "done", 1 after "error".
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback


def _prepare_env() -> None:
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    # transformers 5 would otherwise download optimized layers ("hub kernels") from the internet at load time
    os.environ["USE_HUB_KERNELS"] = "0"
    os.environ.setdefault("DIFFUSERS_VERBOSITY", "error")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HOME", r"C:\Users\YOUR_USER\ThumbAI\cache\hf")
    try:
        import warnings

        warnings.filterwarnings("ignore")
    except Exception:
        pass


def _friendly(exc: BaseException) -> str:
    from .config import ConfigError
    from .pipeline import EngineError
    from .request import RequestError

    if isinstance(exc, (RequestError, ConfigError, EngineError)):
        return str(exc)
    name = type(exc).__name__
    if name == "OutOfMemoryError":
        return ("Memória de vídeo insuficiente. Feche jogos e outros programas que usam a GPU, "
                "ou escolha uma qualidade menor.")
    if isinstance(exc, MemoryError):
        return "Memória RAM insuficiente. Feche outros programas e tente de novo."
    if isinstance(exc, KeyboardInterrupt):
        return "Geração cancelada."
    return f"Erro inesperado ({name}): {exc}"


def cmd_generate(args) -> int:
    from . import events
    from .config import load_config
    from .pipeline import Engine
    from .request import load_request_file, parse_request

    try:
        cfg = load_config()
        if cfg.runtime.get("offline", True):
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
        data = load_request_file(args.request)
        req = parse_request(data, cfg)
        events.set_request_id(req.request_id)
        engine = Engine(cfg, keep_loaded=bool(cfg.runtime.get("keep_models_loaded", False)))
        if args.dry_run:
            info = engine.dry_run(req)
            events.status("Simulação: nada foi carregado")
            events.done([], req.seed, info["prompts"][0] if info["prompts"] else "", dry_run=True, plan=info)
            return 0
        events.status("Preparando")
        result = engine.generate(req)
        events.done(result.pop("images"), result.pop("seed"), result.pop("prompt_used"), **result)
        return 0
    except BaseException as e:  # noqa: BLE001 - every failure becomes an "error" event
        traceback.print_exc()
        events.error(_friendly(e))
        return 1


def cmd_doctor(args) -> int:
    from . import events
    from .config import load_config
    from .doctor import format_text, run_doctor

    try:
        cfg = load_config()
        report = run_doctor(cfg)
    except BaseException as e:  # noqa: BLE001
        traceback.print_exc()
        events.error(_friendly(e))
        return 1
    if args.text:
        events.write_text(format_text(report))
        return 0 if report["ok"] else 1
    for prob in report["problems"]:
        events.status(prob, level="problem")
    for w in report["warnings"]:
        events.status(w, level="warning")
    events.done([], None, "", doctor=report)
    return 0 if report["ok"] else 1


def cmd_serve(args) -> int:
    """One JSON request per stdin line; models stay loaded between requests."""
    from . import events
    from .config import load_config
    from .pipeline import Engine
    from .request import parse_request

    engine = None
    events.status("Motor pronto", ready=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        events.set_request_id(None)
        try:
            data = json.loads(line)
            if isinstance(data, dict) and data.get("cmd") == "quit":
                break
            events.set_request_id(data.get("id") if isinstance(data, dict) else None)
            cfg = load_config()
            if cfg.runtime.get("offline", True):
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
            req = parse_request(data, cfg)
            if engine is None:
                engine = Engine(cfg, keep_loaded=True)
            else:
                engine.cfg = cfg
            if isinstance(data, dict) and data.get("dry_run"):
                info = engine.dry_run(req)
                events.done([], req.seed, info["prompts"][0] if info["prompts"] else "", dry_run=True, plan=info)
                continue
            result = engine.generate(req)
            events.done(result.pop("images"), result.pop("seed"), result.pop("prompt_used"), **result)
        except json.JSONDecodeError:
            events.error("Linha recebida não é um JSON válido.")
        except BaseException as e:  # noqa: BLE001
            traceback.print_exc()
            events.error(_friendly(e))
            if isinstance(e, KeyboardInterrupt):
                return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    from . import events

    _prepare_env()
    events.isolate_stdout()
    parser = argparse.ArgumentParser(prog="thumbengine", description="Motor de thumbnails e ícones (FLUX 3 Image Klein)")
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate", help="gera imagens a partir de um pedido JSON")
    g.add_argument("--request", required=True, help="caminho do pedido JSON")
    g.add_argument("--dry-run", action="store_true", help="valida o pedido e mostra o prompt final sem carregar o modelo")
    d = sub.add_parser("doctor", help="verifica arquivos, pacotes e GPU")
    d.add_argument("--text", action="store_true", help="saída legível em vez de JSON")
    sub.add_parser("serve", help="lê um pedido JSON por linha no stdin e mantém o modelo carregado")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        if e.code not in (0, None):
            events.error("Comando inválido. Use: generate --request pedido.json, doctor ou serve.")
        return int(e.code or 0)
    if args.command == "generate":
        return cmd_generate(args)
    if args.command == "doctor":
        return cmd_doctor(args)
    return cmd_serve(args)


if __name__ == "__main__":
    sys.exit(main())
