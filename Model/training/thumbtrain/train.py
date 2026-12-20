"""`train`: LoRA training for FLUX 3 Image Klein, local (8 GB, experimental) or cloud (recommended).

The trainer is the official diffusers script (vendor/train_dreambooth_lora_flux3_klein.py,
diffusers 0.43.0) on FLUX 3 Image Klein Base, the undistilled checkpoint Black Forest
Labs recommends for LoRA training. The finished LoRA is applied to the distilled Klein
at generation time.

- `local-8gb`: runs on this PC through launch_diffusers.py (4-bit transformer,
  streamed text encoder). Emits JSON-lines progress parsed from the trainer's log.
- `cloud`: builds a ready bundle (dataset + script + instructions) to upload to
  RunPod or Colab; the result comes back with `import-lora`.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from thumbengine import events

from . import TRAINING_DIR

VENDOR_SCRIPT = TRAINING_DIR / "vendor" / "train_dreambooth_lora_flux3_klein.py"
LAUNCHER = Path(__file__).resolve().parent / "launch_diffusers.py"
_STEPS = re.compile(r"Steps:\s*\d+%.*?\|\s*(\d+)/(\d+)")
_LOSS = re.compile(r"loss=([0-9.]+)")


class TrainError(Exception):
    pass


def load_profiles() -> dict[str, Any]:
    with open(TRAINING_DIR / "profiles.json", "r", encoding="utf-8") as f:
        return json.load(f)


def _dataset(cfg: dict[str, Any], name: str) -> tuple[Path, dict[str, Any]]:
    d = Path(cfg["datasets_dir"]) / name
    if not (d / "metadata.jsonl").is_file():
        raise TrainError(f"Dataset não encontrado: {d}. Rode antes: python -m thumbtrain build-dataset")
    manifest = {}
    if (d / "dataset.json").is_file():
        manifest = json.loads((d / "dataset.json").read_text(encoding="utf-8"))
    return d, manifest


def _args_to_cli(args: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for k, v in args.items():
        if k.startswith("_") or v is None or v is False:
            continue
        flag = f"--{k}"
        if v is True:
            out.append(flag)
        else:
            out.append(f"{flag}={v}")
    return out


def prepare_base_dir(cfg: dict[str, Any]) -> Path:
    """The folder the trainer reads: configs and hardlinks only (VAE, tokenizer), no weight copies.
    The transformer and text encoder weights come from the GGUF files (launch_diffusers.py)."""
    from . import ENGINE_DIR

    base = Path(cfg["base_model_dir"])
    (base / "transformer").mkdir(parents=True, exist_ok=True)
    src_cfg = ENGINE_DIR / "thumbengine" / "hf_configs" / "flux-3-image-klein-base" / "transformer" / "config.json"
    shutil.copy2(src_cfg, base / "transformer" / "config.json")
    links = [(Path(cfg["vae_dir"]), base / "vae", ("config.json", "diffusion_pytorch_model.safetensors")),
             (Path(cfg["text_encoder_config_dir"]), base / "text_encoder", None)]
    for src, dst, names in links:
        dst.mkdir(parents=True, exist_ok=True)
        for f in src.iterdir():
            if not f.is_file() or (names and f.name not in names) or f.suffix in (".gguf", ".part"):
                continue
            if f.suffix == ".safetensors" and names is None:
                continue
            target = dst / f.name
            if not target.exists():
                try:
                    os.link(f, target)
                except OSError:
                    if f.stat().st_size > 50_000_000:
                        raise TrainError(f"Não consegui criar o link para {f} (precisa estar no mesmo disco).")
                    shutil.copy2(f, target)
    return base


def check_local_base(cfg: dict[str, Any]) -> list[str]:
    missing = []
    for key in ("base_gguf", "text_encoder_gguf"):
        if not Path(cfg[key]).is_file():
            missing.append(cfg[key])
    for f in ("config.json", "diffusion_pytorch_model.safetensors"):
        if not (Path(cfg["vae_dir"]) / f).is_file():
            missing.append(str(Path(cfg["vae_dir"]) / f))
    for f in ("tokenizer.json", "config.json", "preprocessor_config.json"):
        if not (Path(cfg["text_encoder_config_dir"]) / f).is_file():
            missing.append(str(Path(cfg["text_encoder_config_dir"]) / f))
    return missing


def build_local_command(cfg: dict[str, Any], prof: dict[str, Any], dataset_dir: Path, trigger: str,
                        run_dir: Path, steps: int | None) -> list[str]:
    args = dict(prof["args"])
    if steps:
        args["max_train_steps"] = steps
    cli = [
        f"--pretrained_model_name_or_path={cfg['base_model_dir']}",
        f"--dataset_name={dataset_dir}",
        "--image_column=image",
        "--caption_column=text",
        f"--instance_prompt={trigger}",
        f"--output_dir={run_dir}",
    ]
    if prof.get("bnb"):
        bnb_path = run_dir / "bnb_config.json"
        bnb_path.write_text(json.dumps(prof["bnb"]), encoding="utf-8")
        cli.append(f"--bnb_quantization_config_path={bnb_path}")
    cli += _args_to_cli(args)
    return [sys.executable, str(LAUNCHER), str(VENDOR_SCRIPT), *cli]


def _sidecar(name: str, trigger: str, profile: str, dataset: str, steps: Any, extra: dict | None = None) -> dict:
    data = {
        "name": name,
        "trigger": trigger,
        "base_model": "flux-3-image-klein-base",
        "applies_to": "flux-3-image-klein (destilado)",
        "profile": profile,
        "dataset": dataset,
        "steps": steps,
        "scale": 1.0,
        "created": datetime.now().isoformat(timespec="seconds"),
    }
    data.update(extra or {})
    return data


def train_local(cfg: dict[str, Any], dataset_name: str, lora_name: str, steps: int | None, dry_run: bool) -> dict:
    prof = cfg["profiles"]["local-8gb"]
    dataset_dir, manifest = _dataset(cfg, dataset_name)
    trigger = manifest.get("trigger", "rbxthumb")
    limit = prof.get("max_images")
    if limit and manifest.get("images", 0) > limit:
        raise TrainError(
            f"O dataset tem {manifest.get('images')} imagens; o perfil local aceita até {limit} "
            "(as legendas pré-calculadas ficam na VRAM). Refaça o dataset com --max-images ou use o perfil cloud.")
    run_dir = Path(cfg["runs_dir"]) / lora_name
    run_dir.mkdir(parents=True, exist_ok=True)
    cmd = build_local_command(cfg, prof, dataset_dir, trigger, run_dir, steps)
    missing = check_local_base(cfg)
    plan = {"command": cmd, "run_dir": str(run_dir), "missing_files": missing, "trigger": trigger,
            "dataset_images": manifest.get("images")}
    if dry_run:
        return plan
    if missing:
        raise TrainError("Faltam arquivos do treino: " + ", ".join(missing))
    prepare_base_dir(cfg)
    import torch

    if not torch.cuda.is_available():
        raise TrainError("Nenhuma GPU CUDA encontrada.")
    free = torch.cuda.mem_get_info()[0] / 1e9
    if free < 6.5:
        raise TrainError(f"Só {free:.1f} GB de VRAM livres. Feche jogos e outros programas que usam a GPU.")
    env = dict(os.environ)
    env["THUMBTRAIN_STREAM_TEXT_ENCODER"] = "1" if prof.get("text_encoder_streaming") else "0"
    env["THUMBTRAIN_BASE_GGUF"] = str(cfg["base_gguf"])
    env["THUMBTRAIN_TE_GGUF"] = str(cfg["text_encoder_gguf"])
    env["THUMBTRAIN_TE_CONFIG"] = str(cfg["text_encoder_config_dir"])
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["USE_HUB_KERNELS"] = "0"
    env.setdefault("HF_HUB_OFFLINE", "1")
    events.status("Iniciando o treino local (as primeiras etapas pré-calculam legendas e latentes)")
    log_path = run_dir / "train.log"
    total_steps = int(steps or prof["args"]["max_train_steps"])
    last_step = -1
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, cwd=str(run_dir))
        buf = b""
        assert proc.stdout is not None
        while True:
            ch = proc.stdout.read(1)
            if not ch:
                break
            if ch in (b"\r", b"\n"):
                line = buf.decode("utf-8", errors="replace")
                buf = b""
                if not line.strip():
                    continue
                log.write(line + "\n")
                m = _STEPS.search(line)
                if m:
                    step, total = int(m.group(1)), int(m.group(2))
                    if step != last_step:
                        last_step = step
                        loss = _LOSS.search(line)
                        events.emit("progress", step=step, total=total, preview=None,
                                    loss=float(loss.group(1)) if loss else None)
                elif "Caching latents" in line and "%" not in line:
                    events.status("Pré-calculando latentes e legendas")
            else:
                buf += ch
        code = proc.wait()
    if code != 0:
        raise TrainError(f"O treino parou com erro (código {code}). Veja o log: {log_path}")
    weights = run_dir / "pytorch_lora_weights.safetensors"
    if not weights.is_file():
        raise TrainError(f"O treino terminou mas o LoRA não foi encontrado em {run_dir}.")
    loras = Path(cfg["loras_dir"])
    loras.mkdir(parents=True, exist_ok=True)
    dest = loras / f"{lora_name}.safetensors"
    shutil.copy2(weights, dest)
    dest.with_suffix(".json").write_text(
        json.dumps(_sidecar(lora_name, trigger, "local-8gb", dataset_name, total_steps), ensure_ascii=False, indent=2),
        encoding="utf-8")
    return {"lora": str(dest), "log": str(log_path), "trigger": trigger}


CLOUD_SCRIPT = """#!/usr/bin/env bash
# Treino de LoRA do FLUX 3 Image Klein na nuvem (RunPod, Colab ou outra GPU Linux com 24 GB ou mais).
# Gerado pelo thumbtrain em {created}. Rode dentro desta pasta: bash train_cloud.sh
set -euo pipefail
cd "$(dirname "$0")"
python -m pip install -q "diffusers==0.43.0" transformers accelerate peft bitsandbytes datasets tensorboard prodigyopt huggingface_hub
# O modelo base vem do espelho público da Unsloth (sem login): só as pastas transformer, vae e text_encoder.
python - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download("unsloth/flux-3-image-klein-base", local_dir="base",
                  allow_patterns=["transformer/*", "vae/*", "text_encoder/*", "modular_model_index.json"])
