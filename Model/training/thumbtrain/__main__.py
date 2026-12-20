"""Command line of the training tools (contract 3 in ARCHITECTURE.md).

    python -m thumbtrain build-dataset --kinds thumbnail,icon,character --tiers alto,user [--name NOME]
    python -m thumbtrain train --profile local-8gb|cloud [--dataset NOME] [--name NOME_DO_LORA] [--dry-run]
    python -m thumbtrain import-lora --file arquivo.safetensors --name NOME --trigger rbxthumb

Run with the venv Python from the Model\\training folder. Events are JSON lines on stdout
(status, progress, done, error), the same format as the engine.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import traceback
from datetime import datetime
from pathlib import Path

from . import PROJECT_DIR


def _split(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def main(argv: list[str] | None = None) -> int:
    from thumbengine import events

    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ["USE_HUB_KERNELS"] = "0"  # no code downloads at model load (inherited by the trainer)
    events.isolate_stdout()
    ap = argparse.ArgumentParser(prog="thumbtrain", description="Dataset e treino de LoRA do FLUX 3 Image Klein")
    sub = ap.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build-dataset", help="monta o dataset a partir de References\\index.jsonl")
    b.add_argument("--kinds", default="thumbnail,icon,character")
    b.add_argument("--tiers", default="alto,user")
    b.add_argument("--name", default=None, help="nome do dataset (padrão: roblox-AAAAMMDD)")
    b.add_argument("--references", default=str(PROJECT_DIR / "References"), help="pasta References")
    b.add_argument("--out", default=None, help="pasta raiz dos datasets (padrão: profiles.json)")
    b.add_argument("--trigger", default="rbxthumb")
    b.add_argument("--max-images", type=int, default=None)
    b.add_argument("--min-side", type=int, default=256)

    t = sub.add_parser("train", help="treina o LoRA (local) ou prepara o pacote para a nuvem")
    t.add_argument("--profile", required=True, choices=["local-8gb", "cloud"])
    t.add_argument("--dataset", default=None, help="nome do dataset (padrão: o mais recente)")
    t.add_argument("--name", default=None, help="nome do LoRA (padrão: roblox-style-AAAAMMDD)")
    t.add_argument("--steps", type=int, default=None)
    t.add_argument("--dry-run", action="store_true", help="mostra o comando e confere os arquivos sem treinar")

    c = sub.add_parser("caption-library", help="legendas detalhadas e marcação de cara de IA no conjunto de treino")
    c.add_argument("--references", default=str(PROJECT_DIR / "References"))
    c.add_argument("--limit", type=int, default=None, help="no máximo N imagens nesta rodada (continua depois)")
    c.add_argument("--no-apply", action="store_true", help="só legenda, sem gravar no References")

    i = sub.add_parser("import-lora", help="importa um LoRA treinado na nuvem")
    i.add_argument("--file", required=True)
    i.add_argument("--name", required=True)
    i.add_argument("--trigger", default="rbxthumb")
    i.add_argument("--dataset", default=None)

    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        if e.code not in (0, None):
            events.error("Comando inválido. Use build-dataset, train ou import-lora.")
        return int(e.code or 0)

    from .dataset import DatasetError, build_dataset
    from .train import TrainError, build_cloud_bundle, import_lora, load_profiles, train_local

    try:
        cfg = load_profiles()
        stamp = datetime.now().strftime("%Y%m%d")
        if args.command == "build-dataset":
            name = args.name or f"roblox-{stamp}"
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name):
                raise DatasetError("Nome do dataset: use só letras, números, ponto, hífen e sublinhado.")
            out_root = Path(args.out or cfg["datasets_dir"])
            events.status("Lendo as referências")
            res = build_dataset(
                references_dir=Path(args.references),
                out_root=out_root,
                name=name,
                kinds=_split(args.kinds),
                tiers=_split(args.tiers),
                trigger=args.trigger,
                max_images=args.max_images,
                min_side=args.min_side,
                progress=lambda n, total: events.progress(n, total),
            )
            events.done([], None, "", dataset=str(res.out_dir), image_count=res.written, by_kind=res.by_kind,
                        by_tier=res.by_tier, by_source=res.by_source, skipped=res.skipped)
            return 0

        if args.command == "train":
            ds_root = Path(cfg["datasets_dir"])
            dataset = args.dataset
            if not dataset:
                cands = sorted((p for p in ds_root.glob("*") if (p / "metadata.jsonl").is_file()),
                               key=lambda p: p.stat().st_mtime, reverse=True) if ds_root.is_dir() else []
                if not cands:
                    raise TrainError("Nenhum dataset encontrado. Rode antes: python -m thumbtrain build-dataset")
                dataset = cands[0].name
            name = args.name or f"roblox-style-{stamp}"
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name):
                raise TrainError("Nome do LoRA: use só letras, números, ponto, hífen e sublinhado.")
            if args.profile == "cloud":
                events.status("Montando o pacote para treinar na nuvem")
                info = build_cloud_bundle(cfg, dataset, name, args.steps)
                events.done([], None, "", profile="cloud", **info)
                return 0
            events.status("Conferindo o treino local")
            info = train_local(cfg, dataset, name, args.steps, args.dry_run)
            events.done([], None, "", profile="local-8gb", dry_run=bool(args.dry_run), **info)
            return 0

        if args.command == "caption-library":
            from .caption import run as caption_run

            info = caption_run(Path(args.references), Path(cfg["text_encoder_gguf"]),
                               Path(cfg["text_encoder_gguf"]).with_name("mmproj-Qwen3VL-4B-Instruct-F16.gguf"),
                               Path(cfg["text_encoder_config_dir"]),
                               Path(cfg["runs_dir"]).parent / "captions", args.limit,
                               lambda n, total: events.progress(n, total), events.status, apply=not args.no_apply)
            events.done([], None, "", **info)
            return 0
        info = import_lora(cfg, Path(args.file), args.name, args.trigger, args.dataset)
        events.done([], None, "", **info)
        return 0
    except (DatasetError, TrainError) as e:
        events.error(str(e))
        return 1
    except BaseException as e:  # noqa: BLE001
        traceback.print_exc()
        events.error(f"Erro inesperado ({type(e).__name__}): {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
