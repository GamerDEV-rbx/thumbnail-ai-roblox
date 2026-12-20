"""One conversation turn of the Roblox thumbnail assistant.

Order: understand -> read knowledge, rules, place and references -> (search) -> plan ->
write the caption -> free the GPU -> generate, edit or A/B test through the engine ->
review at small size -> (regenerate) -> answer. Every stage emits `activity` events.
"""

from __future__ import annotations

import json
import os
import traceback
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image

from . import BRAIN_DIR, ENGINE_DIR, protocol
from .engine_client import EngineCallError, run_engine, run_mock
from .intents import Intent, detect_intent
from .knowledge import load_knowledge, similar_references
from .lang import detect_language, t
from .place import analyze_rbxl, brief_images, brief_things, game_info
from .planner import (Plan, answer_question, heuristic_plan, is_horror, llm_plan, mock_answer, write_caption)
from .protocol import ImageRef, Turn
from .providers import Provider, ProviderError, get_provider
from .review import Review, evaluate, vlm_review
from . import websearch


class BrainError(Exception):
    pass


def _resolve(base: Path, value: str) -> Path:
    p = Path(os.path.expandvars(value))
    return p if p.is_absolute() else (base / p).resolve()


def load_brain_config() -> dict[str, Any]:
    path = Path(os.environ.get("THUMBBRAIN_CONFIG", BRAIN_DIR / "config.json"))
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    paths = cfg.get("paths", {})
    cfg["_paths"] = {k: _resolve(path.parent, v) for k, v in paths.items()}
    return cfg


@dataclass
class Output:
    path: str
    seed: int | None
    prompt_used: str
    label: str = ""
    change: str = ""
    review: Review | None = None


