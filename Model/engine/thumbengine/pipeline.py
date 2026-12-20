"""Generation engine: FLUX 3 Image Klein (GGUF Q8_0) through diffusers, sized for 8 GB of VRAM.

Order of work for one request (each stage frees the GPU for the next):

1. captions: template, or the 4-bit Qwen3-VL caption writer (upsampler.py);
2. text embeddings: bf16 Qwen3-VL streamed through the GPU (textenc.py);
3. denoise: GGUF transformer, fully on the GPU when it fits, otherwise streamed
   block by block (group offloading), picked from the free VRAM;
4. decode: the transformer leaves the GPU, the VAE decodes (tiled when large);
5. exact size: scale to cover and center-crop, never stretch (imaging.py).

Measured on the target PC (RTX 4060 Laptop 8 GB, real Q8_0 file, 3-step runs):
1536x864 on the GPU about 1.5 to 2.5 s per step; 1920x1088 streamed about
5 to 6 s per step with 3.7 GB peak; keeping 1920x1088 fully on the GPU spills
into shared memory and gets 5 to 10 times slower, which the placement avoids.
"""

from __future__ import annotations

import gc
import json
import random
import re
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from . import events
from .config import EngineConfig, load_template
from .imaging import fit_exact, load_reference
from .prompt_builder import PromptPlan, build_plans
from .request import GenerationRequest
from .rules import load_rules

ENGINE_VERSION = "1.0.0"
ACT_GB_PER_TOKEN = 1.5e-4  # measured activation peak of the transformer per token (bf16)
TRANSFORMER_EXTRA_GB = 0.1


class EngineError(Exception):
    """Failure with a message the user can read (pt-BR)."""


@dataclass
class MissingFile:
    what: str
    path: Path


def missing_files(cfg: EngineConfig) -> list[MissingFile]:
    p = cfg.paths
    out: list[MissingFile] = []
    if not p.transformer_gguf.is_file():
        out.append(MissingFile("modelo de imagem FLUX 3 Image Klein (GGUF)", p.transformer_gguf))
    te_index = p.text_encoder_dir / "model.safetensors.index.json"
    if p.text_encoder_gguf is not None:
        if not p.text_encoder_gguf.is_file():
            out.append(MissingFile("codificador de texto Qwen3-VL-4B-Instruct (GGUF)", p.text_encoder_gguf))
    elif not te_index.is_file():
        out.append(MissingFile("codificador de texto Qwen3-VL-4B-Instruct (configuração)", te_index))
    else:
        try:
            shards = sorted(set(json.loads(te_index.read_text(encoding="utf-8"))["weight_map"].values()))
        except (OSError, ValueError, KeyError):
            shards = []
        for s in shards:
            if not (p.text_encoder_dir / s).is_file():
                out.append(MissingFile("codificador de texto Qwen3-VL-4B-Instruct (pesos)", p.text_encoder_dir / s))
    for f in ("tokenizer.json", "tokenizer_config.json", "preprocessor_config.json", "config.json"):
        if not (p.text_encoder_dir / f).is_file():
            out.append(MissingFile("codificador de texto Qwen3-VL-4B-Instruct (tokenizer)", p.text_encoder_dir / f))
    for f in ("config.json", "diffusion_pytorch_model.safetensors"):
        if not (p.vae_dir / f).is_file():
            out.append(MissingFile("VAE do FLUX 3 Image Klein", p.vae_dir / f))
    if not (p.hf_config_dir / "transformer" / "config.json").is_file():
        out.append(MissingFile("configuração do transformer (vem com o motor)", p.hf_config_dir / "transformer" / "config.json"))
    return out


def missing_message(missing: list[MissingFile]) -> str:
    lines = ["Faltam arquivos do modelo:"]
    seen = set()
    for m in missing:
        if m.what in seen:
            continue
        seen.add(m.what)
        lines.append(f"- {m.what}: {m.path}")
    lines.append("Rode: C:\\Users\\YOUR_USER\\ThumbAI\\venv\\Scripts\\python.exe Model\\scripts\\download_weights.py")
    return "\n".join(lines)


