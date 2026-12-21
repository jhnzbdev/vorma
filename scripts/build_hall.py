"""Build the hallway furnishings into the accumulated house scene, then auto-fit
every object's AABB to a target corner measured with `vork ask`.

Hall (derived from house geometry, not assumed):
  spine gap (hall <-> Bedroom 3):  z -2.83 .. -1.01   (east wall is OPEN there)
  west wall:  closet east face x -1.945  for z -1.890 .. -0.457
              bath   east face x -1.140  for z < -2.758, nook stub x -1.143
  corridor width 1.89 m in the wide part, 1.09 m north of the nook
  floor y=0, ceiling y=2.7432
Style reference: the user's hallway photo (runner, console with vase, gallery
frames, plant by the door) - the arrangement, not a copy.
"""
import copy, json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]   # repo root (config.py), scripts/ (plan_gate.py)
import config
from plan_gate import aabb_xz, gate, plan_of, room_door

VORK = config.VORK
ASSETS = config.ASSETS
BASE = os.path.join(config.SCENES, "scn_bedroom.json")
os.makedirs(config.OUT, exist_ok=True)
OUT = os.path.join(config.OUT, "scn_hall_build.json")
FIT = OUT + ".fit.json"   # the fitting loop measures here; only a gated scene reaches OUT
RUNNER = os.path.exists(config.RUNNER)
if not RUNNER:
    print(f"note: no runner texture sidecar at {config.RUNNER}: the hall runner is skipped")

HX0, HX1 = -1.945, -0.053      # west wall face .. spine face
HZ0, HZ1 = -2.87, 1.40         # bath south wall .. open living area
CEIL = 2.7432
# spine gap (hall <-> Bedroom 3), an open arch on the east wall
SPINE_Z0, SPINE_Z1 = -2.83, -1.01

def rotY(deg):
    return {"euler": [0.0, math.radians(deg), 0.0]}

# name, asset, rotationY, target min corner (x, z), optional y
ITEMS = [
    # console on the spine (solid only for z -1.01..1.286; the rest is the Bedroom 3 opening)
    dict(n="hconsole", a="ClassicConsole_01",       r=-90, tgt=(-0.652, -0.90)),
    dict(n="hvase",    a="ceramic_vase_01",         r=0,   tgt=(-0.55, -0.50), y=0.949),
    # gallery on the closet east wall x -1.945 (solid z -1.890..-0.457), two staggered rows
    dict(n="hframe2",  a="hanging_picture_frame_02",r=90,  tgt=(-1.945, -1.88), y=1.70),
    dict(n="hclock",   a="wall_clock",              r=90,  tgt=(-1.945, -1.88), y=1.10),
    dict(n="hframe1",  a="hanging_picture_frame_01",r=90,  tgt=(-1.945, -1.10), y=1.00),
    # small frame above the console on the spine
    dict(n="hframe3",  a="hanging_picture_frame_03",r=-90, tgt=(-0.085, -0.60), y=1.50),
    # plant in the corner where the closet wall ends, clear of the bath door
    dict(n="hplant",   a="potted_plant_02",         r=0,   tgt=(-1.85, 0.70)),
]

EXTRA = [
    dict(name="hall_runner", type="mesh",
         geometry={"std": "grid", "size": [0.70, 2.40], "segments": [1, 1]},
         translation=[-1.25, 0.004, -0.65], materials=["runner_tex"]),
    dict(name="hcam", type="camera", translation=[-1.00, 1.55, 1.90],
         target="haim", material="hcamopt"),
    dict(name="haim", type="node", translation=[-1.00, 1.15, -2.20]),
]

def ask(scene, nodes):
    q = [{"node": n, "read": "bounds"} for n in nodes]
    r = subprocess.run([VORK, "ask", scene, json.dumps(q)], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr); sys.exit(1)
    return json.loads(r.stdout)

def build(scene, items, scene_path):
    nodes = [dict(n) for n in CLEAN_NODES]
    for it in items:
        nd = {"name": it["n"], "type": "asset", "file": f"{ASSETS}/{it['a']}_packed.glb"}
        if it.get("r"):
            nd["rotation"] = rotY(it["r"])
        nd["translation"] = it.get("t", [0.0, 0.0, 0.0])
        nodes.append(nd)
    nodes += [dict(e) for e in EXTRA if RUNNER or e["name"] != "hall_runner"]
    scene["nodes"] = nodes
    scene.setdefault("render", {})["camera"] = "hcam"
    scene.setdefault("materials", {})["hcamopt"] = {
        "program": "std/camera", "inputs": {"lens": 22.0, "clip_start": 0.05, "clip_end": 200.0}}
    if RUNNER:
        tex = json.load(open(config.RUNNER))
        scene.setdefault("images", {})
        for k in ("runner_diff", "runner_nor", "runner_rough"):
            scene["images"][k] = {"file": tex[k].replace("\\", "/"), "color_space": "sRGB" if k == "runner_diff" else "Non-Color",
                                  "wrap_s": "repeat", "wrap_t": "repeat"}
        scene["materials"]["runner_tex"] = {"program": "pbr_tiled", "inputs": {
            "base_map": {"image": "runner_diff"}, "normal_map": {"image": "runner_nor"},
            "rough_map": {"image": "runner_rough"}, "uv_scale": [3.0, 3.0],
            "normal_strength": 1.0, "specular_weight": 1.0, "rough_min": 0.7, "rough_max": 1.0}}
    json.dump(scene, open(scene_path, "w"), indent=1)

