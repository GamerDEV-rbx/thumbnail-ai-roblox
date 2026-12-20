"""Métodos chamados pela interface (POST /api/<método>). Mesmo conjunto do mock em ui/js/mock.js."""
from __future__ import annotations

import shutil
import threading
import time
from pathlib import Path

from . import __version__, engine, files, paths, references, roblox, settings, training
from .bus import Bus
from .generator import Generator
from .procs import GpuQueue
from .sessions import Attachments, SessionStore
from .texts import S


class ApiError(Exception):
    def __init__(self, message: str, code: str = "error") -> None:
        super().__init__(message)
        self.code = code


class Context:
    def __init__(self) -> None:
        self.bus = Bus()
        self.sessions = SessionStore()
        self.attachments = Attachments()
        self.gpu = GpuQueue()
        self.gen = Generator(self)
        self.training = training.Training(self)
        self.open_window = None  # definido pela camada de janela (window.py)
        self.dialogs = None      # janelas nativas: diálogos de salvar e escolher pasta
        self._focus: dict[str, bool] = {}
        self._det: dict | None = None
        self._det_at = 0.0
        self._det_lock = threading.Lock()
        threading.Thread(target=self._watch, daemon=True, name="engine-watch").start()

    def detect(self, force: bool = False) -> dict:
        with self._det_lock:
            if force or not self._det or time.monotonic() - self._det_at > 3:
                self._det = engine.detect()
                self._det_at = time.monotonic()
            return self._det

    def set_focus(self, window_id: str, focused: bool) -> None:
        self._focus[window_id] = focused

    def focused(self) -> bool:
        return any(self._focus.values())

    def status(self) -> dict:
        det = self.detect()
        gen_mode, train_mode = engine.resolve_modes(det)
        return {
            "mode": gen_mode,
            "train_mode": train_mode,
            "images_mock": gen_mode == "real" and not det.get("images_ready"),
            "engine": {"state": det["state"], "checks": det["checks"]},
            "trainer": det["trainer"],
            "settings": settings.load(),
            "paths": {"outputs": str(paths.outputs() if gen_mode == "real" else paths.demo_outputs()),
                      "appdata": str(paths.appdata()), "project": str(paths.project_root()),
                      "references": str(paths.references()), "loras": str(paths.loras_dir())},
            "version": __version__,
        }

    def _watch(self) -> None:
        """Percebe quando o motor é instalado (ou removido) e avisa a interface."""
        last = None
        while True:
            time.sleep(8)
            try:
                st = self.status()
                sig = (st["mode"], st["train_mode"], st["engine"]["state"], st["trainer"]["state"])
                if last is not None and sig != last:
                    self.bus.publish({"type": "status", "status": st})
                last = sig
            except Exception:
                pass

    def shutdown(self) -> None:
        self.gen.shutdown()
        self.training.shutdown()


def _path_arg(p: dict, key: str = "path") -> Path:
    v = p.get(key)
    if not v:
        raise ApiError("Caminho ausente")
    return Path(str(v))


