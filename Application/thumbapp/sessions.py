"""Conversas do Gerador: um JSON por conversa em THUMBAI_APPDATA/sessions/."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path

from . import paths
from .texts import S


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def new_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)


def make_title(prompt: str) -> str:
    text = re.sub(r"\s+", " ", (prompt or "").strip())
    text = re.sub(r"https?://\S+", "", text).strip()
    if not text:
        return S("nav.references")
    words, out = text.split(" "), ""
    for w in words:
        if len(out) + len(w) + 1 > 44:
            break
        out = (out + " " + w).strip()
    out = out or text[:44]
    return out[0].upper() + out[1:]


class SessionStore:
    def __init__(self) -> None:
        self.dir = paths.sub("sessions")
        self.trash = paths.sub("sessions-trash")
        self._lock = threading.RLock()
        self._cache: dict[str, dict] = {}
        self._load_all()

    def _load_all(self) -> None:
        for f in self.dir.glob("*.json"):
            try:
                s = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            changed = False
            for t in s.get("turns", []):
                if t.get("state") in ("running", "queued"):
                    t["state"] = "error"
                    t["error"] = {"message": S("turn.interrupted_restart")}
                    t["rev"] = t.get("rev", 0) + 1
                    changed = True
            self._cache[s["id"]] = s
            if changed:
                self._write(s)

    def _write(self, s: dict) -> None:
        f = self.dir / (s["id"] + ".json")
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, f)

    def save(self, s: dict) -> None:
        with self._lock:
            self._cache[s["id"]] = s
            self._write(s)

    def list(self, query: str = "") -> list[dict]:
        q = (query or "").strip().lower()
        with self._lock:
            items = sorted(self._cache.values(), key=lambda s: s.get("updated", ""), reverse=True)
            if q:
                def hay(s):
                    parts = [s.get("title") or ""]
                    for t in s.get("turns", []):
                        parts += [t.get("prompt") or "", t.get("text") or ""]
                    return " ".join(parts).lower()
                items = [s for s in items if q in hay(s)]
            return [{"id": s["id"], "title": s.get("title", ""), "updated": s.get("updated"),
                     "running": any(t.get("state") in ("running", "queued") for t in s.get("turns", []))} for s in items]

    def get(self, sid: str) -> dict | None:
        with self._lock:
            return self._cache.get(sid)

    def create(self, title: str, place: dict | None) -> dict:
        s = {"id": new_id(), "title": title, "created": now_iso(), "updated": now_iso(), "place": place, "turns": []}
        self.save(s)
        return s

    def rename(self, sid: str, title: str) -> None:
        with self._lock:
            s = self._cache.get(sid)
            if s:
                s["title"] = title.strip()[:120]
                self._write(s)

    def set_place(self, sid: str, place: dict | None) -> None:
        with self._lock:
            s = self._cache.get(sid)
            if s:
                s["place"] = place
                self._write(s)

    def delete(self, sid: str) -> None:
        """Move para a lixeira do app (as imagens geradas continuam em Outputs)."""
        with self._lock:
            self._cache.pop(sid, None)
            f = self.dir / (sid + ".json")
            if f.exists():
                shutil.move(str(f), str(self.trash / f.name))

    def restore(self, sid: str) -> None:
        with self._lock:
            f = self.trash / (sid + ".json")
            if f.exists():
                shutil.move(str(f), str(self.dir / f.name))
                self._cache[sid] = json.loads((self.dir / f.name).read_text(encoding="utf-8"))

    def find_turn(self, turn_id: str) -> tuple[dict | None, dict | None]:
        with self._lock:
            for s in self._cache.values():
                for t in s.get("turns", []):
                    if t.get("id") == turn_id:
                        return s, t
        return None, None


class Attachments:
    """Imagens anexadas (prompt ou Estúdio) em THUMBAI_APPDATA/attachments/."""

    def __init__(self) -> None:
        self.dir = paths.sub("attachments")
        self.index_file = self.dir / "index.json"
        self._lock = threading.Lock()
        try:
            self.index: dict[str, dict] = json.loads(self.index_file.read_text(encoding="utf-8"))
        except Exception:
            self.index = {}

    IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
    PLACE_EXT = (".rbxl", ".rbxlx")

    def add_stream(self, name: str, stream, length: int) -> dict:
        """Grava o upload em disco em blocos (arquivos .rbxl podem ter centenas de MB)."""
        from .files import image_size

        ext = Path(name).suffix.lower()
        if ext not in self.IMAGE_EXT + self.PLACE_EXT:
            raise ValueError(S("composer.not_supported"))
        aid = secrets.token_hex(6)
        path = self.dir / (aid + ext)
        left = length
        with open(path, "wb") as f:
            while left > 0:
                chunk = stream.read(min(1 << 20, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
        kind = "place" if ext in self.PLACE_EXT else "image"
        w = h = 0
        if kind == "image":
            w, h = image_size(path)
            if not w:
                path.unlink(missing_ok=True)
                raise ValueError(S("composer.not_supported"))
        elif path.stat().st_size < 16:
            path.unlink(missing_ok=True)
            raise ValueError(S("composer.not_supported"))
        meta = {"id": aid, "kind": kind, "name": Path(name).name[:160], "path": str(path), "width": w, "height": h,
                "size": path.stat().st_size}
        with self._lock:
            self.index[aid] = meta
            self.index_file.write_text(json.dumps(self.index, ensure_ascii=False), encoding="utf-8")
        return meta

    def add_existing(self, path: str, name: str, extra: dict | None = None) -> dict:
        """Registra um arquivo que já existe (ex.: render de personagem em References) sem copiar."""
        from .files import image_size

        p = Path(path)
        w, h = image_size(p)
        aid = "c" + secrets.token_hex(5)
        meta = {"id": aid, "kind": "image", "name": name[:160], "path": str(p), "width": w, "height": h, "size": p.stat().st_size}
        meta.update(extra or {})
        with self._lock:
            self.index[aid] = meta
            self.index_file.write_text(json.dumps(self.index, ensure_ascii=False), encoding="utf-8")
        return meta

    def get(self, aid: str) -> dict | None:
        m = self.index.get(aid)
        if m and Path(m["path"]).exists():
            return dict(m)
        return None
