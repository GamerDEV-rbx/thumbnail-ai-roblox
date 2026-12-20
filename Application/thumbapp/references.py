"""Leitura e escrita na pasta References (contrato 1), usada pelo Estúdio de treino."""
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
from .files import file_url

TIERS = {"alto", "medio", "baixo", "user"}
_lock = threading.Lock()


def _root() -> Path:
    return paths.references()


def _read_json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _atomic_write(p: Path, text: str) -> None:
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def _item_path(item: dict) -> Path | None:
    rel = item.get("path")
    if not rel:
        return None
    p = Path(rel)
    return p if p.is_absolute() else _root() / p


def _client_item(item: dict) -> dict | None:
    p = _item_path(item)
    if not p or not p.exists():
        return None
    out = dict(item)
    out["path"] = str(p)
    out["url"] = file_url(p)
    out["thumb_url"] = file_url(p, width=480 if item.get("kind") != "icon" else 300)
    out.setdefault("kind", "thumbnail")
    if out["kind"] != "character":
        out.setdefault("tier", "medio")
    return out


def library() -> dict:
    root = _root()
    if not root.exists():
        return {"root_exists": False, "root": str(root), "items": []}
    items: dict[str, dict] = {}
    idx = root / "index.jsonl"
    if idx.exists():
        for line in idx.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                it = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(it, dict) and it.get("id"):
                items[it["id"]] = it
    for kind_dir, kind in (("thumbnails", "thumbnail"), ("icons", "icon")):
        d = root / "library" / kind_dir
        if not d.exists():
            continue
        for meta in d.glob("*.json"):
            it = _read_json(meta)
            if isinstance(it, dict) and it.get("id") and it["id"] not in items:
                it.setdefault("kind", kind)
                it.setdefault("path", f"library/{kind_dir}/{meta.stem}.png")
                items[it["id"]] = it
    out = [c for c in (_client_item(i) for i in items.values()) if c]
    seen = {i["path"].lower() for i in out}
    for ch in characters():
        if ch["path"].lower() not in seen:
            out.append({"id": ch["id"], "kind": "character", "path": ch["path"], "url": ch["url"], "thumb_url": ch["thumb_url"],
                        "source": "roblox-official", "game": {"name": ch["name"]}, "caption": ch["prompt"], "notes": ch["role"],
                        "tags": [], "tier": None, "readonly": True})
    out.sort(key=lambda i: (0 if i.get("tier") == "user" else 1, (i.get("metrics") or {}).get("rank") or 10**9, i.get("added") or ""))
    return {"root_exists": True, "root": str(root), "items": out}


def update_item(item_id: str, tier: str | None = None, notes: str | None = None) -> dict:
    if tier is not None and tier not in TIERS:
        raise ValueError("Nível inválido")
    root = _root()
    with _lock:
        updated: dict | None = None
        idx = root / "index.jsonl"
        if idx.exists():
            lines = idx.read_text(encoding="utf-8").splitlines()
            out_lines = []
            for line in lines:
                try:
                    it = json.loads(line)
                except json.JSONDecodeError:
                    out_lines.append(line)
                    continue
                if isinstance(it, dict) and it.get("id") == item_id:
                    if tier is not None:
                        it["tier"] = tier
                    if notes is not None:
                        it["notes"] = notes
                    updated = it
                    line = json.dumps(it, ensure_ascii=False)
                out_lines.append(line)
            if updated:
                _atomic_write(idx, "\n".join(out_lines) + "\n")
        for kind_dir in ("thumbnails", "icons"):
            meta = root / "library" / kind_dir / (item_id + ".json")
            if meta.exists():
                it = _read_json(meta) or {}
                if tier is not None:
                    it["tier"] = tier
                if notes is not None:
                    it["notes"] = notes
                _atomic_write(meta, json.dumps(it, ensure_ascii=False, indent=2))
                updated = updated or it
        if not updated:
            raise FileNotFoundError(item_id)
        return _client_item(updated) or updated


def _safe_stem(name: str) -> str:
    stem = re.sub(r"[^\w\-]+", "-", Path(name).stem, flags=re.UNICODE).strip("-")[:48]
    return stem or "imagem"


