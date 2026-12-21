"""Build the bedroom into the delivered kitchen scene, then auto-fit every
object's AABB to a target footprint measured with `vork ask`.

Room (derived from house geometry, not assumed):
  x 0.053 .. 4.115   (spine east face -> east wall west face)   4.0615 m = 13'-4"
  z -4.724 .. -1.972 (north wall inner -> p_bed_s north face)    2.7523 m = 9'-0"
  floor y=0, ceiling y=2.7432
  door = spine gap z -2.835 .. -1.972 on the west wall
"""
import copy, json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]   # repo root (config.py), scripts/ (plan_gate.py)
import config
from plan_gate import aabb_xz, gate, plan_of, room_door

VORK = config.VORK
ASSETS = config.ASSETS
BASE = os.path.join(config.SCENES, "scn_kitchen.json")
os.makedirs(config.OUT, exist_ok=True)
OUT = os.path.join(config.OUT, "scn_bedroom_build.json")
FIT = OUT + ".fit.json"   # the fitting loop measures here; only a gated scene reaches OUT

RX0, RX1 = 0.05334, 4.1148
RZ0, RZ1 = -4.7244, -1.972056
CEIL = 2.7432
DOOR_Z0, DOOR_Z1 = -2.835, -1.972   # west wall opening: keep x<0.85 clear here

def rotY(deg):
    return {"euler": [0.0, math.radians(deg), 0.0]}

# name, asset, rotationY(deg), target AABB (x0, z0) [min corner on the floor]
# targets are hand-placed; the fitter slides each to its exact min corner.
ITEMS = [
    # bed in the NE corner: x 2.621 starts 9 cm before the second north window ends
    # (2.713), so only a sliver of that window is covered; the first window is clear.
    dict(n="bed",       a="GothicBed_01",            r=0,   tgt=(2.621, -4.7244)),
    dict(n="pillows",   a="throw_pillows_01",        r=0,   tgt=(2.75, -4.62), y=0.55),
    dict(n="nstand",    a="ClassicNightstand_01",    r=0,   tgt=(1.80, -4.7244)),
    dict(n="wardrobe",  a="drawer_cabinet",          r=0,   tgt=(0.05334, -4.7244)),
    dict(n="chair",     a="mid_century_lounge_chair",r=90,  tgt=(0.20, -4.03)),
    dict(n="lamp",      a="modern_ceiling_lamp_01",  r=0,   tgt=(3.20, -3.60), y=1.791),
]

def ask(scene, nodes):
    q = [{"node": n, "read": "bounds"} for n in nodes]
    r = subprocess.run([VORK, "ask", scene, json.dumps(q)], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr); sys.exit(1)
    return json.loads(r.stdout)

EXTRA = [
    dict(name="bed_rug", type="mesh",
         geometry={"std": "grid", "size": [2.60, 1.90], "segments": [1, 1]},
         translation=[1.80, 0.004, -3.60], materials=["rug_tex"]),
    dict(name="bcam", type="camera", translation=[1.05, 1.60, -2.20],
         target="baim", material="bcamopt"),
    dict(name="baim", type="node", translation=[3.20, 0.85, -3.65]),
]

def build(scene, items, scene_path):
    nodes = [dict(n) for n in CLEAN_NODES]
    for it in items:
        nd = {"name": it["n"], "type": "asset", "file": f"{ASSETS}/{it['a']}_packed.glb"}
        if it.get("r"):
            nd["rotation"] = rotY(it["r"])
        nd["translation"] = it.get("t", [0.0, 0.0, 0.0])
        nodes.append(nd)
    nodes += [dict(e) for e in EXTRA]
    scene["nodes"] = nodes
    scene.setdefault("render", {})["camera"] = "bcam"
    scene.setdefault("materials", {})["bcamopt"] = {
        "program": "std/camera", "inputs": {"lens": 14.0, "clip_start": 0.05, "clip_end": 200.0}}
    json.dump(scene, open(scene_path, "w"), indent=1)

base = json.load(open(BASE))
# drop any previous bedroom nodes
BED = {it["n"] for it in ITEMS} | {"bcam", "baim", "bed_rug"}
base["nodes"] = [n for n in base["nodes"] if n["name"] not in BED]
CLEAN_NODES = base["nodes"]

