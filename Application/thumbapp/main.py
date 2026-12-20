"""Ponto de entrada do Gerador e do Estúdio.

    python app.py                 Gerador (janela)
    python app.py --studio        Estúdio de treino (janela)
    python app.py --demo          força o modo demo nesta execução
    python app.py --browser       abre no navegador padrão em vez da janela
    python app.py --server-only   só o servidor (imprime a URL em JSON; usado nos testes)

Se o app já estiver aberto, uma segunda execução só pede para a primeira abrir a janela
(assim Gerador e Estúdio dividem a mesma fila de GPU).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import urllib.request

from . import paths


def _instance_file():
    return paths.appdata() / "instance.json"


def _forward(app: str) -> bool:
    try:
        data = json.loads(_instance_file().read_text(encoding="utf-8"))
        port, token = int(data["port"]), str(data["token"])
    except Exception:
        return False
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/open_window", data=json.dumps({"app": app}).encode(),
                                     headers={"X-Token": token, "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:  # noqa: S310 (localhost)
            return r.status == 200
    except Exception:
        return False


def _claim(srv) -> None:
    try:
        _instance_file().write_text(json.dumps({"port": srv.port, "token": srv.token, "pid": os.getpid()}), encoding="utf-8")
    except OSError:
        pass


def _release() -> None:
    try:
        data = json.loads(_instance_file().read_text(encoding="utf-8"))
        if data.get("pid") == os.getpid():
            _instance_file().unlink()
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--run-mock"] and len(argv) > 1:  # usado pelo .exe para rodar os mocks em subprocesso
        from . import mock_brain, mock_engine, mock_train

        mod = {"engine": mock_engine, "train": mock_train, "brain": mock_brain}.get(argv[1], mock_brain)
        return mod.main(argv[2:])

    ap = argparse.ArgumentParser(prog="ThumbnailAI")
    ap.add_argument("--studio", action="store_true", help="abre o Estúdio de treino")
    ap.add_argument("--demo", action="store_true", help="força o modo demo nesta execução")
    ap.add_argument("--browser", action="store_true", help="abre no navegador padrão")
    ap.add_argument("--server-only", action="store_true", help="só o servidor local")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--debug", action="store_true", help="ferramentas de desenvolvedor na janela")
    args = ap.parse_args(argv)
    app = "studio" if args.studio else "gerador"
    if args.demo:
        os.environ["THUMBAPP_FORCE_DEMO"] = "1"

    windowed = not (args.server_only or args.browser)
    if windowed and _forward(app):
        return 0

    from . import server
    from .api import Context

    ctx = Context()
    srv = server.start(ctx, args.port)
    try:
        if args.server_only:
            print(json.dumps({"url": srv.url(app), "port": srv.port, "token": srv.token}), flush=True)
            threading.Event().wait()
        elif args.browser:
            import webbrowser

            ctx.open_window = lambda a: webbrowser.open(srv.url(a))
            webbrowser.open(srv.url(app))
            print(srv.url(app), flush=True)
            threading.Event().wait()
        else:
            _claim(srv)
            from . import window

            window.run(ctx, srv, app, debug=args.debug)
    except KeyboardInterrupt:
        pass
    finally:
        ctx.shutdown()
        _release()
        srv.shutdown()
    return 0
