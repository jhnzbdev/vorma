#!/usr/bin/env python3
"""
ph_get.py — fetch a Poly Haven (CC0) model and pack it into a forma-ready .glb

forma's load() reads .glb/.obj/.stl but Poly Haven ships .gltf + .bin + textures
as separate files. This packs them into ONE .glb that forma can load directly.

Usage:
    python ph_get.py Sofa_01                       # 2k textures, default out dir
    python ph_get.py GothicBed_01 --res 1k
    python ph_get.py --search sofas               # list furniture matching a term
    python ph_get.py --list furniture             # list a polyhaven category

Notes:
  - Poly Haven models are CC0: commercial use, no attribution.
  - forma keeps UVs + material name but DROPS textures on export, so the .glb
    here is geometry-only where it matters. Re-link textures in your renderer.
  - The mesh is an open shell (not watertight). load() it with strict=false.
"""
import json, os, struct, sys, urllib.request, argparse

API = "https://api.polyhaven.com"
UA = {"User-Agent": "forma-asset-fetch/1.0"}


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def _json(url: str):
    return json.loads(_get(url))


def search(term: str, t: str = "models"):
    assets = _json(f"{API}/assets?t={t}")
    hits = {k: v for k, v in assets.items()
            if term.lower() in k.lower() or term.lower() in (v.get("name") or "").lower()}
    for k, v in hits.items():
        print(f"  {k:28s} {v.get('name'):32s} polys={v.get('polycount')} cats={v.get('categories')}")
    print(f"{len(hits)} match(es)")
    return hits


def listing(cat: str, t: str = "models"):
    assets = _json(f"{API}/assets?t={t}&c={cat}")
    for k, v in assets.items():
        print(f"  {k:28s} {v.get('name'):32s} polys={v.get('polycount')}")
    print(f"{len(assets)} asset(s) in '{cat}'")


def build(asset: str, res: str, outdir: str, stem: str | None = None) -> str:
    files = _json(f"{API}/files/{asset}")
    if "gltf" not in files:
        raise SystemExit(f"{asset}: no glTF variant (has: {list(files)})")
    node = files["gltf"][res]["gltf"]
    gltf_url = node["url"]
    stem = stem or os.path.basename(gltf_url).rsplit(".", 1)[0]

    os.makedirs(outdir, exist_ok=True)
    gltf = json.loads(_get(gltf_url))
    print(f"[1/3] {asset} @ {res}: {len(gltf.get('meshes', []))} mesh(es), "
          f"{len(gltf.get('nodes', []))} node(s)")

    bin_blob = None
    for b in gltf.get("buffers", []):
        uri = b.get("uri")
        if not uri:
            continue
        target = uri
        if not os.path.isabs(uri):
            # buffer URIs are relative to the gltf's own directory
            src = gltf_url.rsplit("/", 1)[0] + "/" + uri
            target = os.path.join(outdir, os.path.basename(uri))
            try:
                open(target, "wb").write(_get(src))
            except Exception as e:
                raise SystemExit(f"buffer fetch failed {src}: {e}")
        b["uri"] = os.path.basename(target)
        if bin_blob is None:
            bin_blob = open(target, "rb").read()

    if bin_blob is None:
        raise SystemExit("no buffer in glTF — nothing to embed")

    # textures are dropped: forma ignores images and exports flat colours anyway.
    gltf.pop("images", None)
    gltf.pop("textures", None)
    gltf.pop("samplers", None)
    for m in gltf.get("materials", []):
        m.pop("normalTexture", None)
        m.pop("occlusionTexture", None)
        pbr = m.get("pbrMetallicRoughness", {})
        pbr.pop("baseColorTexture", None)
        pbr.pop("metallicRoughnessTexture", None)
        pbr.setdefault("baseColorFactor", [0.72, 0.72, 0.72, 1.0])
        m["pbrMetallicRoughness"] = pbr
    # KHR_materials_* pointing at dropped textures would break strict loaders
    ext = gltf.get("extensionsUsed")
    if ext:
        gltf["extensionsUsed"] = [e for e in ext if "texture" not in e.lower()] or None
        if not gltf["extensionsUsed"]:
            gltf.pop("extensionsUsed")

    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    bb = bin_blob + b"\x00" * ((4 - len(bin_blob) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(bb)
    out = struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(js), 0x4E4F534A) + js
    out += struct.pack("<II", len(bb), 0x004E4942) + bb

    dest = os.path.join(outdir, f"{stem}.glb")
    open(dest, "wb").write(out)
    print(f"[2/3] packed -> {dest} ({len(out):,} bytes)")

    for m in gltf.get("meshes", []):
        for p in m.get("primitives", []):
            a = gltf["accessors"][p["attributes"]["POSITION"]]
            mn, mx = a.get("min"), a.get("max")
            if mn and mx:
                size = [round(mx[i] - mn[i], 4) for i in range(3)]
                print(f"[3/3] bounds(m) size={size} verts={a['count']}")
                break
            break
        break
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("asset", nargs="?", help="Poly Haven asset id, e.g. Sofa_01")
    ap.add_argument("--res", default="2k", choices=["1k", "2k", "4k"])
    ap.add_argument("--out", default=".", help="output directory")
    ap.add_argument("--search", help="search asset names")
    ap.add_argument("--list", dest="cat", help="list a category, e.g. furniture")
    a = ap.parse_args()
    if a.search:
        return search(a.search)
    if a.cat:
        return listing(a.cat)
    if not a.asset:
        ap.error("give an asset id, or --search / --list")
    build(a.asset, a.res, a.out)


if __name__ == "__main__":
    main()
