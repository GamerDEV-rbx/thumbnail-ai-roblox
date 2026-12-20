"""Local vision-language model in 4-bit on the GPU (transformers + bitsandbytes).

Default model: Qwen3-VL-4B-Instruct, the same weights FLUX 3 Image Klein uses as its
text encoder, so it needs no extra download. Optional: Qwen3.5-4B (newer, stronger
reasoning, same size class) when downloaded with download_weights.py --with brain-qwen3.5-4b.
About 3 GB of VRAM in nf4; it is unloaded before the image model runs.
"""

from __future__ import annotations

import gc
import re
import threading
from pathlib import Path
from typing import Any, Callable

from PIL import Image

from .base import Provider, ProviderError


def _has_weights(d: Path) -> bool:
    return d.is_dir() and any(d.glob("*.safetensors")) and (d / "config.json").is_file()


def pick_model_dir(cfg: dict[str, Any]) -> Path:
    models = {k: Path(v) for k, v in cfg.get("models", {}).items()}
    choice = cfg.get("model", "auto")
    if choice != "auto":
        d = models.get(choice)
        if d is None or not _has_weights(d):
            raise ProviderError(f"Modelo local '{choice}' não encontrado em {d}.")
        return d
    for key in ("qwen3.5-4b", "qwen3-vl-4b"):
        d = models.get(key)
        if d is not None and _has_weights(d):
            return d
    raise ProviderError("Nenhum modelo de linguagem local encontrado. Rode Model\\scripts\\download_weights.py.")


class LocalQwen(Provider):
    name = "local"
    vision = True
    uses_gpu = True

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.model = None
        self.processor = None
        self.model_dir: Path | None = None
        self.text_llm = None
        has_safetensors = any(_has_weights(Path(v)) for v in cfg.get("models", {}).values())
        if self._gguf() is not None and (cfg.get("model", "auto") == "gguf" or not has_safetensors):
            self.vision = self._mmproj() is not None  # vision needs the mmproj file

    def _mmproj(self) -> Path | None:
        g = self.cfg.get("mmproj")
        if not g:
            return None
        p = Path(g)
        if not p.is_absolute():
            p = (Path(__file__).resolve().parents[2] / p).resolve()
        return p if p.is_file() else None

    def _gguf(self) -> Path | None:
        g = self.cfg.get("gguf")
        if not g:
            return None
        p = Path(g)
        if not p.is_absolute():
            p = (Path(__file__).resolve().parents[2] / p).resolve()
        return p if p.is_file() else None

    def load(self) -> None:
        if self.model is not None or getattr(self, "text_llm", None) is not None:
            return
        gguf = self._gguf()
        has_safetensors = any(_has_weights(Path(v)) for v in self.cfg.get("models", {}).values())
        if gguf is not None and (self.cfg.get("model", "auto") == "gguf" or not has_safetensors):
            from thumbengine.textllm import TextLLM, VisionLLM

            mmproj = self._mmproj()
            if mmproj is not None:
                self.text_llm = VisionLLM(gguf, mmproj, Path(self.cfg.get("gguf_config_dir")),
                                          int(self.cfg.get("max_image_side", 768)))
                self.vision = True
            else:
                self.text_llm = TextLLM(gguf, Path(self.cfg.get("gguf_config_dir")))
                self.vision = False
            return
        import torch
        from transformers import AutoProcessor, BitsAndBytesConfig

        if not torch.cuda.is_available():
            raise ProviderError("Sem GPU CUDA para o modelo de linguagem local.")
        self.model_dir = pick_model_dir(self.cfg)
        quant = self.cfg.get("quantization", "nf4")
        qconf = (BitsAndBytesConfig(load_in_8bit=True) if quant == "int8" else
                 BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type=quant, bnb_4bit_compute_dtype=torch.bfloat16,
                                    bnb_4bit_use_double_quant=True))
        try:
            from transformers import AutoModelForImageTextToText as Auto
        except ImportError:  # pragma: no cover
            from transformers import AutoModelForVision2Seq as Auto
        self.processor = AutoProcessor.from_pretrained(str(self.model_dir), local_files_only=True)
        self.model = Auto.from_pretrained(str(self.model_dir), quantization_config=qconf, dtype=torch.bfloat16,
                                          device_map={"": 0}, low_cpu_mem_usage=True, local_files_only=True,
                                          use_kernels=False)
        self.model.eval()

    def unload(self) -> None:
        if getattr(self, "text_llm", None) is not None:
            self.text_llm.close()
            self.text_llm = None
        self.model = None
        self.processor = None
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass

    def chat(self, system, messages, images=None, max_tokens=1024, on_delta: Callable[[str], None] | None = None,
             web_search=False, task="answer", context=None) -> str:
        import torch
        from transformers import TextIteratorStreamer

        self.load()
        if getattr(self, "text_llm", None) is not None:
            if self.vision:
                return self.text_llm.chat(system, messages, images=images, max_tokens=max_tokens, on_delta=on_delta)
            return self.text_llm.chat(system, messages, max_tokens=max_tokens, on_delta=on_delta)
        side = int(self.cfg.get("max_image_side", 768))
        conv: list[dict[str, Any]] = [{"role": "system", "content": [{"type": "text", "text": system}]}]
        for i, m in enumerate(messages):
            content: list[dict[str, Any]] = []
            if i == len(messages) - 1 and m["role"] == "user":
                for img in images or []:
                    content.append({"type": "image", "image": _shrink(img, side)})
            content.append({"type": "text", "text": m["content"]})
            conv.append({"role": m["role"], "content": content})
        kwargs: dict[str, Any] = {}
        try:
            inputs = self.processor.apply_chat_template(conv, add_generation_prompt=True, tokenize=True,
                                                        return_dict=True, return_tensors="pt",
                                                        enable_thinking=False)
        except TypeError:
            inputs = self.processor.apply_chat_template(conv, add_generation_prompt=True, tokenize=True,
                                                        return_dict=True, return_tensors="pt")
        inputs = inputs.to(self.model.device)
        streamer = TextIteratorStreamer(self.processor.tokenizer if hasattr(self.processor, "tokenizer") else self.processor,
                                        skip_prompt=True, skip_special_tokens=True)
        gen_kwargs = dict(**inputs, max_new_tokens=max_tokens, do_sample=False, repetition_penalty=1.05,
                          streamer=streamer, **kwargs)
        error: list[BaseException] = []

        def run():
            try:
                with torch.no_grad():
                    self.model.generate(**gen_kwargs)
            except BaseException as e:  # noqa: BLE001
                error.append(e)
                streamer.end()

        th = threading.Thread(target=run, daemon=True)
        th.start()
        parts = []
        for piece in streamer:
            parts.append(piece)
            if on_delta and piece:
                on_delta(piece)
        th.join()
        if error:
            raise ProviderError(f"o modelo local falhou: {error[0]}")
        return re.sub(r"<think>.*?(</think>|$)", "", "".join(parts), flags=re.S).strip()


def _shrink(img: Image.Image, side: int) -> Image.Image:
    w, h = img.size
    if max(w, h) <= side:
        return img.convert("RGB")
    s = side / max(w, h)
    return img.convert("RGB").resize((max(16, int(w * s)), max(16, int(h * s))), Image.LANCZOS)
