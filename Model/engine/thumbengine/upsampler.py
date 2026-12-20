"""LLM caption writer ("prompt upsampler") that fits on an 8 GB GPU.

FLUX 3 Image Klein expects a full scene caption. Black Forest Labs ships a 9B
upsampler (18.8 GB), too big for this PC. Its system prompts work with any LLM
(model card), and the image model's own text encoder, Qwen3-VL-4B-Instruct, is a
complete instruct vision-language model. So the engine loads that same checkpoint
a second time in 4-bit (about 2.6 GB of VRAM) to write the caption, reads the
user's language (Portuguese included) and looks at the reference images, then
frees the GPU before the image model runs. No extra download is needed.

If anything fails (bitsandbytes missing, CUDA error, empty or odd output), the
caller falls back to the template caption.
"""

from __future__ import annotations

import gc
import re
from pathlib import Path
from typing import Any

import torch
from PIL import Image

from .imaging import shrink_for_llm
from .prompt_builder import PromptPlan, _sentence

_REFUSAL = re.compile(r"\b(i can(?:no|')t|i am unable|i'm unable|as an ai|sorry)\b", re.IGNORECASE)


class UpsamplerError(Exception):
    pass


def clean_caption(text: str, max_words: int) -> str:
    text = text.strip()
    text = re.sub(r"^\s*(caption|prompt|legenda)\s*:\s*", "", text, flags=re.IGNORECASE)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"<[^>\s]{1,40}>", "", text)  # stray angle-bracket tokens
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    words = text.split(" ")
    if len(words) > max_words:
        text = " ".join(words[:max_words])
        cut = max(text.rfind(". "), text.rfind("! "))
        if cut > len(text) * 0.6:
            text = text[: cut + 1]
    return text


def _strip_unrequested_quotes(text: str) -> str:
    return re.sub(r"[\"“”«»]", "", text)


class CaptionWriter:
    """Writes the caption with the Qwen3-VL-4B weights in 4-bit. With the user's F16 GGUF (text
    only) the reference images are described by their role in the brief instead of being seen."""

    def __init__(self, te_dir: Path, cfg: dict[str, Any], device: str = "cuda", gguf: Path | None = None):
        if not torch.cuda.is_available():
            raise UpsamplerError("sem GPU CUDA")
        self.cfg = cfg
        self.llm = None
        self.model = None
        if gguf is not None and gguf.is_file():
            from .textllm import TextLLM

            self.llm = TextLLM(gguf, te_dir)
            return
        try:
            from transformers import AutoProcessor, BitsAndBytesConfig, Qwen3VLForConditionalGeneration
        except ImportError as e:  # pragma: no cover
            raise UpsamplerError(str(e)) from e
        qconf = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type=cfg.get("quantization", "nf4"),
                                   bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
        self.processor = AutoProcessor.from_pretrained(str(te_dir), local_files_only=True)
        self.model = Qwen3VLForConditionalGeneration.from_pretrained(
            str(te_dir), quantization_config=qconf, dtype=torch.bfloat16, device_map={"": 0},
            low_cpu_mem_usage=True, local_files_only=True, use_kernels=False)
        self.model.eval()

    @torch.no_grad()
    def write(self, plan: PromptPlan, references: list[Image.Image]) -> str:
        max_words = int(self.cfg.get("max_words", 420))
        if self.llm is not None:
            raw = self.llm.chat(plan.system, [{"role": "user", "content": plan.brief}],
                                max_tokens=int(self.cfg.get("max_new_tokens", 640)),
                                repetition_penalty=float(self.cfg.get("repetition_penalty", 1.05)))
        else:
            max_side = int(self.cfg.get("max_reference_side", 512))
            content: list[dict[str, Any]] = [{"type": "image", "image": shrink_for_llm(img, max_side)} for img in references]
            text = plan.brief
            if references:
                text = "Reference images follow in order (the first image, the second image, ...).\n" + text
            content.append({"type": "text", "text": text})
            messages = [{"role": "system", "content": [{"type": "text", "text": plan.system}]},
                        {"role": "user", "content": content}]
            inputs = self.processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True,
                                                        return_dict=True, return_tensors="pt").to(self.model.device)
            out = self.model.generate(**inputs, max_new_tokens=int(self.cfg.get("max_new_tokens", 640)), do_sample=False,
                                      repetition_penalty=float(self.cfg.get("repetition_penalty", 1.05)))
            raw = self.processor.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        caption = clean_caption(raw, max_words)
        n_words = len(caption.split())
        if n_words < int(self.cfg.get("min_words", 60)) or _REFUSAL.search(caption[:200]):
            raise UpsamplerError(f"legenda inválida ({n_words} palavras)")
        return caption

    def close(self) -> None:
        if self.llm is not None:
            self.llm.close()
        self.llm = None
        self.model = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def finalize_llm_caption(caption: str, plan: PromptPlan, template: dict[str, Any]) -> str:
    """Append the must-keep sentences (free corner, no text) the small LLM may drop."""
    tail: list[str] = []
    section = template.get(plan.mode, {})
    keys = template.get("llm", {}).get("append_after_llm", [])
    if plan.edit:
        keys = [k for k in keys if k == "text"]
    for key in keys:
        if key == "text":
            if plan.quoted or plan.text_requested:
                continue
            caption = _strip_unrequested_quotes(caption)
            tail.append(template.get("text", {}).get("none", ""))
        elif key in section:
            from .prompt_builder import _fmt

            tail.append(_fmt(section[key], dict(plan.variant)))
    if plan.mode == "icon" and plan.request and not plan.edit:
        tail.insert(0, f"The image clearly shows: {plan.request}")  # the small writer can drop named objects
    caption = re.sub(r"\b(app |game )?icons?\b", "image", caption, flags=re.IGNORECASE) if plan.mode == "icon" else caption
    tail_text = " ".join(_sentence(t) for t in tail if t)
    return (caption.rstrip() + " " + tail_text).strip()