scene = copy.deepcopy(base)
for it in ITEMS:
    it["t"] = [it["tgt"][0], it.get("y", 0.0), it["tgt"][1]]

for it in ITEMS:
    for attempt in range(3):
        build(scene, ITEMS, FIT)
        b = ask(FIT, [it["n"]])[0]
        dx = it["tgt"][0] - b[0][0]
        dz = it["tgt"][1] - b[0][2]
        dy = it.get("y", 0.0) - b[0][1]
        if abs(dx) < 0.001 and abs(dz) < 0.001 and abs(dy) < 0.001:
            break
        it["t"][0] += dx; it["t"][1] += dy; it["t"][2] += dz

# ---- plan gate: the room box, the west door and every floor-standing piece, before writing OUT
names = [it["n"] for it in ITEMS]
fit_bb = dict(zip(names, ask(FIT, names)))
ROOM = (RX0, RZ0, RX1, RZ1)
plan = plan_of(ROOM, "bedroom", "bedroom",
               openings=[room_door(ROOM, "w", DOOR_Z0, DOOR_Z1, opens="in", name="bedroom_door")],
               # floor-standing only: a 2D plan cannot tell a pillow on a bed from a pillow on the floor
               furniture=[aabb_xz(fit_bb[n], n) for n in names if fit_bb[n] and fit_bb[n][0][1] < 0.3])
if not gate(plan, "bedroom"):
    os.remove(FIT)
    sys.exit(2)
build(scene, ITEMS, OUT)
os.remove(FIT)

# ---- final report: bounds, wall/floor sanity, pairwise overlaps -----------------
names = [it["n"] for it in ITEMS]
bb = dict(zip(names, ask(OUT, names)))
print(f"{'node':10s} {'x0':>7s}{'x1':>7s}{'y0':>6s}{'y1':>6s}{'z0':>7s}{'z1':>7s}  {'W x D x H'}")
for n in names:
    mn, mx = bb[n]
    print(f"{n:10s}{mn[0]:7.3f}{mx[0]:7.3f}{mn[1]:6.3f}{mx[1]:6.3f}{mn[2]:7.3f}{mx[2]:7.3f}"
          f"  {mx[0]-mn[0]:.3f} x {mx[2]-mn[2]:.3f} x {mx[1]-mn[1]:.3f}")

print("\n-- wall / floor / ceiling checks")
bad = 0
for n in names:
    mn, mx = bb[n]
    errs = []
    if mn[0] < RX0 - 0.002: errs.append(f"west {RX0-mn[0]:.3f}")
    if mx[0] > RX1 + 0.002: errs.append(f"east {mx[0]-RX1:.3f}")
    if mn[2] < RZ0 - 0.002: errs.append(f"north {RZ0-mn[2]:.3f}")
    if mx[2] > RZ1 + 0.002: errs.append(f"south {mx[2]-RZ1:.3f}")
    if mx[1] > CEIL + 0.002: errs.append(f"ceiling {mx[1]-CEIL:.3f}")
    if mn[1] < -0.002:      errs.append(f"floor {mn[1]:.3f}")
    if errs:
        bad += 1; print(f"  {n}: OUT {errs}")
if not bad: print("  all inside the room box, nothing sunk or through the ceiling")

# door clearance: x < 0.85 within the door z range
print("\n-- door clearance (x<0.85 for z in door range)")
for n in names:
    mn, mx = bb[n]
    if mx[2] > DOOR_Z0 and mn[2] < DOOR_Z1 and mn[0] < 0.85:
        print(f"  {n}: intrudes to x={mn[0]:.3f} over z[{mn[2]:.2f},{mx[2]:.2f}]")

print("\n-- pairwise overlaps (>1mm on all three axes)")
ALLOW = {("bed", "pillows"), ("bed", "bed_rug"), ("pillows", "bed_rug")}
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

# camera
print("\n-- camera")
c = ask(OUT, ["bcam"])[0]
print("  bcam bounds:", c if c else "(cameras report no bounds)")