def resolve_lora(cfg: EngineConfig, name: str | None) -> tuple[Path | None, dict[str, Any]]:
    if not name:
        return None, {}
    candidates = []
    raw = Path(name)
    if raw.is_absolute():
        candidates.append(raw)
    else:
        stem = name[:-12] if name.endswith(".safetensors") else name
        candidates += [cfg.paths.loras_dir / f"{stem}.safetensors", cfg.paths.loras_dir / stem / "pytorch_lora_weights.safetensors"]
    for c in candidates:
        if c.is_file():
            meta: dict[str, Any] = {}
            side = c.with_suffix(".json") if c.name != "pytorch_lora_weights.safetensors" else c.parent / "thumbtrain.json"
            if side.is_file():
                try:
                    meta = json.loads(side.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    meta = {}
            return c, meta
    raise EngineError(f"LoRA não encontrado: {name}. Os LoRAs ficam em {cfg.paths.loras_dir}.")


def _fix_gguf_dtype(model, dtype):
    """diffusers reports a GGUF model's dtype as uint8 (its first non-fp32 parameter is packed), and
    the Flux3 denoise step casts the latents to that dtype. Pin it to the compute dtype."""
    cls = model.__class__
    model.__class__ = type(cls.__name__, (cls,), {"dtype": property(lambda self: dtype)})
    return model


@dataclass
class _Progress:
    done: int = 0
    total: int = 1
    enabled: bool = False

    def tick(self, *args, **kwargs):
        if not self.enabled:
            return
        self.done += 1
        events.progress(min(self.done, self.total), self.total)


@dataclass
class Engine:
    cfg: EngineConfig
    keep_loaded: bool = False
    _te: Any = None
    _transformer: Any = None
    _transformer_placement: str | None = None
    _placed_tokens: int | None = None
    _vae: Any = None
    _pipe: Any = None
    _lora_key: str | None = None
    _progress: _Progress = field(default_factory=_Progress)

    # ------------------------------------------------------------------ setup
    def _torch(self):
        import torch

        return torch

    def _free_vram_gb(self) -> float:
        torch = self._torch()
        if not torch.cuda.is_available():
            return 0.0
        free, _total = torch.cuda.mem_get_info()
        return free / 1e9

    def _gc(self):
        torch = self._torch()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def _text_encoder(self):
        from .textenc import TextEncoder, text_encoder_bytes

        if self._te is not None:
            return self._te
        placement = self.cfg.runtime.get("text_encoder_placement", "auto")
        if placement == "auto":
            need = text_encoder_bytes(self.cfg.paths.text_encoder_dir, self.cfg.paths.text_encoder_gguf) / 1e9 + 1.0
            placement = "gpu" if self._free_vram_gb() >= need else "group"
        events.status("Carregando o codificador de texto")
        self._te = TextEncoder(self.cfg.paths.text_encoder_dir, placement, gguf=self.cfg.paths.text_encoder_gguf)
        return self._te

    def _drop_text_encoder(self):
        if self._te is not None:
            self._te.unload()
            self._te = None
            self._gc()

    def _transformer_model(self):
        torch = self._torch()
        if self._transformer is not None:
            return self._transformer
        from diffusers import Flux3Transformer2DModel, GGUFQuantizationConfig

        events.status("Carregando o modelo de imagem")
        model = Flux3Transformer2DModel.from_single_file(
            str(self.cfg.paths.transformer_gguf),
            quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16),
            config=str(self.cfg.paths.hf_config_dir),
            subfolder="transformer",
            torch_dtype=torch.bfloat16,
            local_files_only=True,
        )
        model.eval()
        self._transformer = _fix_gguf_dtype(model, torch.bfloat16)
        self._transformer.register_forward_pre_hook(self._progress.tick)
        self._transformer_placement = None
        return self._transformer

    def _transformer_gb(self) -> float:
        model = self._transformer
        return sum(p.numel() * p.element_size() for p in model.parameters()) / 1e9 + TRANSFORMER_EXTRA_GB

    def _place_transformer(self, tokens: int, force: bool = False) -> str:
        torch = self._torch()
        model = self._transformer_model()
        want = self.cfg.runtime.get("transformer_placement", "auto")
        if not torch.cuda.is_available():
            raise EngineError("Nenhuma GPU NVIDIA com CUDA foi encontrada. O motor precisa da GPU para gerar.")
        if want == "auto":
            if (not force and self._transformer_placement is not None
                    and self._placed_tokens is not None and tokens <= self._placed_tokens):
                want = self._transformer_placement  # same or smaller job: keep the placement
            else:
                if self._transformer_placement == "gpu":
                    self._transformer.to("cpu")
                    self._gc()
                need = (self._transformer_gb() + tokens * ACT_GB_PER_TOKEN
                        + float(self.cfg.runtime.get("transformer_vram_margin_gb", 0.35)))
                want = "gpu" if self._free_vram_gb() >= need else "group"
        self._placed_tokens = tokens
        if want == self._transformer_placement:
            if want == "gpu":
                model.to("cuda")
            return want
        if self._transformer_placement == "group" and want == "gpu":
            # hooks cannot be removed cleanly; reload the model for a full-GPU run
            self._release_transformer()
            model = self._transformer_model()
        if want == "gpu":
            model.to("cuda")
        else:
            model.to("cpu")
            model.enable_group_offload(
                onload_device=torch.device("cuda"),
                offload_device=torch.device("cpu"),
                offload_type="block_level",
                num_blocks_per_group=1,
                use_stream=True,
            )
        self._transformer_placement = want
        return want

    def _release_transformer(self):
        self._transformer = None
        self._transformer_placement = None
        self._placed_tokens = None
        self._pipe = None
        self._lora_key = None
        self._gc()

    def _vae_model(self):
        torch = self._torch()
        if self._vae is not None:
            return self._vae
        from diffusers import AutoencoderKLFlux2

        dtype = torch.float32 if self.cfg.runtime.get("vae_dtype", "float32") == "float32" else torch.bfloat16
        self._vae = AutoencoderKLFlux2.from_pretrained(str(self.cfg.paths.vae_dir), torch_dtype=dtype, local_files_only=True)
        self._vae.eval()
        return self._vae

    def _pipeline(self):
        if self._pipe is not None:
            return self._pipe
        from diffusers.modular_pipelines import Flux3DistilledAutoBlocks

        blocks = Flux3DistilledAutoBlocks()
        for name in ("prompt_upsampler", "text_encoder", "decode"):
            if name in blocks.sub_blocks:
                blocks.sub_blocks.pop(name)
        pipe = blocks.init_pipeline()
        pipe.update_components(transformer=self._transformer_model(), vae=self._vae_model())
        pipe.set_progress_bar_config(disable=True)
        self._pipe = pipe
        return pipe

    def _apply_lora(self, path: Path | None, scale: float):
        pipe = self._pipeline()
        key = f"{path}|{scale}" if path else None
        if key == self._lora_key:
            return
        if self._lora_key is not None:
            pipe.unload_lora_weights()
            self._lora_key = None
        if path is None:
            return
        events.status("Aplicando o LoRA")
        try:
            pipe.load_lora_weights(str(path.parent), weight_name=path.name, adapter_name="style")
            pipe.set_adapters(["style"], adapter_weights=[scale])
        except Exception as e:
            raise EngineError(f"Não foi possível aplicar o LoRA {path.name}: {e}") from e
        self._lora_key = key

    # ------------------------------------------------------------------ helpers
    def _decode(self, latents, pixels: int):
        torch = self._torch()
        from diffusers.modular_pipelines.flux3.decoders import Flux3DecodeStep

        vae = self._vae_model()
        vae.to("cuda")
        if pixels >= int(self.cfg.runtime.get("vae_tiling_min_pixels", 1400000)) and hasattr(vae, "enable_tiling"):
            vae.enable_tiling()
        elif hasattr(vae, "disable_tiling"):
            vae.disable_tiling()
        with torch.no_grad():
            lat = latents.to("cuda")
            mean = vae.bn.running_mean.view(1, -1, 1, 1).to(lat.device, lat.dtype)
            std = torch.sqrt(vae.bn.running_var.view(1, -1, 1, 1) + vae.config.batch_norm_eps).to(lat.device, lat.dtype)
            x = Flux3DecodeStep._unpatchify_latents(lat * std + mean)
            img = vae.decode(x.to(vae.dtype), return_dict=False)[0]
            pil = self._pipeline().image_processor.postprocess(img, output_type="pil")[0]
        vae.to("cpu")
        return pil

    # ------------------------------------------------------------------ main
    def plan(self, req: GenerationRequest):
        level = self.cfg.level(req.quality)
        template = load_template(self.cfg)
        rules = load_rules(self.cfg.paths.rules_dir, req.mode)
        lora_path, lora_meta = resolve_lora(self.cfg, req.lora)
        trigger = lora_meta.get("trigger") if lora_meta else None
        max_refs = int(level.get("max_references", 1))
        self._add_characters(req, max_refs)
        if req.edit_image is not None:
            extra = req.reference_images[: max(0, max_refs - 1)]
            refs = [req.edit_image] + extra
            n_extra = len(extra)
        else:
            refs = req.reference_images[:max_refs]
            n_extra = len(refs)
        plans = build_plans(req, template, rules, n_extra, trigger=trigger)
        native = tuple(level["native"][req.mode])
        return level, template, rules, lora_path, lora_meta, refs, plans, native

    def _add_characters(self, req: GenerationRequest, max_refs: int) -> None:
        """Characters named in the prompt (Bacon Hair and Bacon Girl first, see prompt_template.json
        "characters"): their exact prompt text becomes the subject and their style reference goes in as
        an avatar reference while there is room. A prompt that only asks for a generic player gets the
        default main character."""
        if req.edit_image is not None or getattr(req, "_characters_done", False):
            return
        from .characters import find_characters, load_catalog
        from .prompt_builder import fold

        req._characters_done = True  # type: ignore[attr-defined]
        ccfg = load_template(self.cfg).get("characters", {})
        cat = load_catalog(self.cfg.paths.references_dir, ccfg)
        text = " ".join([req.prompt, req.subject])
        chars = find_characters(text, cat, int(ccfg.get("max_per_image", 2)))
        if not chars and cat.default is not None:
            words = [fold(w) for w in ccfg.get("generic_player_words", [])]
            if any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", fold(text)) for w in words):
                chars = [cat.default]
        if not chars:
            return
        if not req.subject:
            req.subject = "; ".join(c.prompt for c in chars)
        if any(c.main for c in chars) and ccfg.get("caption_note"):
            req._caption_note = ccfg["caption_note"]  # type: ignore[attr-defined]
        if "avatar" in req.reference_roles:
            return  # the caller (the brain) already chose avatar references
        for c in chars:
            if c.images and len(req.reference_images) < max_refs and c.images[0] not in req.reference_images:
                req.reference_images.append(c.images[0])
                req.reference_roles.append("avatar")

    @staticmethod
    def _apply_caption_note(req: GenerationRequest, plans: list[PromptPlan]) -> None:
        note = getattr(req, "_caption_note", None)
        if not note:
            return
        sentence = note.rstrip(".") + "."
        for p in plans:
            if p.final_caption and sentence not in p.final_caption:
                p.final_caption = p.final_caption.rstrip() + " " + sentence
            elif not p.final_caption and sentence not in p.caption:
                p.caption = p.caption.rstrip() + " " + sentence

    def dry_run(self, req: GenerationRequest) -> dict[str, Any]:
        level, template, rules, lora_path, lora_meta, refs, plans, native = self.plan(req)
        self._apply_caption_note(req, plans)
        info = {
            "mode": req.mode,
            "size": list(req.size),
            "quality": req.quality,
            "native": list(native),
            "steps": int(level["steps"]),
            "upsampler": level.get("upsampler", "template"),
            "edit_image": str(req.edit_image) if req.edit_image else None,
            "references_used": [str(r) for r in refs],
            "reference_roles": req.reference_roles,
            "references_ignored": [str(r) for r in req.reference_images if r not in refs],
            "things_to_show": req.things_to_show,
            "subject": req.subject,
            "caption_source": plans[0].caption_source if plans else None,
            "lora": str(lora_path) if lora_path else None,
            "lora_trigger": lora_meta.get("trigger") if lora_meta else None,
            "genre_preset": plans[0].genre if plans else None,
            "text_requested": plans[0].text_requested if plans else False,
            "rules_files": rules.names,
            "rules_dir_missing": rules.missing_dir,
            "missing_files": [str(m.path) for m in missing_files(self.cfg)],
            "prompts": [p.prompt_for_model for p in plans],
            "llm_system": plans[0].system if plans else "",
            "llm_brief": plans[0].brief if plans else "",
        }
        return info

    def generate(self, req: GenerationRequest) -> dict[str, Any]:
        torch = self._torch()
        t_start = time.time()
        level, template, rules, lora_path, lora_meta, refs_paths, plans, native = self.plan(req)
        if any(r not in refs_paths for r in req.reference_images):
            events.status(
                f"Nesta qualidade o motor usa {len(refs_paths)} referência(s); as outras foram ignoradas."
            )
        missing = missing_files(self.cfg)
        if missing:
            raise EngineError(missing_message(missing))
        if not torch.cuda.is_available():
            raise EngineError("Nenhuma GPU NVIDIA com CUDA foi encontrada. O motor precisa da GPU para gerar.")
        free = self._free_vram_gb()
        if free < 3.0:
            events.status(
                f"Pouca memória de vídeo livre ({free:.1f} GB). Feche jogos e apps que usam a GPU para gerar mais rápido."
            )

        refs = [load_reference(p, int(level.get("reference_max_pixels", 409600))) for p in refs_paths]
        steps = int(level["steps"])
        base_seed = req.seed if req.seed is not None else random.randint(0, 2**32 - 1 - req.count)
        width, height = req.size

        # 1. captions
        mode = level.get("upsampler", "template")
        # edits keep the template instruction ("In the first image: ... everything else stays the same"):
        # a writer that cannot see the image tends to rewrite the whole scene
        if mode == "llm" and self.cfg.llm.get("enabled", True) and not req.caption and req.edit_image is None:
            self._write_captions(plans, refs, template)

        self._apply_caption_note(req, plans)

        # 2. text embeddings (one per distinct prompt)
        prompts = [p.prompt_for_model for p in plans]
        te = self._text_encoder()
        events.status("Lendo a descrição da cena")
        embeds: dict[str, Any] = {}
        for text in prompts:
            if text not in embeds:
                embeds[text] = te.encode(text)
        if not self.keep_loaded:
            self._drop_text_encoder()

        # 3. denoise
        self._transformer_model()
        self._vae_model()
        pipe = self._pipeline()
        scale = float(lora_meta.get("scale", self.cfg.lora.get("default_scale", 1.0))) if lora_path else 1.0
        self._apply_lora(lora_path, scale)

        ref_tokens = sum(((r.size[0] // 16) * (r.size[1] // 16)) for r in refs)
        text_tokens = max(e.shape[1] for e in embeds.values())
        fallbacks = [tuple(s) for s in self.cfg.quality.get("oom_fallback", {}).get(req.mode, [])]
        sizes = [native] + [s for s in fallbacks if s[0] * s[1] < native[0] * native[1]]

        latents_list = []
        self._progress.total = steps * req.count
        self._progress.done = 0
        for i, plan in enumerate(plans):
            seed = base_seed + i
            events.status(f"Gerando imagem {i + 1} de {req.count}")
            latents = None
            for attempt, (nw, nh) in enumerate(sizes):
                tokens = (nw // 16) * (nh // 16) + ref_tokens + text_tokens
                placement = self._place_transformer(tokens, force=attempt > 0)
                if i == 0 and attempt == 0:
                    events.status(
                        f"Resolução nativa {nw}x{nh}, {steps} passos, modelo {'na GPU' if placement == 'gpu' else 'em blocos (pouca VRAM)'}"
                    )
                try:
                    self._progress.enabled = True
                    kwargs = dict(
                        prompt_embeds=embeds[plan.prompt_for_model].to("cuda"),
                        height=nh,
                        width=nw,
                        num_inference_steps=steps,
                        generator=torch.Generator("cpu").manual_seed(seed),
                        output="latents",
                    )
                    if refs:
                        kwargs["image"] = refs if len(refs) > 1 else refs[0]
                        self._vae_model().to("cuda")  # the pipeline VAE-encodes the references
                    latents = pipe(**kwargs).to("cpu")
                    self._vae_model().to("cpu")
                    native_used = (nw, nh)
                    break
                except torch.cuda.OutOfMemoryError:
                    self._progress.enabled = False
                    self._progress.done = steps * i
                    self._gc()
                    if attempt + 1 >= len(sizes):
                        raise
                    events.status(f"Memória de vídeo insuficiente; tentando em {sizes[attempt + 1][0]}x{sizes[attempt + 1][1]}")
                finally:
                    self._progress.enabled = False
            latents_list.append((plan, seed, latents, native_used))

        # 4. decode
        if self._transformer_placement == "gpu":
            self._transformer.to("cpu")
        self._gc()
        events.status("Finalizando as imagens")
        out_dir = self.cfg.paths.outputs_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        images: list[str] = []
        prompts_used: list[str] = []
        for plan, seed, latents, (nw, nh) in latents_list:
            pil = self._decode(latents, nw * nh)
            if req.mode == "icon":
                from .imaging import remove_rounded_frame

                pil, cut = remove_rounded_frame(pil)
                if cut:
                    events.status(f"Moldura de cantos arredondados removida ({cut}px)")
            final = fit_exact(pil, width, height, sharpen=float(level.get("sharpen", 0.3)))
            name = f"{stamp}_{req.mode}_{width}x{height}_{seed}"
            path = out_dir / f"{name}.png"
            n = 1
            while path.exists():
                path = out_dir / f"{name}_{n}.png"
                n += 1
            final.save(path, format="PNG", optimize=False)
            side = {
                "engine": f"thumbengine {ENGINE_VERSION}",
                "model": self.cfg.paths.transformer_gguf.name,
                "created": datetime.now().isoformat(timespec="seconds"),
                "mode": req.mode,
                "size": [width, height],
                "native": [nw, nh],
                "quality": req.quality,
                "steps": steps,
                "seed": seed,
                "prompt_user": req.prompt,
                "game": {"name": req.game.name, "genre": req.game.genre, "place_id": req.game.place_id},
                "prompt_used": plan.prompt_for_model,
                "caption_source": plan.caption_source,
                "variant": plan.variant,
                "genre_preset": plan.genre,
                "references": [str(r) for r in refs_paths],
                "reference_roles": req.reference_roles,
                "edit_image": str(req.edit_image) if req.edit_image else None,
                "things_to_show": req.things_to_show,
                "lora": str(lora_path) if lora_path else None,
                "rules_files": plan.rules_used,
            }
            path.with_suffix(".json").write_text(json.dumps(side, ensure_ascii=False, indent=2), encoding="utf-8")
            images.append(str(path).replace("\\", "/"))
            prompts_used.append(plan.prompt_for_model)

        if not self.keep_loaded:
            self._release_transformer()
            self._vae = None
            self._gc()
        from .diskcap import enforce

        cap = enforce(self.cfg)
        return {
            "images": images,
            "seed": base_seed,
            "prompt_used": prompts_used[0] if prompts_used else "",
            "prompts": prompts_used,
            "seconds": round(time.time() - t_start, 1),
            "disk": cap,
        }

    def _write_captions(self, plans: list[PromptPlan], refs, template):
        from .upsampler import CaptionWriter, UpsamplerError, finalize_llm_caption

        events.status("Escrevendo a descrição da cena")
        max_caps = max(1, int(self.cfg.llm.get("max_captions_per_request", 2)))
        writer = None
        try:
            writer = CaptionWriter(self.cfg.paths.text_encoder_dir, self.cfg.llm, gguf=self.cfg.paths.text_encoder_gguf)
            # images beyond max_captions_per_request reuse a written caption with another seed
            written: dict[int, str] = {}
            for plan in plans:
                slot = plan.index % max_caps
                if slot not in written:
                    written[slot] = finalize_llm_caption(writer.write(plan, refs), plan, template)
                plan.final_caption = written[slot]
                plan.caption_source = "llm"
        except Exception as e:  # any failure: keep the template captions
            traceback.print_exc()
            for plan in plans:
                plan.final_caption = None
                plan.caption_source = "template"
            reason = e.args[0] if isinstance(e, UpsamplerError) and e.args else type(e).__name__
            events.status(f"O escritor de legenda falhou ({reason}); usando o modelo de texto fixo.")
        finally:
            if writer is not None:
                writer.close()
            self._gc()
