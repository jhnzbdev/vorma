# Rendering forma output in Vork

Vork is the render engine for this pipeline — not Blender. `D:\Blender 5.2\Rust-Blender\Vork\vork.exe`,
by Voyager. Source-available and free during its research preview: check the licence before
building a product on it, because "free during preview" is not "free".

```bash
vork init my-shot          # scaffold a scene.json
vork skills add            # pull its own agent skill
vork render scene.json --profile std/previs --out preview.png
vork render scene.json --profile std/final  --out final.png
vork check scene.json      # validate before a long render
vork help TOPIC --all      # field reference; more current than any remembered copy
```

`std/previs` is cheap and fast for framing; `std/final` is the delivery profile. Always
read `vork help` rather than guessing field names — the schema is not guessable.

## Warm the shader cache once, then keep the scene in one process

The first render of a NEW scene pays shader compilation up front — measured at ~130 s of
wall time against a 36 s render in one case, and ~61 s in another. That tax is paid again
by every fresh process that has never seen the scene, which is why a job farmed out as
eight small sequential renders can look far slower than one long render of the same total
frames.

```bash
vork setup              # check GPU/tools, warm the std/final starter + shared path shaders
vork setup --all        # warm every bundled program/profile, no shader time limit (~10 min hardware budget)
vork setup --skip-warmup --verbose   # probe adapter and encoder support only
```

Two consequences worth designing around:

- Run `vork setup --all` once on a machine before a day of rendering, not per job.
- **Iterate inside ONE long-running task, not a series of short ones.** Repeat renders of
the same scene are near-instant on previs; spawning a fresh agent/task per tweak re-reads
context and re-warms shaders each time. If a render feels slow, check whether the work is
being restarted from cold rather than assuming the engine is slow.

**If setup names the Intel adapter, the discrete GPU is powered off, not broken.** On this
laptop G-Helper's Eco GPU mode leaves only the iGPU on the Vulkan loader and Vork reports
`No supported ray-tracing GPU ... Adapter Intel(R) RaptorLake-S ...`. Switch G-Helper's GPU
mode to Standard (the `ghelper-mode-control` skill drives its UI) and re-run setup: it then
reports the RTX 4060 plus an OIDN denoiser on it. `VORK_GPU=cpu` is not a fallback on
Windows - CPU rendering needs Mesa lavapipe installed, and without it the same error comes
back naming the CPU adapter.

## Write the video directly — do not render a PNG sequence and encode it

`--out` takes an `.mp4` and Vork encodes it itself (FFmpeg `h264_nvenc`):

```sh
vork render scene.json --profile std/previs --channels color \
  --set resolution=1920x1080 --out walk.mp4
# Rendered 172 frames in 19.640s
```

Doing this instead of `--out frames/` + a separate ffmpeg pass removes the whole
intermediate frame set from disk, which matters on a full `C:` drive, and halves the
wall time. Confirmed on a 172-frame 1080p camera move: **19.6 s at 1080p, 6.4 s at 720p**,
on `std/previs`. Only render a PNG sequence when a later step needs the individual files
(propagation, per-frame styling, a frame audit).

Vork has **no MCP server** — it is a CLI and nothing else. Drive `vork.exe` from the shell;
do not look for `mcp__vork__*` tools.

**Give `--out` a Windows path** (`D:/renders/shot.mp4`). In this MSYS shell a
`/d/...` path is not translated for the native binary, so Vork writes to a literal
`d/renders/...` beside the working directory and reports success for a file that is
not where you asked for it.

## Pick the profile from who CONSUMES the render, not from what looks nice

Three different consumers, three different profiles. Getting this wrong is the most
expensive mistake in the pipeline, because look-dev iterations cost minutes each and buy
nothing when the render is only an input.

| The render is consumed by | Profile | Why |
|---|---|---|
| A human, as the deliverable | `std/path` | full bounce GI; `std/final` reads flat indoors |
| A diffusion/video model, as structural reference | `std/previs` | it reads walls, openings and camera path; it invents light and materials itself |
| A verification or measurement pass | `std/previs` | 4 samples, denoise off, fastest |

When a downstream generative model owns the look, **speed is the entire objective** —
flat shading, blown highlights and ugly materials are all irrelevant. Say so when
reporting, and do not tune exposure, compare lighting variants, or add fill emitters for
something whose pixels will be discarded. Ask which consumer it is before choosing a
profile; the same 172-frame move costs 19.6 s at `std/previs` and around 17 minutes at
`std/path` at 1080p.

