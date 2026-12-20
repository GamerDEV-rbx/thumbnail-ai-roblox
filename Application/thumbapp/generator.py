"""Turnos da conversa (v2): monta o pedido do cérebro, roda `thumbbrain chat` e repassa os eventos.

Eventos aceitos do cérebro (ARCHITECTURE.md, v2):
  activity       {"kind", "message", "images": [caminhos]}
  message_delta  {"text": markdown}
  generation     {"event": <evento do motor>}  (também aceita os campos do evento direto no objeto)
  done           {"images": [caminho | {"id","path","label","changes","seed","prompt_used"}], "text"?}
  error          {"message"}
Também tolera status/progress/done do motor no nível de cima (modo 'engine', sem cérebro).
"""
from __future__ import annotations

import json
import secrets
import threading
import time
from pathlib import Path

from . import engine, notify, paths, settings
from .files import file_url, image_size
from .procs import JsonLineProcess
from .sessions import make_title, now_iso
from .texts import S

EFFORTS = ("low", "medium", "high", "xhigh")
ACTIVITY_KINDS = ("reading_references", "searching_web", "analyzing_place", "planning", "generating", "reviewing")
HISTORY_TURNS = 12


def clean_settings(p: dict | None) -> dict:
    p = p or {}
    mode = p.get("mode") if p.get("mode") in ("thumbnail", "icon") else "thumbnail"
    if mode == "thumbnail":
        size = [1920, 1080]
    else:
        n = (p.get("size") or [1024])[0]
        size = [n, n] if n in (512, 1024) else [1024, 1024]
    effort = p.get("effort") or p.get("quality")
    effort = effort if effort in EFFORTS else "high"
    ab = bool(p.get("ab_test"))
    try:
        count = max(1, min(4, int(p.get("count") or 1)))
    except (TypeError, ValueError):
        count = 1
    if ab:
        count = max(2, count)
    seed = p.get("seed")
    try:
        seed = None if seed is None else int(seed) % 4294967296
    except (TypeError, ValueError):
        seed = None
    return {"mode": mode, "size": size, "effort": effort, "quality": effort, "count": count, "ab_test": ab, "seed": seed}


def close_running(T: dict, state: str) -> None:
    now = now_iso()
    for b in T.get("blocks", []):
        if b.get("type") == "activity" and b.get("state") == "running":
            b.update(state=state, finished=now)


def _fwd(path: str | Path) -> str:
    return str(Path(path).resolve()).replace("\\", "/")


