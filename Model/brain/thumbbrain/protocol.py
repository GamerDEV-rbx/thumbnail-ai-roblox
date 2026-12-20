"""Turn request parsing and the brain's JSON-lines events (see ARCHITECTURE.md, v2 brain)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from thumbengine import events

ACTIVITY_KINDS = ("reading_references", "searching_web", "analyzing_place", "planning", "generating", "reviewing")
EFFORTS = ("low", "medium", "high", "xhigh")


class TurnError(Exception):
    """Invalid turn; message shown to the user."""


@dataclass
class ImageRef:
    id: str
    path: str
    label: str = ""
    prompt_used: str = ""
    seed: int | None = None
    mode: str = "thumbnail"
    change: str = ""


@dataclass
class HistoryItem:
    role: str
    text: str
    images: list[ImageRef] = field(default_factory=list)
    attachments: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Turn:
    message: str
    history: list[HistoryItem]
    attachments: list[dict[str, Any]]
    selected_image: str | None
    effort: str
    mode: str
    size: list[int] | None
    place: str | None
    ab_test: bool
    ab_count: int | None
    lora: str | None
    provider: str | None
    allow_web: bool
    generate: bool
    mock: bool
    language: str | None
    turn_id: Any = None
    conversation_id: Any = None

    def all_images(self) -> list[ImageRef]:
        out = []
        for h in self.history:
            out.extend(h.images)
        return out

    def last_images(self) -> list[ImageRef]:
        for h in reversed(self.history):
            if h.role == "assistant" and h.images:
                return h.images
        return []

    def image_attachments(self) -> list[Path]:
        return [Path(a["path"]) for a in self.attachments if a.get("kind") == "image"]

    def rbxl_attachments(self) -> list[Path]:
        return [Path(a["path"]) for a in self.attachments if a.get("kind") == "rbxl"]


def _img(d: dict[str, Any]) -> ImageRef:
    return ImageRef(id=str(d.get("id", "")), path=str(d.get("path", "")), label=str(d.get("label", "") or ""),
                    prompt_used=str(d.get("prompt_used", "") or ""), seed=d.get("seed"),
                    mode=str(d.get("mode", "thumbnail") or "thumbnail"), change=str(d.get("change", "") or ""))


def parse_turn(data: Any) -> Turn:
    if not isinstance(data, dict):
        raise TurnError("O turno deve ser um objeto JSON.")
    message = data.get("message") or ""
    if not isinstance(message, str):
        raise TurnError("O campo 'message' deve ser texto.")
    history = []
    for h in data.get("history") or []:
        if not isinstance(h, dict):
            continue
        history.append(HistoryItem(role=str(h.get("role", "user")), text=str(h.get("text", "") or ""),
                                   images=[_img(i) for i in h.get("images") or [] if isinstance(i, dict)],
                                   attachments=[a for a in h.get("attachments") or [] if isinstance(a, dict)]))
    attachments = []
    for a in data.get("attachments") or []:
        if not isinstance(a, dict) or not a.get("path"):
            continue
        p = Path(str(a["path"]))
        kind = a.get("kind") or ("rbxl" if p.suffix.lower() in (".rbxl", ".rbxlx") else "image")
        if not p.is_file():
            raise TurnError(f"Anexo não encontrado: {p}")
        attachments.append({"kind": kind, "path": str(p)})
    effort = data.get("effort") or "high"
    if effort not in EFFORTS:
        raise TurnError("O campo 'effort' deve ser low, medium, high ou xhigh.")
    mode = data.get("mode") or "thumbnail"
    if mode not in ("thumbnail", "icon"):
        raise TurnError("O campo 'mode' deve ser 'thumbnail' ou 'icon'.")
    size = data.get("size")
    ab_count = data.get("ab_count")
    if ab_count is not None and (not isinstance(ab_count, int) or not 2 <= ab_count <= 4):
        raise TurnError("O teste A/B gera de 2 a 4 imagens.")
    if not message.strip() and not attachments and not data.get("place"):
        raise TurnError("Escreva uma mensagem.")
    return Turn(
        message=message.strip(),
        history=history,
        attachments=attachments,
        selected_image=data.get("selected_image") or None,
        effort=effort,
        mode=mode,
        size=size if isinstance(size, list) and len(size) == 2 else None,
        place=(str(data["place"]).strip() or None) if data.get("place") else None,
        ab_test=bool(data.get("ab_test")),
        ab_count=ab_count,
        lora=data.get("lora") or None,
        provider=data.get("provider") or None,
        allow_web=data.get("allow_web", True) is not False,
        generate=data.get("generate", True) is not False,
        mock=bool(data.get("mock")),
        language=data.get("language") or None,
        turn_id=data.get("id"),
        conversation_id=data.get("conversation_id"),
    )


def load_turn_file(path: str | os.PathLike) -> Any:
    p = Path(path)
    if not p.is_file():
        raise TurnError(f"Arquivo do turno não encontrado: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise TurnError(f"O turno não é um JSON válido (linha {e.lineno}): {e.msg}") from e


# ------------------------------------------------------------------ events

def activity(kind: str, message: str, images: list[str] | None = None) -> None:
    events.emit("activity", kind=kind, message=message, images=[str(i).replace("\\", "/") for i in images or []])


def delta(text: str) -> None:
    if text:
        events.emit("message_delta", text=text)


def generation(event: dict[str, Any]) -> None:
    events.emit("generation", event=event)
