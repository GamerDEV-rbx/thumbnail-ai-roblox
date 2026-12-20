"""`python -m thumbengine doctor`: what is installed, what is missing, what the GPU has free."""

from __future__ import annotations

import importlib
import shutil
import sys
from typing import Any

from .config import EngineConfig

EXPECTED_SIZES = {
    "flux-3-image-klein-Q8_0.gguf": 6092755872,
    "model-00001-of-00002.safetensors": 4967229296,
    "model-00002-of-00002.safetensors": 3908490048,
    "diffusion_pytorch_model.safetensors": 336213556,
    "Qwen3VL-4B-Instruct-F16.gguf": 8051286144,
}

PACKAGES = [
    ("torch", "torch", True),
    ("diffusers", "diffusers", True),
    ("transformers", "transformers", True),
    ("accelerate", "accelerate", True),
    ("gguf", "gguf", True),
    ("safetensors", "safetensors", True),
    ("PIL", "pillow", True),
    ("peft", "peft (LoRA)", True),
    ("bitsandbytes", "bitsandbytes (escritor de legenda em 4 bits)", False),
]


def _version(mod) -> str:
    return str(getattr(mod, "__version__", "?"))


def run_doctor(cfg: EngineConfig) -> dict[str, Any]:
    from .pipeline import missing_files

    report: dict[str, Any] = {"ok": True, "problems": [], "warnings": []}

    def problem(msg: str):
        report["ok"] = False
        report["problems"].append(msg)

    def warn(msg: str):
        report["warnings"].append(msg)

    report["python"] = {"version": sys.version.split()[0], "executable": sys.executable}
    if sys.version_info[:2] != (3, 11):
        warn(f"O motor foi testado com Python 3.11; este é {sys.version.split()[0]}.")
    if "ThumbAI" not in sys.prefix:
        warn(f"Este Python não é o venv C:\\Users\\YOUR_USER\\ThumbAI\\venv ({sys.prefix}).")

    pkgs: dict[str, str | None] = {}
    for module, label, required in PACKAGES:
        try:
            mod = importlib.import_module(module)
            pkgs[label] = _version(mod)
        except Exception:
            pkgs[label] = None
            (problem if required else warn)(f"Pacote ausente: {label}")
    report["packages"] = pkgs

    gpu: dict[str, Any] = {}
    try:
        import torch

        gpu["torch_cuda_build"] = torch.version.cuda
        gpu["cuda_available"] = bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            free, total = torch.cuda.mem_get_info()
            gpu["name"] = torch.cuda.get_device_name(0)
            gpu["vram_total_gb"] = round(total / 1e9, 2)
            gpu["vram_free_gb"] = round(free / 1e9, 2)
            if free / 1e9 < 6.5:
                warn(f"VRAM livre {free / 1e9:.1f} GB: outro programa usa a GPU. A geração continua, mas fica mais lenta.")
        else:
            problem("PyTorch não encontrou GPU CUDA.")
    except Exception as e:
        problem(f"PyTorch não carregou: {e}")
    report["gpu"] = gpu

    try:
        from diffusers import Flux3Transformer2DModel  # noqa: F401
        from diffusers.modular_pipelines import Flux3DistilledAutoBlocks  # noqa: F401

        report["diffusers_flux3"] = True
    except Exception as e:
        report["diffusers_flux3"] = False
        problem(f"Esta versão do diffusers não tem o FLUX 3 (precisa da 0.43.0 ou mais nova): {e}")

    files: dict[str, Any] = {}
    p = cfg.paths
    for label, path in [
        ("transformer_gguf", p.transformer_gguf),
        *([("text_encoder_gguf", p.text_encoder_gguf)] if p.text_encoder_gguf else [
            ("text_encoder_shard_1", p.text_encoder_dir / "model-00001-of-00002.safetensors"),
            ("text_encoder_shard_2", p.text_encoder_dir / "model-00002-of-00002.safetensors")]),
        ("vae", p.vae_dir / "diffusion_pytorch_model.safetensors"),
    ]:
        entry: dict[str, Any] = {"path": str(path), "exists": path.is_file()}
        if path.is_file():
            size = path.stat().st_size
            entry["size"] = size
            expected = EXPECTED_SIZES.get(path.name)
            if expected and size != expected:
                entry["size_ok"] = False
                problem(f"Tamanho inesperado em {path} ({size} bytes, esperado {expected}). O download pode estar incompleto.")
        files[label] = entry
    report["files"] = files
    for m in missing_files(cfg):
        problem(f"Falta: {m.what} ({m.path})")

    rules_dir = p.rules_dir
    if rules_dir.is_dir():
        report["rules"] = sorted(f.name for f in rules_dir.iterdir() if f.suffix.lower() in (".md", ".txt"))
    else:
        report["rules"] = []
        warn(f"Pasta de regras ainda não existe: {rules_dir}. O motor usa só as regras do prompt_template.json.")

    loras = []
    if p.loras_dir.is_dir():
        loras = sorted(f.stem for f in p.loras_dir.glob("*.safetensors"))
    report["loras"] = loras

    try:
        p.outputs_dir.mkdir(parents=True, exist_ok=True)
        probe = p.outputs_dir / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        report["outputs_dir"] = str(p.outputs_dir)
    except OSError as e:
        problem(f"Não consigo gravar em {p.outputs_dir}: {e}")

    try:
        usage = shutil.disk_usage("C:\\")
        report["disk_c_free_gb"] = round(usage.free / 1e9, 1)
        if usage.free / 1e9 < 5:
            warn(f"Pouco espaço livre no C: ({usage.free / 1e9:.1f} GB).")
    except OSError:
        pass

    try:
        from .diskcap import enforce

        report["disk_cap"] = enforce(cfg)
    except Exception as e:  # pragma: no cover
        warn(f"Não consegui medir as imagens geradas: {e}")
    if p.transformer_gguf.is_file() and "OneDrive" in str(p.transformer_gguf):
        warn("Os pesos estão dentro do OneDrive. Marque os arquivos .gguf e .safetensors de Model como 'Sempre manter neste dispositivo' para o OneDrive não liberar o espaço deles.")
    return report


def format_text(report: dict[str, Any]) -> str:
    lines = ["Diagnóstico do thumbengine", ""]
    lines.append("Tudo pronto para gerar." if report["ok"] else "Ainda não dá para gerar. Problemas:")
    for prob in report["problems"]:
        lines.append(f"  - {prob}")
    if report["warnings"]:
        lines.append("Avisos:")
        for w in report["warnings"]:
            lines.append(f"  - {w}")
    gpu = report.get("gpu", {})
    if gpu.get("name"):
        lines.append(f"GPU: {gpu['name']}, {gpu.get('vram_free_gb')} de {gpu.get('vram_total_gb')} GB livres")
    lines.append("Pacotes: " + ", ".join(f"{k} {v or 'ausente'}" for k, v in report.get("packages", {}).items()))
    lines.append("Regras: " + (", ".join(report.get("rules", [])) or "nenhuma"))
    lines.append("LoRAs: " + (", ".join(report.get("loras", [])) or "nenhum"))
    if "disk_c_free_gb" in report:
        lines.append(f"Espaço livre no C: {report['disk_c_free_gb']} GB")
    return "\n".join(lines)
