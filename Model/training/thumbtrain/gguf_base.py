"""FLUX 3 Image Klein Base from the user's BF16 GGUF (`flux-3-image-klein-base-BF16.gguf`), in memory.

No converted copy is written to disk (the C: drive is nearly full): the GGUF is memory-mapped,
every tensor is turned into a plain bf16 tensor, renamed with diffusers' own FLUX 3 converter
and assigned to a `Flux3Transformer2DModel` built from the base config shipped with the engine.
For the 8 GB profile the decoder Linear layers are then quantized to 4-bit nf4 on the GPU
(QLoRA), which PEFT recognizes as bitsandbytes layers.
"""

from __future__ import annotations

from pathlib import Path

import torch

BASE_CONFIG = Path(__file__).resolve().parents[2] / "engine" / "thumbengine" / "hf_configs" / "flux-3-image-klein-base"


def load_base_transformer(gguf_path: Path, dtype: torch.dtype = torch.bfloat16):
    from diffusers import Flux3Transformer2DModel
    from diffusers.loaders.single_file_utils import (convert_flux3_transformer_checkpoint_to_diffusers,
                                                     load_single_file_checkpoint)
    from diffusers.quantizers.gguf.utils import dequantize_gguf_tensor

    raw = load_single_file_checkpoint(str(gguf_path), local_files_only=True)
    sd = {}
    for k in list(raw.keys()):
        v = raw.pop(k)
        t = dequantize_gguf_tensor(v) if hasattr(v, "quant_type") else v
        sd[k] = torch.Tensor(t.data if hasattr(t, "data") else t).to(dtype) if hasattr(v, "quant_type") else t.to(dtype)
    sd = convert_flux3_transformer_checkpoint_to_diffusers(sd)
    config = Flux3Transformer2DModel.load_config(str(BASE_CONFIG), subfolder="transformer")
    with torch.device("meta"):
        model = Flux3Transformer2DModel.from_config(config)
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    if missing or unexpected:
        raise RuntimeError(f"base GGUF não bate com o modelo: faltam {missing[:3]}, sobram {unexpected[:3]}")
    return model.to(dtype).eval()


def quantize_nf4_(model, device: str = "cuda"):
    """Replace every large nn.Linear (1M+ weights) with a bitsandbytes nf4 layer on `device`."""
    import bitsandbytes as bnb

    for name, module in list(model.named_modules()):
        for child_name, child in list(module.named_children()):
            if (isinstance(child, torch.nn.Linear) and not isinstance(child, bnb.nn.Linear4bit)
                    and child.in_features * child.out_features >= 1_000_000 and child.in_features % 64 == 0):
                q = bnb.nn.Linear4bit(child.in_features, child.out_features, bias=child.bias is not None,
                                      compute_dtype=torch.bfloat16, quant_type="nf4", device="cpu")
                q.weight = bnb.nn.Params4bit(child.weight.data.contiguous(), requires_grad=False, quant_type="nf4")
                if child.bias is not None:
                    q.bias = torch.nn.Parameter(child.bias.data, requires_grad=False)
                setattr(module, child_name, q)
    model.to(device)
    model.is_loaded_in_4bit = True
    return model
