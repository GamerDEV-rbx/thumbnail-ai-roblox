"""Baixa os pesos que o motor e o treino precisam, para C:\\Users\\YOUR_USER\\ThumbAI\\models.

Uso (com qualquer Python 3.9+, sem pacotes extras):

    python Model\\scripts\\download_weights.py --list
    python Model\\scripts\\download_weights.py                      (só o necessário para gerar)
    python Model\\scripts\\download_weights.py --with training-base  (também o modelo base do treino local)
    python Model\\scripts\\download_weights.py --with brain-qwen3.5-4b

O download continua de onde parou (arquivos .part), confere o SHA-256 de cada peso e
pula o que já está completo. Nada aqui é baixado sem você rodar o script.
Repositórios usados são públicos (sem login no Hugging Face).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

MODELS = Path(os.environ.get("THUMBAI_MODELS", r"C:\Users\YOUR_USER\ThumbAI\models"))
HF = "https://huggingface.co"
CHUNK = 8 * 1024 * 1024

# (grupo, repo, arquivo no repo, destino relativo a MODELS, tamanho em bytes, sha256 ou None)
FILES = [
    # Codificador de texto do FLUX 3 Image Klein: Qwen3-VL-4B-Instruct, byte a byte igual ao text_encoder/ do pacote da BFL.
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "model-00001-of-00002.safetensors", "qwen3-vl-4b-instruct/model-00001-of-00002.safetensors", 4967229296, "30a01a0556622645a3cce87b655bbbbbc1f170c196099f1b666c93202c3339a9"),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "model-00002-of-00002.safetensors", "qwen3-vl-4b-instruct/model-00002-of-00002.safetensors", 3908490048, "046296a2a387efb43b0c997d5833c789604d168834f6e0d3064bf7bb13d002a6"),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "model.safetensors.index.json", "qwen3-vl-4b-instruct/model.safetensors.index.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "config.json", "qwen3-vl-4b-instruct/config.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "generation_config.json", "qwen3-vl-4b-instruct/generation_config.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "chat_template.json", "qwen3-vl-4b-instruct/chat_template.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "preprocessor_config.json", "qwen3-vl-4b-instruct/preprocessor_config.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "video_preprocessor_config.json", "qwen3-vl-4b-instruct/video_preprocessor_config.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "tokenizer.json", "qwen3-vl-4b-instruct/tokenizer.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "tokenizer_config.json", "qwen3-vl-4b-instruct/tokenizer_config.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "vocab.json", "qwen3-vl-4b-instruct/vocab.json", None, None),
    ("inference", "Qwen/Qwen3-VL-4B-Instruct", "merges.txt", "qwen3-vl-4b-instruct/merges.txt", None, None),
    # VAE do FLUX 3 Image Klein (o mesmo do FLUX.2), formato diffusers. Espelho público da Unsloth do pacote da BFL.
    ("inference", "unsloth/flux-3-image-klein-FP8", "vae/diffusion_pytorch_model.safetensors", "flux-3-image-klein/vae/diffusion_pytorch_model.safetensors", 336213556, "d64f3a68e1cc4f9f4e29b6e0da38a0204fe9a49f2d4053f0ec1fa1ca02f9c4b5"),
    ("inference", "unsloth/flux-3-image-klein-FP8", "vae/config.json", "flux-3-image-klein/vae/config.json", None, None),
    # Treino de LoRA: o modelo base (não destilado) em bf16, formato diffusers. O VAE e o codificador de texto são reaproveitados (links).
    ("training-base", "unsloth/flux-3-image-klein-base", "transformer/diffusion_pytorch_model-00001-of-00002.safetensors", "flux-3-image-klein-base/transformer/diffusion_pytorch_model-00001-of-00002.safetensors", 9887081880, "160026c6235e6a10842208d4f4077fd51018cdc525b57e69385a783d7a4d4b43"),
    ("training-base", "unsloth/flux-3-image-klein-base", "transformer/diffusion_pytorch_model-00002-of-00002.safetensors", "flux-3-image-klein-base/transformer/diffusion_pytorch_model-00002-of-00002.safetensors", 1189878064, "1b4a893a94561112c9cfc2d69f4043d6686e012b050a9c7149d064e23d92413a"),
    ("training-base", "unsloth/flux-3-image-klein-base", "transformer/diffusion_pytorch_model.safetensors.index.json", "flux-3-image-klein-base/transformer/diffusion_pytorch_model.safetensors.index.json", None, None),
    ("training-base", "unsloth/flux-3-image-klein-base", "transformer/config.json", "flux-3-image-klein-base/transformer/config.json", None, None),
    ("training-base", "unsloth/flux-3-image-klein-base", "modular_model_index.json", "flux-3-image-klein-base/modular_model_index.json", None, None),
    # Cérebro local opcional, mais forte que o padrão (o padrão reaproveita o Qwen3-VL-4B acima, sem download extra).
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "model.safetensors-00001-of-00002.safetensors", "qwen3.5-4b/model.safetensors-00001-of-00002.safetensors", 5329398688, "26a93f066e1916adb13453dae5a0c707c0fbc71299ed98779571a907b8e74c61"),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "model.safetensors-00002-of-00002.safetensors", "qwen3.5-4b/model.safetensors-00002-of-00002.safetensors", 3990429408, "cb544bd9bfae93dc59b0f22b292f5933573854a7f9b97835c67060d7d910e188"),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "model.safetensors.index.json", "qwen3.5-4b/model.safetensors.index.json", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "config.json", "qwen3.5-4b/config.json", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "chat_template.jinja", "qwen3.5-4b/chat_template.jinja", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "preprocessor_config.json", "qwen3.5-4b/preprocessor_config.json", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "video_preprocessor_config.json", "qwen3.5-4b/video_preprocessor_config.json", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "tokenizer.json", "qwen3.5-4b/tokenizer.json", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "tokenizer_config.json", "qwen3.5-4b/tokenizer_config.json", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "vocab.json", "qwen3.5-4b/vocab.json", None, None),
    ("brain-qwen3.5-4b", "Qwen/Qwen3.5-4B", "merges.txt", "qwen3.5-4b/merges.txt", None, None),
]

# Pastas do pacote base de treino que reaproveitam arquivos já baixados (hardlink, sem ocupar espaço de novo).
TRAINING_LINKS = [
    ("flux-3-image-klein/vae", "flux-3-image-klein-base/vae"),
    ("qwen3-vl-4b-instruct", "flux-3-image-klein-base/text_encoder"),
]


def human(n: int | None) -> str:
    if not n:
        return "pequeno"
    return f"{n / 1e9:.2f} GB" if n >= 1e8 else f"{n / 1e6:.1f} MB"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def download(repo: str, name: str, dest: Path, size: int | None, sha: str | None, verify: bool) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and (size is None or dest.stat().st_size == size):
        if sha and verify:
            print(f"  conferindo {dest.name} ...", flush=True)
            if sha256_of(dest) != sha:
                print(f"  SHA-256 diferente, baixando de novo: {dest.name}")
                dest.unlink()
            else:
                print(f"  ok (já baixado): {dest.name}")
                return
        else:
            print(f"  ok (já baixado): {dest.name}")
            return
    part = dest.with_name(dest.name + ".part")
    url = f"{HF}/{repo}/resolve/main/{name}"
    token = os.environ.get("HF_TOKEN")
    for attempt in range(1, 8):
        have = part.stat().st_size if part.exists() else 0
        if size and have > size:
            part.unlink()
            have = 0
        req = urllib.request.Request(url, headers={"User-Agent": "thumbai-downloader/1.0"})
        if have:
            req.add_header("Range", f"bytes={have}-")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                if have and r.status != 206:
                    have = 0  # servidor ignorou o Range: recomeça
                    mode = "wb"
                else:
                    mode = "ab" if have else "wb"
                total = size or (have + int(r.headers.get("Content-Length") or 0))
                done = have
                last = time.time()
                with open(part, mode) as f:
                    while True:
                        chunk = r.read(CHUNK)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if time.time() - last > 2 and total:
                            print(f"\r  {dest.name}: {done / 1e9:.2f} / {total / 1e9:.2f} GB ({100 * done / total:.0f}%)", end="", flush=True)
                            last = time.time()
            print()
            if size and part.stat().st_size != size:
                raise IOError(f"tamanho final {part.stat().st_size}, esperado {size}")
            if sha:
                print(f"  conferindo SHA-256 de {dest.name} ...", flush=True)
                got = sha256_of(part)
                if got != sha:
                    part.unlink()
                    raise IOError("SHA-256 não confere; o arquivo foi apagado e será baixado de novo")
            os.replace(part, dest)
            print(f"  pronto: {dest}")
            return
        except (urllib.error.URLError, IOError, TimeoutError, ConnectionError) as e:
            wait = min(60, 5 * attempt)
            print(f"\n  falhou ({e}); tentando de novo em {wait} s (tentativa {attempt} de 7)")
            time.sleep(wait)
    raise SystemExit(f"Não consegui baixar {name} de {repo}. Rode o script de novo para continuar de onde parou.")


def link_tree(src: Path, dst: Path) -> None:
    if not src.is_dir():
        return
    dst.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.is_file() and not f.name.endswith(".part"):
            target = dst / f.name
            if target.exists():
                continue
            try:
                os.link(f, target)
            except OSError:
                shutil.copy2(f, target)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Baixa os pesos do Thumbnail AI")
    ap.add_argument("--with", dest="extra", action="append", default=[],
                    choices=["training-base", "brain-qwen3.5-4b"], help="grupos opcionais")
    ap.add_argument("--list", action="store_true", help="só lista o que seria baixado")
    ap.add_argument("--no-verify", action="store_true", help="não confere o SHA-256 de arquivos já baixados")
    args = ap.parse_args(argv)
    groups = {"inference", *args.extra}
    todo = [f for f in FILES if f[0] in groups]
    need = 0
    print(f"Destino: {MODELS}")
    for group, repo, name, rel, size, _sha in todo:
        dest = MODELS / rel
        have = dest.is_file() and (size is None or dest.stat().st_size == size)
        part = dest.with_name(dest.name + ".part")
        partial = part.stat().st_size if part.exists() else 0
        if not have and size:
            need += size - partial
        print(f"  [{group}] {repo} / {name}  {human(size)}  {'já baixado' if have else ''}")
    print(f"Falta baixar cerca de {need / 1e9:.1f} GB.")
    if args.list:
        return 0
    MODELS.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(MODELS).free
    if free < need + 2e9:
        print(f"Espaço livre insuficiente: {free / 1e9:.1f} GB livres, precisa de {need / 1e9:.1f} GB mais 2 GB de folga.")
        return 1
    for group, repo, name, rel, size, sha in todo:
        print(f"[{group}] {repo}/{name}")
        download(repo, name, MODELS / rel, size, sha, verify=not args.no_verify)
    if "training-base" in groups:
        for src, dst in TRAINING_LINKS:
            link_tree(MODELS / src, MODELS / dst)
        print("Pacote base de treino montado em", MODELS / "flux-3-image-klein-base")
    print("Tudo pronto. Confira com: python -m thumbengine doctor --text (na pasta Model\\engine, com o Python do venv)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
