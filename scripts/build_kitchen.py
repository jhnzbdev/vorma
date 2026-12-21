"""Build the furnished-kitchen Vork scene.

Starts from tmp_walk/walk.json (house + materials + HDRI + kitchen fill lights)
and adds: built-in joinery (geometry), placed Poly Haven CC0 assets, a fridge
(built - no model exists), and a kitchen camera. Writes a NEW scene file.

World convention (verified from house.glb): Y up, +X east, +Z south.
Kitchen = west strip, x -4.3..-0.5, z 0.5..3.5. West wall inner face x=-4.115.
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]   # repo root (config.py), scripts/ (plan_gate.py)
import config
from plan_gate import furn, gate, plan_of, room_door

# the walk scene keeps $PLACEHOLDER paths: resolve it first (scripts/resolve_scene.py) or
# point VORMA_SRC at an already resolved scene
SRC = os.environ.get("VORMA_SRC") or os.path.join(config.SCENES, "scn_shell_walk.json")
A = config.ASSETS.rstrip("/\\") + "/"
T = config.TEX[0].rstrip("/\\") + "/"
os.makedirs(config.OUT, exist_ok=True)
OUT = os.path.join(config.OUT, "scn_kitchen_build.json")

d = json.load(open(SRC))

# ---------------------------------------------------------------- geometry ---
geom = {}
nodes = []

def box(name, x0, x1, y0, y1, z0, z1):
    """Axis-aligned box by world corners."""
    return {"std": "box", "size": [x1 - x0, y1 - y0, z1 - z0]}

def add_box(name, x0, x1, y0, y1, z0, z1, mat):
    geom[name] = {"std": "box", "size": [round(x1-x0,4), round(y1-y0,4), round(z1-z0,4)]}
    nodes.append({"name": name, "type": "mesh", "geometry": name,
                  "translation": [round((x0+x1)/2,4), round((y0+y1)/2,4), round((z0+z1)/2,4)],
                  "materials": [mat]})

def add_slab(name, outline, holes, y0, y1, mat):
    """Flat slab in the XZ plane: outline is in world (x, z). Depth along world Y."""
    geom[name] = {"std": "extrude", "outline": [[round(p[0],4), round(p[1],4)] for p in outline],
                  "depth": round(y1-y0,4)}
    if holes:
        geom[name]["holes"] = [[[round(p[0],4), round(p[1],4)] for p in h] for h in holes]
    nodes.append({"name": name, "type": "mesh", "geometry": name,
                  "translation": [0.0, round((y0+y1)/2,4), 0.0],
                  "rotation": {"euler": [math.pi/2, 0.0, 0.0]},
                  "materials": [mat]})

# ---- key dimensions -------------------------------------------------------
WX = -4.115          # west wall inner face
CW = 0.600           # counter depth
CF = WX + CW         # counter front face  = -3.515
WT_Y0, WT_Y1 = 0.860, 0.900      # worktop slab
BAND_Y0, BAND_Y1 = 0.100, 0.860  # base cabinet band

RUN_Z0, RUN_Z1 = 0.600, 3.200     # counter run along the west wall
STOVE_Z0, STOVE_Z1 = 2.348, 2.996 # gap the range sits in (0.503 wide + clearances)
SINK_Z0, SINK_Z1 = 1.100, 1.550   # sink cut-out
SINK_X0, SINK_X1 = -4.020, -3.620
TOE = 0.070                        # toe-kick recess

# ---- the gated room -------------------------------------------------------
# the docstring's "z 0.5..3.5" is the counter run, not the room: the strip also holds the
# larder (z ~ -0.6) and the fridge (to z 4.0), so the gated room covers them.
KX0, KX1 = WX, -0.5               # west wall inner face .. the strip's east limit
KZ0, KZ1 = -0.65, 4.05

UP_Y0, UP_Y1 = 1.450, 2.150        # upper cabinets
UP_D = 0.380                        # upper cabinet depth
UPF = WX + UP_D                     # -3.735
UP_Z0, UP_Z1 = 0.700, 3.100
SHELF_Y = 1.790

# ---- base cabinets --------------------------------------------------------
for tag, z0, z1 in (("N", RUN_Z0, STOVE_Z0), ("S", STOVE_Z1, RUN_Z1)):
    add_box(f"cab_band_{tag}", WX, CF, BAND_Y0, BAND_Y1, z0, z1, "cab_body")
    add_box(f"cab_toe_{tag}", WX + TOE, CF, 0.0, BAND_Y0, z0, z1, "cab_toe")

# door panels, 0.02 proud of the band front
def door_panels(tag, z0, z1, widths):
    z = z0
    for i, w in enumerate(widths):
        add_box(f"cab_door_{tag}{i+1}", CF, CF + 0.020, BAND_Y0 + 0.005, BAND_Y1 - 0.005,
                z + 0.004, z + w - 0.004, "cab_door")
        z += w

door_panels("N", RUN_Z0, STOVE_Z0, [0.587, 0.587, 0.562])   # 1.748 total
door_panels("S", STOVE_Z1, RUN_Z1, [0.210])                  # 0.224 total

# ---- worktop (two pieces: the range sits in the gap) ----------------------
add_slab("worktop_n", [[WX, RUN_Z0 - 0.020], [WX + CW + 0.050, RUN_Z0 - 0.020],
                       [WX + CW + 0.050, STOVE_Z0], [WX, STOVE_Z0]],
         [[[SINK_X0, SINK_Z0], [SINK_X1, SINK_Z0], [SINK_X1, SINK_Z1], [SINK_X0, SINK_Z1]]],
         WT_Y0, WT_Y1, "worktop")
add_slab("worktop_s", [[WX, STOVE_Z1], [WX + CW + 0.050, STOVE_Z1],
                       [WX + CW + 0.050, RUN_Z1 + 0.020], [WX, RUN_Z1 + 0.020]],
         None, WT_Y0, WT_Y1, "worktop")

# ---- sink basin + drain + tap --------------------------------------------
add_box("sink_basin", SINK_X0 + 0.010, SINK_X1 - 0.010, 0.700, 0.840,
        SINK_Z0 + 0.010, SINK_Z1 - 0.010, "steel")
geom["sink_drain"] = {"std": "cylinder", "radius": 0.048, "height": 0.006, "segments": 24}
nodes.append({"name": "sink_drain", "type": "mesh", "geometry": "sink_drain",
              "translation": [round((SINK_X0+SINK_X1)/2, 4), 0.843,
                              round((SINK_Z0+SINK_Z1)/2, 4)],
              "materials": ["steel_dark"]})

TAP = (SINK_X0 - 0.020, 0.900, (SINK_Z0 + SINK_Z1) / 2)
prof = [[round(0.016*math.cos(2*math.pi*i/14), 5), round(0.016*math.sin(2*math.pi*i/14), 5)]
        for i in range(14)]
geom["tap"] = {"std": "sweep", "profile": prof,
               "path": [[0, 0.000, 0], [0, 0.300, 0], [0.055, 0.345, 0], [0.150, 0.345, 0],
                        [0.185, 0.300, 0]],
               "scale": 1.0, "caps": True}
nodes.append({"name": "tap", "type": "mesh", "geometry": "tap",
              "translation": [TAP[0], TAP[1], TAP[2]], "materials": ["steel"]})

# ---- upper cabinets: carcass shell + closed doors + one open bay ----------
# open bay sits over the sink so the cupboard interior is genuinely visible
add_box("up_back",  WX, WX + 0.020, UP_Y0, UP_Y1, UP_Z0, UP_Z1, "cab_body")
add_box("up_top",   WX, UPF,          UP_Y1 - 0.020, UP_Y1, UP_Z0, UP_Z1, "cab_body")
add_box("up_bot",   WX, UPF,          UP_Y0, UP_Y0 + 0.020, UP_Z0, UP_Z1, "cab_body")
add_box("up_side_n", WX, UPF,         UP_Y0, UP_Y1, UP_Z0, UP_Z0 + 0.020, "cab_body")
add_box("up_side_s", WX, UPF,         UP_Y0, UP_Y1, UP_Z1 - 0.020, UP_Z1, "cab_body")
add_box("up_shelf",  WX + 0.020, UPF - 0.005, SHELF_Y, SHELF_Y + 0.018,
        UP_Z0 + 0.020, UP_Z1 - 0.020, "cab_body")

BAY0, BAY1 = SINK_Z0 - 0.030, SINK_Z1 + 0.030   # 1.070 .. 1.580 open bay
for tag, z0, z1 in (("a", UP_Z0, BAY0), ("b", 1.325, BAY1), ("c", 2.325, UP_Z1)):
    pass

def up_door(tag, z0, z1):
    add_box(f"up_door_{tag}", UPF, UPF + 0.020, UP_Y0 + 0.004, UP_Y1 - 0.004,
            z0 + 0.004, z1 - 0.004, "cab_door")

up_door("a", UP_Z0, BAY0)          # 0.700 .. 1.070
up_door("b", BAY1, 2.325)          # 1.580 .. 2.325
up_door("c", 2.325, UP_Z1)         # 2.325 .. 3.100

# thin partition walls bounding the open bay
add_box("up_bay_n", WX, UPF, UP_Y0, UP_Y1, BAY0 - 0.018, BAY0, "cab_body")
add_box("up_bay_s", WX, UPF, UP_Y0, UP_Y1, BAY1, BAY1 + 0.018, "cab_body")

# ---- fridge: no CC0 model exists anywhere on Poly Haven, so it is built ---
FR_X0, FR_X1 = -4.110, -3.410      # 0.70 wide, back on the west wall
FR_Z0, FR_Z1 = 3.300, 4.000        # 0.70 deep
FR_H = 1.850
geom["fridge"] = {"std": "rounded_box", "size": [0.700, FR_H, 0.700],
                  "radius": 0.030, "segments": 4}
nodes.append({"name": "fridge", "type": "mesh", "geometry": "fridge",
              "translation": [round((FR_X0+FR_X1)/2, 4), FR_H/2, round((FR_Z0+FR_Z1)/2, 4)],
              "materials": ["fridge_enamel"]})
# freezer/fridge split line + door gap on the front face (front = +X side)
add_box("fridge_split", FR_X1 - 0.004, FR_X1 + 0.004, 1.215, 1.228, FR_Z0 + 0.02, FR_Z1 - 0.02, "gap_dark")
add_box("fridge_gap",   FR_X0 + 0.02, FR_X1 - 0.06, 0.002, FR_H - 0.002, FR_Z1 - 0.006, FR_Z1 - 0.001, "gap_dark")
# two bar handles
for tag, y0, y1 in (("a", 0.760, 1.180), ("b", 1.290, 1.700)):
    geom[f"fridge_handle_{tag}"] = {"std": "cylinder", "radius": 0.013,
                                    "height": round(y1 - y0, 4), "segments": 12}
    nodes.append({"name": f"fridge_handle_{tag}", "type": "mesh",
                  "geometry": f"fridge_handle_{tag}",
                  "translation": [FR_X1 + 0.030, round((y0+y1)/2, 4), FR_Z1 - 0.075],
                  "materials": ["steel"]})

# ---- assets ---------------------------------------------------------------
def asset(name, slug, trans, rot=None, scale=None):
    n = {"name": name, "type": "asset", "file": A + slug + "_packed.glb",
         "translation": trans}
    if rot: n["rotation"] = {"euler": rot}
    if scale: n["scale"] = scale
    nodes.append(n)

# tall built-in larder at the NORTH end of the run (drag-and-drop CC0 model)
asset("larder", "drawer_cabinet",
      [round(WX + 0.244, 4), 0.0, round(-0.600 + 0.5705, 4)],
      rot=[0.0, math.pi/2, 0.0])
# the range (the only real kitchen appliance on Poly Haven)
asset("range", "electric_stove", [round(WX + 0.2515, 4), 0.0, round((STOVE_Z0+STOVE_Z1)/2, 4)])
# ceiling fan over the kitchen
asset("fan", "ceiling_fan", [-2.900, 2.735, 1.900])

# counter props
asset("kettle", "vintage_electric_kettle", [round(CF - 0.180, 4), WT_Y1, 0.760])
asset("bowl",   "wooden_bowl_01",          [round(CF - 0.200, 4), WT_Y1, 2.080])
asset("jug",    "jug_01",                  [round(CF - 0.150, 4), WT_Y1, 1.720])
asset("pot",    "brass_pot_02",            [round(CF - 0.230, 4), WT_Y1, 2.250])

# ---- images ---------------------------------------------------------------
d["images"].update({
  "marble_diff":  {"file": T + "marble_01_diffuse_2k.jpg", "color_space": "sRGB",
                   "wrap_s": "repeat", "wrap_t": "repeat"},
  "marble_nor":   {"file": T + "marble_01_nor_gl_2k.jpg", "color_space": "Non-Color",
                   "wrap_s": "repeat", "wrap_t": "repeat"},
  "marble_arm":   {"file": T + "marble_01_arm_2k.jpg", "color_space": "Non-Color",
                   "wrap_s": "repeat", "wrap_t": "repeat"},
  "cabwood_diff": {"file": T + "kitchen_wood_diffuse_2k.jpg", "color_space": "sRGB",
                   "wrap_s": "repeat", "wrap_t": "repeat"},
  "cabwood_nor":  {"file": T + "kitchen_wood_nor_gl_2k.jpg", "color_space": "Non-Color",
                   "wrap_s": "repeat", "wrap_t": "repeat"},
  "cabwood_arm":  {"file": T + "kitchen_wood_arm_2k.jpg", "color_space": "Non-Color",
                   "wrap_s": "repeat", "wrap_t": "repeat"},
})

d["materials"].update({
  "worktop": {"program": "pbr_tiled", "inputs": {
      "base_map": {"image": "marble_diff"}, "normal_map": {"image": "marble_nor"},
      "rough_map": {"image": "marble_arm"},
      "uv_scale": [0.45, 1.20], "normal_strength": 0.35,
      "specular_weight": 0.85, "rough_min": 0.10, "rough_max": 0.34}},
  "cab_body": {"program": "pbr_tiled", "inputs": {
      "base_map": {"image": "cabwood_diff"}, "normal_map": {"image": "cabwood_nor"},
      "rough_map": {"image": "cabwood_arm"},
      "uv_scale": [1.30, 1.30], "normal_strength": 0.6,
      "specular_weight": 0.45, "rough_min": 0.34, "rough_max": 0.66}},
  "cab_door": {"program": "pbr_tiled", "inputs": {
      "base_map": {"image": "cabwood_diff"}, "normal_map": {"image": "cabwood_nor"},
      "rough_map": {"image": "cabwood_arm"},
      "uv_scale": [1.00, 1.00], "normal_strength": 0.7,
      "specular_weight": 0.55, "rough_min": 0.28, "rough_max": 0.55,
      "tint": [0.94, 0.90, 0.84]}},
  "cab_toe":  {"program": "std/openpbr", "inputs": {
      "base_color": [0.055, 0.050, 0.046], "specular_roughness": 0.6}},
  "steel": {"program": "std/openpbr", "inputs": {
      "base_color": [0.62, 0.635, 0.645], "base_metalness": 0.92,
      "specular_roughness": 0.26}},
  "steel_dark": {"program": "std/openpbr", "inputs": {
      "base_color": [0.20, 0.21, 0.22], "base_metalness": 0.85,
      "specular_roughness": 0.35}},
  "fridge_enamel": {"program": "std/openpbr", "inputs": {
      "base_color": [0.855, 0.862, 0.860], "base_metalness": 0.0,
      "specular_roughness": 0.24, "coat_weight": 0.25, "coat_roughness": 0.12}},
  "gap_dark": {"program": "std/openpbr", "inputs": {
      "base_color": [0.030, 0.030, 0.032], "specular_roughness": 0.5}},
})

# ---- camera ---------------------------------------------------------------
nodes.append({"name": "kcam", "type": "camera", "translation": [-2.300, 1.620, 0.100],
              "target": "kaim"})
nodes.append({"name": "kaim", "type": "node", "translation": [-3.950, 1.000, 3.100]})

d["nodes"] = d["nodes"] + nodes
d["geometry"] = geom
d.pop("animation", None)          # still only
d["render"]["camera"] = "kcam"
d["render"]["resolution"] = [1920, 1080]
d["materials"]["camopt"] = {"program": "std/camera",
                            "inputs": {"lens": 18.0, "clip_start": 0.05, "clip_end": 500}}

# ---- plan gate: room, its opening, floor-standing furniture, before writing ----
# A 2D floor plan cannot see height: the worktop, the upper cabinets and the counter props
# all stack above the base run, so only the floor-standing footprints are gated. The asset
# models (larder, range) have no static bounds -- they are not gated here.
KROOM = (KX0, KZ0, KX1, KZ1)
# the strip has no door constant and opens to the living area on its east side; if the shell
# says otherwise, put the real opening here
plan = plan_of(KROOM, "kitchen", "kitchen",
               openings=[room_door(KROOM, "e", KZ0, KZ1, opens=None, kind="arch", name="kitchen_open")],
               furniture=[furn("counter_run", (WX, RUN_Z0, CF + 0.020, RUN_Z1)),
                          furn("fridge", (FR_X0, FR_Z0, FR_X1, FR_Z1))])
print("plan gate: larder/range assets not gated (bounds unknown before the build)")
if not gate(plan, "kitchen"):
    sys.exit(2)

with open(OUT, "w") as f:
    json.dump(d, f, indent=1)
print("WROTE", OUT, os.path.getsize(OUT), "bytes;", len(nodes), "new nodes")
