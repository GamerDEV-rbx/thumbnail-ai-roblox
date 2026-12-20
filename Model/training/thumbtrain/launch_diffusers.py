"""Runs the vendored diffusers FLUX.3 LoRA trainer with memory patches for an 8 GB GPU.

    python launch_diffusers.py <train_script.py> [trainer args...]

Patch (only with THUMBTRAIN_STREAM_TEXT_ENCODER=1): the bf16 Qwen3-VL text encoder
(8.9 GB) does not fit next to the 4-bit transformer, and the trainer moves it to the
GPU whole to pre-compute caption embeddings. Here it stays in RAM and its layers are
streamed through the GPU (diffusers group offloading, leaf level); device moves on it
become no-ops and its unused lm_head is dropped (its weight is tied to the token
embedding, which may be on the CPU when the head would run). Embeddings are computed
once before training, so the streaming cost is paid only at the start.
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path


def _patch_text_encoder() -> None:
    import torch
    import transformers
    from diffusers.hooks import apply_group_offloading

    cls = transformers.Qwen3VLForConditionalGeneration
    original = cls.from_pretrained.__func__

    def from_pretrained(klass, *args, **kwargs):
        model = original(klass, *args, **kwargs)
        model.lm_head = torch.nn.Identity()
        apply_group_offloading(
            model,
            onload_device=torch.device("cuda"),
            offload_device=torch.device("cpu"),
            offload_type="leaf_level",
            use_stream=False,
        )

        def to(*a, **k):  # layers are streamed; ignore device and dtype moves
            return model

        model.to = to
        model._thumbtrain_streamed = True
        print("[thumbtrain] text encoder streamed through the GPU (leaf-level offload)", file=sys.stderr, flush=True)
        return model

    cls.from_pretrained = classmethod(from_pretrained)


def _patch_gguf_sources() -> None:
    """Weights straight from the user's GGUF files, in memory (no converted copy on disk):
    THUMBTRAIN_BASE_GGUF -> the FLUX 3 Klein Base transformer (nf4 when the trainer asks for bitsandbytes),
    THUMBTRAIN_TE_GGUF + THUMBTRAIN_TE_CONFIG -> the Qwen3-VL language model used as text encoder."""
    import torch

    base = os.environ.get("THUMBTRAIN_BASE_GGUF")
    if base:
        from diffusers import Flux3Transformer2DModel

        from thumbtrain.gguf_base import load_base_transformer, quantize_nf4_

        original = Flux3Transformer2DModel.from_pretrained.__func__

        def from_pretrained(klass, *args, **kwargs):
            if kwargs.get("subfolder") != "transformer":
                return original(klass, *args, **kwargs)
            model = load_base_transformer(Path(base))
            if kwargs.get("quantization_config") is not None:
                model = quantize_nf4_(model, "cuda")
            print("[thumbtrain] transformer loaded from the base GGUF", file=sys.stderr, flush=True)
            return model

        Flux3Transformer2DModel.from_pretrained = classmethod(from_pretrained)

    te = os.environ.get("THUMBTRAIN_TE_GGUF")
    if te:
        import transformers
        from diffusers.hooks import apply_group_offloading
        from thumbengine.gguf_qwen import load_text_model

        cfg_dir = Path(os.environ["THUMBTRAIN_TE_CONFIG"])

        def te_from_pretrained(klass, *args, **kwargs):
            model = load_text_model(Path(te), cfg_dir)
            apply_group_offloading(model, onload_device=torch.device("cuda"), offload_device=torch.device("cpu"),
                                   offload_type="leaf_level", use_stream=False)
            model.to = lambda *a, **k: model  # layers are streamed; ignore device and dtype moves
            print("[thumbtrain] text encoder loaded from the GGUF and streamed through the GPU", file=sys.stderr,
                  flush=True)
            return model

        transformers.Qwen3VLForConditionalGeneration.from_pretrained = classmethod(te_from_pretrained)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("uso: launch_diffusers.py <script> [args...]")
    script = sys.argv[1]
    here = Path(__file__).resolve().parents[1]
    for extra in (here, here.parent / "engine"):
        if str(extra) not in sys.path:
            sys.path.insert(0, str(extra))
    if os.environ.get("THUMBTRAIN_TE_GGUF") or os.environ.get("THUMBTRAIN_BASE_GGUF"):
        _patch_gguf_sources()
    elif os.environ.get("THUMBTRAIN_STREAM_TEXT_ENCODER") == "1":
        _patch_text_encoder()
    sys.argv = [script] + sys.argv[2:]
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
