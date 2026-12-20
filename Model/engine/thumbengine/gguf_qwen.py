"""Qwen3-VL-4B-Instruct language model straight from a llama.cpp GGUF (arch "qwen3vl"), in memory.

The user's text encoder file is `Qwen3VL-4B-Instruct-F16.gguf` (language model only, no
vision tower). transformers cannot read this GGUF architecture, so the tensors are read
with the `gguf` package (memory-mapped), renamed to the Hugging Face names and assigned
to a model built from the small config in `qwen3-vl-4b-instruct/` (no extra file on disk).

llama.cpp's converter permutes Q/K only for LLaMA-style rotary; Qwen2/Qwen3 (neox rotary)
are stored as is, so no un-permuting is needed (validated by next-token predictions and by
comparing both model classes below; see README).

- `load_text_model()` -> Qwen3VLTextModel, used as the FLUX 3 text encoder (hidden layers).
- `load_causal_lm()` -> Qwen3ForCausalLM with the same weights, used by the brain to write
  text. For text-only input Qwen3-VL's multimodal rotary (equal t/h/w positions) reduces to
  the plain 1D rotary of Qwen3, so the two are the same network.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import torch

_LAYER_MAP = {
    "attn_q": "self_attn.q_proj",
    "attn_k": "self_attn.k_proj",
    "attn_v": "self_attn.v_proj",
    "attn_output": "self_attn.o_proj",
    "attn_q_norm": "self_attn.q_norm",
    "attn_k_norm": "self_attn.k_norm",
    "attn_norm": "input_layernorm",
    "ffn_norm": "post_attention_layernorm",
    "ffn_gate": "mlp.gate_proj",
    "ffn_up": "mlp.up_proj",
    "ffn_down": "mlp.down_proj",
}
_BLK = re.compile(r"^blk\.(\d+)\.([a-z_]+)\.weight$")


class GGUFLoadError(Exception):
    pass


def _hf_name(gguf_name: str) -> str | None:
    if gguf_name == "token_embd.weight":
        return "embed_tokens.weight"
    if gguf_name == "output_norm.weight":
        return "norm.weight"
    m = _BLK.match(gguf_name)
    if m and m.group(2) in _LAYER_MAP:
        return f"layers.{m.group(1)}.{_LAYER_MAP[m.group(2)]}.weight"
    return None


def read_state_dict(gguf_path: Path, dtype: torch.dtype = torch.bfloat16) -> dict[str, torch.Tensor]:
    """HF-named tensors (without a model prefix) from the GGUF, converted to `dtype` in RAM."""
    import gguf
    import numpy as np

    reader = gguf.GGUFReader(str(gguf_path))
    arch = reader.fields.get("general.architecture")
    arch = arch.contents() if arch is not None else ""
    if arch not in ("qwen3vl", "qwen3"):
        raise GGUFLoadError(f"arquitetura inesperada no GGUF: {arch}")
    sd: dict[str, torch.Tensor] = {}
    for t in reader.tensors:
        name = _hf_name(t.name)
        if name is None:
            continue
        if t.tensor_type.name not in ("F16", "F32", "BF16"):
            raise GGUFLoadError(f"tipo {t.tensor_type.name} em {t.name}: use um GGUF F16, BF16 ou F32")
        arr = np.asarray(t.data)
        if t.tensor_type.name == "BF16":
            ten = torch.from_numpy(arr.view(np.int16).copy()).view(torch.bfloat16)
        else:
            ten = torch.from_numpy(arr.copy())
        sd[name] = ten.to(dtype)
    if "embed_tokens.weight" not in sd:
        raise GGUFLoadError("o GGUF não tem token_embd.weight")
    return sd


def _text_config(config_dir: Path):
    from transformers import Qwen3VLTextConfig

    cfg = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))["text_config"]
    cfg.pop("model_type", None)
    return Qwen3VLTextConfig(**cfg)


def load_text_model(gguf_path: Path, config_dir: Path, dtype: torch.dtype = torch.bfloat16):
    from transformers import Qwen3VLTextModel

    sd = read_state_dict(gguf_path, dtype)
    config = _text_config(config_dir)
    with torch.device("meta"):
        model = Qwen3VLTextModel(config)
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    missing = [m for m in missing if "rotary" not in m]
    if missing or unexpected:
        raise GGUFLoadError(f"pesos não batem: faltam {missing[:3]}, sobram {unexpected[:3]}")
    _materialize_buffers(model, config)
    model.to(dtype)
    return model.eval().requires_grad_(False)


def load_causal_lm(gguf_path: Path, config_dir: Path, dtype: torch.dtype = torch.bfloat16):
    from transformers import Qwen3Config, Qwen3ForCausalLM

    tc = _text_config(config_dir)
    config = Qwen3Config(
        vocab_size=tc.vocab_size, hidden_size=tc.hidden_size, intermediate_size=tc.intermediate_size,
        num_hidden_layers=tc.num_hidden_layers, num_attention_heads=tc.num_attention_heads,
        num_key_value_heads=tc.num_key_value_heads, head_dim=tc.head_dim, rms_norm_eps=tc.rms_norm_eps,
        max_position_embeddings=tc.max_position_embeddings, tie_word_embeddings=True,
        rope_theta=getattr(tc, "rope_theta", None) or (tc.rope_parameters or {}).get("rope_theta", 5_000_000),
        bos_token_id=151643, eos_token_id=151645, pad_token_id=151643,
    )
    try:
        config.rope_parameters = {"rope_type": "default", "rope_theta": 5_000_000.0}
    except Exception:
        pass
    sd = {"model." + k: v for k, v in read_state_dict(gguf_path, dtype).items()}
    sd["lm_head.weight"] = sd["model.embed_tokens.weight"]
    with torch.device("meta"):
        model = Qwen3ForCausalLM(config)
    model.load_state_dict(sd, strict=False, assign=True)
    model.lm_head.weight = model.model.embed_tokens.weight
    _materialize_buffers(model, config)
    model.to(dtype)
    return model.eval().requires_grad_(False)


def _materialize_buffers(model, config) -> None:
    """Rotary inverse frequencies are buffers computed in __init__; rebuild them off the meta device."""
    for name, module in model.named_modules():
        if hasattr(module, "inv_freq") and module.inv_freq.is_meta:
            cfg = module.config if hasattr(module, "config") else config
            with torch.device("cpu"):
                fresh = None
                for kwargs in ({"config": cfg, "device": "cpu"}, {"config": cfg}):
                    try:
                        fresh = type(module)(**kwargs)
                        break
                    except TypeError:
                        continue
                if fresh is None or fresh.inv_freq.shape != module.inv_freq.shape:
                    # vision rotary: inv_freq = 1 / theta ** (arange(0, dim, 2) / dim), theta 10000
                    dim = module.inv_freq.shape[0] * 2
                    module.inv_freq = 1.0 / (10000 ** (torch.arange(0, dim, 2, dtype=torch.float) / dim))
                    continue
            module.inv_freq = fresh.inv_freq
            if hasattr(fresh, "original_inv_freq"):
                module.original_inv_freq = fresh.original_inv_freq
    for name, buf in list(model.named_buffers()):
        if buf.is_meta:
            raise GGUFLoadError(f"buffer sem valor: {name}")


def quantize_nf4_(model, device: str = "cuda"):
    """Swap every nn.Linear inside the decoder layers for a bitsandbytes 4-bit (nf4) layer on the GPU,
    and move the rest (embeddings, norms) to the GPU in bf16. About 2.6 GB of VRAM for this model."""
    import bitsandbytes as bnb

    for name, module in list(model.named_modules()):
        for child_name, child in list(module.named_children()):
            if isinstance(child, torch.nn.Linear) and ".layers." in f".{name}.":
                q = bnb.nn.Linear4bit(child.in_features, child.out_features, bias=child.bias is not None,
                                      compute_dtype=torch.bfloat16, quant_type="nf4", device="cpu")
                q.weight = bnb.nn.Params4bit(child.weight.data.to(torch.bfloat16).contiguous(), requires_grad=False,
                                             quant_type="nf4")
                if child.bias is not None:
                    q.bias = torch.nn.Parameter(child.bias.data, requires_grad=False)
                setattr(module, child_name, q)
    model.to(device)
    return model


# ---------------------------------------------------------------- vision (mmproj)
_VIS_BLOCK = {
    "attn_qkv": "attn.qkv", "attn_out": "attn.proj", "ffn_up": "mlp.linear_fc1", "ffn_down": "mlp.linear_fc2",
    "ln1": "norm1", "ln2": "norm2",
}
_DS_PART = {"fc1": "linear_fc1", "fc2": "linear_fc2", "norm": "norm"}


def read_vision_state_dict(mmproj_path: Path, deepstack_layers=(5, 11, 17), dtype: torch.dtype = torch.bfloat16):
    """HF Qwen3-VL `visual.*` weights from a llama.cpp mmproj GGUF (projector qwen3vl_merger).
    llama.cpp splits the 3D patch convolution (2 frames) into two 2D kernels: they are stacked back."""
    import gguf
    import numpy as np

    reader = gguf.GGUFReader(str(mmproj_path))
    proj = reader.fields.get("clip.projector_type")
    if proj is None or proj.contents() != "qwen3vl_merger":
        raise GGUFLoadError("mmproj inesperado (precisa ser qwen3vl_merger)")
    raw: dict[str, torch.Tensor] = {}
    for t in reader.tensors:
        arr = np.asarray(t.data)
        raw[t.name] = torch.from_numpy(arr.copy()).to(torch.float32)
    sd: dict[str, torch.Tensor] = {}
    ds_index = {f"v.deepstack.{layer}.": i for i, layer in enumerate(deepstack_layers)}
    for name, ten in raw.items():
        m = re.match(r"^v\.blk\.(\d+)\.([a-z0-9_]+)\.(weight|bias)$", name)
        if m and m.group(2) in _VIS_BLOCK:
            sd[f"blocks.{m.group(1)}.{_VIS_BLOCK[m.group(2)]}.{m.group(3)}"] = ten
            continue
        for prefix, i in ds_index.items():
            if name.startswith(prefix):
                part, kind = name[len(prefix):].split(".")
                sd[f"deepstack_merger_list.{i}.{_DS_PART[part]}.{kind}"] = ten
                break
        else:
            simple = {"mm.0.weight": "merger.linear_fc1.weight", "mm.0.bias": "merger.linear_fc1.bias",
                      "mm.2.weight": "merger.linear_fc2.weight", "mm.2.bias": "merger.linear_fc2.bias",
                      "v.post_ln.weight": "merger.norm.weight", "v.post_ln.bias": "merger.norm.bias",
                      "v.patch_embd.bias": "patch_embed.proj.bias", "v.position_embd.weight": "pos_embed.weight"}
            if name in simple:
                sd[simple[name]] = ten
    w0, w1 = raw["v.patch_embd.weight"], raw["v.patch_embd.weight.1"]
    sd["patch_embed.proj.weight"] = torch.stack([w0, w1], dim=2)
    return {k: v.to(dtype) for k, v in sd.items()}


def load_vl_model(text_gguf: Path, mmproj: Path, config_dir: Path, dtype: torch.dtype = torch.bfloat16):
    """Full Qwen3-VL (vision + language) from the two GGUF files, in memory."""
    from transformers import Qwen3VLConfig, Qwen3VLForConditionalGeneration

    cfg = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
    config = Qwen3VLConfig(**{k: v for k, v in cfg.items() if k not in ("architectures", "transformers_version")})
    sd = {"model.language_model." + k: v for k, v in read_state_dict(text_gguf, dtype).items()}
    ds = tuple(config.vision_config.deepstack_visual_indexes)
    sd.update({"model.visual." + k: v for k, v in read_vision_state_dict(mmproj, ds, dtype).items()})
    with torch.device("meta"):
        model = Qwen3VLForConditionalGeneration(config)
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    missing = [m for m in missing if m != "lm_head.weight" and "rotary" not in m]
    if missing or unexpected:
        raise GGUFLoadError(f"pesos de visão não batem: faltam {missing[:4]}, sobram {unexpected[:4]}")
    model.lm_head.weight = model.model.language_model.embed_tokens.weight
    _materialize_buffers(model, config.text_config)
    model.to(dtype)
    return model.eval().requires_grad_(False)