## Importing forma geometry

Node type is `asset` with a `file` field; both `.glb` and `.gltf` load.

```json
{"type":"asset","name":"house","file":"house.glb"}
```

Imported names resolve as `asset/node-name` or `asset/#index` (verified on a nested
sub-mesh: `house/p_spine` works; `house.p_spine`, a bare `p_spine` and `house::p_spine` all
fail with "must name exactly one node"). `vork check` then
`vork render` is the cheapest confirmation loop: a forma house (18 parts, 86 KB `.glb`)
loads and renders geometry, doorway and window openings intact.

## Materials and textures bind by NAME

This is the load-bearing mechanism, because **forma exports zero images** (`IMAGES 0`,
`TEXTURES 0`) while keeping `TEXCOORD_0` UVs on every primitive. Textures must therefore
be supplied separately and re-linked by material name:

- `nodes[].images` (scene level): `{name: {file, color_space}}` - `color_space` is `sRGB`
  for colour maps and `Non-Color` for normal/rough/AO maps; `linear` is rejected with
  `unknown value "linear"`
- `nodes[].materials` (on the asset): `{imported-name|#index|*: material-name | inline}`

`#index` addresses a glTF material index; a specific key beats `*`. `std/openpbr` takes
`{"image": name}` on any texture input, samples UV0, red for scalar inputs and RGB for
colour. Verified by overriding `wall_ext` to brick and `floor` to plaster on a real forma
house — both changed correctly, proving forma's UVs are usable downstream.

Material names emitted by a typical forma floorplan build: `deck, floor, wall_int,
stair, iron, wall_ext`. Match those strings exactly.

## Camera animation

The camera aims at a NODE, and you animate that node's translation — aim follows the
evaluated track. Lens lives in a `std/camera` material, not on the node.

```json
"nodes": [
  {"name":"cam","type":"camera","target":"aim","material":"camopt"},
  {"name":"aim","type":"node","translation":[2.6,0.85,2.4]}
],
"animation":[{"name":"fly","tracks":[
  {"path":["nodes","cam","translation"],"keys":[[0,[-0.9,1.75,6.6]],[2.0,[-0.5,1.68,4.6]],[4.0,[0.1,1.6,3.1]]]},
  {"path":["nodes","aim","translation"],"keys":[[0,[2.4,0.95,2.2]],[2.0,[2.6,0.88,2.4]],[4.0,[2.6,0.80,2.5]]]}
]}]
```

```json
{"program":"std/camera","inputs":{"lens":19.0,"clip_start":0.05,"clip_end":500}}
```

`target` also takes an inline point (`"target":[100,4,12]`), and it is STRUCTURAL: you
cannot key it. To pan, aim at a `node` and animate that node's translation.

### Camera animation yes, skeletal animation no

Vork animates the CAMERA (and any node transform you key). It does NOT evaluate a glTF
skin: a rigged asset with 1 skin, 13 joints and 3 animations renders as one frozen pose,
and two frames sampled at different times come back pixel-identical (measured diff 0.0).
The scene schema does carry `Skin.joints`, `morphs`, `morph_weights` and node `animation`,
so the data is representable -- but embedded glTF animation is not what drives it.

Consequence for any character or creature shot: bake the motion yourself. Step the rig
in Blender, export each pose as static geometry, and render the frames as a sequence --
that is what makes character animation expensive in Vork while a camera move of a
thousand frames stays cheap. Check the animation actually moved (diff two frames) before
claiming a walk cycle.

### A custom program must be declared in the scene

A material that names a Slang program the scene never declares fails the whole render
with `unknown program "<name>"` (exit 3). Declare it at scene level and point at the
`.slang` file:

```json
"programs": {"pbr_tiled": {"file": "<vork programs>/pbr_tiled.slang"}}
```

Referencing another scene's shader by absolute path is fine -- it is a read, not a
change, and does not affect that other scene.

## Sky, sun and airborne shots

- `vork std environment '{"file":"sky.hdr","output":"sky_env.exr"}'` prints a JSON
  fragment (`images`, `materials`, `nodes`) to paste into the scene: the environment light,
  its radiance material and a matched sun. `output` MUST end in `.exr` (a `.json` path is
  refused); it carries the lighting-weight image while the HDR stays the visible sky.
- The emitted sun is dim (~0.5 W/m2). Raise `energy` (3-5) for a shaped lit side on the
  subject; keep its rotation, which is the HDRI's real sun direction.
