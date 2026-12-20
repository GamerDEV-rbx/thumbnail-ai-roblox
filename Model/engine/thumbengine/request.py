"""Request validation (contract 2). Error texts are user-facing, in pt-BR."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import EngineConfig

MAX_MODEL_REFERENCES = 10  # FLUX 3 Image Klein takes up to 10 reference images
MAX_PROMPT_CHARS = 4000
MAX_CAPTION_CHARS = 6000
REFERENCE_ROLES = ("content", "style", "avatar", "place")


class RequestError(Exception):
    """Invalid request; the message is shown to the user."""


@dataclass
class GameInfo:
    name: str = ""
    description: str = ""
    genre: str = ""
    place_id: int | None = None


@dataclass
class GenerationRequest:
    mode: str
    size: tuple[int, int]
    quality: str
    prompt: str
    game: GameInfo
    reference_images: list[Path] = field(default_factory=list)
    lora: str | None = None
    seed: int | None = None
    count: int = 1
    request_id: Any = None
    # optional v2 fields (used by the brain; see ARCHITECTURE.md, contract 2)
    reference_roles: list[str] = field(default_factory=list)
    edit_image: Path | None = None
    caption: str | None = None
    things_to_show: list[str] = field(default_factory=list)
    subject: str = ""
    variant_index: int | None = None


def _as_text(value: Any, label: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise RequestError(f"O campo '{label}' deve ser texto.")
    return value.strip()


def parse_request(data: Any, cfg: EngineConfig) -> GenerationRequest:
    if not isinstance(data, dict):
        raise RequestError("O pedido deve ser um objeto JSON.")

    mode = data.get("mode")
    if mode not in ("thumbnail", "icon"):
        raise RequestError("O campo 'mode' deve ser 'thumbnail' ou 'icon'.")

    valid_sizes = [tuple(s) for s in cfg.quality.get("valid_sizes", {}).get(mode, [])]
    raw_size = data.get("size")
    if raw_size is None:
        size = valid_sizes[0] if valid_sizes else ((1920, 1080) if mode == "thumbnail" else (1024, 1024))
    else:
        if not (isinstance(raw_size, (list, tuple)) and len(raw_size) == 2 and all(isinstance(v, int) for v in raw_size)):
            raise RequestError("O campo 'size' deve ser uma lista com largura e altura, por exemplo [1920, 1080].")
        size = (int(raw_size[0]), int(raw_size[1]))
    if valid_sizes and size not in valid_sizes:
        allowed = ", ".join(f"{w}x{h}" for w, h in valid_sizes)
        kind = "thumbnail" if mode == "thumbnail" else "ícone"
        raise RequestError(f"Tamanho {size[0]}x{size[1]} não é válido para {kind}. Use: {allowed}.")

    quality = data.get("quality") or "high"
    if quality not in cfg.quality.get("levels", {}):
        raise RequestError("O campo 'quality' deve ser low, medium, high ou xhigh.")
    level = cfg.level(quality)

    prompt = _as_text(data.get("prompt"), "prompt")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise RequestError(f"O texto do pedido é longo demais ({len(prompt)} caracteres). O limite é {MAX_PROMPT_CHARS}.")

    game_raw = data.get("game") or {}
    if not isinstance(game_raw, dict):
        raise RequestError("O campo 'game' deve ser um objeto com name, description, genre e place_id.")
    place_id = game_raw.get("place_id")
    if place_id in ("", 0):
        place_id = None
    if place_id is not None:
        try:
            place_id = int(place_id)
        except (TypeError, ValueError) as e:
            raise RequestError("O campo 'game.place_id' deve ser um número.") from e
    game = GameInfo(
        name=_as_text(game_raw.get("name"), "game.name"),
        description=_as_text(game_raw.get("description"), "game.description"),
        genre=_as_text(game_raw.get("genre"), "game.genre"),
        place_id=place_id,
    )

    refs_raw = data.get("reference_images") or []
    if not isinstance(refs_raw, list) or not all(isinstance(r, str) for r in refs_raw):
        raise RequestError("O campo 'reference_images' deve ser uma lista de caminhos de imagem.")
    refs: list[Path] = []
    for r in refs_raw:
        p = Path(r)
        if not p.is_absolute():
            raise RequestError(f"A imagem de referência precisa de caminho absoluto: {r}")
        if not p.is_file():
            raise RequestError(f"Imagem de referência não encontrada: {r}")
        refs.append(p)
    if len(refs) > MAX_MODEL_REFERENCES:
        raise RequestError(f"O modelo aceita no máximo {MAX_MODEL_REFERENCES} imagens de referência.")

    roles_raw = data.get("reference_roles") or []
    if not isinstance(roles_raw, list) or not all(isinstance(r, str) for r in roles_raw):
        raise RequestError("O campo 'reference_roles' deve ser uma lista de textos.")
    roles = [r if r in REFERENCE_ROLES else "content" for r in roles_raw[: len(refs)]]
    roles += ["content"] * (len(refs) - len(roles))

    edit_image = data.get("edit_image")
    if edit_image in ("", None):
        edit_image = None
    else:
        if not isinstance(edit_image, str) or not Path(edit_image).is_absolute():
            raise RequestError("O campo 'edit_image' deve ser o caminho absoluto da imagem a editar.")
        edit_image = Path(edit_image)
        if not edit_image.is_file():
            raise RequestError(f"Imagem a editar não encontrada: {edit_image}")
        if len(refs) + 1 > MAX_MODEL_REFERENCES:
            raise RequestError(f"O modelo aceita no máximo {MAX_MODEL_REFERENCES} imagens, contando a imagem a editar.")

    caption = data.get("caption")
    if caption in ("", None):
        caption = None
    elif not isinstance(caption, str):
        raise RequestError("O campo 'caption' deve ser texto.")
    elif len(caption) > MAX_CAPTION_CHARS:
        raise RequestError("A legenda pronta ('caption') é longa demais.")

    things_raw = data.get("things_to_show") or []
    if not isinstance(things_raw, list) or not all(isinstance(t, str) for t in things_raw):
        raise RequestError("O campo 'things_to_show' deve ser uma lista de textos.")
    things = [t.strip() for t in things_raw if t.strip()][:6]

    subject = _as_text(data.get("subject"), "subject")
    variant_index = data.get("variant_index")
    if variant_index is not None and (isinstance(variant_index, bool) or not isinstance(variant_index, int) or variant_index < 0):
        raise RequestError("O campo 'variant_index' deve ser um inteiro maior ou igual a zero.")

    if not prompt and not caption and not game.name and not game.description and not refs and edit_image is None:
        raise RequestError("Escreva o que a imagem deve mostrar, informe a place do jogo ou anexe uma referência.")
    if edit_image is not None and not prompt and not caption:
        raise RequestError("Diga o que mudar na imagem selecionada.")

    lora = data.get("lora")
    if lora in ("", "null", "none"):
        lora = None
    if lora is not None and not isinstance(lora, str):
        raise RequestError("O campo 'lora' deve ser o nome de um LoRA ou null.")

    seed = data.get("seed")
    if seed is not None:
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0 or seed > 2**32 - 1:
            raise RequestError("O campo 'seed' deve ser um número inteiro entre 0 e 4294967295, ou null.")

    count = data.get("count")
    if count is None:
        count = int(level.get("default_count", 1))
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise RequestError("O campo 'count' deve ser um número inteiro maior que zero.")
    max_count = int(level.get("max_count", 4))
    if count > max_count:
        raise RequestError(f"Nesta qualidade o máximo é {max_count} imagens por pedido.")

    return GenerationRequest(
        mode=mode,
        size=size,
        quality=quality,
        prompt=prompt,
        game=game,
        reference_images=refs,
        lora=lora,
        seed=seed,
        count=count,
        request_id=data.get("id"),
        reference_roles=roles,
        edit_image=edit_image,
        caption=caption,
        things_to_show=things,
        subject=subject,
        variant_index=variant_index,
    )


def load_request_file(path: str | Path) -> Any:
    p = Path(path)
    if not p.is_file():
        raise RequestError(f"Arquivo de pedido não encontrado: {p}")
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise RequestError(f"O pedido não é um JSON válido (linha {e.lineno}): {e.msg}") from e
