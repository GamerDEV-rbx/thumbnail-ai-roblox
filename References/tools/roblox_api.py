"""Public Roblox data for one game or many (contract 1 of ARCHITECTURE.md).

Only public, unauthenticated endpoints are used:

- apis.roblox.com/universes/v1/places/{placeId}/universe   place -> universe
- games.roblox.com/v1/games                                 name, description, genre, playing, visits
- games.roblox.com/v1/games/votes                           likes / dislikes
- thumbnails.roblox.com/v1/games/icons                      icon URL (512x512 max)
- thumbnails.roblox.com/v1/games/multiget/thumbnails        thumbnail URLs (768x432 max)
- apis.roblox.com/explore-api/v1/get-sorts                  Home/Charts sorts (top playing, trending...)
- api.rolimons.com/games/v1/gamelist                        Rolimons list (place id -> name, players)

Every request goes through one rate limiter with retries and a generic
User-Agent. No cookie, account or personal data is ever sent.

Typical use from the app:

    from roblox_api import get_game_info, download_file
    info = get_game_info("https://www.roblox.com/games/920587237/Adopt-Me")
    download_file(info["icon_url"], "icon.png")

All public functions return plain JSON-serialisable dicts/lists.
Errors raise RobloxApiError (with .code and a message in Portuguese).
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Iterable

import requests

USER_AGENT = "ThumbRefTools/1.0 (local reference collector; python-requests)"
TIMEOUT = 30
MIN_INTERVAL = 0.25          # seconds between two requests (about 4 per second)
MAX_RETRIES = 5

ICON_SIZES = ("50x50", "128x128", "150x150", "256x256", "512x512")
THUMBNAIL_SIZES = ("256x144", "384x216", "480x270", "576x324", "768x432")
LARGEST_ICON = "512x512"
LARGEST_THUMBNAIL = "768x432"

ROLIMONS_GAMELIST = "https://api.rolimons.com/games/v1/gamelist"


class RobloxApiError(Exception):
    """Readable error. code: invalid_input | not_found | network | rate_limited | api."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


# --------------------------------------------------------------------------- HTTP

_session: requests.Session | None = None
_lock = threading.Lock()
_last_request = 0.0