PY
python train_dreambooth_lora_flux3_klein.py \\
  --pretrained_model_name_or_path=base \\
  --dataset_name=dataset \\
  --image_column=image --caption_column=text \\
  --instance_prompt="{trigger}" \\
  --output_dir=output \\
{args}
mkdir -p result
cp output/pytorch_lora_weights.safetensors "result/{name}.safetensors"
echo "Pronto: result/{name}.safetensors (baixe este arquivo e importe com thumbtrain import-lora)"
"""

CLOUD_README = """Treino na nuvem: {name}

1. Crie uma conta no RunPod (runpod.io) e adicione crédito (uma hora de RTX 4090 custa pouco).
2. Em Pods, clique em Deploy e escolha uma GPU com 24 GB ou mais (RTX 4090, L40S, A6000 ou H100).
   Template: "RunPod PyTorch" (qualquer versão recente com CUDA 12 ou 13). Disco: 60 GB.
3. Abra o Jupyter do pod, envie o arquivo {zip_name} para /workspace e, no Terminal:
     cd /workspace && unzip {zip_name} -d {name} && cd {name} && bash train_cloud.sh
4. Espere terminar (cerca de 1 a 2 horas para {steps} passos numa RTX 4090). O log mostra "Steps: x/{steps}".
5. Baixe result/{name}.safetensors pelo Jupyter (botão direito, Download) e desligue o pod (Stop e Terminate) para não pagar mais.
6. No PC, importe o LoRA:
     C:\\Users\\YOUR_USER\\ThumbAI\\venv\\Scripts\\python.exe -m thumbtrain import-lora --file CAMINHO\\{name}.safetensors --name {name} --trigger {trigger}
   (rode na pasta Model\\training). Ele vai para C:\\Users\\YOUR_USER\\ThumbAI\\loras e aparece no Gerador.

