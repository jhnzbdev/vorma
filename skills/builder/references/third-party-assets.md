# Third-party assets in forma

`load("path.glb|obj|stl")` imports external meshes. **Those three formats only** — a
`.gltf` + separate `.bin` + textures (how Poly Haven ships models) must be packed into a
single `.glb` before forma will read it.

`load()` kwargs are exactly: `path`/`file`, `yup`, `rot`/`rotate`, `at`/`center`, `z0`.
There is NO `union=` on `load()`. When strict mode rejects a loaded part with *"use
union=true or separate instances"*, that text is a generic hint from the invariant code —
it does not mean `load()` accepts the kwarg. `union=` belongs to `mirror`, `array`,
`pattern_radial`. Booleans (`| add(x)`) are the actual fix.

The 1:1 trade a downloaded furniture model makes:

| You get | You give up |
|---|---|
| correct real-world size, real detail | watertightness — meshes are open shells |
| UVs and the material NAME survive export | textures and UV content do not |

Measured on Poly Haven `Sofa_01` (CC0): `V=2298 F=4101 WT=false NM=0 B=479 g=0`,
bbox `1571 x 658 x 796 mm` after `| scale(1000)`. It is 9 overlapping shell components
(seat, back, arms, legs) — that is normal for asset-store furniture, not corruption.

## Consequences you must design around

- **Never `strict=true` on a scene containing a loaded asset.** Gate the build on the
  forma-authored parts (`WT=ok NM=0 B=0`) and treat every `imported(...)` part as
  intentionally exempt. A strict eval auto-rolls-back and loses the whole build.
- Poly Haven's `.glb` is scaled to METRES. In a `units("mm")` scene the model arrives
  1000x too small — `| scale(1000)` is mandatory, and the resulting bbox is your check.
- **Do not CSG assets.** `cut()` on an open shell runs but always ends `WT=BAD NM=6+`.
  Assets are placeable props, not boolean operands.
- **`solidify()` cannot rescue them.** `solidify(3)` fails with "inverts offset faces",
  `solidify(0.8)` fails with "9 components overlap". Do not promise a watertight prop.
- Textures are dropped on export. `TEXCOORD_0` and the material name survive, so a
  renderer can re-link real textures by material name — plan for that rather than
  expecting forma to carry the look.

## Where the sources actually stand

| Source | Loads into forma? | Needs | Licence |
|---|---|---|---|
| Poly Haven | yes, after packing `.gltf` -> `.glb` | `scripts/ph_get.py` | CC0, no attribution |
| Gazebo Fuel | yes directly — ships `.obj` | download `meshes/*.obj` | per-model, often **CC-BY** (attribution) |
| BlenderKit | `.gltf` per asset, download needs login/token | same packing step | per-asset, free tier |
| Sketchfab | `.gltf`, download needs OAuth | same packing step | CC0 filter works |
| Kenney | zips of `.glb`/`.obj` sets | site blocks plain curl (403/302) — browser needed | CC0 |

Poly Haven is the default choice: CC0, 85 furniture models, a stable public API, and no
account needed. Fuel is the exception where OBJ means no packing step at all.

## What Poly Haven does NOT stock (check before promising a furnished room)

522 models total, but the catalogue is props/nature/industrial, not kitchen-and-bath. Query
before designing a room around an assumption:

```bash
curl -s "https://api.polyhaven.com/categories/models"        # counts per category
curl -s "https://api.polyhaven.com/assets?t=models&c=appliances"
curl -s "https://api.polyhaven.com/assets?t=models" -o all.json
```

Verified absences — a substring search over all 522 asset ids and names for `sink`,
`fridge`, `refrigerator`, `counter`, `cupboard`, `oven` and `kitchen` returns **zero hits**:

