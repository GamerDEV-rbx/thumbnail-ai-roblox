"""Qwen3-VL-4B text encoder for FLUX 3 Image Klein, sized for an 8 GB GPU.

Two sources, picked by config.json:
- `text_encoder_gguf` (current): the language model from the user's F16 GGUF, read into RAM
  as bf16 (gguf_qwen.py); no converted copy on disk.
- `text_encoder_dir` safetensors (original Qwen/Qwen3-VL-4B-Instruct), if present instead.

The bf16 encoder is about 8 GB, as big as the whole GPU. It stays in system RAM and its layers
are streamed to the GPU one by one while a prompt is encoded (diffusers group offloading,
leaf level). Encoding is a single forward pass, so the streaming costs a few seconds.

The embedding recipe (chat template, padding to a multiple of 80 tokens, explicit position
ids, hidden layers 4..32 stacked) is diffusers' own
`Flux3TextEncoderStep._get_qwen3_vl_prompt_embeds`, reused as is.
"""

from __future__ import annotations

from pathlib import Path

import torch

TEXT_ENCODER_OUT_LAYERS = (4, 8, 12, 16, 20, 24, 28, 32)
PAD_MULTIPLE = 80
MAX_SEQUENCE_LENGTH = 8192


class _HiddenStatesOnly(torch.nn.Module):
    """Runs only the language model (no lm_head, no vision), which is all the embeddings need."""

    def __init__(self, language_model: torch.nn.Module, device: torch.device):
        super().__init__()
        self.inner = language_model
        self._device = device

    @property
    def dtype(self) -> torch.dtype:
        return torch.bfloat16

    @property
    def device(self) -> torch.device:
        return self._device

    def forward(self, **kwargs):
        return self.inner(**kwargs)


def text_encoder_bytes(te_dir: Path, gguf: Path | None = None) -> int:
    if gguf is not None and gguf.is_file():
        return gguf.stat().st_size
    return sum(f.stat().st_size for f in te_dir.glob("*.safetensors"))


class TextEncoder:
    def __init__(self, te_dir: Path, placement: str, device: str = "cuda", gguf: Path | None = None):
        from transformers import AutoTokenizer

        self.te_dir = te_dir
        self.processor = _TokenizerAsProcessor(AutoTokenizer.from_pretrained(str(te_dir), local_files_only=True))
        if gguf is not None and gguf.is_file():
            from .gguf_qwen import load_text_model

            lm = load_text_model(gguf, te_dir)
            self.source = "gguf"
        else:
            from transformers import Qwen3VLForConditionalGeneration

            full = Qwen3VLForConditionalGeneration.from_pretrained(
                str(te_dir), dtype=torch.bfloat16, low_cpu_mem_usage=True, local_files_only=True, use_kernels=False)
            lm = full.model.language_model
            self.source = "safetensors"
        lm.eval().requires_grad_(False)
        self.model = lm
        self.placement = placement
        cuda = torch.device(device) if torch.cuda.is_available() else None
        if placement == "gpu" and cuda is not None:
            lm.to(cuda)
            self.exec_device = cuda
        elif placement == "group" and cuda is not None:
            from diffusers.hooks import apply_group_offloading

            apply_group_offloading(lm, onload_device=cuda, offload_device=torch.device("cpu"),
                                   offload_type="leaf_level", use_stream=False)
            self.exec_device = cuda
        else:
            self.placement = "cpu"
            self.exec_device = torch.device("cpu")
        self._wrapper = _HiddenStatesOnly(lm, self.exec_device)

    @torch.no_grad()
    def encode(self, prompt: str) -> torch.Tensor:
        from diffusers.modular_pipelines.flux3.encoders import Flux3TextEncoderStep

        embeds = Flux3TextEncoderStep._get_qwen3_vl_prompt_embeds(
            text_encoder=self._wrapper,
            tokenizer=self.processor,
            prompt=prompt,
            device=self.exec_device,
            max_sequence_length=MAX_SEQUENCE_LENGTH,
            pad_multiple=PAD_MULTIPLE,
            hidden_states_layers=TEXT_ENCODER_OUT_LAYERS,
        )
        return embeds.to("cpu")

    def count_tokens(self, prompt: str) -> int:
        text = self.processor.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True)
        return int(self.processor.tokenizer(text, return_tensors="pt")["input_ids"].shape[1])

    def unload(self) -> None:
        self.model = None
        self._wrapper = None


class _TokenizerAsProcessor:
    """The diffusers recipe calls processor.apply_chat_template and processor.tokenizer(...)."""

    def __init__(self, tokenizer):
        self.tokenizer = tokenizer

    def apply_chat_template(self, *args, **kwargs):
        return self.tokenizer.apply_chat_template(*args, **kwargs)
