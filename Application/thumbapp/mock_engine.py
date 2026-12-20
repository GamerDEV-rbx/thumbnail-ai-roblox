"""Motor falso para o modo demo. Mesmo CLI e mesmos eventos do contrato 2:

    python -m thumbapp.mock_engine generate --request pedido.json

Escreve as imagens em THUMBAPP_DEMO_OUT (padrão: THUMBAI_APPDATA/demo-outputs). Nunca em Outputs\\.
Um prompt com "#erro" simula falta de VRAM, para testar o estado de erro.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

STEPS = {"low": 8, "medium": 16, "high": 24, "xhigh": 32}


def emit(**ev) -> None:
    sys.stdout.write(json.dumps(ev, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="thumbapp.mock_engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--request", required=True)
    a = ap.parse_args(argv)

    req = json.loads(Path(a.request).read_text(encoding="utf-8"))
    w, h = req.get("size") or [1920, 1080]
    count = int(req.get("count") or 1)
    seed = req.get("seed")
    seed = int(seed) if seed is not None else random.randrange(1, 99999)
    total = STEPS.get(req.get("quality"), 16)
    out_root = Path(os.environ.get("THUMBAPP_DEMO_OUT") or Path.home() / "ThumbAI" / "app" / "demo-outputs")
    day = out_root / datetime.now().strftime("%Y-%m-%d")
    stamp = datetime.now().strftime("%H%M%S")

    from thumbapp import mockart  # Pillow só aqui

    emit(type="status", message="Carregando modelo (demo)")
    time.sleep(1.0)
    if req.get("reference_images"):
        emit(type="status", message="Lendo %d referência%s" % (len(req["reference_images"]), "s" if len(req["reference_images"]) > 1 else ""))
        time.sleep(0.5)
    emit(type="status", message="Montando prompt com as regras de CTR")
    time.sleep(0.5)
    preview = day / f"preview-{stamp}-{seed}.jpg"
    for i in range(1, total + 1):
        if i == 2:
            mockart.save(seed, w, h, "", preview, small=True)
        if "#erro" in (req.get("prompt") or "") and i == 3:
            sys.stderr.write("torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 1.20 GiB (demo)\n")
            sys.stderr.flush()
            emit(type="error", message="CUDA out of memory (demo)")
            return 1
        emit(type="progress", step=i, total=total, preview=str(preview) if i >= 2 else None)
        time.sleep(0.12 + random.random() * 0.08)
    emit(type="status", message=f"Ajustando para {w}x{h}")
    images = []
    for k in range(count):
        p = day / f"demo-{stamp}-{seed + k}.png"
        mockart.save(seed + k, w, h, f"demo  ·  {w}x{h}  ·  seed {seed + k}", p)
        images.append(str(p))
    try:
        preview.unlink()
    except OSError:
        pass
    kind = "Ícone quadrado" if req.get("mode") == "icon" else "Thumbnail 16:9"
    game = (req.get("game") or {}).get("name")
    used = (f"{kind} de jogo Roblox. {req.get('prompt') or 'Inspirado nas referências.'}. Sujeito único e grande, expressão forte, "
            f"contraste alto, fundo simples" + (", sem texto." if req.get("mode") == "icon" else ", no máximo duas palavras de texto grande com contorno, legível em tamanho pequeno.")
            + (f" Jogo: {game}." if game else "") + " (Modo demo: este texto é um exemplo.)")
    emit(type="done", images=images, seed=seed, prompt_used=used)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
