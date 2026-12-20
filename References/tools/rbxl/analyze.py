"""Turn a parsed place into material for the thumbnail brain (game_brief.json).

analyze_place(path, out_dir, fetch_thumbnails=False) -> dict (the brief)

Writes to out_dir:
    game_brief.json     compact summary: mechanics evidence, player actions, currencies, collections
                        (pets/eggs/cars...), UI texts, palette, meshes, ranked script excerpts
    place_extract.json  raw extraction: service tree, every UI text, models, meshes, all scripts metadata
    scripts\\           source of every non-library script (.lua), for the LLM to read
    asset_thumbnails\\  (optional) public renders of the most used meshes/models
The mechanics/loop summary itself is written by Model\\brain (thumbbrain) from this material.
"""

from __future__ import annotations

import colorsys
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .reader import Instance, Place, read_place

SCRIPT_CLASSES = {"Script", "LocalScript", "ModuleScript"}
TEXT_CLASSES = {"TextLabel", "TextButton", "TextBox"}
PART_CLASSES = {"Part", "MeshPart", "WedgePart", "CornerWedgePart", "TrussPart", "UnionOperation", "Seat",
                "VehicleSeat", "SpawnLocation", "PartOperation", "IntersectOperation", "NegateOperation"}
REMOTE_CLASSES = {"RemoteEvent", "RemoteFunction", "UnreliableRemoteEvent"}
GENERIC_NAMES = {"model", "part", "meshpart", "union", "folder", "handle", "wedge", "decal", "texture",
                 "attachment", "weld", "motor6d", "humanoid", "script", "localscript", "modulescript", "frame",
                 "textlabel", "textbutton", "imagelabel", "imagebutton", "uicorner", "uistroke", "uigradient",
                 "camera", "terrain", "baseplate", "spawnlocation", "hitbox", "root", "primary", "body", "base"}
VENDOR_NAMES = re.compile(
    r"(?i)^(knit|promise|signal|goodsignal|fastsignal|trove|janitor|maid|profileservice|profilestore|replicaservice|"
    r"replica|topbarplus|icon|roact|roact-?rodux|rodux|fusion|react|reactroblox|cmdr|zone|zoneplus|spring|tableutil|"
    r"fastcast|partcache|bytenet|red|warp|datastore2|lapis|iris|t|typecheck|ratelimit|loader|comm|timer|option|"
    r"streamable|component|input|enumlist|symbol|concur|ser|sequent|quaternion|bezier|tween|easing|spr|"
    r"abbreviations?|numberformat|format|util|utils|utilities|lib|library|logger|debug)$")
VENDOR_PATH = re.compile(r"(?i)(\.packages\.|\._index\.|\.vendor\.|\.libraries\.|\.lib\.|\.shared\.packages|node_modules|wally)")
CORE_IGNORE = re.compile(r"(?i)^(PlayerModule|CameraModule|ControlModule|ChatScript|BubbleChat|RbxCharacterSounds|"
                         r"Animate|Health|ChatServiceRunner|ChatMain|ClientChatModules|ChatModules)$")

