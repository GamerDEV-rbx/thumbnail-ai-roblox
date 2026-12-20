"""Turns the user's request into the caption FLUX 3 Image Klein reads.

FLUX 3 Image Klein wants a full scene caption (medium and style, layout with
frame positions, lighting, subjects with colors); a short prompt gives generic
output. This module produces, per image:

- `caption`: a deterministic English caption built from prompt_template.json
  (the "template" upsampler, and the fallback of the LLM one);
- `brief` + `system`: the request and art direction for an LLM caption writer
  (the engine's own 4-bit Qwen3-VL, or the brain), which can also read
  Portuguese and look at the reference images.

All CTR rules live in prompt_template.json and References/rules, not here.
A request can also bring a ready `caption` (written by the brain); then it is
used as is.
"""

from __future__ import annotations

import json
import re
import string
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from .config import PACKAGE_DIR
from .request import GenerationRequest
from .rules import RuleSet, fill_placeholders

_URL = re.compile(r"(https?://\S+|www\.\S+|discord\.gg/\S+)", re.IGNORECASE)
_SPAM_LINE = re.compile(
    r"(\blike\b|\bfav|favorit|\bjoin\b|\bgroup\b|grupo|discord|\bcodes?\b|c[oó]digos?|\bupdate log|\bthumbs? up|"
    r"\bfollow\b|\bsegue\b|\binscrev|youtube|tiktok|twitter|\bx\.com)",
    re.IGNORECASE,
)
_QUOTED = re.compile(r"[\"“”«»]([^\"“”«»]{1,60})[\"“”«»]")
ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh"]


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


def _fmt(template: str, values: dict[str, Any]) -> str:
    return string.Formatter().vformat(template, (), _SafeDict(values))


def _strip_symbols(text: str) -> str:
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith("S") and ch not in "&+%$#":
            continue
        if cat in ("Co", "Cn", "Cs"):
            continue
        out.append(ch)
    return "".join(out)


