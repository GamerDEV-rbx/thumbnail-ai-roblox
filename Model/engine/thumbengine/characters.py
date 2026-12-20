"""Roblox characters from References/knowledge/avatars (owned by the References agent; may not exist).

User decision (19/12/2026): the two MAIN characters are **Bacon Hair** (boy, slug
`bacon-hair-boy`) and **Bacon Girl** (`bacon-hair-girl`), drawn in the style of the user's own
reference pictures (`style_ref` in avatars.json). Every other character (Noob, Guest,
Builderman, ...) is secondary and used only when the request names it. When a scene needs a
generic player and names nobody, the default is the first main character (see the
"characters" section of prompt_template.json, which can override main/default).

avatars.json fields read (all optional): `rendered_characters.characters[]` {slug, name,
prompt, files{view: path}, style_ref, priority}, `main_characters`, `aliases` {phrase: slug},
legacy `characters[]` {slug, name, prompt, parts} with `items[]` {slug, file}. Renders in
`characters/<slug>/*.png` are picked up even without metadata.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")
VIEW_ORDER = ("three-quarter", "front", "run", "wave")
GIRL_WORDS = ("girl", "menina", "garota", "mulher", "female", "woman", "chica")
BUILTIN_ALIASES = {
    "bacon": "bacon-hair-boy", "bacon hair": "bacon-hair-boy", "baconhair": "bacon-hair-boy",
    "bacon boy": "bacon-hair-boy", "menino bacon": "bacon-hair-boy", "cabelo de bacon": "bacon-hair-boy",
    "bacon girl": "bacon-hair-girl", "bacon hair girl": "bacon-hair-girl", "menina bacon": "bacon-hair-girl",
    "garota bacon": "bacon-hair-girl", "noob": "noob", "nub": "noob", "guest": "guest", "convidado": "guest",
    "builderman": "builderman", "builder man": "builderman",
}
LEGACY_REPLACED = {"bacon-hair": "bacon-hair-boy"}


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", (text or "").lower()) if not unicodedata.combining(c))


@dataclass
class Character:
    slug: str
    name: str
    prompt: str
    images: list[Path] = field(default_factory=list)  # style_ref first for the main characters
    main: bool = False


@dataclass
class Catalog:
    characters: list[Character] = field(default_factory=list)
    aliases: dict[str, str] = field(default_factory=dict)  # folded phrase -> slug
    main: list[str] = field(default_factory=list)

    def get(self, slug: str) -> Character | None:
        return next((c for c in self.characters if c.slug == slug), None)

    @property
    def default(self) -> Character | None:
        for slug in self.main:
            c = self.get(slug)
            if c:
                return c
        return None


def _rel(adir: Path, p: str | None) -> Path | None:
    if not p:
        return None
    path = Path(p)
    for cand in (path, adir / path, adir / "characters" / path):
        if cand.is_file():
            return cand
    return None


def load_catalog(references_dir: Path, overrides: dict | None = None) -> Catalog:
    cat = Catalog(aliases={_fold(k): v for k, v in BUILTIN_ALIASES.items()})
    adir = references_dir / "knowledge" / "avatars"
    data: dict = {}
    if (adir / "avatars.json").is_file():
        try:
            data = json.loads((adir / "avatars.json").read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            data = {}
    chars: dict[str, Character] = {}
    rendered = (data.get("rendered_characters") or {}).get("characters") or []
    for c in rendered:
        if not isinstance(c, dict) or not c.get("slug"):
            continue
        imgs: list[Path] = []
        style = _rel(adir, c.get("style_ref"))
        if style:
            imgs.append(style)
        files = c.get("files") or {}
        for view in VIEW_ORDER + tuple(k for k in files if k not in VIEW_ORDER):
            p = _rel(adir, files.get(view))
            if p and p not in imgs:
                imgs.append(p)
        chars[c["slug"]] = Character(slug=c["slug"], name=str(c.get("name") or c["slug"]),
                                     prompt=str(c.get("prompt") or c.get("name") or c["slug"]), images=imgs,
                                     main=c.get("priority") == "main")
    items = {i.get("slug"): i for i in data.get("items", []) if isinstance(i, dict)}
    for c in data.get("characters", []):  # legacy entries (prompt + part renders)
        if not isinstance(c, dict) or not c.get("slug"):
            continue
        slug = LEGACY_REPLACED.get(c["slug"], c["slug"])
        if slug in chars:
            continue
        parts = [adir / (items.get(p) or {}).get("file", "") for p in c.get("parts") or []]
        chars[slug] = Character(slug=slug, name=str(c.get("name") or slug), prompt=str(c.get("prompt") or slug),
                                images=[p for p in parts if p.is_file()])
    cdir = adir / "characters"
    if cdir.is_dir():
        for sub in sorted(p for p in cdir.iterdir() if p.is_dir()):
            files = sorted(f for f in sub.iterdir() if f.suffix.lower() in IMAGE_EXT)
            ch = chars.get(sub.name)
            if ch is None:
                chars[sub.name] = Character(slug=sub.name, name=sub.name.replace("-", " ").title(),
                                            prompt=f"{sub.name.replace('-', ' ')} Roblox avatar")
                ch = chars[sub.name]
            style = [f for f in files if f.stem == "style_ref"]
            rest = sorted((f for f in files if f.stem != "style_ref"),
                          key=lambda f: VIEW_ORDER.index(f.stem) if f.stem in VIEW_ORDER else 99)
            ch.images = list(dict.fromkeys(style + [i for i in ch.images if i not in style] + rest))
    for k, v in (data.get("aliases") or {}).items():
        cat.aliases[_fold(k)] = LEGACY_REPLACED.get(v, v)
    main = (overrides or {}).get("main") or data.get("main_characters") or [s for s, c in chars.items() if c.main]
    cat.main = [LEGACY_REPLACED.get(s, s) for s in main]
    for s in cat.main:
        if s in chars:
            chars[s].main = True
    cat.characters = list(chars.values())
    default = (overrides or {}).get("default")
    if default and default in chars:
        cat.main = [default] + [s for s in cat.main if s != default]
    return cat


def find_characters(text: str, cat: Catalog, limit: int = 2) -> list[Character]:
    """Characters the text names (aliases first, longest phrase first: 'menina bacon' beats 'bacon')."""
    folded = " " + re.sub(r"[^a-z0-9]+", " ", _fold(text)) + " "
    found: list[str] = []
    taken = folded
    for phrase in sorted(cat.aliases, key=len, reverse=True):
        key = " " + re.sub(r"[^a-z0-9]+", " ", phrase).strip() + " "
        if key.strip() and key in taken:
            slug = cat.aliases[phrase]
            if slug not in found and cat.get(slug):
                found.append(slug)
            taken = taken.replace(key, " | ")
    for c in cat.characters:
        for k in {_fold(c.name), _fold(c.slug.replace("-", " "))}:
            key = " " + re.sub(r"[^a-z0-9]+", " ", k).strip() + " "
            if len(key.strip()) >= 3 and key in taken and c.slug not in found:
                found.append(c.slug)
    if "bacon-hair-boy" in found and "bacon-hair-girl" not in found and any(w in folded for w in GIRL_WORDS) \
            and cat.get("bacon-hair-girl") and " bacon " in folded:
        found[found.index("bacon-hair-boy")] = "bacon-hair-girl"
    return [cat.get(s) for s in found[:limit] if cat.get(s)]


# backwards-compatible helpers
def load_characters(references_dir: Path) -> list[Character]:
    return load_catalog(references_dir).characters


def get_character(slug: str, characters) -> Character | None:
    if isinstance(characters, Catalog):
        return characters.get(slug)
    return next((c for c in characters if c.slug == slug), None)
