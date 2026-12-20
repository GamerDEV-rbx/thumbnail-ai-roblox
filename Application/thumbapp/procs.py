"""Execução de processos que falam JSON por linha (motor, treino, mocks) e a fila única de GPU."""
from __future__ import annotations

import collections
import json
import os
import subprocess
import threading
from typing import Callable

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


class JsonLineProcess:
    """Roda um comando e entrega cada linha JSON do stdout como evento.

    Linhas que não são JSON e o stderr vão para on_log. stderr fica guardado (últimas linhas)
    para mostrar em "Detalhes técnicos" quando algo dá errado.
    """

    def __init__(self, cmd: list[str], cwd: str, env: dict,
                 on_event: Callable[[dict], None], on_log: Callable[[str, str], None] | None = None) -> None:
        self.cmd = cmd
        self.cwd = cwd
        self.env = env
        self.on_event = on_event
        self.on_log = on_log or (lambda line, stream: None)
        self.proc: subprocess.Popen | None = None
        self.stderr_tail: collections.deque[str] = collections.deque(maxlen=60)
        self.cancelled = False
        self.terminal_event = False

    def run(self) -> int:
        """Bloqueia até o processo terminar. Retorna o código de saída."""
        self.proc = subprocess.Popen(
            self.cmd, cwd=self.cwd, env=self.env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=CREATE_NO_WINDOW)
        t_err = threading.Thread(target=self._read_err, daemon=True)
        t_err.start()
        assert self.proc.stdout is not None
        for raw in self.proc.stdout:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if not line.strip():
                continue
            ev = None
            if line.lstrip().startswith("{"):
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    ev = None
            if isinstance(ev, dict) and "type" in ev:
                if ev.get("type") in ("done", "error"):
                    self.terminal_event = True
                try:
                    self.on_event(ev)
                except Exception as exc:  # um bug na interface não derruba a leitura
                    self.on_log(f"[app] erro ao tratar evento: {exc}", "err")
            else:
                self.on_log(line, "out")
        code = self.proc.wait()
        t_err.join(timeout=2)
        return code

    def _read_err(self) -> None:
        assert self.proc is not None and self.proc.stderr is not None
        for raw in self.proc.stderr:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if line.strip():
                self.stderr_tail.append(line)
                self.on_log(line, "err")

    def cancel(self) -> None:
        self.cancelled = True
        p = self.proc
        if p and p.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=CREATE_NO_WINDOW)
            else:
                p.kill()

    def tail(self, n: int = 25) -> str:
        return "\n".join(list(self.stderr_tail)[-n:])


class GpuQueue:
    """Uma tarefa de GPU por vez (8 GB de VRAM): gerações e treino local entram na mesma fila."""

    def __init__(self) -> None:
        self._q: collections.deque = collections.deque()
        self._cv = threading.Condition()
        self.current = None
        threading.Thread(target=self._loop, daemon=True, name="gpu-queue").start()

    def submit(self, task) -> None:
        """task precisa de .run() (bloqueante) e .key (para cancelar na fila)."""
        with self._cv:
            self._q.append(task)
            self._cv.notify()

    def remove(self, key: str) -> bool:
        with self._cv:
            for t in list(self._q):
                if t.key == key:
                    self._q.remove(t)
                    return True
        return False

    def busy(self) -> bool:
        with self._cv:
            return self.current is not None or bool(self._q)

    def current_kind(self) -> str | None:
        cur = self.current
        return getattr(cur, "kind", None) if cur else None

    def _loop(self) -> None:
        while True:
            with self._cv:
                while not self._q:
                    self._cv.wait()
                task = self._q.popleft()
                self.current = task
            try:
                task.run()
            except Exception:
                pass
            finally:
                with self._cv:
                    self.current = None
