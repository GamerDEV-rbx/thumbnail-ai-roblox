"""Creates the tiny synthetic References fixture used to test build-dataset.

    python make_fixture.py

Writes fixtures/References/index.jsonl and small PNGs. It covers: user references,
high tier, an excluded image, the low-CTR contrast set, a duplicate and a missing file.
"""

import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent / "References"


def img(path: Path, size, color, accent):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", size, color)
    d = ImageDraw.Draw(im)
    w, h = size
    d.rectangle([w * 0.1, h * 0.3, w * 0.4, h * 0.9], fill=accent)
    d.ellipse([w * 0.55, h * 0.2, w * 0.9, h * 0.6], fill=(255, 220, 60))
    im.save(path)


def rec(id_, kind, path, size, source, tier, caption, **extra):
    r = {"id": id_, "kind": kind, "path": path, "width": size[0], "height": size[1], "source": source,
         "game": {"name": "Fixture Game", "universe_id": 0, "place_id": 0, "genre": "Simulation"},
         "metrics": {"playing": None, "visits": None, "rank": None, "collected_at": "2026-12-18"},
         "tier": tier, "caption": caption, "tags": ["teste"], "notes": "", "added": "2026-12-18T00:00:00Z"}
    r.update(extra)
    return r


def main():
    T, I = (768, 432), (512, 512)
    records = []
    img(ROOT / "library/thumbnails/fx-top-1.png", T, (90, 170, 250), (240, 90, 40))
    records.append(rec("fx-top-1", "thumbnail", "library/thumbnails/fx-top-1.png", T, "roblox-top", "alto",
                       "Roblox game thumbnail: a huge orange avatar on the left swings a hammer at a giant golden egg on the right, blue sky.",
                       metrics={"playing": 50000, "visits": 1000000, "rank": 3, "collected_at": "2026-12-18"}))
    img(ROOT / "library/thumbnails/fx-user-1.png", T, (60, 200, 220), (250, 60, 60))
    records.append(rec("fx-user-1", "thumbnail", "library/thumbnails/fx-user-1.png", T, "user", "user",
                       "A red Roblox drift rings a glowing upgrade pad while coins fly out, bright teal background."))
    img(ROOT / "library/icons/fx-icon-1.png", I, (40, 120, 255), (255, 150, 30))
    records.append(rec("fx-icon-1", "icon", "library/icons/fx-icon-1.png", I, "roblox-top", "alto",
                       "Roblox game icon (square): close-up of a shocked Roblox avatar holding a golden egg, blue background.",
                       metrics={"playing": 30000, "visits": 500000, "rank": 7, "collected_at": "2026-12-18"}))
    img(ROOT / "library/icons/fx-icon-excluded.png", I, (20, 20, 20), (255, 255, 255))
    records.append(rec("fx-icon-excluded", "icon", "library/icons/fx-icon-excluded.png", I, "roblox-top", "alto",
                       "Icon covered by a 24 HOURS countdown.", exclude_from_training=True,
                       exclude_reason="contador de atualização"))
    img(ROOT / "library/thumbnails/fx-low-1.png", T, (120, 120, 120), (90, 90, 90))
    records.append(rec("fx-low-1", "thumbnail", "library/thumbnails/fx-low-1.png", T, "roblox-low", "baixo",
                       "Dull grey screenshot with tiny characters."))
    records.append(rec("fx-top-1-dup", "thumbnail", "library/thumbnails/fx-top-1.png", T, "roblox-top", "alto",
                       "Duplicate of fx-top-1."))
    records.append(rec("fx-missing", "thumbnail", "library/thumbnails/does-not-exist.png", T, "roblox-top", "alto",
                       "Missing file."))
    img(ROOT / "library/thumbnails/fx-medio-1.png", T, (200, 200, 90), (30, 30, 200))
    records.append(rec("fx-medio-1", "thumbnail", "library/thumbnails/fx-medio-1.png", T, "roblox-top", "medio",
                       "Medium tier thumbnail."))
    C = (512, 768)
    img(ROOT / "knowledge/avatars/characters/bacon-hair-boy/front.png", C, (230, 230, 230), (30, 30, 30))
    records.append(rec("fx-char-bacon", "character", "knowledge/avatars/characters/bacon-hair-boy/front.png", C, "roblox-official",
                       "ref", "Full-body render of the Bacon Hair Roblox avatar on a plain light background."))
    with open(ROOT / "index.jsonl", "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(records)} registros em {ROOT / 'index.jsonl'}")


if __name__ == "__main__":
    main()
