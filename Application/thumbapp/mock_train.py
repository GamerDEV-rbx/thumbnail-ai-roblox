"""Treino falso para o modo demo. Mesmo CLI e eventos do contrato 3:

    python -m thumbapp.mock_train build-dataset --kinds thumbnail,icon --tiers alto,user
    python -m thumbapp.mock_train train --profile local-8gb

Não grava nenhum LoRA (para não poluir C:\\Users\\YOUR_USER\\ThumbAI\\loras com arquivos falsos).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time


def emit(**ev) -> None:
    sys.stdout.write(json.dumps(ev, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="thumbapp.mock_train")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("build-dataset")
    d.add_argument("--kinds", default="thumbnail,icon")
    d.add_argument("--tiers", default="alto,user")
    t = sub.add_parser("train")
    t.add_argument("--profile", default="local-8gb")
    a = ap.parse_args(argv)

    if a.cmd == "build-dataset":
        emit(type="status", message="Lendo index.jsonl (demo)")
        time.sleep(0.6)
        total = 24
        emit(type="status", message="Copiando imagens e legendas")
        for i in range(1, total + 1):
            emit(type="progress", step=i, total=total, message=f"imagem {i}/{total}  legenda ok")
            time.sleep(0.08)
        emit(type="done", message=f"Modo demo: dataset simulado com {total} imagens ({a.kinds}; {a.tiers}).")
        return 0

    emit(type="status", message="Carregando modelo base (demo)")
    time.sleep(0.8)
    emit(type="status", message="Preparando dataset")
    time.sleep(0.6)
    emit(type="status", message="Treinando")
    total = 200
    loss = 0.21
    for i in range(1, total + 1):
        loss = max(0.05, loss - 0.0006 + random.uniform(-0.004, 0.004))
        emit(type="progress", step=i, total=total, message=(f"step {i}/{total}  loss {loss:.4f}  lr 1.0e-4" if i % 10 == 0 else None))
        time.sleep(0.05)
    emit(type="done", message="Modo demo: nenhum LoRA foi salvo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