| Wanted | Poly Haven reality |
|---|---|
| kitchen sink | **none** — search `dishes`/`containers` for a stand-in, or build the basin as a box |
| refrigerator | **none** — build it as a box; a clean box in the right place beats nothing |
| kitchen counter | no dedicated model — use `drawer_cabinet` / `modern_wooden_cabinet` / `painted_wooden_cabinet` as the base run |
| upper cabinets | `Shelf_01`, `wooden_bookshelf_worn`, `painted_wooden_cabinets` |
| range / stove | `electric_stove` — the only real kitchen appliance in the catalogue |
| misc appliance | `vintage_microwave`, `vintage_electric_kettle`, `ceiling_fan`, `wall_clock` |

For a genuine sink or fridge, Poly Haven is the wrong library: try Sketchfab's CC0 filter,
Kenney, Quaternius or Gazebo Fuel. Do not spend long — a correctly-sized box that reads as
an appliance at camera distance is acceptable reference geometry, and saying "this library
does not stock one" up front is worth more than a long search that ends in the same answer.

### Bedroom, verified 4 Dec 2026 (substring search over all 522 ids and names)

| Wanted | Poly Haven reality |
|---|---|
| bed | 3 only: `GothicBed_01` (1.49 x 2.04 x 1.53), `old_bed_frame` (0.90 x 2.00 x 1.20, narrow), `vintage_day_bed` (daybed) |
| mattress, duvet, blanket, bedding | **none** — the bed models carry their own bedding geometry |
| wardrobe, closet | **none** — use `drawer_cabinet` (1.88 m tall) or `chinese_cabinet` (2.87 m, too tall for a 2.74 m ceiling) |
| dresser | no model named dresser; `vintage_wooden_drawer_01` (1.72 x 1.01 x 1.09) is a chest of drawers |
| nightstand | 2: `ClassicNightstand_01`, `painted_wooden_nightstand` |
| rug / carpet | **no model** — but carpet *textures* exist, so a flat `grid` mesh with a carpet material is the practical rug |
| curtain | **none** |
| chair | plenty: `mid_century_lounge_chair`, `ArmChair_01`, `modern_arm_chair_01` |
| mirror / lamp | `ornate_mirror_01`; 8 lamps incl. `modern_ceiling_lamp_01` |

## Orient an asset by its mesh, never by its bounds

A bounding box cannot tell a headboard from a footboard or a chair's back from its seat. Two
cheap measurements on the packed glb decide it, before you ever render:

- **Height profile along an axis.** Slice the vertices into bands and take max Y per band.
  `GothicBed_01` peaks at 1.53 on the `-Z` end and 1.25 on the `+Z` end -> the headboard is at
  `-Z`. `mid_century_lounge_chair` peaks 1.17 at `-Z`, 0.71 at `+Z` -> the backrest is `-Z`,
  so the seat faces `+Z`.
- **Vertex density near each face.** Drawer fronts and handles carry far more vertices than
  a back panel: `vintage_wooden_drawer_01` 1455 low-end vs 3350 high-end, `drawer_cabinet` 7066
  vs 10346, `ClassicNightstand_01` 509 vs 1174 -> all three have their front at `+Z`.

Then pick the Y rotation so the front lands where you want it: `+Z` front on a west wall needs
`rotY(+90)` (front -> `+X`), on an east wall `rotY(-90)`; `-Z` backrest on an east wall needs
`rotY(-90)` so the seat faces west into the room.

**Asset origins are not reliably at the floor.** `ornate_mirror_01` spans `Y[-0.41,+0.33]`
(pivot mid-height) and `modern_ceiling_lamp_01` spans `Y[0.22,1.17]`. Measure bounds and align
by the MIN CORNER, never assume `translation y=0` puts an object on the floor.

**Check every asset's height against the ceiling before choosing it**: `chinese_cabinet` is
2.87 m in a 2.74 m room and cannot be used at all.

## Fetching a Poly Haven asset

`scripts/ph_get.py` packs `.gltf` + `.bin` into a forma-loadable `.glb` and strips
textures so the file stays small:

```bash
python ph_get.py --list furniture          # 85 models
python ph_get.py --search sofa
python ph_get.py Sofa_01 --res 2k --out <dir>
```

Then in forma:

```
units("mm")
sofa = load("<dir>/Sofa_01_2k.glb") | scale(1000) | move(0,-900,0)
```