MECHANICS = {
    "ovos e chocar (eggs/hatch)": r"\b(eggs?|hatch\w*|incubat\w*)\b",
    "pets": r"\b(pets?|companions?|equippet\w*)\b",
    "rebirth": r"\brebirth\w*",
    "upgrades": r"\bupgrades?\b",
    "moeda (cash/coins/gems)": r"\b(cash|coins?|money|gems?|diamonds?|tokens?|bucks)\b",
    "fábrica / esteira / dropper": r"\b(conveyors?|droppers?|factory|factories|machines?|collectors?|production)\b",
    "tycoon / plot / base": r"\b(tycoon|plots?|claim\w*)\b",
    "veículos": r"\b(vehicles?|cars?|drive|driving|driver|vehicleseat|kart|bikes?|scooters?|motorcycle)\b",
    "corrida / pista": r"\b(race|racing|laps?|track|drift\w*|finish)\b",
    "obby / checkpoints": r"\b(obby|checkpoints?|killbrick|stages?)\b",
    "combate": r"\b(damage|takedamage|weapons?|swords?|guns?|shoot\w*|attack\w*|kills?)\b",
    "vender": r"\b(sell\w*|merchant)\b",
    "loja": r"\b(shop|store|purchase\w*)\b",
    "robux (gamepass/produtos)": r"(gamepass\w*|developerproduct|promptproductpurchase|promptgamepasspurchase|processreceipt|\brobux\b)",
    "troca (trade)": r"\btrad(e|es|ing)\b",
    "sorte / raridade / RNG": r"\b(luck|lucky|rng|rarity|rarities|chance|rolls?|secret|legendary|mythic)\b",
    "missões": r"\b(quests?|missions?|objectives?)\b",
    "recompensas diárias / roleta": r"\b(daily|streak|spin|wheel ?spin|rewards?)\b",
    "leaderboard": r"\b(leaderboard\w*|leaderstats|globalleaderboard)\b",
    "offline / idle": r"\b(offline|idle|afk)\b",
    "mineração": r"\b(mine|mining|ores?|pickaxe|dig\w*)\b",
    "fazenda / plantar": r"\b(farm\w*|crops?|seeds?|plants?|harvest\w*|grow\w*)\b",
    "pesca": r"\b(fish\w*|rods?|bait|catch\w*)\b",
    "construção / colocar": r"\b(placement|place[a-z]*|blueprint|build\w*)\b",
    "velocidade / passos (+1)": r"(\bwalkspeed\b|\bspeed\b|\bsteps?\b|\+1\b)",
    "rodadas / times": r"\b(rounds?|intermission|lobby|matchmaking|teams?)\b",
}
_MECH_RE = {k: re.compile(v, re.I) for k, v in MECHANICS.items()}
_FUNC_RE = re.compile(r"function\s+([\w\.:]+)\s*\(")
_REMOTE_USE = re.compile(r"(FireServer|OnServerEvent|FireClient|OnClientEvent|InvokeServer|OnServerInvoke|FireAllClients)")
_LEADERSTAT_RE = re.compile(r"leaderstats", re.I)
_NAME_ASSIGN = re.compile(r"\.Name\s*=\s*[\"']([^\"']{1,30})[\"']")
_ASSET_ID = re.compile(r"(\d{5,})")
_MARKET_ID = re.compile(r"(?:PromptGamePassPurchase|PromptProductPurchase|UserOwnsGamePassAsync)\s*\([^,\)]*,\s*(\d{5,})")

MATERIALS = {256: "Plastic", 272: "SmoothPlastic", 288: "Neon", 512: "Wood", 528: "WoodPlanks", 784: "Marble",
             800: "Slate", 816: "Concrete", 832: "Granite", 848: "Brick", 864: "Pebble", 880: "Cobblestone",
             896: "Rock", 1040: "CorrodedMetal", 1056: "DiamondPlate", 1072: "Foil", 1088: "Metal", 1280: "Grass",
             1296: "Sand", 1312: "Fabric", 1328: "Snow", 1536: "Ice", 1552: "Glacier", 1568: "Glass", 1584: "ForceField"}


# --------------------------------------------------------------------------- helpers