- `render.background` is a field INSIDE `render` (`{"render":{"background":"environment"}}`).
  A top-level `render_background` is rejected as an unknown field.
- For a shot that lives in the air, pick a Poly Haven **`_puresky`** HDRI (its `pure skies`
  category). An ordinary sky HDRI keeps terrain in the lower hemisphere, so the moment the
  camera tilts down you are flying over a field, not through cloud. Cloud depth comes from
  the HDRI's own layers plus a camera that pans across them; a flat colour backdrop never
  reads as sky.

**Measure a subject flyby before rendering it.** Project the subject's bbox corners
through the interpolated camera/aim keys every frame and print NDC x/y, on-screen size and
the largest per-frame NDC step. Pass marks: |NDC| < 1 (nothing clipped), a size arc that
grows ~5-10x into the pass and shrinks after, max step under ~0.05 half-frames per frame.
A camera that follows the subject with ~0.8 s of smoothing swings ±0.3 NDC around the
pass - that lag is what makes the move read as someone filming rather than a locked rig.

## Framing a room: solve the camera, do not eyeball it

`render.camera` is a SCENE field. `--set` accepts only `resolution, fps, seed, samples,
`denoise` (verified: `--set camera="bcam"` is rejected with "allowed fields: ... scene fields
belong in the scene"). Set the camera in the scene json, and remember a camera node's lens is
ignored unless the node names a `std/camera` material.

In a small room the first guess is usually unusable and the numbers say so immediately.
Project every object's AABB corners through the real camera model (pinhole, 36 mm sensor,
auto sensor fit, up = world Y) and report per object: NDC x/y range, and minimum view depth.
On a 4.06 x 2.75 m bedroom the first pose put the bed's foot **0.57 m** from the lens and the
wardrobe at NDC x `-6.6` (off frame). Sweeping position x aim x lens and ranking by "how many
objects are fully in frame, nothing nearer than 0.5 m" found a 11 mm pose with 7 of 8 fully in
frame in ~18 passing candidates. Wide lenses are correct indoors: 11-14 mm on a 36 mm sensor
is normal for a 9 ft room, and 50 mm (Vork's silent default) is hopeless.

**Score the camera's own position too, not just the framing.** A pure framing score happily
puts the lens 2 cm above an armchair, because the chair is then "fully in frame" at the
bottom edge. Add a term for the camera's distance to every object's AABB (xz-only when you
want standing room, full 3D when floating over furniture is acceptable) and reject anything
under ~0.35 m. The winning pose went from "on top of the chair" to a clear 1.06 m from all
furniture with the same coverage.

## When vision calls the geometry warped, measure before rebuilding

A vision critique said a wall "bulges toward the viewer" and a shelf was "tilted half out of
the room". Both were false: bounds showed the shelf fully inside the room box, and the wall's
vertex coordinates had exactly two x-planes and two z-planes, i.e. perfectly flat. The
"bulge" was denoiser smear at 4 samples and the "tilt" was a wide-angle foreshortening.

Before acting on a vision complaint about geometry, dump the unique plane coordinates of the
mesh (unique x/y/z values from POSITION accessors). A correct wall has 2 values on its
thickness axis and 2 on its span axis; anything else is real warping. Vision is reliable
about *composition* (what is cropped, what reads as broken, does it look like a room) and
unreliable about *metric geometry* at low sample counts.

The same holds for a vehicle or prop in a 3/4 shot: a single angled view had the reviewer
calling a horizontal wing a "vertical slab" and a fin a "duplicate fin". Render clean
front / side / top views of the subject alone on a plain background and judge the model
from those; use the 3/4 shot for composition only.

## Verifying a render without a vision model

When image analysis is unavailable, do not guess whether the shot worked:

- Render the same view with the furniture removed and diff the two. Per object, take its
  projected screen bbox and count pixels changing by more than ~8 levels: 8 items, 2k-119k
  changed pixels each = every object genuinely visible, not hidden inside a wall.
- A 3x3 grid of mean |diff| shows WHERE the furniture sits; 44% of the frame changed is a
  furnished room, ~0% is a camera pointed at a blank wall.
- `--channels object_index` gives a per-object mask in one pass, which is cheaper than a
diff pair when you need exact per-object coverage.
- Exposure line from the render log (`mean`, `near-black`, `clipped`) catches a black or
  blown frame for free.

## Look-dev limits in Vork

- **There is no portal light.** Light shapes are area (rectangle/ellipse), point, spot,
  sun and environment only. Approximate a portal with an area light seated on the
  interior face of the opening, sized to the window and aimed inward - and say it is an
  approximation, not a portal.
- **`pbr_tiled` has no coat inputs.** `coat_weight`/`coat_roughness` belong to
  `std/openpbr`; passing them to `pbr_tiled` is refused with a list of valid names.
  For a polished tiled surface, tighten `rough_min`/`rough_max` instead.
- **High-sample 1080p can exceed VRAM.** On an 8 GB card, 128 samples at 1920x1080 failed
  with `camera evaluation metadata` needing ~2 GB while other apps held the memory; 96
  samples fitted once VRAM was free. The headline free-VRAM number can look generous
  while the compatible Vulkan heap is nearly full - retry at a lower sample count.
- **Small bevels are invisible at room distance.** 1.5-4 mm `rounded_box` radii on
  counters and plinths did not register in a vision comparison at 960x540 or 1080p.
  Spend that effort where the camera is close, or do not claim the bevel as an improvement.
- **Fake fill lights dominate a scene's look.** Wall-flooding rectangles and ceiling
  fills swamp real window light; removing them raised image std from 36 to 47 and was
  the only change vision credited as a real improvement (lighting 4 -> 7, materials 4 ->
  5.5). Adding window lights without removing the fakes changed almost nothing.
- **A sun boost does little when no window is in frame.** Raising sun energy 10 -> 40
  with exposure compensation moved std only 47.6 -> 48.7.

## Depth and normal passes

`--channels color,depth,view_normal` — also `object_index, motion, camera,
shadow_catcher, aov:NAME, all`.

- `depth` is 16-bit greyscale PNG and **metric**; `meta.json` carries `depth_unit_m` per
  frame. EXR Z is metres with background `1e10`. It is view-axis metres to the nearest
  surface, not blended across edges.
- `view_normal` is RGB8 `(v+1)/2` in **camera space** — Blender's Normal pass is world
  space, so do not cross-feed them.

These are the passes a styling step needs, and also the passes needed to reproject a
styled still back onto geometry.

## Measured on an RTX 4060 Laptop 8 GB

| Job | Frames | Res | Channels | Profile | Time |
|---|---|---|---|---|---|
| one still | 1 | 1280x720 | color | std/previs | 7.6 s |
| texture-bound still | 1 | 960x540 | color | std/final | 20.8 s |
| Poly Haven asset still | 1 | 800x600 | color | std/final | 36.0 s |
| furnished interior still | 1 | 1920x1080 | color | std/final, 96 samples, no denoiser | 37.2 s |
| camera anim + passes | 72 | 960x540 | color+depth+view_normal | std/previs | 2.9 s |
| full pipeline | 96 | 1920x1080 | color+depth+view_normal | std/final | 41.1 s |
| **delivered interior shot** | **96** | **1920x1080** | color+depth+view_normal | **std/path** | **383.0 s** |
| partial-GI draft | 96 | 1280x720 | color | std/draft | 118.4 s |
| **full 192-frame shot** | **192** | **1920x1080** | color | **std/final** | **116.9 s** |
| outdoor flyby, full shot | 240 | 1920x1080 | color | std/final | 44.9 s |
| same flyby, previs | 240 | 960x540 | color | std/previs | 10.4 s |
| 192 frames with passes | 192 | 1280x720 | color+depth+motion+view_normal | std/final | 16.4 s |
| 192 frames, controls only | 192 | 1280x720 | depth+motion+view_normal | std/final | 2.4 s |
| **full house tour (1148 frames)** | **1148** | **1920x1080** | color | **std/final** | **2241 s (37.4 min)** |
| same tour, preview | 1148 | 960x540 | color | std/final | 559 s (9.3 min) |

The first render of a new scene pays shader compilation once (61 s wall for a 36 s render);
repeat renders are near-instant on previs. **Frame count is not the cost driver** — a
camera move of hundreds of frames is seconds, and a complete 192-frame 1080p shot costs
two minutes. Never invoke render cost as a reason to avoid animating, and never let a
frame count be the argument against a per-frame pipeline: the budget that actually runs
out is the image model's (~1 img/min through a browser), not Vork's.

At 1080p and 8 samples the delivered tour lands at ~2 s/frame, so a rough estimate for any
length is `frames x 2 s`. Quote it as an estimate with the slice as evidence, not a promise.

**A lower-resolution preview can be a BIGGER file.** The 960x540 render of the same 1148
frames came out 59 MB against 39 MB for the 1080p one, because the encoder's bitrate is set
per profile and resolution rather than tracking pixel count. Check `ls -l` before telling
the user the preview is the lighter file, and re-encode if size is the point.

## Asset packing: Vork is stricter than forma

Poly Haven ships `.gltf` + a separate `.bin` + loose JPEGs. Both tools refuse that as-is,
but they need DIFFERENT repacks:

- **forma** wants a single `.glb` and drops textures anyway — `scripts/ph_get.py` is right
  there (strips images, keeps the file small).
- **Vork** wants buffers AND images embedded as bufferViews. A repack that inlines the BIN
  but leaves image URIs pointing at `textures/*.jpg` fails with *"restore a valid asset and
  its referenced files"*. Embed all images; the working sofa came out at 517 KB with 3
  images and 7 bufferViews.

Do not reuse `ph_get.py` output as a Vork asset — it has no textures to bind. Confirm binary
assets and their referenced files travel together before blaming the scene.

Real scale is preserved through the repack; check with
`vork ask scene.json '[{"node":"sofa","read":"bounds"}]'` and compare against the source
dimensions. The argument is a JSON **LIST** of question objects — a bare object fails with
`ask: questions must be a JSON list`.

## What materials alone can and cannot reach

Real CC0 textures plus a real HDRI close most of the "technical render" gap but stop
short of a photograph. Measured end to end on a furnished interior:

**Gets you there:** wood floor with grain, a real rug, foliage/sky through the windows
instead of a flat colour block, correct shadow direction. Reads as good archviz.

**Does not get you there** — the remaining tells, judged on the delivered 1080p frames:

- Fabric micro-detail. A 2k diffuse tile stretched once over a whole sofa loses the
  weave at camera distance; upholstery stays smooth.
- Flat walls. A beige albedo with no normal or roughness variation is smooth however
  good the lighting is; the eye reads CG immediately.
- Repeating wood grain. One tile over a floor makes an obvious loop.
- Nothing is dirty. No dust, scuffs or imperfect shadow contact.

**The lighting is authored, not simulated.** With HDRI plus sun only and no fill, an
interior with large openings measured **51% of the frame near-black** (mean luminance
0.155) — Vork at `std/path` cannot resolve that much inter-reflection in 64 samples. The
delivered look restored the missing bounce with broad soft area emitters the size of the
openings, so penumbra geometry stays roughly honest but the brightness level is a human
decision (0.9% near-black, mean 0.34). Say this out loud when reporting: it survives a
still and can betray itself in motion.

**So: materials make it good archviz; only a generative styling pass makes it a
photograph.** Present that as a choice about the GOAL, not a technical necessity — if the
ask is "communicate the house", textures alone are finished work.

## The std/final vs std/path quality trap

`std/final` is approximate GI at 8 samples; `std/path` is full bounce transport adaptive
to 64 samples with OIDN. At 1080p the cost is 5.4 s/frame vs 5.6-5.9 s/frame — a rounding
error — but the interior reads visibly flatter and blunter on `std/final`. **Choose
`std/path` for any delivered interior shot**; a 96-frame 1080p delivery measured 383 s.
Keep `std/final` for grey technical renders that will be styled anyway, where speed is
the only thing that matters.

## Placing cameras from an annotated floor plan

When the user marks a route on a plan, do NOT convert image positions to world
coordinates by eye. Derive the axis mapping from real geometry first, then place.

1. **Get the real bounds**: `vork ask scene.json '[{"node":"house","read":"bounds"}]'`
   (also for `sofa`, `rug`, any named part). This returns min/max on every axis, and
   those numbers already include the exterior deck.
2. **Decide which axis is up, and which two are the floor plane.** Query a node of
   known height (a wall, a ceiling, a camera at eye level) - the axis whose range is
   metres of headroom is up. Eye height for a walkthrough sits 1.5-1.7 in that axis.
3. **Match the plan's long/short side to the two horizontal extents** measured in
   step 1. A 28 ft x 32 ft plan maps to whichever world extents have that ratio;
   verify the ratio, do not assume X is width. The deck's known size is the
   tie-breaker when two axes are close.
4. **Only then map plan positions to coordinates**, and sanity-check each placement by
   querying a nearby named part rather than trusting the arithmetic alone.
5. **Verify every camera with vision before delivering.** A camera that lands inside a
   wall or outside the shell still renders a plausible-looking frame. Look at it,
   confirm the intended room is in view, and re-render if not - a wrong angle is worse
   than a slow one.

Set the camera node's translation for position and the `aim` node's translation for
direction; both are animatable tracks, so the same coordinates become a camera move or a
set of fixed stills depending on whether an `animation` block references them.

**Lead the aim.** Point the `aim` node at the NEXT waypoint, not the current one, so a
corner reads as a turn instead of a snap. Pin the final aim past the last waypoint so the
move settles looking into the destination room.

**Time the move by distance, not by frame count.** At walking pace (~1.2-1.4 m/s) put a
camera key at the arrival time of each waypoint: `t = 0.4 + cumulative_distance / speed`,
add a ~0.4 s settle at the start and a ~1 s hold at the end, then `duration = last_t +
hold`. A measured 6.9 m route through a small house came to 7.13 s / 171 frames at 24 fps,
which is what a walk through that plan actually feels like. Even key spacing in TIME warps
the path — long straight runs get hurried and tight turns crawl.

**Corner stills for a generative model need the camera backed into a corner looking
ACROSS the room**, wide (lens ~16-17 mm), so one image shows two or three walls plus the
floor. An eye-level shot down a corridor shows a single wall face and gives the image
model almost nothing to extrapolate from.

## Keyframe density, measured

If an image model is used to restyle stills, ONE keyframe is not enough: reprojection
matches at the source pose (mean abs diff 31/255) but loses **67-74% of the frame to black**
as the camera moves away from it. Multiple keyframes are the mechanism, not a refinement.
That is why reference-driven video tools ask for 2-3 images.

## Walkthrough video: level the eye, then measure before committing

- **Level the camera by construction.** Put the `aim` node at the SAME height as the camera.
  Any aim point lower than the lens pitches the shot at the floor, and the fix is the aim's
  geometry, not a post-hoc rotation. A level 1.6 m interior reads roughly 5% floor and keeps
  verticals vertical - check that on a still before rendering the move.
- **`render.duration` must cover the animation.** It is a scene field and it truncates the
  clip silently; set it to the last key time.
- **Measure the per-frame cost with a slice first.**
  `--frame-start 300 --frame-end 323 --out slice.mp4` renders 24 frames and reports the real
  time (measured 45 s warm = 1.9 s per 1080p frame at 8 samples), so the full length is an
  extrapolation rather than a guess. The slice also proves the move moves - but read
  `<slice>.mp4.camera.json` before concluding anything: a run of near-identical poses usually
  means the slice landed inside a pause, not that the camera is frozen.
- **Start exterior shots where floor geometry exists.** The slab ends at the exterior wall,
  so a camera outside it at eye height renders a flat wall with no ground and reads as
  floating over nothing however level it is (3/10 in review). The deck or any exterior slab
  is the place an establishing shot has something under the camera - check the start point
  against `vork ask house/floor` bounds first.

## Memory failures that are host RAM, not VRAM

Both of these are measured "using Windows physical and commit availability", so a free GPU
helps neither:

- `Slang compilation exceeded the available host memory limit (N MiB for this compiler)` at
  scene install. Retry when RAM frees, and/or render a TRIMMED copy of the scene holding
  only what the camera can see - keep the full scene json as the deliverable. Trimming took
  the same render from failing to completing.
- `denoising needs more memory; reduce resolution or use --set denoise=false` at 1080p. OIDN
  is CPU-side: watch free physical RAM, not VRAM. `--set denoise=false` works but needs far
  more samples than 8 (48 samples still read as visibly noisy in glass).

## Checking a camera path against the geometry

Sample the polyline every ~5 cm and test each point against wall boxes carrying their
opening intervals, plus a block list of furniture AABBs. Two pitfalls:

- **Use BOTH axes in the distance.** A metric that only measures penetration into the wall's
  thickness band reports 0.00 m for a point that is 0.3 m away along the span (and the
  reverse) - compute `hypot(span_overshoot, thickness_overshoot)`.
- **Walls alone are not enough.** A route can clear every wall and still walk through the
  sofa, the bed or a console; add every furniture AABB from the scene as a block, or the
  check passes on a path that clips furniture.
- Report the tightest clearance and where it happens. Passing a wall corner at ~0.11 m is
  fine and worth stating; 0.01 m is not.
