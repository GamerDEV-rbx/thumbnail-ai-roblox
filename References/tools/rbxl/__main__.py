import argparse
import json
import sys

from . import RbxlError, analyze_place


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m rbxl", description="Analisa um .rbxl/.rbxlx e gera game_brief.json.")
    p.add_argument("place", help="arquivo .rbxl, .rbxm, .rbxlx ou .rbxmx (só leitura)")
    p.add_argument("out_dir", help="pasta onde salvar game_brief.json, place_extract.json e scripts\\")
    p.add_argument("--thumbs", action="store_true", help="baixa as imagens públicas dos meshes mais usados")
    a = p.parse_args(argv)
    try:
        brief = analyze_place(a.place, a.out_dir, fetch_thumbnails=a.thumbs)
    except (RbxlError, OSError) as exc:
        print(json.dumps({"type": "error", "message": str(exc)}, ensure_ascii=False))
        return 1
    summary = {"type": "done", "out_dir": a.out_dir, "instances": brief["instance_count"],
               "scripts": brief["script_count"], "top_mechanics": [m["name"] for m in brief["mechanics"][:8]],
               "leaderstats": brief["leaderstats"], "collections": [c["path"] for c in brief["content_collections"][:8]]}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
