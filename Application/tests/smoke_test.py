"""Teste de ponta a ponta do backend em modo demo, isolado em uma pasta temporária.

    python tests/smoke_test.py

Sobe `app.py --server-only --demo` com THUMBAI_APPDATA e THUMBAI_REFERENCES apontando para uma pasta
temporária (não escreve em References\\ nem em Outputs\\), chama a API, acompanha o SSE e confere:
geração completa, cancelamento, erro simulado, biblioteca, regras, inbox e treino simulado.
"""
from __future__ import annotations

import io
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
ok_count = 0


def check(cond, label):
    global ok_count
    if not cond:
        raise SystemExit(f"FALHOU: {label}")
    ok_count += 1
    print(f"  ok  {label}")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="thumbapp-test-"))
    refs = tmp / "References"
    (refs / "library" / "thumbnails").mkdir(parents=True)
    (refs / "rules").mkdir(parents=True)
    from PIL import Image

    Image.new("RGB", (768, 432), "#336699").save(refs / "library" / "thumbnails" / "t1.png")
    item = {"id": "t1", "kind": "thumbnail", "path": "library/thumbnails/t1.png", "width": 768, "height": 432, "source": "roblox-top",
            "game": {"name": "Jogo Teste", "genre": "Obby"}, "metrics": {"playing": 100, "rank": 1}, "tier": "alto",
            "caption": "teste", "tags": ["a"], "notes": "", "added": "2026-12-18T00:00:00Z"}
    (refs / "index.jsonl").write_text(json.dumps(item, ensure_ascii=False) + "\n", encoding="utf-8")
    (refs / "library" / "thumbnails" / "t1.json").write_text(json.dumps(item), encoding="utf-8")
    (refs / "rules" / "ctr_alto.md").write_text("# regra\n", encoding="utf-8")
    av = refs / "knowledge" / "avatars"
    av.mkdir(parents=True)
    Image.new("RGB", (420, 420), "#C08040").save(av / "bacon-hair-boy.png")
    (av / "avatars.json").write_text(json.dumps({"items": [{"slug": "bacon-hair-boy", "name": "Bacon Hair (boy)", "prompt": "classic Bacon Hair avatar", "file": "bacon-hair-boy.png"}]}), encoding="utf-8")

    env = dict(os.environ, THUMBAI_APPDATA=str(tmp / "app"), THUMBAI_REFERENCES=str(refs), THUMBAI_HOME=str(tmp / "home"),
               PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen([sys.executable, str(APP / "app.py"), "--server-only", "--demo"], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        info = json.loads(proc.stdout.readline())
        base, token = f"http://127.0.0.1:{info['port']}", info["token"]
        print("servidor:", base)

        def call(method, params=None):
            req = urllib.request.Request(base + "/api/" + method, data=json.dumps(params or {}).encode(),
                                         headers={"X-Token": token, "Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read())["result"]

        events: queue.Queue = queue.Queue()

        def sse():
            with urllib.request.urlopen(base + "/api/events?t=" + token, timeout=120) as r:
                for raw in r:
                    line = raw.decode("utf-8").strip()
                    if line.startswith("data: "):
                        events.put(json.loads(line[6:]))

        threading.Thread(target=sse, daemon=True).start()
        time.sleep(0.4)

        # segurança
        try:
            urllib.request.urlopen(urllib.request.Request(base + "/api/status", data=b"{}", method="POST"), timeout=5)
            check(False, "API sem token recusada")
        except urllib.error.HTTPError as e:
            check(e.code == 403, "API sem token recusada (403)")

        st = call("status")
        check(st["mode"] == "demo", "status em modo demo")
        html = urllib.request.urlopen(base + "/index.html").read().decode("utf-8")
        check("core.js" in html, "index.html servido")
        js = urllib.request.urlopen(base + "/js/core.js")
        check("javascript" in js.headers.get("Content-Type", ""), "core.js com MIME de JavaScript")

        # upload
        buf = io.BytesIO()
        Image.new("RGB", (300, 300), "#AA3300").save(buf, "PNG")
        req = urllib.request.Request(base + "/api/upload", data=buf.getvalue(), headers={"X-Token": token, "X-Filename": "ref%20teste.png"}, method="POST")
        up = json.loads(urllib.request.urlopen(req).read())["result"]
        check(up["width"] == 300 and Path(up["path"]).exists(), "upload de referência")

        def wait_turn(tid, states=("done", "error", "cancelled"), timeout=90):
            seen = {"progress": 0, "preview": False, "delta": 0}
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    m = events.get(timeout=1)
                except queue.Empty:
                    continue
                if m.get("turn_id") == tid and m["type"] == "progress":
                    seen["progress"] += 1
                    seen["preview"] = seen["preview"] or bool(m.get("preview"))
                if m.get("turn_id") == tid and m["type"] == "delta":
                    seen["delta"] += 1
                if m["type"] == "turn" and m["turn"]["id"] == tid and m["turn"]["state"] in states:
                    return m["turn"], seen
            return None, seen

        # conversa completa (protocolo v2 do cérebro, modo demo)
        res = call("generate", {"session_id": None, "prompt": "Pet hatchery tycoon with Bacon Hair", "attachments": [up["id"]],
                                "params": {"mode": "thumbnail", "size": [1920, 1080], "effort": "low", "count": 2, "seed": 4242},
                                "place": {"place_id": 123, "name": "Jogo X", "genre": "Tycoon", "description": "d"}})
        sid, tid = res["session"]["id"], res["turn"]["id"]
        check(res["turn"]["state"] == "queued", "turno criado na fila")
        done, seen = wait_turn(tid)
        check(done and done["state"] == "done", "turno terminou (done)")
        check(seen["progress"] >= 8 and seen["preview"], "progresso e prévia da geração chegaram por SSE")
        check(seen["delta"] >= 10, "texto do assistente chegou aos poucos (message_delta)")
        kinds = [b.get("kind") for b in done["blocks"] if b["type"] == "activity"]
        check({"reading_references", "planning", "generating", "reviewing"} <= set(kinds), "atividades em ordem: " + ", ".join(kinds))
        check(any(b["type"] == "text" and "Bacon Hair" in b["text"] for b in done["blocks"]), "markdown do plano nos blocos")
        check(all(b.get("state") == "done" for b in done["blocks"] if b["type"] == "activity"), "atividades fechadas no fim")
        check(len(done["images"]) == 2 and done["seed"] == 4242, "2 imagens com a seed pedida")
        img = done["images"][0]
        check(img["width"] == 1920 and img["height"] == 1080 and img["id"], "imagem 1920x1080 com id")
        check(urllib.request.urlopen(base + img["url"]).read()[:4] == b"\x89PNG", "imagem servida em /f/")
        reqf = json.loads((tmp / "app" / "requests" / (tid + ".json")).read_text(encoding="utf-8"))
        check(reqf["version"] == 2 and reqf["place"] == "123" and reqf["place_info"]["name"] == "Jogo X" and reqf["effort"] == "low"
              and reqf["attachments"][0]["kind"] == "image" and reqf["mode"] == "thumbnail", "pedido no formato do thumbbrain gravado")
        check("demo-outputs" in img["path"], "demo não escreve em Outputs")

        # A/B + contexto de imagem + histórico
        res2 = call("generate", {"session_id": sid, "prompt": "muda o fundo", "context_image": img["id"],
                                 "params": {"mode": "thumbnail", "effort": "low", "count": 2, "ab_test": True}})
        t2, seen2 = wait_turn(res2["turn"]["id"])
        check(t2 and t2["state"] == "done" and [i["label"] for i in t2["images"]] == ["A", "B"] and t2["images"][1]["changes"], "A/B com rótulos e mudança")
        req2 = json.loads((tmp / "app" / "requests" / (t2["id"] + ".json")).read_text(encoding="utf-8"))
        check(req2["selected_image"] == img["id"] and req2["ab_test"] and req2["ab_count"] == 2 and len(req2["history"]) == 2
              and req2["history"][1]["images"][0]["id"] == img["id"], "imagem selecionada, A/B e histórico no pedido")
        check(any(b["type"] == "text" and "Editando" in b["text"] for b in t2["blocks"]), "resposta na língua do usuário (pt)")

        # .rbxl
        req = urllib.request.Request(base + "/api/upload", data=b"<roblox!" + b"\0" * 2048, headers={"X-Token": token, "X-Filename": "Egg%20Factory.rbxl"}, method="POST")
        rb = json.loads(urllib.request.urlopen(req).read())["result"]
        check(rb["kind"] == "place" and rb["size"] > 2000, "upload de .rbxl")
        res3 = call("generate", {"session_id": sid, "prompt": "icon", "attachments": [rb["id"]], "params": {"mode": "icon", "size": [512, 512], "effort": "low"}})
        t3, _ = wait_turn(res3["turn"]["id"])
        check(t3 and any(b.get("kind") == "analyzing_place" for b in t3["blocks"]) and t3["images"][0]["width"] == 512, "análise da place e ícone 512")
        req3 = json.loads((tmp / "app" / "requests" / (t3["id"] + ".json")).read_text(encoding="utf-8"))
        check(req3["attachments"][0]["kind"] == "rbxl", ".rbxl enviado como kind rbxl")

        # sessão, busca
        s = call("session_get", {"id": sid})
        check(len(s["turns"]) == 3 and s["place"]["name"] == "Jogo X", "sessão persistida com place")
        check([x["id"] for x in call("sessions_list", {"query": "bacon"})] == [sid], "busca no conteúdo das conversas")
        check(call("sessions_list", {"query": "zzzz-nada"}) == [], "busca sem resultado")

        # cancelamento
        res4 = call("generate", {"session_id": sid, "prompt": "longo", "params": {"effort": "xhigh"}})
        time.sleep(2.5)
        call("cancel", {"turn_id": res4["turn"]["id"]})
        t4, _ = wait_turn(res4["turn"]["id"], timeout=20)
        check(t4 and t4["state"] == "cancelled", "cancelamento durante o turno")

        # erro simulado
        res5 = call("generate", {"session_id": sid, "prompt": "teste #erro", "params": {"effort": "low"}})
        t5, _ = wait_turn(res5["turn"]["id"], timeout=30)
        check(t5 and t5["state"] == "error" and "memory" in t5["error"]["message"].lower(), "erro do cérebro traduzido (VRAM)")

        # salvar como sem janela nativa
        try:
            call("save_image_as", {"path": img["path"]})
            check(False, "salvar como sem janela pede fallback")
        except urllib.error.HTTPError as e:
            check(json.loads(e.read())["error"]["code"] == "no_dialog", "salvar como sem janela pede fallback (no_dialog)")

        # personagens
        chars = call("characters_list")
        check(len(chars) == 1 and chars[0]["name"] == "Bacon Hair (boy)", "personagens lidos de knowledge/avatars")
        ch = call("attach_character", {"id": chars[0]["id"]})
        check(ch["character"] == "Bacon Hair (boy)" and Path(ch["path"]).name == "bacon-hair-boy.png", "personagem anexado sem copiar")
        r6 = call("generate", {"session_id": sid, "prompt": "with @bacon", "attachments": [ch["id"]], "params": {"effort": "low"}})
        t6, _ = wait_turn(r6["turn"]["id"])
        req6 = json.loads((tmp / "app" / "requests" / (t6["id"] + ".json")).read_text(encoding="utf-8"))
        check(req6["attachments"][0]["role"] == "character" and req6["attachments"][0]["character"] == "Bacon Hair (boy)", "personagem vai no pedido do cérebro")

        # Estúdio
        lib = call("library_list")
        check(lib["root_exists"] and len([i for i in lib["items"] if i["kind"] != "character"]) == 1 and any(i["kind"] == "character" for i in lib["items"]), "biblioteca lida do index.jsonl (+ personagens)")
        thumb = urllib.request.urlopen(base + [i for i in lib["items"] if i["kind"] != "character"][0]["thumb_url"]).read()
        check(thumb[:2] == b"\xff\xd8", "miniatura JPEG da biblioteca")
        call("library_update", {"id": "t1", "tier": "baixo", "notes": "nota teste"})
        line = json.loads((refs / "index.jsonl").read_text(encoding="utf-8").splitlines()[0])
        meta = json.loads((refs / "library" / "thumbnails" / "t1.json").read_text(encoding="utf-8"))
        check(line["tier"] == "baixo" and meta["notes"] == "nota teste", "nível e nota gravados no index e no .json")
        r = call("rules_read", {"name": "ctr_alto.md"})
        check(r["text"].startswith("# regra"), "regra lida")
        call("rules_write", {"name": "ctr_alto.md", "text": "# nova\n"})
        check((refs / "rules" / "ctr_alto.md").read_text(encoding="utf-8") == "# nova\n", "regra salva")
        call("rules_write", {"name": "../../fora.md", "text": "x"})
        check(not (tmp / "fora.md").exists() and (refs / "rules" / "fora.md").exists(), "caminho com ../ fica dentro de rules")
        try:
            call("rules_read", {"name": "programa.exe"})
            check(False, "extensão de regra inválida recusada")
        except urllib.error.HTTPError as e:
            check(e.code == 400, "extensão de regra inválida recusada")
        added = call("inbox_add", {"items": [{"upload_id": up["id"], "name": "ref teste.png", "kind": "icon", "tier": "alto", "note": "boa"}]})
        inbox = list((refs / "inbox").iterdir())
        check(added["added"] == 1 and any(p.suffix == ".txt" for p in inbox) and any(p.suffix == ".png" for p in inbox), "inbox: imagem e nota .txt")

        job = call("train_dataset", {"kinds": ["thumbnail"], "tiers": ["alto", "user"]})["job"]
        fin = None
        deadline = time.time() + 30
        logs = 0
        while time.time() < deadline:
            try:
                m = events.get(timeout=1)
            except queue.Empty:
                continue
            if m["type"] == "train_log":
                logs += 1
            if m["type"] == "train" and m["job"]["id"] == job["id"] and m["job"]["state"] in ("done", "error"):
                fin = m["job"]
                break
        check(fin and fin["state"] == "done" and logs > 5, "dataset simulado com log ao vivo")

        # arquivos fora das pastas permitidas não são servidos
        import base64

        tok = base64.urlsafe_b64encode(b"C:/Windows/win.ini").decode().rstrip("=")
        try:
            urllib.request.urlopen(base + "/f/" + tok + "/win.ini")
            check(False, "arquivo fora das pastas permitidas recusado")
        except urllib.error.HTTPError as e:
            check(e.code == 404, "arquivo fora das pastas permitidas recusado")

        print(f"\n{ok_count} verificações passaram.")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
