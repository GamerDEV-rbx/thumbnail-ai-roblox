"""JSON-lines events on stdout (contract 2 in ARCHITECTURE.md).

Only this module writes to the real stdout. `isolate_stdout()` points the process
stdout (Python and C level) at stderr, so prints and progress bars from torch,
diffusers or transformers can never corrupt the event stream.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from typing import Any

_lock = threading.Lock()
_stream = None
_request_id: Any = None


def isolate_stdout() -> None:
    """Keep a private handle on stdout for events and send everything else to stderr."""
    global _stream
    if _stream is not None:
        return
    try:
        sys.stdout.flush()
        fd = os.dup(1)
        _stream = os.fdopen(fd, "w", encoding="utf-8", buffering=1, newline="\n")
        os.dup2(2, 1)
        sys.stdout = sys.stderr
    except (OSError, ValueError):
        _stream = sys.stdout


def set_request_id(value: Any) -> None:
    """Echo an optional request id in every event (used by `serve`)."""
    global _request_id
    _request_id = value


def emit(event_type: str, **fields: Any) -> None:
    payload = {"type": event_type}
    payload.update(fields)
    if _request_id is not None and "id" not in payload:
        payload["id"] = _request_id
    line = json.dumps(payload, ensure_ascii=True, default=str)
    stream = _stream or sys.stdout
    with _lock:
        stream.write(line + "\n")
        stream.flush()


def write_text(text: str) -> None:
    """Plain text on stdout, for human-readable commands (doctor --text)."""
    stream = _stream or sys.stdout
    with _lock:
        stream.write(text + "\n")
        stream.flush()


def status(message: str, **extra: Any) -> None:
    emit("status", message=message, **extra)


def progress(step: int, total: int, preview: str | None = None) -> None:
    emit("progress", step=int(step), total=int(total), preview=preview)


def done(images: list[str], seed: int | None, prompt_used: str, **extra: Any) -> None:
    emit("done", images=images, seed=seed, prompt_used=prompt_used, **extra)


def error(message: str, **extra: Any) -> None:
    emit("error", message=message, **extra)
