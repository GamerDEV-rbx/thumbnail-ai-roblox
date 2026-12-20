"""Cérebro falso para o modo demo. Mesmo CLI e mesmos eventos do contrato v2 (thumbbrain):

    python -m thumbapp.mock_brain chat --request turno.json

Mostra o fluxo completo (ler referências, analisar a place, pesquisar, planejar, gerar, revisar) com
texto em markdown na língua do usuário (português ou inglês) e imagens de exemplo.
"#error" ou "#erro" na mensagem simula falta de VRAM, para testar o estado de erro.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

STEPS = {"low": 8, "medium": 14, "high": 20, "xhigh": 28}
PACE = {"low": 0.55, "medium": 0.8, "high": 1.0, "xhigh": 1.25}
PT = re.compile(r"[ãõçáéíóúâêô]|\b(que|uma|um|com|para|não|nao|jogo|quero|coloca|muda|faz|deixa|mais|fundo|imagem)\b", re.I)

TEXT = {
    "en": {
        "place": "Analyzing place {name}",
        "refs": "Reading {n} references",
        "web": "Searching the web: trending {genre} thumbnails",
        "plan": "Planning the thumbnail",
        "gen": "Generating {n} image{s}",
        "review": "Reviewing against CTR and AI-look rules",
        "intro_edit": "Editing **{label}** from the previous result. Same composition, only what you asked changes.\n\n",
        "intro": "Here's the plan for a {kind} that still reads at small size:\n\n",
        "plan_lines": ["- **Hero:** one big Roblox avatar (Bacon Hair) with a shocked face, filling the left third",
                       "- **3 things you do in the game:** {a1}, {a2}, {a3}",
                       "- **Text:** two words max, huge, white with a thick dark outline",
                       "- **Look:** blocky Roblox props and lighting, nothing realistic or glossy"],
        "ab": "\n\n**A/B test:** same seed and layout, one change per variant so the Roblox thumbnail test can tell them apart.",
        "outro": "\n\nDone. Click an image to keep editing it, or ask for more variations.",
        "outro_ab": "\n\nDone. Upload the variants to the Roblox thumbnail test and keep the winner.",
        "acts": ["hatching eggs", "upgrading the conveyor", "collecting cash"],
        "ab_changes": ["Original", "Warmer background", "Cooler background", "Higher contrast"],
        "game": "your game",
        "kind_t": "thumbnail", "kind_i": "icon",
    },
    "pt": {
        "place": "Analisando a place {name}",
        "refs": "Lendo {n} referências",
        "web": "Pesquisando na internet: thumbnails de {genre} em alta",
        "plan": "Planejando a thumbnail",
        "gen": "Gerando {n} {s}",
        "review": "Revisando com as regras de CTR e de visual de IA",
        "intro_edit": "Editando **{label}** do resultado anterior. Mesma composição, só muda o que você pediu.\n\n",
        "intro": "Plano para uma {kind} que continua legível pequena:\n\n",
        "plan_lines": ["- **Herói:** um avatar Roblox grande (Bacon Hair) com cara de susto, ocupando o terço esquerdo",
                       "- **3 coisas do jogo:** {a1}, {a2}, {a3}",
                       "- **Texto:** no máximo duas palavras, enormes, brancas com contorno escuro",
                       "- **Visual:** objetos e luz no estilo Roblox, nada realista ou brilhoso"],
        "ab": "\n\n**Teste A/B:** mesma seed e layout, uma mudança por variação para o teste de thumbnails do Roblox separar as duas.",
        "outro": "\n\nPronto. Clique numa imagem para continuar editando, ou peça mais variações.",
        "outro_ab": "\n\nPronto. Suba as variações no teste de thumbnails do Roblox e fique com a vencedora.",
        "acts": ["chocar ovos", "melhorar a esteira", "coletar dinheiro"],
        "ab_changes": ["Original", "Fundo mais quente", "Fundo mais frio", "Mais contraste"],
        "game": "seu jogo",
        "kind_t": "thumbnail", "kind_i": "ícone",
    },
}


def emit(**ev) -> None:
    sys.stdout.write(json.dumps(ev, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def stream(text: str, pace: float) -> None:
    for chunk in re.findall(r"\S+\s*|\s+", text):
        emit(type="message_delta", text=chunk)
        time.sleep(0.028 * pace)


def library_refs(mode: str, k: int, seed: int) -> list[str]:
    root = Path(os.environ.get("THUMBAI_REFERENCES") or "")
    sub = root / "library" / ("icons" if mode == "icon" else "thumbnails")
    if not sub.exists():
        return []
    pngs = sorted(sub.glob("*.png"))[:400]
    random.Random(seed).shuffle(pngs)
    return [str(p) for p in pngs[:k]]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="thumbapp.mock_brain")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("chat")
    c.add_argument("--request", required=True)
    a = ap.parse_args(argv)

    req = json.loads(Path(a.request).read_text(encoding="utf-8"))
    msg = req.get("message") or ""
    lang = "pt" if PT.search(msg) else "en"
    L = TEXT[lang]
    st = req.get("settings") or {}
    mode = req.get("mode") or st.get("mode", "thumbnail")
    w, h = req.get("size") or st.get("size") or [1920, 1080]
    effort = req.get("effort") or st.get("effort", "high")
    pace = PACE.get(effort, 1.0)
    count = int(req.get("count") or st.get("count") or 1)
    ab = bool(req.get("ab_test", st.get("ab_test")))
    if ab:
        count = int(req.get("ab_count") or max(2, count))
    ctx = req.get("context_image")
    seed = st.get("seed")
    if seed is None:
        seed = (ctx or {}).get("seed") if ctx else None
    if seed is None:
        seed = int(hashlib.sha1((msg + req.get("turn_id", "")).encode()).hexdigest()[:6], 16) % 99999
    place = req.get("place_info") or {}
    atts = req.get("attachments") or []
    genre = (place.get("genre") or "simulator").lower()

    from thumbapp import mockart

    out = Path(os.environ.get("THUMBAPP_DEMO_OUT") or Path.home() / "ThumbAI" / "app" / "demo-outputs") / datetime.now().strftime("%Y-%m-%d")
    stamp = datetime.now().strftime("%H%M%S")

    for f in [x for x in atts if x.get("kind") in ("rbxl", "place")]:
        emit(type="activity", kind="analyzing_place", message=L["place"].format(name=f.get("name") or "place"))
        time.sleep(1.4 * pace)
    if place.get("name") and not any(x.get("kind") in ("rbxl", "place") for x in atts):
        emit(type="activity", kind="analyzing_place", message=L["place"].format(name=place["name"]))
        time.sleep(0.7 * pace)

    user_imgs = [x["path"] for x in atts if x.get("kind", "image") == "image"]
    refs = user_imgs + library_refs(mode, 6 - min(len(user_imgs), 4), seed)
    if ctx:
        refs = [ctx["path"]] + refs
    emit(type="activity", kind="reading_references", message=L["refs"].format(n=max(1, len(refs))), images=refs[:6])
    time.sleep(1.5 * pace)

    if req.get("allow_web", st.get("web_search", True)) and (effort in ("high", "xhigh") or re.search(r"meme|trend|search|pesquis|tend", msg, re.I)):
        emit(type="activity", kind="searching_web", message=L["web"].format(genre=genre))
        time.sleep(1.3 * pace)

    emit(type="activity", kind="planning", message=L["plan"])
    kind = L["kind_i"] if mode == "icon" else L["kind_t"]
    a1, a2, a3 = L["acts"]
    plan = (L["intro_edit"].format(label=(ctx or {}).get("label") or ("image" if lang == "en" else "imagem")) if ctx else L["intro"].format(kind=kind))
    plan += "\n".join(x.format(a1=a1, a2=a2, a3=a3) for x in L["plan_lines"])
    if ab:
        plan += L["ab"]
    stream(plan, pace)

    if re.search(r"#err(or|o)\b", msg, re.I):
        time.sleep(0.4)
        sys.stderr.write("torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 1.20 GiB (demo)\n")
        sys.stderr.flush()
        emit(type="error", message="CUDA out of memory (demo)")
        return 1

    plural = ("" if count == 1 else "s") if lang == "en" else ("imagem" if count == 1 else "imagens")
    emit(type="activity", kind="generating", message=L["gen"].format(n=count, s=plural))
    emit(type="generation", event={"type": "status", "message": "Loading model (demo)"})
    time.sleep(0.6 * pace)
    total = STEPS.get(effort, 20)
    preview = out / f"preview-{stamp}-{seed}.jpg"
    for i in range(1, total + 1):
        if i == 2:
            mockart.save(seed, w, h, "", preview, small=True)
        emit(type="generation", event={"type": "progress", "step": i, "total": total, "preview": str(preview) if i >= 2 else None})
        time.sleep((0.1 + random.random() * 0.06) * pace)

    images = []
    for k in range(count):
        variant = k if ab else 0
        s_k = seed if ab else seed + k
        p = out / f"demo-{stamp}-{s_k}-{k}.png"
        mockart.save(s_k, w, h, f"demo  ·  {w}x{h}  ·  seed {s_k}", p, variant=variant)
        item = {"path": str(p), "seed": s_k,
                "prompt_used": f"Roblox {'game icon' if mode == 'icon' else 'game thumbnail 16:9'}, {msg or 'from the references'}. "
                               "Blocky Roblox avatars, one big subject, three game actions visible, bold two-word text, high contrast. (demo)"}
        if ab:
            item["label"] = "ABCD"[k]
            item["change"] = L["ab_changes"][k % 4]
        images.append(item)
    try:
        preview.unlink()
    except OSError:
        pass

    emit(type="activity", kind="reviewing", message=L["review"], images=[x["path"] for x in images])
    time.sleep(1.1 * pace)
    stream(L["outro_ab"] if ab else L["outro"], pace)
    emit(type="done", images=images, seed=seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
