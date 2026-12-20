"""Estúdio de treino: montar dataset, treinar LoRA (contrato 3) e processar a inbox de referências."""
from __future__ import annotations

import os
import secrets
import shutil
import sys
import threading
from datetime import datetime
from pathlib import Path

from . import engine, paths, references
from .procs import JsonLineProcess
from .sessions import now_iso
from .texts import S

KINDS = {"thumbnail", "icon"}
TRAIN_TIERS = {"alto", "medio", "user"}
PROFILES = {"local-8gb", "cloud"}


def loras() -> list[dict]:
    d = paths.loras_dir()
    if not d.exists():
        return []
    out = []
    for p in d.glob("*.safetensors"):
        st = p.stat()
        out.append({"name": p.stem, "size": st.st_size, "modified": datetime.fromtimestamp(st.st_mtime).isoformat()})
    out.sort(key=lambda x: x["modified"], reverse=True)
    return out


class TrainJob:
    def __init__(self, svc: "Training", kind: str, args: list[str], gpu: bool) -> None:
        self.svc = svc
        self.kind = kind if kind != "train" else "train"
        self.args = args
        self.gpu = gpu
        self.key = "job-" + secrets.token_hex(4)
        self.proc: JsonLineProcess | None = None
        self.state = {"id": self.key, "kind": kind, "state": "queued" if gpu and svc.ctx.gpu.busy() else "running",
                      "status": "", "step": 0, "total": 0, "started": now_iso(), "finished": None, "error": None, "result": None}
        self.log: list[dict] = []

    def snapshot(self, with_log: bool = False) -> dict:
        s = dict(self.state)
        if with_log:
            s["log"] = self.log[-600:]
        return s

    def push(self) -> None:
        self.svc.ctx.bus.publish({"type": "train", "job": self.snapshot()})

    def add_log(self, text: str, level: str | None = None) -> None:
        entry = {"text": text, "level": level}
        self.log.append(entry)
        if len(self.log) > 3000:
            del self.log[:1000]
        self.svc.ctx.bus.publish({"type": "train_log", "job_id": self.key, "text": text, "level": level})

    def run(self) -> None:
        st = self.state
        if st["state"] == "cancelled":
            return
        det = self.svc.ctx.detect()
        _, mode = engine.resolve_modes(det)
        cmd, cwd, env = engine.trainer_command(self.args, mode, det)
        st.update(state="running", started=now_iso(), status=S("turn.starting"))
        self.push()
        self.add_log("$ " + ("thumbtrain (demo) " if mode == "demo" else "python -m thumbtrain ") + " ".join(self.args), "status")
        self.proc = JsonLineProcess(cmd, cwd, env, self.on_event, self.on_log)
        try:
            self.proc.run()
        except OSError as exc:
            self.finish("error", error=f"{S('errors.trainer_missing')} ({exc})")
            return
        if st["state"] == "running":
            if self.proc.cancelled:
                self.finish("cancelled")
            else:
                self.finish("error", error=engine.friendly_error(None, self.proc.tail()) if self.proc.tail() else S("errors.trainer_silent"))

    def on_event(self, ev: dict) -> None:
        st = self.state
        typ = ev.get("type")
        if typ == "status":
            st["status"] = str(ev.get("message") or "")
            self.add_log(st["status"], "status")
            self.push()
        elif typ == "progress":
            try:
                st["step"] = int(ev.get("step") or 0)
                st["total"] = int(ev.get("total") or 0)
            except (TypeError, ValueError):
                pass
            if ev.get("message"):
                self.add_log(str(ev["message"]))
            self.push()
        elif typ == "done":
            result = {k: v for k, v in ev.items() if k != "type"}
            st["result"] = result
            for k in ("lora", "path", "output", "dataset", "message"):
                if result.get(k):
                    self.add_log(f"{k}: {result[k]}", "ok")
            self.finish("done")
        elif typ == "error":
            self.add_log(str(ev.get("message") or ""), "err")
            self.finish("error", error=str(ev.get("message") or S("training.failed")))

    def on_log(self, line: str, stream: str) -> None:
        self.add_log(line, "err" if stream == "err" and ("error" in line.lower() or "traceback" in line.lower()) else None)

    def finish(self, state: str, error: str | None = None) -> None:
        st = self.state
        if st["state"] in ("done", "error", "cancelled"):
            return
        st.update(state=state, finished=now_iso(), error=error)
        self.push()
        if self.kind == "train" and state == "done":
            self.svc.publish_loras()

    def cancel(self) -> None:
        if self.state["state"] == "queued":
            self.svc.ctx.gpu.remove(self.key)
            self.finish("cancelled")
        elif self.proc:
            self.proc.cancel()


class Training:
    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self.job: TrainJob | None = None
        self._lock = threading.Lock()

    def state(self) -> dict:
        return {"job": self.job.snapshot(with_log=True) if self.job else None}

    def _start(self, kind: str, args: list[str], gpu: bool) -> dict:
        with self._lock:
            if self.job and self.job.state["state"] in ("running", "queued"):
                raise RuntimeError("Já existe um treino rodando.")
            job = TrainJob(self, kind, args, gpu)
            self.job = job
        if gpu:
            if job.state["state"] == "queued":
                job.add_log(S("training.gpu_busy"), "status")
            self.ctx.gpu.submit(job)
        else:
            threading.Thread(target=job.run, daemon=True, name=f"train-{kind}").start()
        job.push()
        return {"job": job.snapshot(with_log=True)}

    def dataset(self, kinds: list[str], tiers: list[str]) -> dict:
        kinds = [k for k in kinds if k in KINDS] or ["thumbnail", "icon"]
        tiers = [t for t in tiers if t in TRAIN_TIERS] or ["alto", "user"]
        return self._start("dataset", ["build-dataset", "--kinds", ",".join(kinds), "--tiers", ",".join(tiers)], gpu=False)

    def train(self, profile: str) -> dict:
        profile = profile if profile in PROFILES else "local-8gb"
        return self._start("train", ["train", "--profile", profile], gpu=(profile == "local-8gb"))

    def stop(self) -> None:
        if self.job:
            self.job.cancel()

    def publish_loras(self) -> None:
        from . import settings

        self.ctx.bus.publish({"type": "loras", "loras": {"items": loras(), "active": settings.load().get("active_lora")}})

    def ingest(self, added: list[dict]) -> str:
        """Importa as imagens da inbox com References/tools/add_reference.py, uma por vez, com o tipo,
        o nível e a nota escolhidos no Estúdio. Retorna 'started' ou 'none' (ferramenta ausente)."""
        tool = references.find_ingest_tool()
        if not tool or not added:
            return "none"
        py = paths.engine_python()
        if not py.exists():
            py = Path(sys.executable) if not paths.FROZEN else Path(shutil.which("python") or "python")
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", PYTHONUTF8="1")

        def run():
            for it in added:
                cmd = [str(py), str(tool)]
                if tool.name == "add_reference.py":
                    cmd += ["--file", str(it["path"]), "--kind", it["kind"], "--tier", it["tier"], "--json"]
                    if it.get("note"):
                        cmd += ["--note", it["note"]]
                proc = JsonLineProcess(cmd, str(tool.parent), env, lambda ev: None, lambda line, s: None)
                try:
                    proc.run()
                except OSError:
                    break
                if tool.name != "add_reference.py":
                    break  # ferramentas genéricas processam a inbox inteira de uma vez
            self.ctx.bus.publish({"type": "library"})

        threading.Thread(target=run, daemon=True, name="ingest").start()
        return "started"

    def shutdown(self) -> None:
        if self.job and self.job.state["state"] == "running":
            self.job.cancel()