def sanitize_description(desc: str, max_chars: int) -> str:
    """Roblox descriptions are noisy (emoji, links, codes, 'like and favorite'). Keep the gist."""
    if not desc:
        return ""
    lines = []
    for raw in desc.splitlines():
        line = _URL.sub("", raw)
        line = _strip_symbols(line).strip(" -*_~=|>#\t")
        if not line or _SPAM_LINE.search(line):
            continue
        if re.fullmatch(r"(update|atualiza[cç][aã]o|new|novo)\s*\d*\s*!*", line, re.IGNORECASE):
            continue
        if sum(c.isalpha() for c in line) < 3:
            continue
        lines.append(line)
    text = " ".join(lines)
    text = re.sub(r"[\"“”«»]", "", text)
    text = re.sub(r"\bUPDATE\s*\d+\b", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_chars:
        cut = text[:max_chars]
        dot = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        text = cut[: dot + 1] if dot > max_chars * 0.5 else cut.rsplit(" ", 1)[0]
    return text.rstrip(" ,;:.!")


def extract_quoted(prompt: str) -> list[str]:
    return [m.group(1).strip() for m in _QUOTED.finditer(prompt or "") if m.group(1).strip()]


def join_list(items: list[str]) -> str:
    items = [i.strip().rstrip(".") for i in items if i and i.strip()]
    if len(items) <= 1:
        return items[0] if items else ""
    return ", ".join(items[:-1]) + " and " + items[-1]


def detect_genre(template: dict[str, Any], req: GenerationRequest) -> str | None:
    genres = {k: v for k, v in template.get("genres", {}).items() if not k.startswith("_")}
    haystack = fold(" ".join([req.game.genre, req.game.name, req.game.description[:400], req.prompt,
                              " ".join(req.things_to_show)]))
    best, best_hits = None, 0
    for key, preset in genres.items():
        hits = sum(1 for kw in preset.get("keywords", []) if re.search(r"(?<![a-z])" + re.escape(fold(kw)), haystack))
        if hits > best_hits:
            best, best_hits = key, hits
    return best or template.get("default_genre")


def _genre_phrase(genre: str) -> str:
    g = genre.strip()
    if not g or fold(g) in ("all", "todos", "none", "nenhum"):
        return ""
    return g.lower()


def _sentence(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"([.!?])\.+", r"\1", text)
    if not text:
        return ""
    if text[-1] not in ".!?\"":
        text += "."
    return text[0].upper() + text[1:]


def _fix_articles(text: str) -> str:
    text = re.sub(r"\b([Aa]) ([aeiouAEIOU])", lambda m: ("An" if m.group(1) == "A" else "an") + " " + m.group(2), text)
    return re.sub(r"\s{2,}", " ", text)


@dataclass
class PromptPlan:
    index: int
    mode: str
    variant: dict[str, Any]
    caption: str
    system: str
    brief: str
    genre: str | None
    text_requested: bool
    quoted: list[str] = field(default_factory=list)
    trigger: str | None = None
    rules_used: list[str] = field(default_factory=list)
    final_caption: str | None = None  # set by the LLM caption writer, or the request's own caption
    caption_source: str = "template"
    edit: bool = False
    request: str = ""

    @property
    def prompt_for_model(self) -> str:
        cap = self.final_caption or self.caption
        if self.trigger and not cap.lower().startswith(self.trigger.lower()):
            return f"{self.trigger}, {cap}"
        return cap


def _bfl_system_prompts() -> dict[str, str]:
    path = PACKAGE_DIR / "data" / "bfl_pup_system_prompts.json"
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


class _Builder:
    def __init__(self, req: GenerationRequest, template: dict[str, Any], rules: RuleSet, n_refs: int):
        self.req = req
        self.t = template
        self.rules = rules
        self.n_refs = n_refs  # references that reach the model, not counting the edited image
        self.edit = req.edit_image is not None
        self.genre_key = detect_genre(template, req)
        self.genre = template.get("genres", {}).get(self.genre_key) if self.genre_key else None
        self.quoted = extract_quoted(req.prompt)
        keywords = [fold(k) for k in template.get("text", {}).get("request_keywords", [])]
        folded_prompt = fold(req.prompt)
        self.text_requested = bool(self.quoted) or any(
            re.search(r"(?<![a-z])" + re.escape(k), folded_prompt) for k in keywords)

    def values(self, variant: dict[str, Any]) -> dict[str, Any]:
        desc = sanitize_description(self.req.game.description, int(self.t.get("game_description_max_chars", 240)))
        v = dict(variant)
        v.update({
            "style_anchor": self.t.get("style_anchor", "").rstrip("."),
            "prompt": (self.req.prompt or "").strip().rstrip("."),
            "genre": _genre_phrase(self.req.game.genre),
            "description": desc,
            "things": join_list(self.req.things_to_show),
            "thing_1": (self.req.things_to_show[0] if len(self.req.things_to_show) > 0 else ""),
            "thing_2": (self.req.things_to_show[1] if len(self.req.things_to_show) > 1 else ""),
            "thing_3": join_list(self.req.things_to_show[2:]) if len(self.req.things_to_show) > 2 else "",
            "subject": self.req.subject.strip().rstrip("."),
        })
        return v

    def _ordinal(self, i: int) -> str:
        return f"the {ORDINALS[min(i, len(ORDINALS) - 1)]} image"

    def references_sentence(self) -> str:
        if self.n_refs <= 0:
            return ""
        roles_text = self.t.get("references", {}).get("roles", {})
        offset = 1 if self.edit else 0
        phrases = []
        for i in range(self.n_refs):
            role = self.req.reference_roles[i] if i < len(self.req.reference_roles) else "content"
            tpl = roles_text.get(role) or roles_text.get("content", "the characters and items from {ordinal}")
            phrases.append(_fmt(tpl, {"ordinal": self._ordinal(i + offset)}))
        prefix = self.t.get("references", {}).get("prefix", "The scene uses ")
        return prefix + "; ".join(phrases) + "."

    def rule_snippets(self, values: dict[str, Any]) -> str:
        patterns = self.t.get("rule_snippets", {}).get("edit" if self.edit else self.req.mode, [])
        fills = {
            "acao": values.get("things"),
            "action": values.get("things"),
            "personagem": values.get("subject"),
            "character": values.get("subject"),
            "sujeito": values.get("subject"),
            "subject": values.get("subject"),
        }
        out = []
        for rule in self.rules.by_patterns(patterns):
            if not rule.prompt:
                continue
            filled = fill_placeholders(rule.prompt, fills)
            if filled:
                out.append(_sentence(filled))
        return " ".join(out)

    def section_text(self, key: str, section: dict[str, Any], values: dict[str, Any]) -> str:
        if key == "scene":
            return _fmt(section.get("scene", "{prompt}."), values) if values["prompt"] else ""
        if key == "instruction":
            return _fmt(section.get("instruction", "{prompt}."), values) if values["prompt"] else ""
        if key == "things":
            if len(self.req.things_to_show) >= 3:
                return _fmt(section.get("things", ""), values)
            return (f"The player activities {values['things']} are clearly visible at the same time"
                    if values["things"] else "")
        if key == "subject":
            return _fmt(section.get("subject", ""), values) if values["subject"] else ""
        if key == "game":
            return _fmt(section.get("game", ""), values) if values["description"] else ""
        if key == "references":
            return self.references_sentence()
        if key == "rules":
            return self.rule_snippets(values)
        if key == "text":
            texts = self.t.get("text", {})
            if self.quoted:
                return _fmt(texts.get("requested", ""), dict(values, text=self.quoted[0]))
            if self.text_requested:
                return ""
            return texts.get("none", "")
        if self.genre and self.req.mode == "thumbnail" and not self.edit and key in self.genre and key != "keywords":
            return _fmt(self.genre[key], values)
        raw = section.get(key, "")
        if isinstance(raw, list):
            raw = " ".join(raw)
        return _fmt(raw, values)

    def section(self) -> dict[str, Any]:
        return self.t.get("edit" if self.edit else self.req.mode, {})

    def caption(self, variant: dict[str, Any]) -> str:
        section = self.section()
        values = self.values(variant)
        parts = [_sentence(self.section_text(k, section, values)) for k in section.get("order", [])]
        return _fix_articles(" ".join(p for p in parts if p))

    def brief(self, variant: dict[str, Any]) -> tuple[str, str]:
        section = self.section()
        values = self.values(variant)
        bfl = _bfl_system_prompts()
        uses_images = self.n_refs > 0 or self.edit
        base_system = bfl.get("i2i" if uses_images else "t2i", "")
        llm = self.t.get("llm", {})
        appendix = llm.get("system_appendix", [])
        if isinstance(appendix, list):
            appendix = "\n".join(f"- {a}" for a in appendix)
        system_parts = [base_system.strip(), "Roblox art direction:\n" + appendix]
        rules_text = self.rules.excerpt(int(llm.get("owner_rules_max_chars", 3500)), prefer=("avoid", "ai"))
        if rules_text:
            system_parts.append(llm.get("owner_rules_header", "Owner rules:") + "\n" + rules_text)
        system = "\n\n".join(p for p in system_parts if p)

        canvas = "16:9" if self.req.mode == "thumbnail" else "1:1"
        kind = "Roblox game thumbnail (wide key art)" if self.req.mode == "thumbnail" else "square 1:1 close-up key art image for a Roblox game"
        lines = [f"TARGET CANVAS: {canvas}"]
        if self.edit:
            lines.append(f"Edit the first image, a {kind}. Change only what the request asks; keep everything else identical.")
            lines.append(f"Edit request: {self.req.prompt}")
        else:
            lines.append(f"Make a {kind}.")
            lines.append(f"User request: {self.req.prompt}" if self.req.prompt
                         else "User request: none; design the image from the game description.")
        if values["subject"]:
            lines.append(f"Main subject: {values['subject']}")
        if values["things"] and not self.edit:
            lines.append(f"Things the player does in this game (show at least three of them at once): {values['things']}")
        if self.req.game.name:
            lines.append(f"Game name (context only, do not write it in the image): {self.req.game.name}")
        if self.req.game.genre:
            lines.append(f"Genre: {self.req.game.genre}")
        if values["description"]:
            lines.append(f"Game description (context only): {values['description']}")
        refs = self.references_sentence()
        if refs:
            lines.append("Reference images: " + refs)
        if not self.edit:
            lines.append("Art direction (apply all of it):")
            for key in section.get("order", []):
                if key in ("scene", "game", "references", "things", "subject"):
                    continue
                sent = _sentence(self.section_text(key, section, values))
                if sent:
                    lines.append(f"- {_fix_articles(sent)}")
        lines.append("Output the caption.")
        return system, "\n".join(lines)


def build_plans(req: GenerationRequest, template: dict[str, Any], rules: RuleSet, n_refs: int,
                trigger: str | None = None) -> list[PromptPlan]:
    b = _Builder(req, template, rules, n_refs)
    variants_all = template.get("variants", {}).get(req.mode) or [{}]
    start = req.variant_index or 0
    plans = []
    for i in range(req.count):
        variant = dict(variants_all[(start + i) % len(variants_all)])
        caption = b.caption(variant)
        system, brief = b.brief(variant)
        plan = PromptPlan(
            index=i,
            mode=req.mode,
            variant=variant,
            caption=caption,
            system=system,
            brief=brief,
            genre=b.genre_key,
            text_requested=b.text_requested,
            quoted=b.quoted,
            trigger=trigger,
            rules_used=rules.names,
            edit=b.edit,
            request=(req.prompt or "").strip().rstrip("."),
        )
        if req.caption:
            plan.final_caption = req.caption.strip()
            plan.caption_source = "request"
        plans.append(plan)
    return plans