class TurnTask:
    kind = "generate"

    def __init__(self, gen: "Generator", session: dict, turn: dict) -> None:
        self.gen = gen
        self.s = session
        self.T = turn
        self.key = turn["id"]
        self.proc: JsonLineProcess | None = None
        self.t0 = 0.0
        self.log_lines: list[str] = []
        self.engine_images: list = []
        self._last_turn_push = 0.0

    # ---------------- ciclo de vida ----------------
    def run(self) -> None:
        T, s = self.T, self.s
        if T["state"] != "queued":
            return
        det = self.gen.ctx.detect()
        mode, _ = engine.resolve_modes(det)
        T.update(state="running", started=now_iso(), demo=(mode == "demo"), mode_used=mode)
        T["live"] = {"status": S("turn.starting")}
        self.t0 = time.monotonic()
        self.gen.publish_turn(s, T, save=True)

        req = self.gen.build_request(s, T)
        req_file = paths.sub("requests") / (T["id"] + ".json")
        req_file.write_text(json.dumps(req, ensure_ascii=False, indent=2), encoding="utf-8")
        if mode == "engine":
            req_file.with_suffix(".engine.json").write_text(json.dumps(self.gen.engine_request(req), ensure_ascii=False, indent=2), encoding="utf-8")
        cmd, cwd, env = engine.brain_command(req_file, mode, det)
        if mode == "demo":
            env["THUMBAPP_DEMO_OUT"] = str(paths.demo_outputs())
            env["THUMBAI_REFERENCES"] = str(paths.references())
        self.proc = JsonLineProcess(cmd, cwd, env, self.on_event, self.on_log)
        try:
            self.proc.run()
        except OSError as exc:
            self.fail(S("errors.engine_start"), f"{exc}\n{' '.join(cmd)}")
        if T["state"] == "running":
            if self.proc and self.proc.cancelled:
                self.finish_cancel()
            elif self.engine_images:
                self.finish_done({"images": self.engine_images})
            else:
                tail = self.proc.tail() if self.proc else ""
                self.fail(engine.friendly_error(None, tail) if tail else S("errors.engine_silent"), tail)
        self.write_log()

    # ---------------- eventos ----------------
    def on_event(self, ev: dict) -> None:
        T = self.T
        if T["state"] != "running":
            return
        typ = ev.get("type")
        if typ == "activity":
            self.activity(ev)
        elif typ == "message_delta":
            text = str(ev.get("text") or "")
            if text:
                T["text"] = (T.get("text") or "") + text
                blocks = T.setdefault("blocks", [])
                if blocks and blocks[-1].get("type") == "text":
                    blocks[-1]["text"] += text
                else:
                    blocks.append({"type": "text", "text": text})
                self.gen.ctx.bus.publish({"type": "delta", "session_id": self.s["id"], "turn_id": T["id"], "text": text})
                self.maybe_save()
        elif typ == "message":
            T["text"] = str(ev.get("text") or "")
            T.setdefault("blocks", []).append({"type": "text", "text": T["text"]})
            self.push_turn()
        elif typ == "generation":
            inner = ev.get("event") if isinstance(ev.get("event"), dict) else {k: v for k, v in ev.items() if k != "type"}
            itype = inner.get("type") or inner.get("stage") or ("progress" if "step" in inner else "status")
            self.engine_event(dict(inner, type=itype))
        elif typ in ("status", "progress"):
            self.engine_event(ev)
        elif typ == "done":
            if T.get("mode_used") == "engine" and not ev.get("text"):
                self.engine_event(ev)  # done do motor direto
                self.finish_done({"images": self.engine_images, "seed": ev.get("seed"), "prompt_used": ev.get("prompt_used")})
            else:
                self.finish_done(ev)
        elif typ == "error":
            tail = self.proc.tail() if self.proc else ""
            msg = str(ev.get("message") or "")
            self.fail(engine.friendly_error(msg, tail), (msg + ("\n\n" + tail if tail else "")).strip())

    def activity(self, ev: dict) -> None:
        T = self.T
        blocks = T.setdefault("blocks", [])
        now = now_iso()
        close_running(T, "done")
        kind = ev.get("kind") if ev.get("kind") in ACTIVITY_KINDS else "working"
        images = [str(p) for p in (ev.get("images") or []) if p][:8]
        blocks.append({"type": "activity", "kind": kind, "message": str(ev.get("message") or S("activity." + kind)),
                       "images": images, "started": now, "state": "running"})
        T.setdefault("live", {})["status"] = blocks[-1]["message"]
        self.push_turn(force=True)

    def engine_event(self, ev: dict) -> None:
        T, s = self.T, self.s
        live = T.setdefault("live", {})
        typ = ev.get("type")
        if typ == "status":
            live["gen_status"] = str(ev.get("message") or "")
            self.gen.publish_progress(s, T)
        elif typ == "progress":
            if not live.get("step"):
                live["gen_status"] = None  # "Carregando modelo" já passou quando os passos começam
            try:
                live["step"] = int(ev.get("step") or 0)
                live["total"] = int(ev.get("total") or 0) or None
            except (TypeError, ValueError):
                pass
            pv = ev.get("preview")
            if pv and Path(pv).exists():
                live["preview_path"] = str(pv)
                live["preview_v"] = live.get("step") or secrets.token_hex(2)
            if not any(b.get("kind") == "generating" and b.get("state") == "running" for b in T.get("blocks", [])):
                self.activity({"kind": "generating", "message": S("activity.generating")})
            self.gen.publish_progress(s, T)
        elif typ == "done":
            for p in ev.get("images") or []:
                self.engine_images.append(p)
            if ev.get("seed") is not None:
                T["seed"] = ev.get("seed")
            if ev.get("prompt_used"):
                T["prompt_used"] = ev.get("prompt_used")
        elif typ == "error":
            live["gen_error"] = str(ev.get("message") or "")

    def on_log(self, line: str, stream: str) -> None:
        self.log_lines.append(("[err] " if stream == "err" else "") + line)
        if len(self.log_lines) > 4000:
            del self.log_lines[:1000]

    # ---------------- fim ----------------
    def finish_done(self, ev: dict) -> None:
        T, s = self.T, self.s
        imgs = []
        raw = ev.get("images") or self.engine_images
        for i, item in enumerate(raw):
            d = item if isinstance(item, dict) else {"path": item}
            p = Path(str(d.get("path") or ""))
            if not d.get("path"):
                continue
            w, h = image_size(p) if p.exists() else (0, 0)
            imgs.append({"id": str(d.get("id") or f"{T['id']}-{i}"), "path": str(p), "width": w, "height": h,
                         "label": d.get("label") or None, "changes": d.get("changes") or d.get("change") or None,
                         "seed": d.get("seed", ev.get("seed", T.get("seed"))), "prompt_used": d.get("prompt_used") or ev.get("prompt_used") or T.get("prompt_used")})
        if ev.get("text") and not T.get("text"):
            T["text"] = str(ev["text"])
            T.setdefault("blocks", []).append({"type": "text", "text": T["text"]})
        now = now_iso()
        close_running(T, "done")
        T.update(state="done", finished=now, elapsed=round(time.monotonic() - self.t0, 1), images=imgs,
                 seed=ev.get("seed", T.get("seed") if T.get("seed") is not None else (imgs[0]["seed"] if imgs else None)),
                 prompt_used=ev.get("prompt_used") or T.get("prompt_used") or (imgs[0]["prompt_used"] if imgs else None))
        T.pop("live", None)
        s["updated"] = now
        self.gen.publish_turn(s, T, save=True)
        self.gen.ctx.bus.publish({"type": "sessions"})
        self.gen.notify_done(s, T)

    def fail(self, message: str, detail: str = "") -> None:
        T, s = self.T, self.s
        if T["state"] not in ("running", "queued"):
            return
        now = now_iso()
        close_running(T, "error")
        T.update(state="error", finished=now, error={"message": message, "detail": detail or None})
        T.pop("live", None)
        s["updated"] = now
        self.gen.publish_turn(s, T, save=True)
        self.gen.ctx.bus.publish({"type": "sessions"})
        self.gen.notify_done(s, T)

    def finish_cancel(self) -> None:
        T, s = self.T, self.s
        now = now_iso()
        close_running(T, "cancelled")
        T.update(state="cancelled", finished=now)
        T.pop("live", None)
        self.gen.publish_turn(s, T, save=True)
        self.gen.ctx.bus.publish({"type": "sessions"})

    def cancel(self) -> None:
        if self.proc:
            self.proc.cancel()

    def push_turn(self, force: bool = False) -> None:
        self.gen.publish_turn(self.s, self.T, save=False)

    def maybe_save(self) -> None:
        if time.monotonic() - self._last_turn_push > 2:
            self._last_turn_push = time.monotonic()
            self.gen.ctx.sessions.save(self.s)

    def write_log(self) -> None:
        if not self.log_lines:
            return
        try:
            (paths.sub("logs") / (self.T["id"] + ".log")).write_text("\n".join(self.log_lines), encoding="utf-8")
        except OSError:
            pass


