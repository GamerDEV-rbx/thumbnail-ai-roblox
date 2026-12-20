"""Text-only chat LLM from the Qwen3-VL-4B F16 GGUF (same weights as the text encoder), 4-bit on the GPU.

Used by the engine's caption writer and by the brain's local provider. The user's GGUF has no
vision tower, so this model reads text only; restoring vision needs the matching mmproj file
(see Model/README.md). Load: about 30 s (GGUF -> bf16 in RAM -> nf4 on the GPU, ~2.6 GB VRAM).
"""

from __future__ import annotations

import gc
import re
import threading
from pathlib import Path
from typing import Callable

import torch


class TextLLM:
    def __init__(self, gguf: Path, config_dir: Path):
        from transformers import AutoTokenizer

        from .gguf_qwen import load_causal_lm, quantize_nf4_

        if not torch.cuda.is_available():
            raise RuntimeError("sem GPU CUDA")
        self.tokenizer = AutoTokenizer.from_pretrained(str(config_dir), local_files_only=True)
        model = load_causal_lm(gguf, config_dir)
        self.model = quantize_nf4_(model, "cuda")
        gc.collect()

    @torch.no_grad()
    def chat(self, system: str, messages: list[dict[str, str]], max_tokens: int = 800,
             on_delta: Callable[[str], None] | None = None, repetition_penalty: float = 1.05) -> str:
        from transformers import TextIteratorStreamer

        conv = [{"role": "system", "content": system}] + [{"role": m["role"], "content": m["content"]} for m in messages]
        try:
            text = self.tokenizer.apply_chat_template(conv, tokenize=False, add_generation_prompt=True,
                                                      enable_thinking=False)
        except TypeError:
            text = self.tokenizer.apply_chat_template(conv, tokenize=False, add_generation_prompt=True)
        ids = self.tokenizer(text, return_tensors="pt").to("cuda")
        streamer = TextIteratorStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)
        errors: list[BaseException] = []

        def run():
            try:
                self.model.generate(**ids, max_new_tokens=max_tokens, do_sample=False,
                                    repetition_penalty=repetition_penalty, streamer=streamer,
                                    pad_token_id=self.tokenizer.pad_token_id or 151643)
            except BaseException as e:  # noqa: BLE001
                errors.append(e)
                streamer.end()

        th = threading.Thread(target=run, daemon=True)
        th.start()
        parts = []
        for piece in streamer:
            parts.append(piece)
            if on_delta and piece:
                on_delta(piece)
        th.join()
        if errors:
            raise RuntimeError(str(errors[0]))
        return re.sub(r"<think>.*?(</think>|$)", "", "".join(parts), flags=re.S).strip()

    def close(self) -> None:
        self.model = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


class VisionLLM:
    """Qwen3-VL-4B with vision: language model from the F16 GGUF + vision tower from the mmproj GGUF,
    both read into memory (gguf_qwen.load_vl_model), language layers in 4-bit on the GPU, vision in bf16.
    About 3.5 GB of VRAM; load about 35 s."""

    def __init__(self, gguf: Path, mmproj: Path, config_dir: Path, max_image_side: int = 768):
        from transformers import AutoProcessor

        from .gguf_qwen import load_vl_model, quantize_nf4_

        if not torch.cuda.is_available():
            raise RuntimeError("sem GPU CUDA")
        self.processor = AutoProcessor.from_pretrained(str(config_dir), local_files_only=True)
        self.tokenizer = self.processor.tokenizer
        self.model = quantize_nf4_(load_vl_model(gguf, mmproj, config_dir), "cuda")
        self.max_side = max_image_side
        gc.collect()

    def _shrink(self, img):
        from PIL import Image

        img = img.convert("RGB")
        w, h = img.size
        if max(w, h) > self.max_side:
            s = self.max_side / max(w, h)
            img = img.resize((max(32, int(w * s)), max(32, int(h * s))), Image.LANCZOS)
        return img

    @torch.no_grad()
    def chat(self, system: str, messages: list[dict[str, str]], images: list | None = None, max_tokens: int = 800,
             on_delta: Callable[[str], None] | None = None, repetition_penalty: float = 1.05) -> str:
        from transformers import TextIteratorStreamer

        conv = [{"role": "system", "content": [{"type": "text", "text": system}]}]
        for i, m in enumerate(messages):
            content = []
            if i == len(messages) - 1 and m["role"] == "user":
                content += [{"type": "image", "image": self._shrink(img)} for img in images or []]
            content.append({"type": "text", "text": m["content"]})
            conv.append({"role": m["role"], "content": content})
        inputs = self.processor.apply_chat_template(conv, add_generation_prompt=True, tokenize=True,
                                                    return_dict=True, return_tensors="pt").to("cuda")
        streamer = TextIteratorStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)
        errors: list[BaseException] = []

        def run():
            try:
                self.model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False,
                                    repetition_penalty=repetition_penalty, streamer=streamer)
            except BaseException as e:  # noqa: BLE001
                errors.append(e)
                streamer.end()

        th = threading.Thread(target=run, daemon=True)
        th.start()
        parts = []
        for piece in streamer:
            parts.append(piece)
            if on_delta and piece:
                on_delta(piece)
        th.join()
        if errors:
            raise RuntimeError(str(errors[0]))
        return re.sub(r"<think>.*?(</think>|$)", "", "".join(parts), flags=re.S).strip()

    def close(self) -> None:
        self.model = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
