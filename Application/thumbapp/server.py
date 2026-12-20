"""Servidor HTTP local (só 127.0.0.1): interface estática, API JSON, eventos SSE e imagens.

Segurança: porta aleatória, token por execução exigido em toda chamada da API e no SSE,
checagem do cabeçalho Host (contra DNS rebinding) e arquivos servidos só de pastas permitidas.
"""
from __future__ import annotations

import json
import mimetypes
import queue
import secrets
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import files, paths
from .api import ApiError, Context, build
from .texts import S

MAX_UPLOAD = 1024 * 1024 * 1024   # arquivos .rbxl grandes
MAX_JSON = 16 * 1024 * 1024

# O registro do Windows às vezes associa .js a text/plain, o que bloqueia o script com nosniff
for _ext, _type in ((".js", "application/javascript"), (".css", "text/css"), (".json", "application/json"),
                    (".svg", "image/svg+xml"), (".webp", "image/webp"), (".png", "image/png"), (".jpg", "image/jpeg")):
    mimetypes.add_type(_type, _ext)


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, ctx: Context, port: int = 0) -> None:
        self.ctx = ctx
        self.token = secrets.token_urlsafe(24)
        self.methods = build(ctx)
        self.ui = paths.ui_dir().resolve()
        super().__init__(("127.0.0.1", port), Handler)

    @property
    def port(self) -> int:
        return self.server_address[1]

    def url(self, app: str = "gerador") -> str:
        return f"http://127.0.0.1:{self.port}/index.html?t={self.token}" + ("&app=studio" if app == "studio" else "")


class Handler(BaseHTTPRequestHandler):
    server: AppServer
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # silencioso
        pass

    # ---------- util ----------
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in (f"127.0.0.1:{self.server.port}", f"localhost:{self.server.port}")

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                   {"Cache-Control": "no-store"})

    def _err(self, code: int, message: str, ecode: str = "error") -> None:
        self._json(code, {"error": {"message": message, "code": ecode}})

    # ---------- GET ----------
    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        u = urlparse(self.path)
        if u.path == "/api/events":
            if parse_qs(u.query).get("t", [""])[0] != self.server.token:
                return self._send(403, b"forbidden", "text/plain")
            return self._events()
        if u.path.startswith("/f/"):
            return self._file(u)
        return self._static(u.path)

    def _static(self, path: str) -> None:
        rel = unquote(path).lstrip("/") or "index.html"
        target = (self.server.ui / rel).resolve()
        try:
            target.relative_to(self.server.ui)
        except ValueError:
            return self._send(404, b"not found", "text/plain")
        if not target.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        self._send(200, target.read_bytes(), ctype, {"Cache-Control": "no-cache"})

    def _file(self, u) -> None:
        parts = u.path.split("/")
        p = files.decode_token(parts[2]) if len(parts) > 2 else None
        if not p or not files.servable(p):
            return self._send(404, b"not found", "text/plain")
        q = parse_qs(u.query)
        try:
            if q.get("w"):
                p = files.thumbnail(p, int(q["w"][0]))
            data = p.read_bytes()
        except Exception:
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        self._send(200, data, ctype, {"Cache-Control": "private, max-age=3600"})

    def _events(self) -> None:
        bus = self.server.ctx.bus
        q = bus.subscribe()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            self.wfile.write(b"retry: 1500\n: ok\n\n")
            self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=15)
                    chunk = "data: " + json.dumps(msg, ensure_ascii=False) + "\n\n"
                except queue.Empty:
                    chunk = ": ping\n\n"
                self.wfile.write(chunk.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            bus.unsubscribe(q)
            self.close_connection = True

    # ---------- POST ----------
    def do_POST(self) -> None:  # noqa: N802
        if not self._host_ok() or self.headers.get("X-Token") != self.server.token:
            return self._err(403, "forbidden", "forbidden")
        length = int(self.headers.get("Content-Length") or 0)
        u = urlparse(self.path)
        if u.path == "/api/upload":
            name = unquote(self.headers.get("X-Filename") or "image.png")
            if length > MAX_UPLOAD:
                return self._err(413, S("errors.upload_failed", name=name))
            try:
                meta = self.server.ctx.attachments.add_stream(name, self.rfile, length)
            except ValueError as exc:
                return self._err(400, str(exc))
            except Exception:
                return self._err(500, S("errors.upload_failed", name=name))
            return self._json(200, {"result": dict(meta, url=files.file_url(meta["path"]) if meta["kind"] == "image" else None)})
        if length > MAX_JSON:
            return self._err(413, S("errors.generic"))
        body = self.rfile.read(length) if length else b""
        if not u.path.startswith("/api/"):
            return self._err(404, "not found")
        method = u.path[5:]
        fn = self.server.methods.get(method)
        if not fn:
            return self._err(404, f"Método desconhecido: {method}")
        try:
            params = json.loads(body.decode("utf-8")) if body else {}
            if not isinstance(params, dict):
                params = {}
            result = fn(params)
        except ApiError as exc:
            return self._err(400, str(exc), exc.code)
        except json.JSONDecodeError:
            return self._err(400, "JSON inválido")
        except Exception:
            traceback.print_exc()
            return self._err(500, S("errors.generic"))
        self._json(200, {"result": result})


def start(ctx: Context, port: int = 0) -> AppServer:
    srv = AppServer(ctx, port)
    threading.Thread(target=srv.serve_forever, daemon=True, name="http").start()
    return srv
