"""Download a Poly Haven model at 1k and pack gltf+bin+textures into ONE self-contained .glb.

Vork (and forma) both want a single file. Poly Haven ships a gltf that references
Sofa_01.bin and textures/*.jpg; this inlines the bin into a BIN chunk and embeds
the images as bufferViews so nothing external is needed.
"""
import json, os, struct, sys, urllib.request, base64

UA = {"User-Agent": "forma-asset-fetch/1.0"}
API = "https://api.polyhaven.com"

def get(url, timeout=180):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()

def main(slug, outdir, res="1k"):
    os.makedirs(outdir, exist_ok=True)
    d = json.loads(get(f"{API}/files/{slug}"))
    node = d["gltf"][res]["gltf"]          # {include: {...}, url: ...}
    inc = node["include"]
    gltf_url = node["url"]

    # download gltf json first
    gj = json.loads(get(gltf_url))
    print("gltf buffers:", gj.get("buffers"))
    print("gltf images:", [i.get("uri") for i in gj.get("images", [])])

    # fetch every include (bin + textures), keeping the relative path
    blobs = {}
    for rel, meta in inc.items():
        data = get(meta["url"])
        blobs[rel] = data
        print("got", rel, len(data))

    # bin chunk: inline buffers[0]
    bin_name = gj["buffers"][0]["uri"]
    binbytes = blobs[bin_name]
    gj["buffers"][0] = {"byteLength": len(binbytes)}

    # pad BIN chunk to 4 bytes
    while len(binbytes) % 4:
        binbytes += b"\x00"

    # embed images into the same buffer
    views = gj.setdefault("bufferViews", [])
    for img in gj.get("images", []):
        uri = img.get("uri")
        if not uri or uri.startswith("data:"):
            continue
        raw = blobs[uri]
        while len(binbytes) % 4:
            binbytes += b"\x00"
        views.append({"buffer": 0, "byteOffset": len(binbytes), "byteLength": len(raw)})
        binbytes += raw
        img.pop("uri", None)
        img["bufferView"] = len(views) - 1
        img.setdefault("mimeType", "image/jpeg")

    while len(binbytes) % 4:
        binbytes += b"\x00"
    gj["buffers"][0]["byteLength"] = len(binbytes)

    js = json.dumps(gj, separators=(",", ":")).encode("utf-8")
    while len(js) % 4:
        js += b" "

    total = 12 + 8 + len(js) + 8 + len(binbytes)
    out = bytearray()
    out += b"glTF" + struct.pack("<II", 2, total)
    out += struct.pack("<I", len(js)) + b"JSON" + js
    out += struct.pack("<I", len(binbytes)) + b"BIN\x00" + binbytes

    p = os.path.join(outdir, f"{slug}_packed.glb")
    with open(p, "wb") as f:
        f.write(out)
    print("WROTE", p, len(out), "bytes; images:", len(gj.get("images", [])),
          "bufferViews:", len(views))
    return p

if __name__ == "__main__":
    slug = sys.argv[1] if len(sys.argv) > 1 else "Sofa_01"
    out = sys.argv[2] if len(sys.argv) > 2 else "."
    main(slug, out)
