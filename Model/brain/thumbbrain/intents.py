"""What the user wants this turn, from the message alone (fast, no model needed).

The LLM planner can refine the plan, but routing (edit / A/B / question / generate /
search) and resolving "the second image" are deterministic so they work in every
provider, mock included.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .lang import fold
from .protocol import ImageRef, Turn

_ORDINALS = {
    1: ["primeira", "primeiro", "first", "1a", "1ª", "1º", "#1", "imagem 1", "image 1", "opcao 1", "option 1", "a", "primera"],
    2: ["segunda", "segundo", "second", "2a", "2ª", "2º", "#2", "imagem 2", "image 2", "opcao 2", "option 2", "b"],
    3: ["terceira", "terceiro", "third", "3a", "3ª", "3º", "#3", "imagem 3", "image 3", "opcao 3", "option 3", "c", "tercera"],
    4: ["quarta", "quarto", "fourth", "4a", "4ª", "4º", "#4", "imagem 4", "image 4", "opcao 4", "option 4", "d", "cuarta"],
}
_LAST = ["ultima", "ultimo", "last", "essa imagem", "this image", "this one", "essa ai", "esta imagen", "a de cima"]
_EDIT_VERBS = ["muda", "mude", "troca", "troque", "coloca", "coloque", "tira", "tire", "remove", "deixa", "deixe",
               "aumenta", "diminui", "adiciona", "adicione", "poe", "bota", "edita", "edite", "arruma", "corrige",
               "change", "make it", "make the", "add", "remove", "replace", "turn the", "edit", "fix", "swap",
               "cambia", "agrega", "quita", "pon "]
_GEN_WORDS = ["faz", "faca", "fazer", "gera", "gere", "gerar", "cria", "crie", "criar", "desenha", "make", "generate",
              "create", "draw", "render", "thumbnail", "thumb", "icone", "icon", "miniatura", "haz", "genera", "crea",
              "capa", "imagem", "image"]
_SEARCH_WORDS = ["pesquisa", "pesquise", "procura na internet", "busca na internet", "google", "search", "look up",
                 "na internet", "on the web", "online", "busca en internet", "trending", "em alta", "tendencia"]
_AB_WORDS = ["a/b", "teste ab", "ab test", "a b test", "teste a b", "split test", "variacoes parecidas",
             "similar variations", "prueba ab"]
_QUESTION_START = ["o que", "oque", "qual", "quais", "como", "por que", "porque", "quanto", "what", "how", "why",
                   "which", "when", "is it", "does", "do you", "que es", "cual", "explica", "explain"]


@dataclass
class Intent:
    kind: str  # "generate" | "edit" | "ab_test" | "question"
    target: ImageRef | None = None
    wants_search: bool = False


def _has_any(folded: str, words: list[str]) -> bool:
    return any(re.search(r"(?<![a-z0-9])" + re.escape(fold(w)) + r"(?![a-z0-9])", folded) for w in words)


def resolve_image(turn: Turn) -> ImageRef | None:
    images = turn.all_images()
    if turn.selected_image:
        for img in images:
            if img.id == turn.selected_image:
                return img
    recent = turn.last_images()
    if not recent:
        return None
    folded = fold(turn.message)
    for n, words in _ORDINALS.items():
        multi = [w for w in words if len(w) > 1]  # single letters only with "imagem/opcao"
        if _has_any(folded, multi) or re.search(r"(imagem|image|opcao|option|variacao|variation|versao|version)\s+" + "abcd"[n - 1] + r"\b", folded):
            return recent[n - 1] if n <= len(recent) else None
    if _has_any(folded, _LAST):
        return recent[-1]
    return None


def detect_intent(turn: Turn) -> Intent:
    folded = fold(turn.message)
    wants_search = turn.allow_web and _has_any(folded, _SEARCH_WORDS)
    if turn.ab_test or _has_any(folded, _AB_WORDS):
        return Intent("ab_test", target=resolve_image(turn), wants_search=wants_search)
    target = resolve_image(turn)
    if target is not None and (turn.selected_image or _has_any(folded, _EDIT_VERBS)):
        return Intent("edit", target=target, wants_search=wants_search)
    is_question = folded.rstrip().endswith("?") or any(folded.startswith(q) for q in _QUESTION_START)
    if not turn.generate or (is_question and not _has_any(folded, ["faz", "faca", "gera", "gere", "cria", "crie",
                                                                    "make", "generate", "create", "draw"])):
        return Intent("question", wants_search=wants_search)
    if target is not None and _has_any(folded, _EDIT_VERBS):
        return Intent("edit", target=target, wants_search=wants_search)
    return Intent("generate", wants_search=wants_search)
