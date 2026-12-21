"""Resolve the $PLACEHOLDER paths stored in scenes/ to this machine's directories.

The scenes keep no machine paths: an asset is "$ASSETS/sofa_packed.glb", a texture
"$TEX/wall_diff_2k.jpg", the house shell "$SHELL/house.glb". This rewrites them from
config.py (or its environment variables) into a scene vork can load:

    python scripts/resolve_scene.py scenes/scn_kitchen.json -o output/scn_kitchen.json
    VORMA_TEX="assets/tex:assets/kitchen-tex" python scripts/resolve_scene.py ...

A $TEX entry may name several directories (os.pathsep between them): the first one that
actually holds the file wins, so textures from different downloads can live apart.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402

PLACES = {"ASSETS": [config.ASSETS], "TEX": config.TEX, "SHELL": [config.SHELL], "SCENES": [config.SCENES]}


def resolve(s, missing):
    for name, dirs in PLACES.items():
        key = "$" + name
        if key not in s:
            continue
        rest = s.split(key, 1)[1].lstrip("/\\").replace("/", os.sep)
        for d in dirs:
            if os.path.exists(os.path.join(d, rest)):
                return s.replace(key, d, 1)
        missing.append(s)
        return s.replace(key, dirs[0], 1)
    return s


def walk(o, missing):
    if isinstance(o, dict):
        return {k: walk(v, missing) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, missing) for v in o]
    if isinstance(o, str):
        return resolve(o, missing)
    return o


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("-o", "--out", help="output scene (default: the same path with .resolved.json)")
    a = ap.parse_args()
    out = a.out or os.path.splitext(a.scene)[0] + ".resolved.json"
    missing = []
    d = walk(json.load(open(a.scene, encoding="utf-8")), missing)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump(d, open(out, "w", encoding="utf-8"), indent=1)
    print(f"WROTE {out}")
    if missing:
        print(f"WARNING: {len(missing)} path(s) not found in any configured dir, kept the first candidate:")
        for m in missing[:5]:
            print("  ", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