def _color_name(rgb) -> str:
    r, g, b = (c / 255 for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if v < 0.18:
        return "preto"
    if s < 0.15:
        return "branco" if v > 0.85 else ("cinza claro" if v > 0.6 else "cinza")
    deg = h * 360
    if 15 <= deg < 45 and v < 0.6:
        return "marrom"
    for upper, name in ((15, "vermelho"), (40, "laranja"), (65, "amarelo"), (95, "verde-lima"), (150, "verde"),
                        (190, "ciano"), (250, "azul"), (285, "roxo"), (330, "rosa"), (361, "vermelho")):
        if deg < upper:
            return name
    return "vermelho"


def _quant(rgb, step=24):
    return tuple(min(255, int(c / step) * step + step // 2) for c in rgb)


def _service_of(inst: Instance) -> str:
    node = inst
    while node.parent is not None:
        node = node.parent
    return node.name


def _is_vendor(inst: Instance, path: str) -> bool:
    return bool(VENDOR_NAMES.match(inst.name) or VENDOR_PATH.search(path) or CORE_IGNORE.match(inst.name))


def _safe(name: str) -> str:
    return re.sub(r"[^\w\-\.]+", "_", name)[:150]


def _excerpt(source: str, max_lines: int = 45) -> str:
    lines = source.splitlines()
    if len(lines) <= max_lines:
        return source.strip()
    best, best_i = -1, 0
    for i in range(0, max(1, len(lines) - max_lines), 5):
        window = "\n".join(lines[i:i + max_lines])
        score = sum(len(r.findall(window)) for r in _MECH_RE.values()) + 3 * len(_REMOTE_USE.findall(window))
        if score > best:
            best, best_i = score, i
    return "\n".join(lines[best_i:best_i + max_lines]).strip()


def _tree(inst: Instance, depth: int, max_children: int = 40) -> dict:
    node = {"name": inst.name, "class": inst.class_name}
    kids = inst.children
    if kids:
        node["descendants"] = sum(1 for _ in inst.descendants())
        if depth > 0:
            groups = Counter((k.name, k.class_name) for k in kids)
            shown = []
            seen = set()
            for k in kids:
                key = (k.name, k.class_name)
                if key in seen:
                    continue
                seen.add(key)
                child = _tree(k, depth - 1, max_children)
                if groups[key] > 1:
                    child["copies"] = groups[key]
                shown.append(child)
                if len(shown) >= max_children:
                    break
            node["children"] = shown
            if len(seen) < len(groups):
                node["more_children"] = len(groups) - len(seen)
    return node


# --------------------------------------------------------------------------- main

def analyze_place(path: str | Path, out_dir: str | Path, *, fetch_thumbnails: bool = False,
                  max_thumbnails: int = 12, write_scripts: bool = True) -> dict:
    """Analyse a .rbxl/.rbxlx place file and write game_brief.json (+ raw extraction) to out_dir."""
    path = Path(path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    place: Place = read_place(path)
    insts = list(place.all())
    services = {r.name: sum(1 for _ in r.descendants()) for r in place.roots}

    # ---- scripts
    scripts = []
    for inst in insts:
        if inst.class_name not in SCRIPT_CLASSES:
            continue
        src = inst.props.get("Source")
        if not isinstance(src, str):
            continue
        p = inst.path()
        vendor = _is_vendor(inst, p)
        hits = {k: len(r.findall(src)) for k, r in _MECH_RE.items()}
        hits = {k: v for k, v in hits.items() if v}
        remote_uses = len(_REMOTE_USE.findall(src))
        score = sum(min(v, 15) for v in hits.values()) + 3 * min(remote_uses, 10)
        score += 5 if _LEADERSTAT_RE.search(src) else 0
        if vendor:
            score = round(score * 0.1, 1)
        scripts.append({"path": p, "class": inst.class_name, "service": _service_of(inst), "lines": src.count("\n") + 1,
                        "chars": len(src), "vendor": vendor, "score": score, "mechanics": sorted(hits, key=lambda k: -hits[k])[:6],
                        "functions": list(dict.fromkeys(_FUNC_RE.findall(src)))[:25], "_src": src, "_inst": inst})

    # ---- names, UI, remotes
    name_counter = Counter(i.name for i in insts if i.name.lower() not in GENERIC_NAMES)
    remotes = sorted({i.name for i in insts if i.class_name in REMOTE_CLASSES})
    screens = sorted({i.name for i in insts if i.class_name == "ScreenGui"})
    texts = Counter()
    buttons = Counter()
    for i in insts:
        if i.class_name in TEXT_CLASSES:
            t = i.props.get("Text")
            if isinstance(t, str):
                t = re.sub(r"<[^>]+>", "", t)
                t = re.sub(r"[\ue000-\uf8ff]", "", t).strip()  # icon-font glyphs
                if t.startswith("@"):
                    continue  # usernames in leaderboard templates: personal data, not game content
                if t and not re.fullmatch(r"[\d\s\.,:$%/x+\-]*|label|textlabel|button|textbutton|text|\.\.\.", t, re.I):
                    texts[t] += 1
                    if i.class_name == "TextButton":
                        buttons[t] += 1
        if i.class_name in ("ImageButton", "TextButton") and i.name.lower() not in GENERIC_NAMES:
            buttons[f"[{i.name}]"] += 1

    # ---- mechanics evidence
    mech = []
    all_names = " ".join(name_counter.keys())
    all_ui = " ".join(texts.keys()) + " " + " ".join(buttons.keys())
    for key, rx in _MECH_RE.items():
        in_scripts = sum(1 for s in scripts if not s["vendor"] and key in s["mechanics"])
        in_names = len(rx.findall(all_names))
        in_ui = len(rx.findall(all_ui))
        score = in_scripts * 2 + in_names + in_ui * 3
        if score:
            examples = sorted({n for n in name_counter if rx.search(n)}, key=lambda n: -name_counter[n])[:8]
            ui_ex = sorted({t for t in list(texts) + list(buttons) if rx.search(t)}, key=len)[:6]
            mech.append({"name": key, "score": score, "evidence": {"scripts": in_scripts, "names": in_names, "ui": in_ui},
                         "examples": examples, "ui_examples": ui_ex})
    mech.sort(key=lambda m: -m["score"])

    # ---- leaderstats / currencies / marketplace ids
    stats = Counter()
    market_ids = set()
    for s in scripts:
        if s["vendor"]:
            continue
        src = s["_src"]
        for m in _LEADERSTAT_RE.finditer(src):
            for n in _NAME_ASSIGN.findall(src[m.end():m.end() + 1500]):
                stats[n] += 1
        market_ids.update(_MARKET_ID.findall(src))
    for i in insts:
        if i.name.lower() == "leaderstats":
            for c in i.children:
                stats[c.name] += 3

    # ---- content collections (folders full of models: pets, eggs, cars...)
    collections = []
    for i in insts:
        if i.class_name not in ("Folder", "Model", "Configuration") or len(i.children) < 4:
            continue
        models = [c for c in i.children if c.class_name in ("Model", "MeshPart", "Part", "Tool", "Folder", "Accessory")]
        names = [c.name for c in models if c.name.lower() not in GENERIC_NAMES]
        distinct = list(dict.fromkeys(names))
        if len(distinct) >= 4 and len(distinct) >= 0.5 * len(models):
            collections.append({"path": i.path(), "count": len(distinct), "examples": distinct[:15]})
    collections.sort(key=lambda c: -c["count"])
    collections = collections[:25]

    # ---- workspace palette and materials (weighted by surface area)
    color_area = Counter()
    mat_area = Counter()
    for i in insts:
        if i.class_name not in PART_CLASSES or _service_of(i) != "Workspace":
            continue
        if isinstance(i.props.get("Transparency"), float) and i.props["Transparency"] >= 0.9:
            continue
        size = i.props.get("size") or i.props.get("Size")
        if isinstance(size, tuple) and len(size) == 3:
            x, y, z = (abs(v) for v in size)
            area = 2 * (x * y + y * z + x * z)
        else:
            area = 1.0
        area = min(area, 5000.0)  # one giant baseplate must not hide everything else
        col = i.props.get("Color3uint8") or i.props.get("Color")
        if isinstance(col, tuple):
            color_area[_quant(col)] += area
        mat = i.props.get("Material")
        if isinstance(mat, int):
            mat_area[MATERIALS.get(mat, f"Material{mat}")] += area
    total_c = sum(color_area.values()) or 1
    palette = [{"rgb": list(c), "hex": "#%02X%02X%02X" % c, "name": _color_name(c), "share": round(a / total_c, 3)}
               for c, a in color_area.most_common(10)]
    total_m = sum(mat_area.values()) or 1
    materials = [{"material": m, "share": round(a / total_m, 3)} for m, a in mat_area.most_common(8)]

    # ---- meshes
    mesh_counter = Counter()
    mesh_examples = defaultdict(list)
    for i in insts:
        for prop in ("MeshContent", "MeshId", "MeshID"):
            v = i.props.get(prop)
            if isinstance(v, str) and v:
                m = _ASSET_ID.search(v)
                if m:
                    mesh_counter[m.group(1)] += 1
                    owner = i.parent.name if i.parent is not None and i.name.lower() in GENERIC_NAMES else i.name
                    if owner not in mesh_examples[m.group(1)] and len(mesh_examples[m.group(1)]) < 4:
                        mesh_examples[m.group(1)].append(owner)
                break
    meshes = [{"asset_id": a, "count": n, "examples": mesh_examples[a]} for a, n in mesh_counter.most_common(30)]

    # ---- ranked scripts
    ranked = sorted((s for s in scripts if not s["vendor"]), key=lambda s: -s["score"])
    scripts_ranked = [{k: s[k] for k in ("path", "class", "service", "lines", "score", "mechanics", "functions")}
                      | {"excerpt": _excerpt(s["_src"])} for s in ranked[:25]]

    # ---- optional public thumbnails of the most used meshes
    thumbs = {}
    if fetch_thumbnails and meshes:
        try:
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
            import roblox_api as api
            ids = [m["asset_id"] for m in meshes[:max_thumbnails]]
            data = api.get_json("https://thumbnails.roblox.com/v1/assets",
                                {"assetIds": ",".join(ids), "size": "420x420", "format": "Png", "isCircular": "false"})
            tdir = out / "asset_thumbnails"
            for row in data.get("data", []):
                if row.get("state") == "Completed" and row.get("imageUrl"):
                    dest = tdir / f"{row['targetId']}.png"
                    api.download_file(row["imageUrl"], dest)
                    thumbs[str(row["targetId"])] = str(dest)
                else:
                    thumbs[str(row["targetId"])] = None
        except Exception as exc:  # network problems must not break the analysis
            thumbs = {"error": str(exc)}

    # ---- player actions: what a player does (UI buttons + remotes), the raw material for "3 things"
    actions = [b for b, _ in buttons.most_common(40)]
    actions += [f"remote:{r}" for r in remotes[:40]]

    brief = {
        "source_file": str(path),
        "format": place.format,
        "analyzed_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "name_guess": re.sub(r"[_\-]+", " ", path.stem).strip(),
        "instance_count": len(insts),
        "script_count": {"total": len(scripts), "game": sum(1 for s in scripts if not s["vendor"]),
                         "library_or_core": sum(1 for s in scripts if s["vendor"])},
        "services": {k: v for k, v in sorted(services.items(), key=lambda kv: -kv[1]) if v},
        "class_counts_top": Counter(i.class_name for i in insts).most_common(25),
        "mechanics": mech,
        "player_actions": actions,
        "leaderstats": [n for n, _ in stats.most_common(14) if n.lower() != "leaderstats"][:12],
        "remotes": remotes,
        "marketplace_ids": sorted(market_ids)[:40],
        "content_collections": collections,
        "ui": {"screens": screens, "buttons": [b for b, _ in buttons.most_common(40)],
               "texts_top": [t for t, _ in texts.most_common(60)]},
        "models_top": [n for n, _ in name_counter.most_common(60)],
        "palette": {"workspace_by_area": palette, "materials": materials},
        "meshes_top": meshes,
        "scripts_ranked": scripts_ranked,
        "asset_thumbnails": thumbs,
        "warnings": place.warnings[:20],
        "notes": "Material para o cérebro (Model\\brain). O resumo do loop e das mecânicas é feito lá, a partir daqui.",
    }

    extract = {
        "source_file": str(path),
        "meta": {k: v for k, v in place.meta.items() if k != "_class_assets"},
        "class_assets": place.meta.get("_class_assets", {}),
        "tree": [_tree(r, 3) for r in place.roots if sum(1 for _ in r.descendants())],
        "ui_texts": texts.most_common(),
        "buttons": buttons.most_common(),
        "names": name_counter.most_common(400),
        "scripts": [{k: s[k] for k in ("path", "class", "service", "lines", "chars", "vendor", "score", "mechanics")}
                    for s in sorted(scripts, key=lambda s: -s["score"])],
        "meshes": [{"asset_id": a, "count": n, "examples": mesh_examples[a]} for a, n in mesh_counter.most_common()],
    }

    (out / "game_brief.json").write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "place_extract.json").write_text(json.dumps(extract, ensure_ascii=False, indent=1), encoding="utf-8")
    if write_scripts:
        sdir = out / "scripts"
        sdir.mkdir(exist_ok=True)
        used = set()
        for s in scripts:
            if s["vendor"]:
                continue
            fname = _safe(s["path"]) + ".lua"
            while fname in used:
                fname = fname[:-4] + "_.lua"
            used.add(fname)
            (sdir / fname).write_text(f"-- {s['path']} ({s['class']})\n" + s["_src"], encoding="utf-8")
    return brief
