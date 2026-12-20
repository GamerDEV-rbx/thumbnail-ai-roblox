"""Keyless web search with polite pacing and a cache. Only the query text goes out.

Sources, in order, until there are enough results:

1. DuckDuckGo HTML endpoint (general web). When it answers with its bot check
   (HTTP 202 "anomaly" page) the engine does not try to get around it: it backs
   off for 30 minutes and uses the next sources.
2. Roblox DevForum search (Discourse JSON API): metrics, algorithm, CTR, retention.
3. Wikipedia search API: memes and general terms.

Results are cached for `cache_hours`; requests to the same host are spaced by
`min_interval_s`, shared across runs.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

UA_BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
UA_TOOL = "ThumbAI/1.0 (personal Roblox thumbnail tool)"
DDG = "https://html.duckduckgo.com/html/"
DEVFORUM = "https://devforum.roblox.com/search.json"
WIKI = "https://en.wikipedia.org/w/api.php"
_RESULT = re.compile(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_SNIPPET = re.compile(r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>', re.S)
_TAG = re.compile(r"<[^>]+>")
DDG_BACKOFF_S = 30 * 60


class SearchError(Exception):
    pass


def _clean(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub("", fragment or ""))).strip()


def _real_url(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    parsed = urllib.parse.urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        return urllib.parse.parse_qs(parsed.query).get("uddg", [""])[0] or href
    return href


def parse_ddg(page: str, max_results: int) -> list[dict[str, str]]:
    links, snippets, out = _RESULT.findall(page), _SNIPPET.findall(page), []
    for i, (href, title) in enumerate(links):
        url = _real_url(html.unescape(href))
        if "duckduckgo.com/y.js" in url:
            continue
        out.append({"title": _clean(title), "url": url, "snippet": _clean(snippets[i]) if i < len(snippets) else "",
                    "source": "duckduckgo"})
        if len(out) >= max_results:
            break
    return out


class _Pacer:
    def __init__(self, cache_dir: Path, min_interval_s: float):
        self.dir = cache_dir
        self.min = min_interval_s

    def wait(self, host: str) -> None:
        stamp = self.dir / f"_last_{host}"
        if stamp.is_file():
            delay = self.min - (time.time() - stamp.stat().st_mtime)
            if delay > 0:
                time.sleep(delay)
        stamp.write_text(str(time.time()), encoding="utf-8")


def _get(url: str, headers: dict[str, str], data: bytes | None = None, timeout: float = 20.0) -> tuple[int, str]:
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", errors="replace")


def _ddg(query: str, n: int, pacer: _Pacer, cache_dir: Path) -> list[dict[str, str]]:
    backoff = cache_dir / "_ddg_backoff"
    if backoff.is_file() and time.time() - backoff.stat().st_mtime < DDG_BACKOFF_S:
        return []
    pacer.wait("ddg")
    data = urllib.parse.urlencode({"q": query, "kl": "wt-wt"}).encode("ascii")
    status, page = _get(DDG, {"User-Agent": UA_BROWSER, "Accept-Language": "en,pt;q=0.8"}, data)
    if status == 202 or "anomaly" in page.lower():
        backoff.write_text(str(time.time()), encoding="utf-8")  # bot check: back off, never work around it
        return []
    return parse_ddg(page, n)


def _devforum(query: str, n: int, pacer: _Pacer) -> list[dict[str, str]]:
    pacer.wait("devforum")
    _, body = _get(DEVFORUM + "?" + urllib.parse.urlencode({"q": query}), {"User-Agent": UA_TOOL, "Accept": "application/json"})
    data = json.loads(body)
    blurbs = {}
    for p in data.get("posts") or []:
        blurbs.setdefault(p.get("topic_id"), _clean(p.get("blurb", "")))
    out = []
    for t in (data.get("topics") or [])[:n]:
        out.append({"title": _clean(t.get("title", "")), "url": f"https://devforum.roblox.com/t/{t.get('slug')}/{t.get('id')}",
                    "snippet": blurbs.get(t.get("id"), ""), "source": "devforum"})
    return out


def _wikipedia(query: str, n: int, pacer: _Pacer) -> list[dict[str, str]]:
    pacer.wait("wikipedia")
    params = {"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": n}
    _, body = _get(WIKI + "?" + urllib.parse.urlencode(params), {"User-Agent": UA_TOOL})
    out = []
    for s in (json.loads(body).get("query") or {}).get("search") or []:
        title = s.get("title", "")
        out.append({"title": title, "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                    "snippet": _clean(s.get("snippet", "")), "source": "wikipedia"})
    return out


def search(query: str, cache_dir: Path, max_results: int = 5, min_interval_s: float = 3.0,
           cache_hours: float = 24.0) -> list[dict[str, str]]:
    query = query.strip()[:200]
    if not query:
        return []
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(query.lower().encode("utf-8")).hexdigest()[:24]
    cached = cache_dir / f"{key}.json"
    if cached.is_file() and time.time() - cached.stat().st_mtime < cache_hours * 3600:
        try:
            return json.loads(cached.read_text(encoding="utf-8"))[:max_results]
        except (OSError, ValueError):
            pass
    pacer = _Pacer(cache_dir, min_interval_s)
    results: list[dict[str, str]] = []
    errors = []
    stop = {"roblox", "what", "is", "the", "a", "an", "meaning", "means", "how", "to", "do", "does", "of", "o", "que",
            "e", "é", "significa", "como", "qual", "de", "da", "do", "um", "uma", "pra", "para", "about", "sobre"}
    words = [w for w in re.findall(r"[\w/+-]+", query) if w.lower() not in stop]
    devforum_query = " ".join(words) or query
    for name, fn in (("duckduckgo", lambda: _ddg(query, max_results, pacer, cache_dir)),
                     ("devforum", lambda: _devforum(devforum_query, max_results, pacer)),
                     ("wikipedia", lambda: _wikipedia(devforum_query, 3, pacer))):
        if len(results) >= max_results:
            break
        try:
            results += fn()
        except Exception as e:  # network or format change: try the next source
            errors.append(f"{name}: {e}")
    if not results and errors:
        raise SearchError("; ".join(errors))
    results = results[:max_results]
    if results:
        cached.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    return results


def format_results(results: list[dict[str, Any]]) -> str:
    return "\n".join(f"- {r['title']} ({r['url']}): {r['snippet']}" for r in results)