Google Colab: crie um notebook com GPU A100 ou L4, envie o zip, e rode numa célula:
     !unzip -q {zip_name} -d {name} && cd {name} && bash train_cloud.sh

Gatilho do LoRA (vai no começo do prompt automaticamente): {trigger}
"""


def build_cloud_bundle(cfg: dict[str, Any], dataset_name: str, lora_name: str, steps: int | None) -> dict:
    prof = cfg["profiles"]["cloud"]
    dataset_dir, manifest = _dataset(cfg, dataset_name)
    trigger = manifest.get("trigger", "rbxthumb")
    args = dict(prof["args"])
    if steps:
        args["max_train_steps"] = steps
    bundle = Path(cfg["cloud_dir"]) / lora_name
    if bundle.exists():
        shutil.rmtree(bundle)
    (bundle / "dataset").mkdir(parents=True)
    for f in dataset_dir.iterdir():
        if f.is_file():
            shutil.copy2(f, bundle / "dataset" / f.name)
    shutil.copy2(VENDOR_SCRIPT, bundle / VENDOR_SCRIPT.name)
    arg_lines = " \\\n".join(f"  {shlex.quote(a)}" for a in _args_to_cli(args))
    (bundle / "train_cloud.sh").write_text(
        CLOUD_SCRIPT.format(created=datetime.now().isoformat(timespec="seconds"), trigger=trigger, args=arg_lines,
                            name=lora_name), encoding="utf-8", newline="\n")
    zip_path = bundle.parent / f"{lora_name}.zip"
    (bundle / "LEIA-ME.txt").write_text(
        CLOUD_README.format(name=lora_name, zip_name=zip_path.name, steps=args["max_train_steps"], trigger=trigger),
        encoding="utf-8")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in bundle.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(bundle))
    return {"bundle": str(bundle), "zip": str(zip_path), "instructions": str(bundle / "LEIA-ME.txt"), "trigger": trigger}


def import_lora(cfg: dict[str, Any], file: Path, name: str, trigger: str, dataset: str | None) -> dict:
    if not file.is_file():
        raise TrainError(f"Arquivo não encontrado: {file}")
    if file.suffix != ".safetensors":
        raise TrainError("O LoRA deve ser um arquivo .safetensors.")
    loras = Path(cfg["loras_dir"])
    loras.mkdir(parents=True, exist_ok=True)
    dest = loras / f"{name}.safetensors"
    shutil.copy2(file, dest)
    dest.with_suffix(".json").write_text(
        json.dumps(_sidecar(name, trigger, "cloud", dataset or "", None), ensure_ascii=False, indent=2), encoding="utf-8")
    return {"lora": str(dest), "trigger": trigger}
