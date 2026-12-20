"""Download small official renders of famous Roblox avatars and parts into knowledge\\avatars\\.

    python fetch_avatars.py

Only official items created by Roblox (bundles and assets), rendered by the public
thumbnails API at 420x420. Writes <slug>.png and avatars.json (what each image is and how
to describe the character in a prompt). Importable: fetch_avatars() -> list[dict].
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library as lib  # noqa: E402
import roblox_api as api  # noqa: E402

OUT_DIR = lib.REFERENCES_DIR / "knowledge" / "avatars"

# kind: bundle | asset. All created by Roblox (checked with catalog details on 2026-12-18).
ITEMS = [
    {"slug": "robloxian-2-0", "kind": "bundle", "id": 311, "name": "Robloxian 2.0",
     "role": "corpo padrão em blocos (R15) usado pelo Bacon Hair e pelo Noob modernos",
     "prompt": "default blocky Robloxian 2.0 body, cylindrical head, rectangular torso, block arms and legs"},
    {"slug": "man", "kind": "bundle", "id": 238, "name": "Man", "role": "avatar padrão masculino clássico",
     "prompt": "classic default Roblox male avatar"},
    {"slug": "woman", "kind": "bundle", "id": 239, "name": "Woman", "role": "avatar padrão feminino clássico",
     "prompt": "classic default Roblox female avatar"},
    {"slug": "john", "kind": "bundle", "id": 126, "name": "John", "role": "personagem oficial do Roblox (pacote inicial)",
     "prompt": "Roblox starter character John"},
    {"slug": "lin", "kind": "bundle", "id": 130, "name": "Lin", "role": "personagem oficial do Roblox (pacote inicial)",
     "prompt": "Roblox starter character Lin"},
    {"slug": "city-life-woman", "kind": "bundle", "id": 337, "name": "City Life Woman", "role": "corpo feminino estilizado oficial",
     "prompt": "Roblox City Life Woman body"},
    {"slug": "junkbot", "kind": "bundle", "id": 589, "name": "Junkbot", "role": "robô oficial do Roblox",
     "prompt": "Roblox Junkbot robot character"},
    {"slug": "classic-male-face", "kind": "bundle", "id": 959, "name": "Classic Male Face", "role": "cabeça dinâmica 'Classic Male Face' (sorriso de lado, sobrancelhas). Não é o rosto do Bacon Hair: ele usa o sorriso simples visto no render do Robloxian 2.0",
     "prompt": "Roblox dynamic head with a smirk"},
    {"slug": "pal-hair", "kind": "asset", "id": 63690008, "name": "Pal Hair",
     "role": "o cabelo do Bacon Hair (o nome vem da franja que parece bacon)",
     "prompt": "Roblox Pal Hair, brown chunky swept hair that looks like bacon strips"},
    {"slug": "bacon-shirt", "kind": "asset", "id": 144076358, "name": "Blue and Black Motorcycle Shirt",
     "role": "camisa do Bacon Hair (jaqueta preta aberta, camiseta azul com moto)",
     "prompt": "black open jacket over a blue t-shirt with a motorcycle print"},
    {"slug": "bacon-pants", "kind": "asset", "id": 144076760, "name": "Dark Green Jeans",
     "role": "calça do Bacon Hair", "prompt": "dark green jeans"},
]

# Characters that are a combination of parts or colours (no single official render exists).
CHARACTERS = [
    {"slug": "bacon-hair", "name": "Bacon Hair",
     "parts": ["robloxian-2-0", "pal-hair", "bacon-shirt", "bacon-pants"],
     "descricao": "O avatar padrão de quem acabou de criar a conta: cabelo Pal Hair castanho, jaqueta preta com camiseta azul, "
                  "calça jeans verde-escura, rosto sorridente clássico. Virou meme de 'jogador novo'. É o herói mais comum "
                  "das thumbnails de simulador.",
     "prompt": "Bacon Hair Roblox avatar: brown Pal Hair, black open jacket over a blue t-shirt, dark green jeans, "
               "classic smile decal face, blocky Robloxian body, simple block hands"},
    {"slug": "noob", "name": "Noob",
     "parts": [],
     "colors": {"head_and_arms": {"brickcolor": "Bright yellow", "rgb": [245, 205, 48]},
                "torso": {"brickcolor": "Bright blue", "rgb": [13, 105, 172]},
                "legs": {"brickcolor": "Br. yellowish green", "rgb": [164, 189, 71]}},
     "descricao": "O avatar clássico de 2006 a 2010: cabeça e braços amarelos, tronco azul, pernas verdes, sem cabelo, "
                  "rosto sorridente. Sinônimo de iniciante e de 'old Roblox'.",
     "prompt": "classic Roblox Noob avatar: bright yellow head and arms, bright blue torso, yellow-green legs, no hair, "
               "classic smile decal face, blocky body"},
    {"slug": "guest", "name": "Guest",
     "parts": [],
     "descricao": "Visitante sem conta (removido em 2017): boné preto com o logo antigo do Roblox, camiseta preta, calça cinza. "
                  "Usado em memes de nostalgia.",
     "prompt": "Roblox Guest avatar: black cap with an old R logo, black t-shirt, grey pants, blocky body"},
]


def fetch_avatars(log=print) -> list[dict]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bundle_ids = [i["id"] for i in ITEMS if i["kind"] == "bundle"]
    asset_ids = [i["id"] for i in ITEMS if i["kind"] == "asset"]
    urls: dict[tuple[str, int], str | None] = {}
    data = api.get_json("https://thumbnails.roblox.com/v1/bundles/thumbnails", {
        "bundleIds": ",".join(map(str, bundle_ids)), "size": "420x420", "format": "Png", "isCircular": "false"})
    for row in data.get("data", []):
        urls[("bundle", int(row["targetId"]))] = row.get("imageUrl") if row.get("state") == "Completed" else None
    data = api.get_json("https://thumbnails.roblox.com/v1/assets", {
        "assetIds": ",".join(map(str, asset_ids)), "size": "420x420", "format": "Png", "isCircular": "false"})
    for row in data.get("data", []):
        urls[("asset", int(row["targetId"]))] = row.get("imageUrl") if row.get("state") == "Completed" else None
    out = []
    for item in ITEMS:
        url = urls.get((item["kind"], item["id"]))
        entry = dict(item)
        entry["catalog_url"] = (f"https://www.roblox.com/bundles/{item['id']}" if item["kind"] == "bundle"
                                else f"https://www.roblox.com/catalog/{item['id']}")
        if url:
            api.download_file(url, OUT_DIR / f"{item['slug']}.png")
            entry["file"] = f"{item['slug']}.png"
        else:
            entry["file"] = None
            log(f"sem render: {item['name']}")
        out.append(entry)
    manifest = {"source": "thumbnails.roblox.com (itens oficiais criados pelo Roblox)", "collected_at": lib.today(),
                "items": out, "characters": CHARACTERS}
    old = OUT_DIR / "avatars.json"
    if old.exists():  # keep the Studio renders section (characters/), written by another step
        try:
            prev = json.loads(old.read_text(encoding="utf-8"))
            if "rendered_characters" in prev:
                manifest["rendered_characters"] = prev["rendered_characters"]
        except ValueError:
            pass
    (OUT_DIR / "avatars.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    for e in fetch_avatars():
        print(e["slug"], e["file"])