class Brain:
    def __init__(self, cfg: dict[str, Any], force_mock: bool = False):
        self.cfg = cfg
        self.force_mock = force_mock
        p = cfg["_paths"]
        self.references = p["references"]
        self.engine_dir = p.get("engine_dir", ENGINE_DIR)
        self.outputs = p["outputs"]
        self.cache = p["cache"]
        self.python = str(p.get("python", "python"))

    # ------------------------------------------------------------ helpers
    def _provider(self, turn: Turn, lang: str) -> Provider:
        name = "mock" if (self.force_mock or turn.mock) else (turn.provider or self.cfg.get("provider", "local"))
        try:
            return get_provider(name, self.cfg, turn.effort)
        except ProviderError as e:
            protocol.activity("planning", f"{e} -> mock")
            return get_provider("mock", self.cfg, turn.effort)

    def _engine(self, request: dict[str, Any], mock: bool, label: str = "") -> dict[str, Any]:
        if mock:
            return run_mock(request, self.outputs, label)
        try:
            return run_engine(request, self.python, Path(self.engine_dir), self.cache / "requests")
        except EngineCallError as e:
            raise BrainError(str(e)) from e

    @staticmethod
    def _summary(turn: Turn, game: dict[str, Any], brief: dict | None, refs: list[dict], search: list[dict]) -> str:
        lines = [f"Mode: {turn.mode}. Effort: {turn.effort}."]
        hist = [h for h in turn.history if h.text][-6:]
        if hist:
            lines.append("Recent conversation:")
            for h in hist:
                lines.append(f"- {h.role}: {h.text[:300]}")
        lines.append(f"Owner's message: {turn.message}")
        if game.get("name"):
            lines.append(f"Game: {game.get('name')} | genre: {game.get('genre', '')}")
        if game.get("description"):
            lines.append(f"Game description: {game['description'][:600]}")
        if brief:
            lines.append("Place analysis (.rbxl): " + json.dumps(brief, ensure_ascii=False)[:1500])
        if refs:
            lines.append("High-CTR references from similar games:")
            for r in refs[:5]:
                lines.append(f"- {r.get('game', {}).get('name', '')}: {r.get('caption', '')[:200]}")
        if search:
            lines.append("Web search results:\n" + websearch.format_results(search))
        return "\n".join(lines)

    @staticmethod
    def _stream(text: str) -> None:
        for chunk in [text[i:i + 48] for i in range(0, len(text), 48)]:
            protocol.delta(chunk)

    # ------------------------------------------------------------ main
    def run(self, turn: Turn) -> dict[str, Any]:
        lang = turn.language or detect_language(turn.message or next((h.text for h in reversed(turn.history)
                                                                         if h.role == "user"), ""))
        eff = self.cfg["effort"][turn.effort]
        mock = self.force_mock or turn.mock
        protocol.activity("planning", t("understanding", lang))
        intent: Intent = detect_intent(turn)

        knowledge = load_knowledge(self.references)
        from thumbengine.rules import load_rules

        rules = load_rules(self.references / "rules", turn.mode)
        if knowledge.texts or rules.files:
            protocol.activity("reading_references", t("reading_knowledge", lang))

        # place: public game data and the .rbxl analysis
        game: dict[str, Any] = {"name": "", "description": "", "genre": ""}
        brief = None
        place_images: list[str] = []
        if turn.place:
            protocol.activity("analyzing_place", t("analyzing_place", lang))
            try:
                info = game_info(self.references, turn.place, self.cache / "places")
                game.update({k: info.get(k, "") for k in ("name", "description", "genre")})
                game["place_id"] = info.get("place_id")
                place_images = [p for p in (info.get("local_thumbnails") or []) if p] + \
                               ([info["local_icon"]] if info.get("local_icon") else [])
                protocol.activity("analyzing_place", f"{info.get('name', '')} ({info.get('genre', '')})", place_images)
            except Exception as e:  # network, private game, bad link
                protocol.activity("analyzing_place", f"{t('analyzing_place', lang)}: {e}")
        for rbxl in turn.rbxl_attachments():
            protocol.activity("analyzing_place", t("analyzing_rbxl", lang))
            try:
                brief = analyze_rbxl(self.references, rbxl, self.cache / "rbxl" / rbxl.stem)
            except Exception as e:
                traceback.print_exc()
                protocol.activity("analyzing_place", f"{t('analyzing_rbxl', lang)}: {e}")
                brief = None
            if brief is None:
                protocol.activity("analyzing_place", t("rbxl_missing", lang))
            else:
                game["name"] = game["name"] or str(brief.get("name") or "")
                game["genre"] = game["genre"] or str(brief.get("genre") or "")
                if not game["description"]:
                    game["description"] = str(brief.get("summary") or brief.get("core_loop") or "")[:600]
                bimgs = brief_images(brief)
                place_images += bimgs
                protocol.activity("analyzing_place", ", ".join(brief_things(brief)) or "ok", bimgs)

        # references from similar games
        similar: list[dict[str, Any]] = []
        if intent.kind in ("generate", "ab_test"):
            query = " ".join([turn.message, game.get("name", ""), game.get("description", "")[:300]])
            similar = similar_references(self.references, turn.mode, query, game.get("genre", ""), limit=6)
            if similar:
                protocol.activity("reading_references", t("reading_refs", lang), [r["abs_path"] for r in similar])

        # provider and web search
        provider = self._provider(turn, lang)
        use_llm = bool(eff.get("use_llm")) and provider.name != "mock"
        search: list[dict[str, str]] = []

        def do_search(query: str) -> None:
            nonlocal search
            if not (turn.allow_web and self.cfg.get("web_search", {}).get("enabled", True)) or provider.native_web_search:
                return
            q = query if "roblox" in query.lower() else query + " roblox"
            protocol.activity("searching_web", f"{t('searching', lang)}: {q[:80]}")
            ws = self.cfg.get("web_search", {})
            try:
                search = websearch.search(q, self.cache / "search", int(ws.get("max_results", 5)),
                                          float(ws.get("min_interval_s", 3.0)), float(ws.get("cache_hours", 24)))
                protocol.activity("searching_web", f"{len(search)} resultados" if lang == "pt" else f"{len(search)} results")
            except websearch.SearchError as e:
                protocol.activity("searching_web", f"{t('searching', lang)}: {e}")

        if intent.wants_search:
            do_search(turn.message[:200])

        # plan
        ab_count = turn.ab_count or int(self.cfg.get("ab_test", {}).get("default_count", 3))
        plan: Plan = heuristic_plan(turn.message, lang, intent.kind, game, brief_things(brief),
                                    self.cfg.get("ab_test", {}).get("changes", []), ab_count)
        knowledge_text = knowledge.excerpt(3000)
        if use_llm:
            protocol.activity("planning", t("loading_llm", lang))
            try:
                provider.load()
                protocol.activity("planning", t("planning", lang))
                ref_imgs = [Image.open(p) for p in turn.image_attachments()[:2]]
                if intent.kind == "edit" and intent.target is not None and Path(intent.target.path).is_file():
                    ref_imgs.insert(0, Image.open(intent.target.path))  # the model sees what it edits
                plan = llm_plan(provider, plan, self._summary(turn, game, brief, similar, search), knowledge_text,
                                intent.kind, ab_count, ref_imgs or None)
                if plan.search_queries and not search and turn.effort in ("high", "xhigh"):
                    do_search(plan.search_queries[0])
                    if search:
                        plan = llm_plan(provider, plan, self._summary(turn, game, brief, similar, search),
                                        knowledge_text, intent.kind, ab_count, ref_imgs or None)
            except Exception as e:
                traceback.print_exc()
                protocol.activity("planning", f"{e}")
                use_llm = False

        if intent.kind == "ab_test" or (intent.kind == "edit" and not provider.vision):
            # a text-only model cannot see the image it would describe: keep the deterministic reply and
            # the controlled A/B changes from config.json (one detail each)
            base_plan = heuristic_plan(turn.message, lang, intent.kind, game, brief_things(brief),
                                       self.cfg.get("ab_test", {}).get("changes", []), ab_count)
            plan.reply = ""
            plan.ab_changes = base_plan.ab_changes

        # questions: answer and stop
        if intent.kind == "question":
            if use_llm:
                text = answer_question(provider, lang, turn.message, "", knowledge_text,
                                       websearch.format_results(search), protocol.delta)
            else:
                text = mock_answer(lang, turn.message, knowledge.lookup(turn.message), search)
                self._stream(text)
            provider.unload()
            return {"message": text, "images": [], "intent": intent.kind, "language": lang, "provider": provider.name,
                    "plan": plan.as_dict()}

        intro = plan.reply or self._default_intro(lang, plan, intent, game)
        self._stream(intro + "\n\n")

        # references for the engine, by role
        refs: list[tuple[str, str]] = []
        for p in turn.image_attachments():
            refs.append((str(p), "content"))
        # famous characters named in the message (or the default generic player): exact prompt text + renders
        from thumbengine.characters import find_characters, load_catalog
        from thumbengine.config import load_config as _load_engine_config, load_template as _load_template

        ccfg = _load_template(_load_engine_config()).get("characters", {})
        catalog = load_catalog(self.references, ccfg)
        chars = find_characters(turn.message + " " + plan.subject, catalog, int(ccfg.get("max_per_image", 2)))
        if not chars and intent.kind != "edit" and not turn.image_attachments() and catalog.default:
            chars = [catalog.default]  # generic player: the main character (Bacon Hair)
        if chars and intent.kind != "edit":
            char_text = "; ".join(c.prompt for c in chars)
            plan.subject = f"{plan.subject} ({char_text})" if plan.subject and char_text not in plan.subject else (plan.subject or char_text)
            for c in chars:
                if c.images:
                    refs.append((str(c.images[0]), "avatar"))
            protocol.activity("reading_references", ", ".join(c.name for c in chars),
                              [str(c.images[0]) for c in chars if c.images])
        if place_images and intent.kind != "edit":
            refs.append((place_images[0], "place"))
        if similar and intent.kind != "edit" and turn.effort in ("medium", "high", "xhigh"):
            refs.append((similar[0]["abs_path"], "style"))
        refs = refs[: int(eff.get("references", 2))]
        quality = eff["quality"]
        size = turn.size or ([1920, 1080] if turn.mode == "thumbnail" else [1024, 1024])

        def engine_request(**over: Any) -> dict[str, Any]:
            req = {
                "mode": turn.mode, "size": size, "quality": quality, "prompt": plan.scene,
                "game": {"name": game.get("name", ""), "description": game.get("description", ""),
                         "genre": game.get("genre", ""), "place_id": game.get("place_id")},
                "reference_images": [r[0] for r in refs], "reference_roles": [r[1] for r in refs],
                "lora": turn.lora, "seed": None, "count": 1, "things_to_show": plan.things,
                "subject": plan.subject,
            }
            req.update(over)
            return req

        def caption_for(req: dict[str, Any]) -> str | None:
            if not (use_llm and eff.get("write_caption")):
                return None
            protocol.activity("planning", t("writing_caption", lang))
            try:
                from thumbengine.config import load_config, load_template
                from thumbengine.imaging import load_reference
                from thumbengine.prompt_builder import build_plans
                from thumbengine.request import parse_request
                from thumbengine.upsampler import finalize_llm_caption

                ecfg = load_config()
                greq = parse_request(req, ecfg)
                template = load_template(ecfg)
                n_extra = len(greq.reference_images)
                eplan = build_plans(greq, template, rules, n_extra)[0]
                imgs = []
                if greq.edit_image:
                    imgs.append(load_reference(greq.edit_image, 400_000))
                imgs += [load_reference(Path(p), 400_000) for p in greq.reference_images[:3]]
                cap = write_caption(provider, eplan.system, eplan.brief, imgs or None)
                return finalize_llm_caption(cap, eplan, template)
            except Exception as e:
                traceback.print_exc()
                protocol.activity("planning", f"{t('writing_caption', lang)}: {e}")
                return None

        outputs: list[Output] = []
        try:
            if intent.kind == "edit" and intent.target is not None:
                target = intent.target
                req = engine_request(edit_image=target.path, prompt=plan.edit_instruction or turn.message,
                                     reference_images=[r[0] for r in refs if r[1] == "content"],
                                     reference_roles=["content" for r in refs if r[1] == "content"],
                                     seed=target.seed, mode=target.mode or turn.mode, things_to_show=[], subject="")
                req["caption"] = caption_for(req)
                if provider.uses_gpu:
                    provider.unload()
                protocol.activity("generating", t("editing", lang), [target.path])
                res = self._engine(req, mock, label="edit")
                outputs += [Output(p, res.get("seed"), res.get("prompt_used", ""), change=req["prompt"])
                            for p in res.get("images", [])]
            elif intent.kind == "ab_test":
                if intent.target is not None:
                    base = Output(intent.target.path, intent.target.seed, intent.target.prompt_used, label="A")
                else:
                    req = engine_request(count=1)
                    req["caption"] = caption_for(req)
                    if provider.uses_gpu:
                        provider.unload()
                    protocol.activity("generating", t("generating", lang))
                    res = self._engine(req, mock, label="A")
                    base = Output(res["images"][0], res.get("seed"), res.get("prompt_used", ""), label="A")
                if provider.uses_gpu:
                    provider.unload()
                base.label = "A"
                base.change = "Original" if lang != "pt" else "Original"
                outputs.append(base)
                protocol.activity("generating", t("ab", lang), [base.path])
                for n, change in enumerate(plan.ab_changes[: max(1, ab_count - 1)]):
                    letter = "BCD"[n]
                    req = engine_request(edit_image=base.path, prompt=change["change"], seed=base.seed,
                                         reference_images=[], reference_roles=[], things_to_show=[], subject="")
                    res = self._engine(req, mock, label=f"{letter}: {change['label']}")
                    for p in res.get("images", []):
                        outputs.append(Output(p, res.get("seed"), res.get("prompt_used", ""), label=letter,
                                              change=change["label"]))
            else:
                req = engine_request(count=int(eff.get("candidates", 1)))
                req["caption"] = caption_for(req)
                if provider.uses_gpu:
                    provider.unload()
                protocol.activity("generating", t("generating", lang), [r[0] for r in refs])
                res = self._engine(req, mock)
                outputs += [Output(p, res.get("seed"), res.get("prompt_used", "")) for p in res.get("images", [])]
        finally:
            if provider.uses_gpu:
                provider.unload()

        # review
        outputs = self._review(outputs, turn, plan, provider, use_llm and eff.get("vlm_review"), rules, lang,
                               intent, eff, engine_request, mock)

        summary = self._final_text(lang, plan, intent, outputs, game)
        self._stream(summary)
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        images = []
        for n, o in enumerate(outputs, 1):
            images.append({"id": f"img-{stamp}-{n}", "path": o.path, "label": o.label, "change": o.change,
                           "prompt_used": o.prompt_used, "seed": o.seed, "mode": turn.mode,
                           "review": o.review.as_dict() if o.review else None, "mock": mock})
        return {"message": intro + "\n\n" + summary, "images": images, "intent": intent.kind, "language": lang,
                "provider": provider.name, "plan": plan.as_dict(),
                "references": [{"path": r[0], "role": r[1]} for r in refs]}

    # ------------------------------------------------------------ review
    def _review(self, outputs, turn, plan, provider, use_vlm, rules, lang, intent, eff, engine_request, mock):
        if not outputs:
            return outputs
        protocol.activity("reviewing", t("reviewing", lang), [o.path for o in outputs])
        horror = is_horror(" ".join([turn.message, plan.scene]))
        rcfg = self.cfg.get("review", {})
        corner = "upper-right"
        ai_rules = rules.file_text("avoid")[:1500]
        for i, o in enumerate(outputs):
            if mock:
                o.review = Review(metrics={}, issues=[], score=100.0)
                continue
            corner = "upper-right" if i % 2 == 0 else "upper-left"  # matches the template's variant order
            img = Image.open(o.path)
            o.review = evaluate(img, turn.mode, rcfg, corner if intent.kind == "generate" else None, horror)
            if turn.mode == "thumbnail" and intent.kind in ("generate", "ab_test") and len(plan.things) < 3:
                o.review.issues.append("things")  # user checklist: at least 3 things from the game
                o.review.score = max(0.0, o.review.score - 25)
        if use_vlm and not mock and provider.vision:
            try:
                provider.load()
                for o in outputs:
                    o.review.vlm = vlm_review(provider, Image.open(o.path), turn.mode, plan.things, ai_rules, lang)
                    seen = (o.review.vlm or {}).get("things_visible") or []
                    if turn.mode == "thumbnail" and intent.kind == "generate" and o.review.vlm and len(seen) < 3:
                        o.review.issues.append("things_seen")  # the user's checklist, counted on the image
            except Exception as e:
                traceback.print_exc()
                protocol.activity("reviewing", f"{e}")
            finally:
                if provider.uses_gpu:
                    provider.unload()
        retries = int(eff.get("retries", 0))
        if intent.kind == "generate" and not mock:
            attempt = 0
            def fixable(o):  # a missing "3 things" needs the user's input, not another seed
                return o.review and [i for i in o.review.issues if i != "things"]

            while attempt < retries and all(fixable(o) for o in outputs):
                attempt += 1
                worst = min(outputs, key=lambda o: o.review.score if o.review else 0)
                fix = worst.review.fix_text() if worst.review else ""
                protocol.activity("reviewing", f"{t('retrying', lang)}: {', '.join(worst.review.describe(lang))}")
                req = engine_request(count=1, seed=(worst.seed or 0) + 1000 * attempt)
                if worst.prompt_used:
                    req["caption"] = worst.prompt_used.rstrip(". ") + ". " + fix + "."
                try:
                    res = self._engine(req, mock)
                except BrainError as e:
                    protocol.activity("reviewing", str(e))
                    break
                for p in res.get("images", []):
                    o = Output(p, res.get("seed"), res.get("prompt_used", ""))
                    o.review = evaluate(Image.open(p), turn.mode, rcfg, corner, horror)
                    outputs.append(o)
            outputs.sort(key=lambda o: (o.review.passed if o.review else False, o.review.score if o.review else 0),
                         reverse=True)
        return outputs

    # ------------------------------------------------------------ texts
    @staticmethod
    def _default_intro(lang: str, plan: Plan, intent: Intent, game: dict[str, Any]) -> str:
        things = plan.things
        if lang == "pt":
            if intent.kind == "edit":
                return f"Vou editar a imagem selecionada: **{plan.edit_instruction or 'ajuste pedido'}**, mantendo o resto igual."
            if intent.kind == "ab_test":
                return "Vou montar um teste A/B: a mesma thumbnail com um detalhe diferente em cada versão."
            head = "Vou fazer a thumbnail no estilo Roblox, com uma ideia só e sujeito grande."
            if len(things) >= 3:
                return head + "\n\nO que o jogo mostra:\n" + "\n".join(f"- {x}" for x in things[:3])
            return head + "\n\nDica: me diga **3 coisas que se faz no jogo** para eu colocar na imagem."
        if intent.kind == "edit":
            return f"Editing the selected image: **{plan.edit_instruction or 'requested change'}**, keeping everything else."
        if intent.kind == "ab_test":
            return "Setting up an A/B test: the same thumbnail with one detail changed per version."
        head = "Making a Roblox-style thumbnail with one big idea and a large subject."
        if len(things) >= 3:
            return head + "\n\nShowing from the game:\n" + "\n".join(f"- {x}" for x in things[:3])
        return head + "\n\nTip: tell me **3 things you do in the game** so I can show them."

    @staticmethod
    def _final_text(lang: str, plan: Plan, intent: Intent, outputs: list[Output], game: dict[str, Any]) -> str:
        pt = lang == "pt"
        lines = []
        if intent.kind == "ab_test":
            lines.append("**Teste A/B**" if pt else "**A/B test**")
            for o in outputs:
                lines.append(f"- **{o.label}**: {o.change}")
            lines.append("Suba as versões no teste de thumbnails do Roblox e espere 7 dias antes de decidir." if pt
                         else "Upload them to Roblox thumbnail personalization and wait 7 days before deciding.")
        else:
            n = len(outputs)
            lines.append((f"Pronto: {n} imagem(ns)." if pt else f"Done: {n} image(s)."))
        for i, o in enumerate(outputs, 1):
            if o.review and o.review.describe(lang):
                tag = o.label or str(i)
                lines.append(f"- {tag}: " + "; ".join(o.review.describe(lang)))
        if intent.kind != "ab_test":
            lines.append("Texto e logo entram na edição (o modelo deixa o canto livre)." if pt
                         else "Add text and logo in post (the model leaves a corner free).")
        return "\n".join(lines)