class Generator:
    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self.tasks: dict[str, TurnTask] = {}
        self._lock = threading.Lock()

    # ---------------- formato para a interface ----------------
    def client_turn(self, T: dict) -> dict:
        c = {k: v for k, v in T.items() if k != "live"}
        c["attachments"] = [dict(a, url=file_url(a.get("path")) if a.get("kind", "image") == "image" else None) for a in T.get("attachments", [])]
        c["images"] = [dict(i, url=file_url(i.get("path"))) for i in T.get("images", [])]
        c["blocks"] = [dict(b, thumbs=[file_url(p, width=160) for p in b.get("images", []) if Path(p).exists()][:6]) if b.get("type") == "activity" else b
                       for b in T.get("blocks", [])]
        ctx_img = T.get("context_image")
        if ctx_img:
            c["context_image"] = dict(ctx_img, url=file_url(ctx_img.get("path")))
        live = T.get("live")
        if live:
            c["live"] = self._live(live)
        return c

    def _live(self, live: dict) -> dict:
        return {"status": live.get("status"), "gen_status": live.get("gen_status"), "step": live.get("step"), "total": live.get("total"),
                "preview": file_url(live.get("preview_path"), version=live.get("preview_v")) if live.get("preview_path") else None}

    def client_session(self, s: dict) -> dict:
        return {"id": s["id"], "title": s.get("title"), "created": s.get("created"), "updated": s.get("updated"),
                "place": s.get("place"), "turns": [self.client_turn(t) for t in s.get("turns", [])]}

    def summary(self, s: dict) -> dict:
        return {"id": s["id"], "title": s.get("title"), "updated": s.get("updated")}

    def publish_turn(self, s: dict, T: dict, save: bool = False) -> None:
        T["rev"] = T.get("rev", 0) + 1
        if save:
            self.ctx.sessions.save(s)
        self.ctx.bus.publish({"type": "turn", "session_id": s["id"], "turn": self.client_turn(T)})

    def publish_progress(self, s: dict, T: dict) -> None:
        msg = {"type": "progress", "session_id": s["id"], "turn_id": T["id"]}
        msg.update(self._live(T.get("live") or {}))
        self.ctx.bus.publish(msg)

    # ---------------- pedido do cérebro ----------------
    def find_image(self, image_id: str) -> tuple[dict | None, dict | None, int]:
        for s in [self.ctx.sessions.get(x["id"]) for x in self.ctx.sessions.list()]:
            if not s:
                continue
            for T in s.get("turns", []):
                for i, img in enumerate(T.get("images", [])):
                    if img.get("id") == image_id:
                        return T, img, i
        return None, None, -1

    def build_request(self, s: dict, T: dict) -> dict:
        """Turno no formato do cérebro (Model/brain/thumbbrain/protocol.py, parse_turn) + campos extras do app.

        thumbbrain lê: message, history, attachments [{kind: image|rbxl, path}], selected_image (id de uma imagem
        do histórico), effort, mode, size, place (texto: link ou ID), ab_test, ab_count, lora, allow_web, id,
        conversation_id. Os extras (version, settings, place_info, context_image, paths) são ignorados por ele.
        """
        place = s.get("place") or None
        ctx_img = T.get("context_image")
        turns = [t for t in s.get("turns", []) if t["id"] != T["id"]]
        prior = turns[-HISTORY_TURNS:]
        if ctx_img and ctx_img.get("turn_id") and all(t["id"] != ctx_img["turn_id"] for t in prior):
            prior = [t for t in turns if t["id"] == ctx_img["turn_id"]] + prior  # a imagem selecionada precisa estar no histórico

        def att(a: dict) -> dict:
            kind = "rbxl" if a.get("kind") == "place" else "image"
            d = {"kind": kind, "path": _fwd(a["path"]), "name": a.get("name"), "id": a.get("id")}
            if a.get("character"):
                d.update(role="character", character=a["character"], prompt=a.get("prompt") or "")
            return d

        history = []
        for t in prior:
            history.append({"role": "user", "turn_id": t["id"], "text": t.get("prompt", ""), "images": [],
                            "attachments": [att(a) for a in t.get("attachments", []) if Path(a["path"]).exists()]})
            history.append({"role": "assistant", "turn_id": t["id"], "text": t.get("text") or "",
                            "images": [{"id": i["id"], "path": _fwd(i["path"]), "label": i.get("label") or "",
                                        "change": i.get("changes") or "", "seed": i.get("seed"), "prompt_used": i.get("prompt_used") or "",
                                        "mode": t["params"].get("mode", "thumbnail")} for i in t.get("images", []) if Path(i["path"]).exists()]})
        st = settings.load()
        p = T["params"]
        sett = dict(p)
        sett.update({"lora": st.get("active_lora"), "web_search": bool(st.get("web_search", True))})
        return {
            "version": 2,
            "id": T["id"],
            "turn_id": T["id"],
            "conversation_id": s["id"],
            "message": T.get("prompt", ""),
            "history": history,
            "attachments": [att(a) for a in T.get("attachments", []) if Path(a["path"]).exists()],
            "selected_image": ctx_img["id"] if ctx_img and Path(ctx_img["path"]).exists() else None,
            "effort": p["effort"],
            "mode": p["mode"],
            "size": p["size"],
            "count": p["count"],
            "seed": p.get("seed"),
            "ab_test": bool(p.get("ab_test")),
            "ab_count": p["count"] if p.get("ab_test") else None,
            "lora": st.get("active_lora"),
            "allow_web": bool(st.get("web_search", True)),
            "place": str(place.get("place_id")) if place and place.get("place_id") else None,
            "mock": not self.ctx.detect().get("images_ready"),
            # extras do app
            "place_info": ({k: place.get(k) for k in ("place_id", "universe_id", "name", "description", "genre", "icon_url", "thumbnail_urls")} if place else None),
            "context_image": ({"id": ctx_img["id"], "path": _fwd(ctx_img["path"]), "turn_id": ctx_img.get("turn_id"),
                               "label": ctx_img.get("label"), "seed": ctx_img.get("seed"), "prompt_used": ctx_img.get("prompt_used")}
                              if ctx_img and Path(ctx_img["path"]).exists() else None),
            "settings": sett,
            "paths": {"outputs": _fwd(paths.outputs()), "references": _fwd(paths.references())},
        }

    def engine_request(self, req: dict) -> dict:
        """Pedido do contrato 2 (modo 'engine', sem cérebro)."""
        st = req["settings"]
        place = req.get("place_info") or {}
        refs = [a["path"] for a in req["attachments"] if a["kind"] == "image"]
        if req.get("context_image"):
            refs.insert(0, req["context_image"]["path"])
        return {"mode": st["mode"], "size": st["size"], "quality": st["effort"], "prompt": req["message"],
                "game": {"name": place.get("name") or "", "description": place.get("description") or "",
                         "genre": place.get("genre") or "", "place_id": int(place.get("place_id") or 0)},
                "reference_images": refs, "lora": st.get("lora"),
                "seed": st.get("seed") if st.get("seed") is not None else (req["context_image"] or {}).get("seed"), "count": st["count"]}

    # ---------------- API ----------------
    def generate(self, p: dict) -> dict:
        ctx = self.ctx
        params = clean_settings(p.get("params"))
        prompt = str(p.get("prompt") or "").strip()[:8000]
        place = p.get("place") if isinstance(p.get("place"), dict) else None
        s = ctx.sessions.get(p.get("session_id") or "") if p.get("session_id") else None
        if s is None:
            s = ctx.sessions.create(make_title(prompt), place)
        elif place:
            s["place"] = place

        atts = []
        for aid in (p.get("attachments") or [])[:8]:
            m = ctx.attachments.get(str(aid))
            if m:
                atts.append(m)
        ctx_img = None
        if p.get("context_image"):
            src_turn, img, idx = self.find_image(str(p["context_image"]))
            if img and Path(img["path"]).exists():
                ctx_img = {"id": img["id"], "path": img["path"], "turn_id": src_turn["id"], "index": idx,
                           "label": img.get("label"), "seed": img.get("seed"), "prompt_used": img.get("prompt_used")}
        if not prompt and not atts and not ctx_img:
            raise ValueError(S("composer.need_prompt"))

        params["lora"] = settings.load().get("active_lora")
        if p.get("seed_from") and params.get("seed") is None:
            params["seed"] = p.get("seed_from")
        T = {"id": secrets.token_hex(6), "rev": 0, "created": now_iso(), "prompt": prompt, "attachments": atts,
             "context_image": ctx_img, "params": params, "state": "queued", "blocks": [], "text": "",
             "demo": engine.resolve_modes(ctx.detect())[0] == "demo",
             "queue_reason": ("training" if ctx.gpu.current_kind() == "train" else "generation") if ctx.gpu.busy() else None}
        s.setdefault("turns", []).append(T)
        s["updated"] = now_iso()
        ctx.sessions.save(s)
        task = TurnTask(self, s, T)
        with self._lock:
            self.tasks[T["id"]] = task
        T["rev"] = 1
        ctx.gpu.submit(task)
        return {"session": self.summary(s), "turn": self.client_turn(T)}

    def cancel(self, turn_id: str) -> None:
        with self._lock:
            task = self.tasks.get(turn_id)
        if not task:
            return
        T = task.T
        if T["state"] == "queued" and self.ctx.gpu.remove(turn_id):
            T.update(state="cancelled", finished=now_iso())
            self.publish_turn(task.s, T, save=True)
            self.ctx.bus.publish({"type": "sessions"})
        elif T["state"] == "running":
            task.cancel()

    def notify_done(self, s: dict, T: dict) -> None:
        if not settings.load().get("notify", True) or self.ctx.focused():
            return
        title = s.get("title") or S("app.name")
        if T["state"] == "done":
            notify.toast(S("notify.done_title"), S("notify.done_body", title=title, n=len(T.get("images", []))),
                         image=(T.get("images") or [{}])[0].get("path"))
        elif T["state"] == "error":
            notify.toast(S("notify.error_title"), S("notify.error_body", title=title, message=(T.get("error") or {}).get("message", "")))

    def shutdown(self) -> None:
        with self._lock:
            tasks = list(self.tasks.values())
        for t in tasks:
            if t.T.get("state") == "running":
                t.cancel()
