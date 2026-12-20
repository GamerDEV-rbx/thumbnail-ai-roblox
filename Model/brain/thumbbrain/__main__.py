"""Command line of the brain (ARCHITECTURE.md, v2).

    python -m thumbbrain chat --request turno.json [--mock]
    python -m thumbbrain doctor [--text]

Run with the venv Python from the Model\\brain folder. Events are JSON lines on stdout:
activity, message_delta, generation (engine events, passed through), done, error.
"""

from __future__ import annotations

import argparse
import os
import sys
import traceback


def _prepare_env() -> None:
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ["USE_HUB_KERNELS"] = "0"  # no code downloads at model load
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("HF_HOME", r"C:\Users\YOUR_USER\ThumbAI\cache\hf")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    import warnings

    warnings.filterwarnings("ignore")


def cmd_chat(args) -> int:
    from thumbengine import events

    from .brain import Brain, BrainError, load_brain_config
    from .protocol import TurnError, load_turn_file, parse_turn

    try:
        cfg = load_brain_config()
        data = load_turn_file(args.request)
        turn = parse_turn(data)
        events.set_request_id(turn.turn_id)
        result = Brain(cfg, force_mock=args.mock).run(turn)
        try:
            from thumbengine.config import load_config
            from thumbengine.diskcap import enforce

            enforce(load_config())  # user rule: generated images stay under the disk cap
        except Exception:
            traceback.print_exc()
        events.emit("done", **result)
        return 0
    except (TurnError, BrainError) as e:
        events.error(str(e))
        return 1
    except BaseException as e:  # noqa: BLE001
        traceback.print_exc()
        events.error(f"Erro inesperado ({type(e).__name__}): {e}")
        return 1


def cmd_doctor(args) -> int:
    from thumbengine import events

    from .doctor import format_text, run_doctor

    report = run_doctor()
    if args.text:
        events.write_text(format_text(report))
    else:
        events.emit("done", images=[], doctor=report)
    return 0


def main(argv: list[str] | None = None) -> int:
    from thumbengine import events

    _prepare_env()
    events.isolate_stdout()
    ap = argparse.ArgumentParser(prog="thumbbrain", description="Cérebro do assistente de thumbnails Roblox")
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("chat", help="processa um turno da conversa")
    c.add_argument("--request", required=True)
    c.add_argument("--mock", action="store_true", help="sem modelos: planejamento por regras e imagens MOCK")
    d = sub.add_parser("doctor", help="mostra quais provedores e ferramentas estão disponíveis")
    d.add_argument("--text", action="store_true")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        if e.code not in (0, None):
            events.error("Comando inválido. Use: chat --request turno.json ou doctor.")
        return int(e.code or 0)
    return cmd_chat(args) if args.command == "chat" else cmd_doctor(args)


if __name__ == "__main__":
    sys.exit(main())