base = json.load(open(BASE))
HALL = {it["n"] for it in ITEMS} | {"hcam", "haim", "hall_runner"}
base["nodes"] = [n for n in base["nodes"] if n["name"] not in HALL]
CLEAN_NODES = base["nodes"]

scene = copy.deepcopy(base)
for it in ITEMS:
    it["t"] = [it["tgt"][0], it.get("y", 0.0), it["tgt"][1]]

for it in ITEMS:
    for attempt in range(4):
        build(scene, ITEMS, FIT)
        b = ask(FIT, [it["n"]])[0]
        dx = it["tgt"][0] - b[0][0]
        dz = it["tgt"][1] - b[0][2]
        dy = it.get("y", 0.0) - b[0][1]
        if abs(dx) < 0.001 and abs(dz) < 0.001 and abs(dy) < 0.001:
            break
        it["t"][0] += dx; it["t"][1] += dy; it["t"][2] += dz

# ---- plan gate: the hall box, the spine arch and every floor-standing piece, before writing OUT
names = [it["n"] for it in ITEMS]
fit_bb = dict(zip(names, ask(FIT, names)))
ROOM = (HX0, HZ0, HX1, HZ1)
plan = plan_of(ROOM, "hall", "hall",
               # the west wall is not straight (closet face, bath face, nook); only the spine gap
               # is a documented opening, so only it is gated
               openings=[room_door(ROOM, "e", SPINE_Z0, SPINE_Z1, opens=None, kind="arch", name="spine_gap")],
               # floor-standing only: frames, clock and vase hang above the floor
               furniture=[aabb_xz(fit_bb[n], n) for n in names if fit_bb[n] and fit_bb[n][0][1] < 0.3])
if not gate(plan, "hall"):
    os.remove(FIT)
    sys.exit(2)
build(scene, ITEMS, OUT)
os.remove(FIT)

# ---- report -------------------------------------------------------------------
names = [it["n"] for it in ITEMS]
bb = dict(zip(names, ask(OUT, names)))
print(f"{'node':10s} {'x0':>7s}{'x1':>7s}{'y0':>6s}{'y1':>6s}{'z0':>7s}{'z1':>7s}  {'W x D x H'}")
for n in names:
    mn, mx = bb[n]
    print(f"{n:10s}{mn[0]:7.3f}{mx[0]:7.3f}{mn[1]:6.3f}{mx[1]:6.3f}{mn[2]:7.3f}{mx[2]:7.3f}"
          f"  {mx[0]-mn[0]:.3f} x {mx[2]-mn[2]:.3f} x {mx[1]-mn[1]:.3f}")

print("\n-- wall / floor / ceiling checks (hall box)")
bad = 0
for n in names:
    mn, mx = bb[n]
    errs = []
    if mn[0] < HX0 - 0.002: errs.append(f"west {HX0-mn[0]:.3f}")
    if mx[0] > HX1 + 0.002: errs.append(f"east {mx[0]-HX1:.3f}")
    if mn[2] < HZ0 - 0.002: errs.append(f"north {HZ0-mn[2]:.3f}")
    if mx[2] > HZ1 + 0.002: errs.append(f"south {mx[2]-HZ1:.3f}")
    if mx[1] > CEIL + 0.002: errs.append(f"ceiling {mx[1]-CEIL:.3f}")
    if mn[1] < -0.002:      errs.append(f"floor {mn[1]:.3f}")
    if errs:
        bad += 1; print(f"  {n}: OUT {errs}")
if not bad: print("  all inside the hall box, nothing sunk or through the ceiling")

print("\n-- pairwise overlaps (>1mm on all three axes)")
ALLOW = {("hconsole", "hvase")}
hit = 0
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        a, b = names[i], names[j]
        if (a, b) in ALLOW or (b, a) in ALLOW: continue
        o = [min(bb[a][1][k], bb[b][1][k]) - max(bb[a][0][k], bb[b][0][k]) for k in range(3)]
        if all(v > 0.001 for v in o):
            hit += 1
            print(f"  {a} <-> {b}: {o[0]:.3f} x {o[2]:.3f} x {o[1]:.3f}")
if not hit: print("  none")
