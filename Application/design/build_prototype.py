"""Gera design/prototype/index.html: a interface real (ui/) num único arquivo, com o backend simulado.

    python design/build_prototype.py

Abra o arquivo gerado em qualquer navegador. ?app=studio abre o Estúdio. O botão "Prototype" no canto
troca os cenários (IA ausente, pronta, modelo ausente, próxima geração falha).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "ui"
OUT = Path(__file__).resolve().parent / "prototype" / "index.html"


def main() -> None:
    html = (UI / "index.html").read_text(encoding="utf-8")
    css = (UI / "css" / "app.css").read_text(encoding="utf-8")
    strings = json.loads((UI / "strings.en.json").read_text(encoding="utf-8"))
    scripts = re.findall(r'<script src="([^"]+)"></script>', html)
    js = "\n".join((UI / s).read_text(encoding="utf-8") for s in scripts)
    head = ("<script>window.__FORCE_MOCK__ = true; window.__PROTOTYPE__ = true; window.__STRINGS__ = "
            + json.dumps(strings, ensure_ascii=False) + ";</script>")
    html = html.replace('<link rel="stylesheet" href="css/app.css">', "<style>\n" + css + "\n</style>\n" + head)
    html = re.sub(r"<!-- build:scripts -->.*?<!-- /build:scripts -->", lambda m: "<script>\n" + js.replace("</script", "<\\/script") + "\n</script>", html, flags=re.S)
    html = html.replace("<title>Thumbnail AI</title>", "<title>Thumbnail AI (prototype)</title>")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"{OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
