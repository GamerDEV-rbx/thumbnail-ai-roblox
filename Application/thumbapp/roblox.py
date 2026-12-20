"""Dados públicos de uma place do Roblox.

Primeiro tenta o módulo compartilhado References/tools/roblox_api.py (contrato 1). Se ele ainda não
existir ou falhar, usa as APIs públicas do Roblox direto. Só o ID da place sai do PC.
"""
from __future__ import annotations

import importlib.util
import json
import re
import urllib.request
from pathlib import Path

from . import paths

UA = "ThumbnailAI/0.1 (aplicativo local)"
FUNC_NAMES = ("get_game_info", "fetch_place", "get_place", "fetch_game", "get_game", "get_place_info", "lookup_place", "lookup")


def parse_place_id(query: str) -> int | None:
    q = (query or "").strip()
    m = re.search(r"roblox\.com/(?:[a-z]{2}/)?games/(\d+)", q, re.I) or re.search(r"[?&]placeId=(\d+)", q, re.I)
    if m:
        return int(m.group(1))
    if re.fullmatch(r"\d{4,15}", q):
        return int(q)
    return None


def _shared_module():
    f = paths.references() / "tools" / "roblox_api.py"
    if not f.exists():
        return None
    spec = importlib.util.spec_from_file_location("thumbai_roblox_api", f)
    if not spec or not spec.loader:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _normalize(data: dict, place_id: int) -> dict:
    def pick(*keys):
        for k in keys:
            v = data.get(k)
            if v not in (None, ""):
                return v
        return None

    icon = pick("icon_url", "iconUrl", "icon")
    if isinstance(icon, dict):
        icon = icon.get("url") or icon.get("imageUrl")
    thumbs = pick("thumbnail_urls", "thumbnails", "thumbnailUrls") or []
    if thumbs and isinstance(thumbs[0], dict):
        thumbs = [t.get("url") or t.get("imageUrl") for t in thumbs if isinstance(t, dict)]
    return {"ok": bool(pick("name")), "place_id": int(pick("place_id", "placeId", "rootPlaceId") or place_id),
            "universe_id": pick("universe_id", "universeId", "id"), "name": pick("name") or "",
            "description": (pick("description") or "")[:1200], "genre": pick("genre", "genre_l1") or "",
            "icon_url": icon, "thumbnail_urls": [t for t in thumbs if t][:6],
            "playing": pick("playing"), "visits": pick("visits")}


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310 (URLs fixas do Roblox)
        return json.loads(r.read().decode("utf-8"))


def _direct(place_id: int) -> dict:
    uni = _get(f"https://apis.roblox.com/universes/v1/places/{place_id}/universe").get("universeId")
    if not uni:
        return {"ok": False, "place_id": place_id}
    g = (_get(f"https://games.roblox.com/v1/games?universeIds={uni}").get("data") or [{}])[0]
    icon = None
    try:
        icon = (_get(f"https://thumbnails.roblox.com/v1/games/icons?universeIds={uni}&returnPolicy=PlaceHolder&size=150x150&format=Png&isCircular=false")
                .get("data") or [{}])[0].get("imageUrl")
    except Exception:
        pass
    g = dict(g, icon_url=icon, universe_id=uni, place_id=place_id)
    return _normalize(g, place_id)


def lookup(query: str) -> dict:
    place_id = parse_place_id(query)
    if not place_id:
        raise ValueError("Link ou ID inválido")
    try:
        mod = _shared_module()
    except Exception:
        mod = None
    if mod:
        for name in FUNC_NAMES:
            fn = getattr(mod, name, None)
            if callable(fn):
                try:
                    data = fn(place_id)
                    if isinstance(data, dict):
                        res = _normalize(data, place_id)
                        if res["ok"]:
                            res["source"] = "References/tools/roblox_api.py"
                            return res
                except Exception:
                    pass
                break
    try:
        res = _direct(place_id)
        res["source"] = "roblox.com"
        return res
    except Exception:
        return {"ok": False, "place_id": place_id}
