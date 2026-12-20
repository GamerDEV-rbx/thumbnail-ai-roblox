"""Roblox knowledge, rules and references from the References folder (all optional, re-read every turn)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .lang import fold

NEVER_REF_SOURCES = {"roblox-low", "clearly-ai", "ai-bad"}


@dataclass
class Knowledge:
    texts: dict[str, str] = field(default_factory=dict)  # file name -> text
    glossary: dict[str, str] = field(default_factory=dict)  # folded term -> definition line
    avatars: list[Path] = field(default_factory=list)

    def excerpt(self, max_chars: int) -> str:
        if not self.texts:
            return ""
        per = max(500, max_chars // len(self.texts))
        parts = []
        for name, text in self.texts.items():
            body = re.sub(r"\n{3,}", "\n\n", text.strip())
            parts.append(f"[{name}]\n{body[:per]}")
        return "\n\n".join(parts)[:max_chars]

    def lookup(self, message: str, limit: int = 6) -> list[tuple[str, str]]:
        folded = fold(message)
        hits = []
        for term, definition in self.glossary.items():
            if len(term) >= 2 and re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", folded):
                hits.append((term, definition))
        return hits[:limit]



_TERM_LINE = re.compile(r"^\s*(?:[-*]\s*)?\*\*([^*]{1,60})\*\*\s*[:\-–]?\s*(.+)$")
_HEADING_TERM = re.compile(r"^\s*#{2,4}\s+(.{1,60})$")


def load_knowledge(references_dir: Path) -> Knowledge:
    k = Knowledge()
    kdir = references_dir / "knowledge"
    if kdir.is_dir():
        for f in sorted(kdir.glob("*.md")) + sorted(kdir.glob("*.txt")):
            try:
                text = f.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            k.texts[f.name] = text
            lines = text.splitlines()
            for i, line in enumerate(lines):
                m = _TERM_LINE.match(line)
                if m:
                    k.glossary.setdefault(fold(m.group(1).strip()), m.group(2).strip())
                    continue
                m = _HEADING_TERM.match(line)
                if m and i + 1 < len(lines):
                    nxt = next((ln for ln in lines[i + 1:i + 4] if ln.strip()), "")
                    if nxt and not nxt.startswith("#"):
                        k.glossary.setdefault(fold(m.group(1).strip()), nxt.strip())
        adir = kdir / "avatars"
        if adir.is_dir():
            k.avatars = sorted(p for p in adir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
    return k



def read_index(references_dir: Path) -> list[dict[str, Any]]:
    path = references_dir / "index.jsonl"
    out = []
    if not path.is_file():
        return out
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    return out


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", fold(text)) if len(w) > 2}


def similar_references(references_dir: Path, mode: str, query: str, genre: str, limit: int) -> list[dict[str, Any]]:
    """High-CTR references of the same kind whose genre and caption overlap the request.

    Excludes the low-CTR contrast set and anything flagged for exclusion. User-picked
    references get a bonus (they are the owner's taste)."""
    q = _tokens(query) | _tokens(genre)
    g = fold(genre)
    scored = []
    for rec in read_index(references_dir):
        if rec.get("kind") != mode or rec.get("source") in NEVER_REF_SOURCES or rec.get("tier") == "baixo":
            continue
        if rec.get("exclude_from_training"):
            continue
        path = references_dir / (rec.get("path") or "")
        if not path.is_file():
            continue
        game = rec.get("game") or {}
        text = " ".join([rec.get("caption", ""), game.get("genre", "") or "", game.get("genre_l2", "") or "",
                         game.get("name", "") or ""])
        overlap = len(q & _tokens(text))
        score = overlap * 2.0
        if g and g in fold(game.get("genre", "") or "") + " " + fold(game.get("genre_l2", "") or ""):
            score += 3
        if rec.get("source") == "user":
            score += 2.5
        if rec.get("tier") == "alto":
            score += 1
        rank = (rec.get("metrics") or {}).get("rank")
        if isinstance(rank, int):
            score += max(0.0, 1.0 - rank / 200)
        scored.append((score, rec, path))
    scored.sort(key=lambda x: x[0], reverse=True)
    out = []
    for score, rec, path in scored[:limit]:
        r = dict(rec)
        r["abs_path"] = str(path)
        r["score"] = round(score, 2)
        out.append(r)
    return out