def add_to_inbox(items: list[dict], attachments) -> list[dict]:
    """Copia para References/inbox a imagem e a nota em .txt com o mesmo nome (contrato 1).

    Retorna, por imagem, o caminho na inbox e o tipo/nível escolhidos no Estúdio, que vão como
    argumentos para a ferramenta de ingestão (References/tools/add_reference.py).
    """
    inbox = _root() / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    added = []
    for it in items:
        meta = attachments.get(str(it.get("upload_id")))
        if not meta:
            continue
        src = Path(meta["path"])
        stem = _safe_stem(it.get("name") or meta.get("name") or src.name) + "-" + secrets.token_hex(2)
        dest = inbox / (stem + src.suffix.lower())
        shutil.copy2(src, dest)
        note = str(it.get("note") or "").strip()
        if note:
            (inbox / (stem + ".txt")).write_text(note, encoding="utf-8")
        kind = it.get("kind") if it.get("kind") in ("thumbnail", "icon") else "auto"
        tier = it.get("tier") if it.get("tier") in TIERS else "user"
        added.append({"path": dest, "kind": kind, "tier": tier, "note": note})
    return added


def find_ingest_tool() -> Path | None:
    tools = _root() / "tools"
    for name in ("add_reference.py", "ingest.py", "ingest_inbox.py"):
        p = tools / name
        if p.exists():
            return p
    return None


# ---------------- regras ----------------
def _rules_dir() -> Path:
    return _root() / "rules"


def _rule_path(name: str) -> Path:
    name = Path(str(name)).name
    if not re.fullmatch(r"[\w\-. ]{1,80}\.(md|txt)", name, flags=re.UNICODE):
        raise ValueError("Nome de arquivo inválido")
    return _rules_dir() / name


def rules_list() -> dict:
    d = _rules_dir()
    order = ["ctr_alto.md", "ctr_baixo.md", "thumbnail.md", "icon.md"]
    items = []
    if d.exists():
        for p in d.iterdir():
            if p.is_file() and p.suffix.lower() in (".md", ".txt"):
                st = p.stat()
                items.append({"name": p.name, "size": st.st_size, "modified": datetime.fromtimestamp(st.st_mtime).isoformat()})
    items.sort(key=lambda i: (order.index(i["name"]) if i["name"] in order else 99, i["name"].lower()))
    return {"dir": str(d), "exists": d.exists(), "items": items}


def rules_read(name: str) -> dict:
    p = _rule_path(name)
    return {"name": p.name, "text": p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""}


def rules_write(name: str, text: str) -> None:
    p = _rule_path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(p, text.replace("\r\n", "\n"))


def rules_create(name: str) -> dict:
    p = _rule_path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text("", encoding="utf-8")
    return {"name": p.name}


def count_for_dataset(kinds: list[str], tiers: list[str]) -> int:
    return sum(1 for i in library()["items"] if i.get("kind") in kinds and i.get("tier") in tiers)


# ---------------- personagens Roblox (Bacon Hair, Noob, ...) ----------------
def characters() -> list[dict]:
    """Renders de personagens para anexar ao pedido.

    Lê, nesta ordem: linhas `kind: "character"` do index.jsonl, `knowledge/avatars/characters/*.json` (ou
    `characters.json`) e `knowledge/avatars/avatars.json` (itens com `file`). Repetidos (mesmo arquivo) entram uma vez.
    """
    root = _root()
    out: dict[str, dict] = {}

    def add(item: dict, base: Path) -> None:
        f = item.get("path") or item.get("file")
        if not f:
            return
        p = Path(f)
        p = p if p.is_absolute() else (root / p if (root / p).exists() else base / p)
        if not p.exists() or p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            return
        key = str(p.resolve()).lower()
        if key in out:
            return
        name = item.get("name") or (item.get("game") or {}).get("name") or p.stem.replace("-", " ").title()
        out[key] = {"id": str(item.get("id") or item.get("slug") or p.stem), "name": name, "path": str(p),
                    "role": item.get("role") or item.get("caption") or "", "prompt": item.get("prompt") or item.get("caption") or "",
                    "group": item.get("group") or item.get("kind") or "character",
                    "url": file_url(p), "thumb_url": file_url(p, width=160)}

    idx = root / "index.jsonl"
    if idx.exists():
        for line in idx.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                it = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(it, dict) and it.get("kind") == "character":
                add(it, root)
    av = root / "knowledge" / "avatars"
    chars = av / "characters"
    for manifest in [chars / "characters.json"] + (sorted(chars.glob("*.json")) if chars.exists() else []) + [av / "avatars.json"]:
        data = _read_json(manifest) if manifest.exists() else None
        if not data:
            continue
        items = data.get("items") if isinstance(data, dict) and "items" in data else (data if isinstance(data, list) else [data])
        for it in items or []:
            if isinstance(it, dict):
                add(it, manifest.parent)
    if chars.exists():
        for p in sorted(chars.glob("*.png")):
            add({"path": str(p)}, chars)
    return list(out.values())