def build(ctx: Context) -> dict:
    def status(p):
        return ctx.status()

    def recheck(p):
        ctx.detect(force=True)
        st = ctx.status()
        ctx.bus.publish({"type": "status", "status": st})
        return st

    def settings_set(p):
        try:
            data = settings.update(p)
        except ValueError as exc:
            raise ApiError(str(exc))
        if "engine_mode" in p:
            ctx.bus.publish({"type": "status", "status": ctx.status()})
        if "active_lora" in p:
            ctx.bus.publish({"type": "loras", "loras": {"items": training.loras(), "active": data.get("active_lora")}})
        return data

    def sessions_list(p):
        return ctx.sessions.list(str(p.get("query") or ""))

    def open_url(p):
        url = str(p.get("url") or "")
        if not url.startswith(("https://", "http://")):
            raise ApiError(S("errors.generic"))
        import webbrowser

        webbrowser.open(url)
        return True

    def focus_state(p):
        ctx.set_focus(str(p.get("window") or "main"), bool(p.get("focused")))
        return True

    def _image(p, key="path") -> Path:
        path = _path_arg(p, key)
        if not files.servable(path):
            raise ApiError(S("errors.file_missing", path=str(path)))
        return path

    def save_image_as(p):
        src = _image(p)
        if not ctx.dialogs:
            raise ApiError("no dialog", "no_dialog")
        dest = ctx.dialogs.save_file(src.name, str(Path.home() / "Downloads"))
        if not dest:
            return {"saved": None}
        dest = Path(dest)
        if not dest.suffix:
            dest = dest.with_suffix(src.suffix)
        shutil.copy2(src, dest)
        return {"saved": str(dest)}

    def save_images(p):
        srcs = [_image({"path": x}) for x in (p.get("paths") or [])]
        if not srcs:
            raise ApiError(S("errors.generic"))
        if not ctx.dialogs:
            raise ApiError("no dialog", "no_dialog")
        folder = ctx.dialogs.pick_folder(str(Path.home() / "Downloads"))
        if not folder:
            return {"saved": None}
        out = []
        for src in srcs:
            dest = Path(folder) / src.name
            n = 1
            while dest.exists():
                dest = Path(folder) / f"{src.stem}-{n}{src.suffix}"
                n += 1
            shutil.copy2(src, dest)
            out.append(str(dest))
        return {"saved": folder, "files": out}

    def session_get(p):
        s = ctx.sessions.get(str(p.get("id")))
        if not s:
            raise ApiError("Conversa não encontrada", "not_found")
        return ctx.gen.client_session(s)

    def session_rename(p):
        ctx.sessions.rename(str(p.get("id")), str(p.get("title") or ""))
        return True

    def session_delete(p):
        ctx.sessions.delete(str(p.get("id")))
        return True

    def session_restore(p):
        ctx.sessions.restore(str(p.get("id")))
        return True

    def session_set_place(p):
        place = p.get("place") if isinstance(p.get("place"), dict) else None
        ctx.sessions.set_place(str(p.get("id")), place)
        return True

    def place_lookup(p):
        try:
            return roblox.lookup(str(p.get("query") or ""))
        except ValueError:
            raise ApiError(S("composer.place_invalid"))

    def generate(p):
        try:
            return ctx.gen.generate(p)
        except ValueError as exc:
            raise ApiError(str(exc))

    def cancel(p):
        ctx.gen.cancel(str(p.get("turn_id")))
        return True

    def loras_list(p):
        return {"items": training.loras(), "active": settings.load().get("active_lora")}

    def open_path(p):
        path, reveal = _path_arg(p), bool(p.get("reveal"))
        if not path.exists():
            if path.parent.exists() and paths.is_allowed(path.parent):
                path, reveal = path.parent, False
            else:
                raise ApiError(S("errors.file_missing", path=str(path)))
        try:
            files.open_path(path, reveal)
        except (FileNotFoundError, PermissionError):
            raise ApiError(S("errors.generic"))
        return True

    def copy_image(p):
        try:
            files.copy_image_to_clipboard(_path_arg(p))
        except Exception:
            raise ApiError(S("turn.copy_failed"))
        return True

    def open_window(p):
        app = "studio" if p.get("app") == "studio" else "gerador"
        if ctx.open_window:
            ctx.open_window(app)
            return True
        raise ApiError("Janela indisponível neste modo")

    # ---------- Estúdio ----------
    def characters_list(p):
        return references.characters()

    def attach_character(p):
        ch = next((c for c in references.characters() if c["id"] == str(p.get("id"))), None)
        if not ch:
            raise ApiError(S("errors.file_missing", path=str(p.get("id"))))
        meta = ctx.attachments.add_existing(ch["path"], ch["name"], {"character": ch["name"], "prompt": ch.get("prompt") or ""})
        return dict(meta, url=files.file_url(meta["path"]))

    def library_list(p):
        return references.library()

    def library_update(p):
        try:
            return references.update_item(str(p.get("id")), p.get("tier"), p.get("notes"))
        except FileNotFoundError:
            raise ApiError("Imagem não encontrada no índice", "not_found")
        except ValueError as exc:
            raise ApiError(str(exc))

    def inbox_add(p):
        items = p.get("items") or []
        if not isinstance(items, list):
            raise ApiError("Pedido inválido")
        added = references.add_to_inbox(items, ctx.attachments)
        ingest = ctx.training.ingest(added)
        return {"added": len(added), "ingest": ingest}

    def rules_list(p):
        return references.rules_list()

    def rules_read(p):
        try:
            return references.rules_read(str(p.get("name")))
        except ValueError as exc:
            raise ApiError(str(exc))

    def rules_write(p):
        try:
            references.rules_write(str(p.get("name")), str(p.get("text") or ""))
        except ValueError as exc:
            raise ApiError(str(exc))
        return True

    def rules_create(p):
        try:
            return references.rules_create(str(p.get("name")))
        except ValueError as exc:
            raise ApiError(str(exc))

    def train_state(p):
        return ctx.training.state()

    def train_dataset(p):
        try:
            return ctx.training.dataset(list(p.get("kinds") or []), list(p.get("tiers") or []))
        except RuntimeError as exc:
            raise ApiError(str(exc))

    def train_start(p):
        try:
            return ctx.training.train(str(p.get("profile") or "local-8gb"))
        except RuntimeError as exc:
            raise ApiError(str(exc))

    def train_stop(p):
        ctx.training.stop()
        return True

    return {k: v for k, v in locals().items() if callable(v) and not k.startswith("_") and k not in ("ctx", "build", "p")}