def _get_session() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json, image/*"})
    return _session


def _wait_turn(min_interval: float) -> None:
    global _last_request
    with _lock:
        now = time.monotonic()
        delay = _last_request + min_interval - now
        if delay > 0:
            time.sleep(delay)
        _last_request = time.monotonic()


def http_get(url: str, params: dict | None = None, *, stream: bool = False,
             min_interval: float = MIN_INTERVAL, retries: int = MAX_RETRIES) -> requests.Response:
    """GET with polite pacing, retries on 429/5xx/network errors and Retry-After support."""
    last_error = ""
    for attempt in range(retries + 1):
        _wait_turn(min_interval)
        try:
            resp = _get_session().get(url, params=params, timeout=TIMEOUT, stream=stream)
        except requests.RequestException as exc:
            last_error = str(exc)
            time.sleep(min(30, 1.5 * 2 ** attempt))
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            retry_after = resp.headers.get("Retry-After")
            try:
                wait = float(retry_after) if retry_after else 0.0
            except ValueError:
                wait = 0.0
            wait = max(wait, min(60, 2 * 2 ** attempt))
            last_error = f"HTTP {resp.status_code}"
            time.sleep(wait)
            continue
        return resp
    code = "rate_limited" if last_error == "HTTP 429" else "network"
    raise RobloxApiError(code, f"Falha ao acessar {url.split('?')[0]} ({last_error}). Tente de novo em alguns minutos.")


def get_json(url: str, params: dict | None = None, **kwargs) -> dict:
    resp = http_get(url, params, **kwargs)
    if resp.status_code == 404:
        raise RobloxApiError("not_found", "Não encontrado no Roblox.")
    if resp.status_code >= 400:
        raise RobloxApiError("api", f"O Roblox recusou o pedido (HTTP {resp.status_code}): {resp.text[:200]}")
    try:
        return resp.json()
    except ValueError as exc:
        raise RobloxApiError("api", "Resposta inválida do Roblox.") from exc


def _chunks(items: list, size: int) -> Iterable[list]:
    for i in range(0, len(items), size):
        yield items[i:i + size]


# --------------------------------------------------------------------------- input parsing

_URL_PATTERNS = (
    re.compile(r"roblox\.com/(?:[a-z]{2}(?:-[a-z]{2})?/)?games/(\d+)", re.I),
    re.compile(r"[?&]placeId=(\d+)", re.I),
    re.compile(r"roblox\.com/(?:[a-z]{2}(?:-[a-z]{2})?/)?experiences/(\d+)", re.I),
)


def parse_place_input(text: str | int) -> int:
    """Return the place ID from an ID or a roblox.com game URL.

    Accepts: 920587237, "920587237", "https://www.roblox.com/games/920587237/Adopt-Me",
    "roblox.com/games/start?placeId=920587237", "https://www.roblox.com/pt/games/920587237".
    Share links (roblox.com/share?code=...) need a logged-in session and are rejected.
    """
    if isinstance(text, int):
        if text > 0:
            return text
        raise RobloxApiError("invalid_input", "ID de place inválido.")
    value = str(text).strip()
    if value.isdigit():
        return int(value)
    for pattern in _URL_PATTERNS:
        match = pattern.search(value)
        if match:
            return int(match.group(1))
    if "share" in value.lower() and "code=" in value.lower():
        raise RobloxApiError("invalid_input", "Links de compartilhamento não funcionam sem login. Use o link da página do jogo (roblox.com/games/...).")
    raise RobloxApiError("invalid_input", "Não reconheci o link. Use o ID da place ou um link roblox.com/games/<ID>/...")


# --------------------------------------------------------------------------- lookups

def place_to_universe(place_id: int, *, min_interval: float = MIN_INTERVAL) -> int:
    """Universe ID of a place. The endpoint allows about 1 request/second per IP."""
    data = get_json(f"https://apis.roblox.com/universes/v1/places/{int(place_id)}/universe",
                    min_interval=min_interval)
    universe_id = data.get("universeId")
    if not universe_id:
        raise RobloxApiError("not_found", f"A place {place_id} não existe ou é privada.")
    return int(universe_id)


def get_games(universe_ids: list[int]) -> dict[int, dict]:
    """Raw games.roblox.com records keyed by universe ID (batches of 50)."""
    out: dict[int, dict] = {}
    for chunk in _chunks([int(u) for u in universe_ids], 50):
        data = get_json("https://games.roblox.com/v1/games", {"universeIds": ",".join(map(str, chunk))})
        for item in data.get("data", []):
            out[int(item["id"])] = item
    return out


def get_votes(universe_ids: list[int]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for chunk in _chunks([int(u) for u in universe_ids], 50):
        data = get_json("https://games.roblox.com/v1/games/votes", {"universeIds": ",".join(map(str, chunk))})
        for item in data.get("data", []):
            out[int(item["id"])] = {"up_votes": item.get("upVotes", 0), "down_votes": item.get("downVotes", 0)}
    return out


def get_icon_urls(universe_ids: list[int], size: str = LARGEST_ICON) -> dict[int, str | None]:
    if size not in ICON_SIZES:
        raise RobloxApiError("invalid_input", f"Tamanho de ícone inválido: {size}")
    out: dict[int, str | None] = {}
    for chunk in _chunks([int(u) for u in universe_ids], 100):
        data = get_json("https://thumbnails.roblox.com/v1/games/icons", {
            "universeIds": ",".join(map(str, chunk)), "size": size, "format": "Png",
            "isCircular": "false", "returnPolicy": "PlaceHolder"})
        for item in data.get("data", []):
            ok = item.get("state") == "Completed" and item.get("imageUrl")
            out[int(item["targetId"])] = item["imageUrl"] if ok else None
    return out


def get_thumbnail_urls(universe_ids: list[int], count: int = 2,
                       size: str = LARGEST_THUMBNAIL) -> dict[int, list[dict]]:
    """Up to `count` current thumbnails per universe, in the order the creator set.

    Each entry: {"image_id": int, "url": str}. Moderated, pending or video
    thumbnails come back without an URL and are skipped.
    """
    if size not in THUMBNAIL_SIZES:
        raise RobloxApiError("invalid_input", f"Tamanho de thumbnail inválido: {size}")
    out: dict[int, list[dict]] = {}
    for chunk in _chunks([int(u) for u in universe_ids], 100):
        data = get_json("https://thumbnails.roblox.com/v1/games/multiget/thumbnails", {
            "universeIds": ",".join(map(str, chunk)), "countPerUniverse": max(1, min(int(count), 10)),
            "defaults": "true", "size": size, "format": "Png", "isCircular": "false"})
        for item in data.get("data", []):
            thumbs = []
            for t in item.get("thumbnails") or []:
                if t.get("state") == "Completed" and t.get("imageUrl"):
                    thumbs.append({"image_id": t.get("targetId"), "url": t["imageUrl"]})
            out[int(item["universeId"])] = thumbs
    return out


def _like_ratio(up: int, down: int) -> float | None:
    total = (up or 0) + (down or 0)
    return round(up / total, 4) if total else None


def summarize_game(raw: dict, votes: dict | None = None) -> dict:
    """Turn a games.roblox.com record into the compact dict the tools use."""
    votes = votes or {}
    up, down = votes.get("up_votes", 0), votes.get("down_votes", 0)
    creator = raw.get("creator") or {}
    return {
        "universe_id": int(raw["id"]),
        "place_id": int(raw.get("rootPlaceId") or 0),
        "name": raw.get("name", ""),
        "description": raw.get("description") or "",
        "creator": creator.get("name", ""),
        "creator_type": creator.get("type", ""),
        "genre": raw.get("genre_l1") or raw.get("genre") or "",
        "genre_l1": raw.get("genre_l1") or "",
        "genre_l2": raw.get("genre_l2") or "",
        "genre_legacy": raw.get("genre") or "",
        "playing": int(raw.get("playing") or 0),
        "visits": int(raw.get("visits") or 0),
        "favorites": int(raw.get("favoritedCount") or 0),
        "max_players": int(raw.get("maxPlayers") or 0),
        "up_votes": up,
        "down_votes": down,
        "like_ratio": _like_ratio(up, down),
        "created": raw.get("created"),
        "updated": raw.get("updated"),
        "url": f"https://www.roblox.com/games/{raw.get('rootPlaceId')}",
    }


def get_game_info(place_or_url: str | int, *, thumbnail_count: int = 3,
                  universe_id: int | None = None) -> dict:
    """Everything public about one game, from a place ID or a roblox.com URL.

    Returns summarize_game(...) plus icon_url (512x512) and thumbnail_urls
    (list of 768x432 URLs, creator order).
    """
    if universe_id is None:
        place_id = parse_place_input(place_or_url)
        universe_id = place_to_universe(place_id)
    games = get_games([universe_id])
    if universe_id not in games:
        raise RobloxApiError("not_found", "Jogo não encontrado (pode ser privado ou removido).")
    info = summarize_game(games[universe_id], get_votes([universe_id]).get(universe_id))
    info["icon_url"] = get_icon_urls([universe_id]).get(universe_id)
    info["thumbnail_urls"] = [t["url"] for t in get_thumbnail_urls([universe_id], thumbnail_count).get(universe_id, [])]
    return info


# --------------------------------------------------------------------------- popularity lists

def fetch_rolimons_gamelist() -> list[dict]:
    """Every game Rolimons tracks, sorted by current players (desc).

    Each item: {"place_id", "name", "playing", "rolimons_icon"}. The endpoint is
    public but unofficial (undocumented array: [name, players, icon url]).
    """
    data = get_json(ROLIMONS_GAMELIST, min_interval=1.0)
    games = []
    for place_id, row in (data.get("games") or {}).items():
        if not isinstance(row, list) or len(row) < 2:
            continue
        games.append({"place_id": int(place_id), "name": row[0], "playing": int(row[1] or 0),
                      "rolimons_icon": row[2] if len(row) > 2 else None})
    games.sort(key=lambda g: -g["playing"])
    return games


def fetch_explore_sorts() -> dict[str, list[dict]]:
    """Home/Charts sorts as served to a logged-out visitor (all devices, all locations).

    Returns {sort_id: [ {universe_id, place_id, name, playing, up_votes, down_votes, genre_l1, position}, ... ]}.
    """
    session_id = str(uuid.uuid4())
    data = get_json("https://apis.roblox.com/explore-api/v1/get-sorts", {"sessionId": session_id})
    out: dict[str, list[dict]] = {}
    for sort in data.get("sorts") or []:
        if sort.get("contentType") != "Games":
            continue
        rows = []
        for pos, g in enumerate(sort.get("games") or [], start=1):
            rows.append({"universe_id": g.get("universeId"), "place_id": g.get("rootPlaceId"),
                         "name": g.get("name"), "playing": g.get("playerCount"),
                         "up_votes": g.get("totalUpVotes"), "down_votes": g.get("totalDownVotes"),
                         "genre_l1": g.get("genreL1"), "sponsored": g.get("isSponsored", False),
                         "position": pos})
        out[sort.get("sortId") or sort.get("sortDisplayName", "sort")] = rows
    return out


# --------------------------------------------------------------------------- downloads

def download_bytes(url: str, *, min_interval: float = MIN_INTERVAL) -> bytes:
    resp = http_get(url, min_interval=min_interval)
    if resp.status_code >= 400:
        raise RobloxApiError("api", f"Falha ao baixar a imagem (HTTP {resp.status_code}).")
    return resp.content


def download_file(url: str, dest: str | Path, *, min_interval: float = MIN_INTERVAL) -> dict:
    """Download url to dest (folders are created). Returns {"path", "bytes"}."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = download_bytes(url, min_interval=min_interval)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(content)
    tmp.replace(dest)
    return {"path": str(dest), "bytes": len(content)}


def download_game_images(info: dict, dest_dir: str | Path, *, max_thumbnails: int = 3) -> dict:
    """Download the icon and thumbnails of a get_game_info() result into dest_dir.

    Files: <universe>-icon.png, <universe>-thumb-<n>.png. Returns their paths.
    """
    dest_dir = Path(dest_dir)
    uid = info["universe_id"]
    result = {"icon": None, "thumbnails": []}
    if info.get("icon_url"):
        result["icon"] = download_file(info["icon_url"], dest_dir / f"{uid}-icon.png")["path"]
    for n, url in enumerate(info.get("thumbnail_urls", [])[:max_thumbnails]):
        result["thumbnails"].append(download_file(url, dest_dir / f"{uid}-thumb-{n}.png")["path"])
    return result


# --------------------------------------------------------------------------- CLI

def _main(argv: list[str]) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Dados públicos de um jogo Roblox (ID da place ou link).")
    parser.add_argument("place", help="ID da place ou link roblox.com/games/...")
    parser.add_argument("--download", metavar="PASTA", help="baixa ícone e thumbnails para esta pasta")
    parser.add_argument("--thumbs", type=int, default=3, help="quantas thumbnails buscar (padrão 3)")
    args = parser.parse_args(argv)
    try:
        info = get_game_info(args.place, thumbnail_count=args.thumbs)
        if args.download:
            info["downloaded"] = download_game_images(info, args.download, max_thumbnails=args.thumbs)
    except RobloxApiError as exc:
        print(json.dumps({"error": exc.to_dict()}, ensure_ascii=False))
        return 1
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(_main(sys.argv[1:]))
