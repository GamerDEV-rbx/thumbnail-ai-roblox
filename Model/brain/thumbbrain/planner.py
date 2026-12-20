"""Planning: what to show (subject, the 3+ in-game things, scene), the reply text, the A/B
changes, and the final caption for the image model. Works with an LLM or, when there is
none (mock, low effort, failures), with deterministic rules."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .lang import fold
from .providers import Provider, ProviderError, extract_json

LANG_NAME = {"pt": "Brazilian Portuguese", "en": "English", "es": "Spanish"}


@dataclass
class Plan:
    language: str
    scene: str
    subject: str = ""
    things: list[str] = field(default_factory=list)
    concept: str = ""
    reply: str = ""
    ab_changes: list[dict[str, str]] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)
    edit_instruction: str = ""
    source: str = "rules"

    def as_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def things_from_text(text: str) -> list[str]:
    """In-game actions from a description: 'Hatch eggs, collect rare pets and trade with friends'."""
    if not text:
        return []
    bullets = [m.strip(" -*•\t") for m in re.findall(r"(?m)^\s*[-*•]\s*(.+)$", text)]
    if len(bullets) >= 2:
        return [b for b in bullets if 2 <= len(b.split()) <= 10][:6]
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        if ":" in sentence:
            sentence = sentence.split(":", 1)[1]
        parts = re.split(r",|;|\s+(?:and|e|y|then|depois)\s+", sentence)
        parts = [re.sub(r"^(voce|você|you|tu|u)\s+", "", p.strip(" .!?"), flags=re.IGNORECASE)
                 for p in parts if p.strip(" .!?")]
        good = [p for p in parts if 1 <= len(p.split()) <= 8 and re.search(r"[A-Za-zÀ-ÿ]", p)]
        if len(good) >= 3:
            return good[:6]
    return []


def heuristic_plan(message: str, lang: str, intent: str, game: dict[str, Any], brief_things: list[str],
                   ab_defaults: list[dict[str, str]], ab_count: int) -> Plan:
    things = list(brief_things) or things_from_text(message) or things_from_text(game.get("description", ""))
    scene = message.strip() or (game.get("description", "")[:200])
    plan = Plan(language=lang, scene=scene, things=things[:6], source="rules")
    if intent == "edit":
        plan.edit_instruction = message.strip()
    if intent == "ab_test":
        key = "label" if lang == "pt" else "label_en"
        plan.ab_changes = [{"label": c.get(key) or c["label"], "change": c["change"]}
                           for c in ab_defaults[: max(1, ab_count - 1)]]
    return plan


PLAN_SYSTEM = """You are the planning brain of a personal Roblox thumbnail assistant. The owner makes recent, high-performing Roblox simulators, tycoons and incremental games (in the style of today's top simulators and tycoons) and wants thumbnails that reach 6% to 17% click-through rate.
You only do Roblox. Everything becomes Roblox: everyday requests (a guy drinking coffee) become blocky Roblox avatars in a Roblox world. You understand Roblox terms (CTR, qPTR, play-through rate, average playtime, D1/D7/D30 retention, CCU, sorts, thumbnail personalization) and memes (Bacon Hair, Noob, OOF, brainrot, skibidi).
The owner's minimum checklist for a good thumbnail: a clear description; Roblox character renders as references; at least 3 things you do in the game visible at once; good references from similar games. Never show something that is not in the game.
{knowledge}
Reply with ONE JSON object and nothing else:
{{"reply": "2 to 5 short lines of markdown in {lang_name} telling the owner what you will make and why (mention the 3 things); for a question, the full answer",
  "subject": "the main subject in English, concrete (who or what, colors, pose)",
  "scene": "one English paragraph describing the image idea: the single idea, the peak moment, the story from subject to target, the setting",
  "things": ["English: thing the player does 1", "thing 2", "thing 3"],
  "concept": "one line in {lang_name} naming the concept",
  "search_queries": ["only if you need facts you do not know; otherwise empty"],
  "ab_changes": [{{"label": "short label in {lang_name}", "change": "English edit instruction that changes ONE detail and keeps everything else identical"}}],
  "edit_instruction": "for an edit: the English instruction for the image editor, keeping everything else identical; otherwise empty"}}"""


def llm_plan(provider: Provider, base: Plan, turn_summary: str, knowledge_text: str, intent: str,
             ab_count: int, images: list | None) -> Plan:
    system = PLAN_SYSTEM.format(knowledge=("Knowledge:\n" + knowledge_text) if knowledge_text else "",
                                lang_name=LANG_NAME.get(base.language, "English"))
    user = (f"Intent: {intent}. A/B variations wanted: {max(0, ab_count - 1) if intent == 'ab_test' else 0}.\n"
            f"{turn_summary}")
    text = provider.chat(system, [{"role": "user", "content": user}], images=images, max_tokens=900, task="plan")
    data = extract_json(text)
    if not data:
        raise ProviderError("o planejamento não veio em JSON")
    plan = Plan(language=base.language, scene=str(data.get("scene") or base.scene), source=provider.name)
    plan.subject = str(data.get("subject") or "")
    things = [str(t) for t in data.get("things") or [] if str(t).strip()]
    plan.things = (things or base.things)[:6]
    plan.concept = str(data.get("concept") or "")
    plan.reply = str(data.get("reply") or "")
    plan.search_queries = [str(q) for q in data.get("search_queries") or [] if str(q).strip()][:2]
    changes = []
    for c in data.get("ab_changes") or []:
        if isinstance(c, dict) and c.get("change"):
            changes.append({"label": str(c.get("label") or c["change"][:40]), "change": str(c["change"])})
    plan.ab_changes = changes or base.ab_changes
    plan.edit_instruction = str(data.get("edit_instruction") or base.edit_instruction)
    return plan


ANSWER_SYSTEM = """You are a Roblox thumbnail and game-growth assistant for one developer who makes recent simulators, tycoons and incremental games. You only talk about Roblox. Answer in {lang_name}, in concise markdown (lists with "-" when useful). Use the knowledge below and the search results when given; say plainly when you are not sure.
{knowledge}"""


def answer_question(provider: Provider, lang: str, question: str, history: str, knowledge_text: str,
                    search_text: str, on_delta) -> str:
    system = ANSWER_SYSTEM.format(lang_name=LANG_NAME.get(lang, "English"),
                                  knowledge=("Knowledge:\n" + knowledge_text) if knowledge_text else "")
    user = (history + "\n" if history else "") + question
    if search_text:
        user += "\n\nWeb search results:\n" + search_text
    return provider.chat(system, [{"role": "user", "content": user}], max_tokens=900, on_delta=on_delta,
                         web_search=bool(provider.native_web_search), task="answer")


def mock_answer(lang: str, question: str, glossary_hits: list[tuple[str, str]], search: list[dict]) -> str:
    lines = []
    if glossary_hits:
        for term, definition in glossary_hits:
            lines.append(f"- **{term}**: {definition}")
    if search:
        head = "Achei isto na internet:" if lang == "pt" else "Found this on the web:"
        lines.append(head)
        for r in search[:3]:
            lines.append(f"- [{r['title']}]({r['url']}): {r['snippet'][:160]}")
    if not lines:
        lines.append("Modo de teste (sem modelo de linguagem): ainda não sei responder isso." if lang == "pt"
                     else "Test mode (no language model): I can't answer that yet.")
    return "\n".join(lines)


def write_caption(provider: Provider, system: str, brief: str, images: list | None, max_words: int = 420) -> str:
    from thumbengine.upsampler import clean_caption

    text = provider.chat(system, [{"role": "user", "content": brief}], images=images, max_tokens=700, task="caption")
    caption = clean_caption(text, max_words)
    if len(caption.split()) < 50 or caption.lstrip().startswith("{"):
        raise ProviderError("legenda curta ou inválida")
    return caption


def is_horror(text: str) -> bool:
    f = fold(text)
    return any(w in f for w in ("horror", "terror", "scary", "assustador", "monstro", "creepy", "backrooms"))
