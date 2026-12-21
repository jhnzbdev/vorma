---
name: builder
description: Build watertight 3D with forma (Forma-Pipe) and render it with Vork.
---

# Builder - watertight 3D from Forma-Pipe code, rendered in Vork

Forma is a pure-Rust headless modeling engine (v0.4.2 at the time of writing) that turns
declarative `Forma-Pipe` code into watertight polyhedral solids. Z is up, numbers are
unit-agnostic (default metres - declare `units("mm")` for CAD-sized parts).
Vork renders the exported `.glb` scenes on the GPU (Vulkan).

## Answering "can we do X" about this toolchain

When the user asks whether forma can do something, he is asking whether YOU can, using the
tools — not what the binary contains. Answer that question: the pipeline, and which step is
yours rather than the engine's.

**Before promising a render, find out what the deliverable is consumed by.** Asked for a
walkthrough, the honest first question is "is this the finished video, or an input to a
generative model?" — because it decides the render profile, the lighting effort and whether
any of that work survives. Rendering 100 look-dev frames for something a diffusion model
will overwrite is pure waste, and he will say so ("lighting and shaders don't matter,
the diffusion model will handle it").

**Match the effort to the deliverable at every step, not just the last one.** When the
output is reference material for a generative model, the whole job is *structure*: correct
walls, correct openings, correct camera path, right proportions. Ship that at the fastest
profile that still reads clearly. Do not tune exposure, do not compare lighting variants,
do not add fill emitters. Speed IS the specification.

**That instruction has a lifetime, and it expires when the deliverable changes.** When the
generative step is dropped and the render itself becomes the product, an earlier "lighting
doesn't matter" must be revisited out loud, not silently kept in force -- the same words
that were right for a reference pass are wrong for a photoreal one. Real look-dev in Vork
means: HDRI ambient, area lights at the actual fixture positions, a PORTAL light at every
window so daylight enters instead of leaking, roughness variation (a perfectly uniform
wall reads as CG instantly), bump/normal detail, and bevels on hard box edges. On 8 GB of
VRAM the sample cap is SCENE-dependent, so measure it per scene rather than trusting a
number: 96 held on a simple shell but OOM'd on 11 of 15 shots of a furnished house, where
64 was what actually fit, and 128 never fits while other apps hold memory. Start at 64,
raise until it OOMs, and keep the high count for STILLS -- motion hides sampling noise, so
a video is fine at a fraction of a still's samples.
Judge the result against the previous still, and report what did NOT visibly change as
honestly as what did.

Keep it to 2-3 sentences plus the next action he must take. Do NOT open with a
route-comparison table of "three ways, cheapest first" — he reads that as a menu he has to
choose from, which is the thing he most rejects. State the decision, then what you need
to proceed (a file, one known dimension). He asks for depth when he wants it; when he has
to say "give me short ans" twice, the answer was already too long.

When he asks whether a cheaper or smarter route exists, he means **search for an existing
tool and name it**. Search GitHub with `gh search repos` on several concrete phrasings before
answering. A brute-force pipeline (style every frame, generate every sample) is not a
workaround — he will reject it as "not a good alternative", because the existence of an
automation he did not have to invent was the whole question. Report real repo names with
stars and what each one actually does; do not theorise about technique without them.

The recurring case: forma has no vision. A floor plan image does not "go into forma" —
you read the drawing into coordinates and forma extrudes them. Say that plainly instead
of explaining for paragraphs what the engine cannot perceive.

When he RESTATES the pipeline back to you as a question — "so X gives 8 frames, then
propagation copies it, then we have the video?" — answer **yes or no in the first word**,
then fix at most the one word he got wrong, then stop. Do not use that turn to introduce a
new option, a table, or a proposal. A restatement is him checking his own model of the
flow; a fresh menu in reply reads as not answering, and he says so ("you didn't answer my
question"). Reserve new options for a turn where he asks for them.

**Do not move the goalposts when a test comes back disappointing.** If you agreed to try
route A, ran it, and it fell short, the next turn presents the SHORTFALL and a choice
between "this is enough for your goal" and "the other route fixes exactly these things" —
it does not announce that the other route is now needed. He tracks agreements and will call
it out ("we decided we will use only those, and now you are saying we have to use X
again"). Frame it as a decision about the GOAL ("does it need to be a photograph, or does
it need to communicate the house?"), never as a technical necessity you have discovered.
Getting from "no AI" to "AI after all" is legitimate ONLY as his pick between two
accurately-described outcomes.

When he asks who or what performs a step ("who's the propagation? you?"), name the
PROGRAM and separate the two roles plainly: the program does the arithmetic, you drive it,
verify the output and fix it when it is wrong. Do not let a step sound like agent magic.

Explain a pipeline as a chain of CONCRETE FILES: what goes in, what comes out, at each
step. "Nano Banana makes it photoreal" means nothing to him until you say "you hand it
`hero_1080p.png` and it hands back one restyled picture" — otherwise he asks "where are we
going to use that? the picture?" Use plain-English mechanism (a colourist paints 8 frames,
a machine copies that paint onto the other 184), never the technique's name. Model names,
stage names and acronyms are labels, not explanations.

Never propose a per-frame generative pipeline — style all 192 frames, generate every
sample. He rejects it outright ("not a good alternative") and he is right: through a
browser UI at ~1 image/minute it is hours of driving a web page that breaks partway. Find
the keyframe-plus-propagation route, or the tool that makes the brute force unnecessary,
and name that.

## Where things live (this machine)

- MCP server binary: `D:\Blender 5.2\Rust-Blender\forma\target\release\forma-mcp.exe`
- CLI binary: `D:\Blender 5.2\Rust-Blender\forma\target\release\forma.exe`
- Repo (READ ONLY — user's project): `D:\Blender 5.2\Rust-Blender\forma\`
- Blender: `D:\Blender 5.2\blender.exe` (5.2.2 LTS)
- Hermes MCP entry `forma` already in `profiles/blender/config.yaml`, 4 tools enabled.

## The one rule that bites: `--scene`

Without `--scene`, a multi-part model exports as ONE merged node named `forma_mesh`.
With it, every named part becomes its own glTF node (`boss`, `cap`, `plate`).
Verify with a GLB JSON-chunk audit: `nodes=N meshes=N` + names list.

- CLI: `forma eval --strict --scene --out model.glb model.forma`
- MCP: `export(path="model.glb", scene=true)`

## Adding the MCP entry, and what a restart actually fixes

Add the entry by editing the CURRENT profile's `config.yaml` under `mcp_servers:`
(`<your agent's config dir>/config.yaml`) — do not assume
`hermes mcp add` scopes to the profile you are running as. Back the file up first.

No gateway restart is needed to use the new tools. MCP servers are spawned per session,
not by the gateway, and Hermes re-scans `mcp_servers:` (see `.mcp-discovery.lock`), so
the `mcp__<server>__*` tools appear in the live toolset and are callable straight away.

To confirm the CLI registry agrees, the profile flag is GLOBAL and must sit BEFORE the
subcommand: `hermes -p blender mcp list` / `hermes -p blender mcp test forma`. The `mcp
list` and `mcp test` subcommands have no profile flag of their own, so `hermes mcp test
forma --profile blender` is wrong. A healthy result reads `✓ Connected (<n>ms)` plus the
tool list.
The `hermes update` pulled code but did not restart gateways warning is a DIFFERENT
problem — stale Python modules in the running gateway, unrelated to an MCP entry —
and answering a restart question about MCP with yes is wrong. A restart would only
clear that warning, at the cost of dropping the session.

To prove an MCP server works, call its tool through the MCP interface and quote the real
return (`OK [2.53ms] parts=2 unit=mm`, per-part `WT=ok NM=0`). Speak stdio JSON-RPC
directly (`initialize` -> `notifications/initialized` -> `tools/list` -> `tools/call`)
only when the tools are genuinely absent from the toolset. Never report a CLI run of the
underlying binary as an MCP test.

MCP tool schemas as built:
- `eval{code, strict}` — returns `parts=N unit=xx`, per-part `V/F/WT/NM/B/g/vol/bbox/size/tags`
- `inspect{topic}` — `scene` topic explains the multi-node graph
- `tx{action, tag}` — checkpoint/rollback/undo/reset
- `export{path, part?, scene?, size?}` — `path` is required

## Reading the eval diff (this is the acceptance test)

Accept only `WT=ok NM=0` per part and `B=0` (no boundary edges). `WARN: micro-sliver faces`
is cosmetic at bevel widths that clash with segment counts, not a failure.

`g` is NOT part of the acceptance test. `g>0` is normal on any wall or railing that has a
through-opening cut into it — a `cut` leaves the opening's inner shell facing inward, so the
part is one solid with a tunnel. Judge on WT/NM/B only; rejecting on `g>0` throws away
correct geometry.

`eval` ACCUMULATES into the live scene, it does not replace it. A calibration box or a
discarded attempt stays in the export. Run `tx reset` immediately before the final build,
and check the eval's first line (`parts=N`) equals the part count you intended.

**Every named assignment is a part, so never keep a piece AND its merge.**
`w_north = box(...)` followed by `walls = w_north | add(w_east)` exports the same geometry
twice (both `w_north` and `walls` are nodes, and the volumes add up). Either chain the merge
inline (`walls = box(...) | add(box(...))`) or keep the pieces as the exported parts and drop
the merged name. Pick one and count `parts=N` against the intended list.

## Blender import gotcha — MUST weld before manifold checks

glTF splits vertices per-normal/per-UV. Imported meshes report every edge non-manifold
(e.g. `boss` 576 v / 576 non-manifold edges) even when the source mesh is perfectly closed.
Fix: `bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)` before counting
`e.is_manifold` / `e.is_boundary` / `bm.calc_volume(signed=True)`.

Sanity cross-check: the welded vertex count must equal forma's reported `V` per part
(192/12/316 for the reference model) — that proves nothing was lost or duplicated.

## Blender render recipe that works here

- `bpy.ops.wm.read_factory_settings(use_empty=True)` then `bpy.ops.import_scene.gltf(filepath=...)`
- Engine: iterate `('BLENDER_EEVEE_NEXT','BLENDER_EEVEE','CYCLES')` with try/except —
  **do not** probe `bpy.types.RenderEngine.__subclasses__()` for `bl_idname` (HydraRenderEngine
  has no such attribute and kills the script). This box resolves to `BLENDER_EEVEE`.
- `sc.eevee.use_gtao` does NOT exist in 5.2 — wrap EEVEE tweaks in try/except.
- Frame camera from the actual world-space bbox (join all parts' verts), not from a guess.
- .glb from forma is scaled to METRES even when modelled in mm: a 47 mm part imports at
  max Z = 0.047. Divide by 1000 if you need mm in Blender.
- Render multiple views by moving one camera; print each PNG path + size so you can verify.
- A straight-down plan view is DEGENERATE for `to_track_quat('-Z','Y')` — the camera view
  axis is parallel to the up axis. Set `cam.rotation_euler = (0,0,0)` and put the camera
  directly above the centre instead of calling look_at; then the model's +Y renders as up.
- A roofless "dollhouse" shell is the CORRECT deliverable for a plan-to-3D task. Vision
  review will fault the missing roof, glass, door leaves and textures. That is expected of
  a massing model, not a defect to chase — check openings, room positions and orientation
  instead.
- The same applies to an EXTERIOR shot: with no roof, siding or ground plane, a camera that
  starts outside sees an open-topped box. Before rendering an outside-in tour, say plainly
  that the exterior is bare massing (or add roof/siding/ground), so the first seconds of the
  video are not a surprise.

## Forma-Pipe quick reference

`name = expr | op | op`. Primitives: `box(sx,sy,sz,at=,z0=)`, `cyl(r,h,segs=,axis=,at=,z0=)`,
`cone`, `sphere`, `torus`, `pipe(ro,ri,h)`, `extrude2d(poly, z0, z1, holes=)`, `revolve`, `loft`, `thread`,
`arc_tube`, `tube`, `text3d("TEXT", height=, depth=)`, `load("f.glb|obj|stl")`.
Ops: `add`, `cut`, `intersect`, `bevel(vertical|top_rim|bottom_rim|outer_rim|sharp|all, w, segs=)`,
`shell(t,open_top=)`,
`subsurf`, `extrude(faces,d)`, `inset`, `move/rot/scale`, `align(x|y|z,min|center|max,val)`, `on`, `align_z0`,
`mirror(x|y|z)`, `array(n,step)`, `radial(n,r=,axis=)`, `mat(name,color=,metallic=,roughness=)`, `color`,
`section(part,z)`, `clearance(a,b)`, `units("m|cm|mm|um|in|ft")`.

Pitfalls: `at=` is the CENTRE of the primitive, not a corner — `box(1,1,1,at=(0,0,0.5))`
yields bbox `[-0.5,-0.5,0]..[0.5,0.5,1]`. Derive `at` as the midpoint; use `z0=` only to pin
the bottom. `at=` must be a full 3-tuple even when `z0=` carries the height —
`cyl(r,h,at=(x,y),z0=z)` fails with `expected 3-tuple (x, y, z)`. Make through-cutters
TALLER than the target; overlap joins by ~0.02 instead of kissing at zero thickness;
`bevel` BEFORE `shell` on enclosures; batch hole cuts with an `at=[...]` list rather than
chaining `cut()`. Several `| add(box(...))` calls merge into ONE named part reporting a
single WT/NM — use that to collapse a set of partitions, treads or railing bars into a few
exportable nodes instead of dozens. `add`/`cut` are piped ops with the left operand implicit:
`x | add(y, at=...)` works, a line that STARTS with `add(...)` fails `missing operand`.
`mirror(axis)` DUPLICATES the geometry inside the same part (`nacelle | mirror(y)` gives
both sides in one WT/NM report), which builds a symmetric set without naming the half.

`forma spec` for the 355-token reference — it is more current than any remembered copy,
but it is NOT exhaustive: it omits `text3d`, `load`/`import`, `bezier`, `nurbs`, `sweep`,
`checkpoint`/`rollback`/`undo`, and `extrude2d(holes=)` — all of which work (verified on
v0.4.2). `del` is the exception: the binary's own help lists it, but the parser answers
`unknown identifier 'del'`, so a helper you do not want exported must be inlined into the
part that uses it. `inspect(topic=)` also takes `deform|curves|uv|remesh|scene`.
The repo also ships its own `SKILL.md` and `llms.txt` at its root; read those before
improvising syntax from memory or from the MCP tool descriptions, which are a summary.

## Importing external assets with `load()`

`load(str)` pulls an existing mesh into the scene, so downloaded props (furniture, vehicles,
scanned objects) can be placed alongside Forma-Pipe geometry. Verified kwargs:
`path, file, yup, rot, rotate, at, center, z0` — so `at=`/`rot=`/`z0=` place a prop by
coordinate with no GUI step.

- **Import .stl or .obj, not .glb/.gltf.** glTF splits vertices per-normal/per-UV, so a .glb
  arrives `WT=BAD NM=4` and `strict` rolls it back even though the source mesh is closed.
  `.stl`/`.obj` are welded single-shell formats and import clean.
- **`union=true` in the error message is a trap.** On a multi-shell import forma reports
  `has overlapping/self-intersecting shells (15 components; use union=true)`, but `load()`
  rejects `union` as an unknown keyword. Do not pass it; convert the asset to `.stl` instead.
- A `.glb` that does import partially can be inspected with `strict:false` to read its
  vertex/face counts and plates before deciding whether it is worth converting.
- Imported parts carry a single `imported(N)` tag rather than semantic face tags, so
  `bevel(vertical, ...)` and friends will not find edges on them.

## What forma geometry does NOT carry into a renderer (measured)

Three defects in forma's export that bite every downstream renderer. Check all
three before blaming the renderer for a bad look:

1. **UVs are in METRES, not 0-1.** A tiled PBR material stretches to one texel
   across the whole wall unless you scale the UVs. Vork needs a custom Slang
   program to rescale UV0; a stock `std/openpbr` binding looks wrong.
2. **No inner/outer material split.** The perimeter walls are a single material
   name, so the interior paint and the exterior siding cannot differ. Interior
   shots therefore show the exterior material or vice versa.
3. **NO textures are exported** (`IMAGES 0`); `TEXCOORD_0` survives. Every
   material must be re-bound by name in the renderer.

Material names forma emits: `deck, floor, wall_int, stair, iron, wall_ext`.

## Vork: HDRI is first-class, use it for any sky

Do NOT fake a sky with a coloured backdrop (a flat blue `render.background`
reads as a fake block instantly and is the single biggest realism killer).
Vork has real HDR environments:

- node `shape: "environment"` + `std/environment_image`
- `vork std environment <file.hdr>` returns BOTH the environment radiance AND a
  matched sun (rotation quaternion, ~0.92 deg disc, ~4.29 W/m2)
- `render.background: environment` makes camera escapes see the real sky

Poly Haven normal maps are tangent-space **+Y (GL)**: use the `nor_gl` variant.
`nor_dx` inverts the bump direction.

## A stacked sub-workstream's self-report is not the artifact

When a sub-workstream reports "rendered 4s 1920x1080" while still running, verify
with ffprobe before repeating the claim. A mislabelled interim render (1280x720,
2.08 s) was reported as the 1080p deliverable; the file on disk disagreed.

**A step counter that has not moved is not evidence of a stall.** A workstream showing
"0 of 5 steps done" for fifteen minutes may be rendering continuously — the label only
advances when a whole planned step completes, and look-dev iteration lives inside one step.
Check the output directory for fresh artefacts (`ls -lat`, count PNGs, look at mtimes)
before telling the user it is stuck. Reporting "it's stuck" to a user whose job is running
fine costs trust, and telling them "it's working" without looking is the same error inverted.

## Where forma stops and Blender starts

**This project stays in forma.** The user builds in forma and exports; Blender is a
downstream option used only when a task genuinely needs it, never the default. Never
reframe a forma workflow as a Blender workflow, and never assume Blender is the styling
layer — he corrected this twice in one session, so treat it as settled fact.

**The renderer is VORK**, not Blender: `D:\Blender 5.2\Rust-Blender\Vork\vork.exe`, in the
same `Rust-Blender` folder as forma. It is a GPU render engine for agents, driven by
`scene.json` + Slang, and it imports forma's `.glb` directly. He has already rendered a
forma export with it. Verified detail — node types, material binding by name, camera
animation, measured frame times on the RTX 4060, depth/normal channels, placing cameras
from an annotated floor plan, and the asset packing Vork requires:
`references/vork-rendering.md`.

Filling a shell's openings with real windows and doors (frame, glass, sill, casing), and
which wall spans are solid enough to hang things on: `references/vork-house-openings.md`.

Check the sibling folders under `D:\Blender 5.2\Rust-Blender\` before asking him where a
tool lives — `search_files(target='files')` there lists forma, Vork and the rest in one call,
which answers most "which engine / which binary" questions. Asking one he has already
answered twice reads as not listening.

Do not substitute a Blender art/production skill pack for this one. They are different
layers and do not overlap:

- **forma** = a geometry kernel. Parametric, headless, no GPU, ~5-17 ms, and it REFUSES
  to hand back non-manifold output (`strict` rolls back). Right tool for mechanical parts,
  CAD dimensions, threads, booleans, anything that must be watertight.
- **Blender** = a renderer-first tool that tolerates bad topology. Art/UV/retopo/lookdev
  playbooks (e.g. the 94-skill `arjun988/blender-skills` pack) execute through the
  BlenderMCP addon driving a RUNNING Blender GUI session. They know nothing of Forma-Pipe
  and will produce non-watertight meshes for a part forma gets exact in one line.
- The chain that works: **forma builds the watertight geometry -> export .glb -> Vork for
  materials, lights, camera and render**. Re-link textures by material name at that step,
  because forma exports zero images. Reach for a Blender art pack only if a task genuinely
  needs a Blender-only feature, and then verify the BlenderMCP addon runs on the installed
  Blender major first — those addons break across majors.

A skill pack is taste and process; the MCP tool is capability. Whatever art pack is
installed, the Forma-Pipe conventions in this file still govern the geometry step.

## Drawing-driven builds

Turning a 2D drawing (floor plan, elevation, section) into a watertight shell has its own
order of work: calibrate the raster to real units, cross-check every dimension the drawing
STATES against the walls it DRAWS, then cut each opening in its own wall before assembly.
Do not build from a written coordinate list without that check — a "first-pass" list is a
hypothesis, the raster is the artifact. Full procedure in
`references/raster-floorplan-to-3d.md`.

Validate the plan's NUMBERS as a gate before any build (overlapping rooms, a room nobody
can reach, furniture sitting in a door swing): §7 of the same reference. The stdlib-only
port is `scripts/validate_plan_port.py` (`--selftest`, then `plan.json`;
exit 1 blocks). A plan can be perfectly calibrated and still unbuildable.

Parallelising one plan across several workers has only one safe split (shell vs
independent dimension spec, then a numeric diff of the two room tables): fix the
coordinate convention in every brief first, or the workers build different houses. Same
reference. The spec worker's validator ships as `scripts/check_spec.py` - run it on any
`spec.json` of this shape and it reports containment, overlaps, the area budget and every
stated-vs-measured mismatch.

## Third-party assets (furniture, props)

`load()` reads `.glb`/`.obj`/`.stl` only, and downloaded furniture is an OPEN SHELL, not a
solid — so it never passes `strict=true` and cannot be a boolean operand. It IS fully
usable as a placed prop inside a forma-built room: load it, `| scale(1000)` (Poly Haven
glTF is metres), place it, export `scene=true`. Textures are dropped on export; UVs and
the material NAME survive. Poly Haven is the default source (CC0, public API, no account);
Gazebo Fuel ships `.obj` so it needs no packing step but is often CC-BY.
Full detail, the licence table and the measured invariants:
`references/third-party-assets.md`. Fetcher: `scripts/ph_get.py`.

## Verifying a camera move before you trust it (Vork)

Never judge a walkthrough by eye on a contact sheet — measure the rendered
`<out>.mp4.camera.json`, which Vork writes beside every video. It holds per-frame
`R`/`t`, so you can reconstruct the exact pose: `pos = -R.T @ t`, forward = `R[2]`
(row, not column). Compute and check:

- **pitch spread** — `asin(fwd.y)` across the clip. A large spread means the aim
target travelled toward the camera and tipped the view at the floor.
- **yaw rate** — `unwrap(atan2(fwd.x, fwd.z))`, diffed. Above ~2 deg/frame at 24 fps
  reads as a whip pan.
- **per-frame step** — `norm(diff(pos))`. A run of zeros at frame 0 = keys that do not
  start at 0, i.e. a frozen opening.
- **camera height** — should be exactly the eye height on every frame.

The two defects this catches every time: aiming at a MOVING point that closes on the
camera (the look-ahead distance collapses as the path ends, so pitch dives), and
building yaw by blending two headings computed in different `atan2` branches — align
the second yaw into the first's unwrapped branch before blending, or the camera spins
~360 deg in one frame.

**Author the move as a constant eye line, not as look-at targets.** Height locked,
pitch locked to a small negative angle, and yaw taken from the path tangent after
box-smoothing ~0.7 s. That gives a tripod-steady horizon with zero floor dips, and it
is what a diffusion model can actually track. Use a look-at target only for the final
beat (turning into a room), and keep the target at least ~2 m away.

Path-side checks worth doing before rendering, all cheap in numpy against the imported
`house.glb` triangles (parse the GLB yourself; `trimesh` is not installed for
`python3` here, but `numpy` is): min clearance of the camera polyline to every
non-floor triangle, and a segment/triangle (Moller-Trumbore) test that no step crosses
a wall. Report both numbers — 0 crossings and >0.3 m clearance is the pass mark.

Also verify the shot actually CONTAINS the furniture: project the sofa's world verts
with the per-frame `K` matrix. A path that starts beside the sofa can walk away from it
and show 0 % coverage for the entire clip while still looking fine frame by frame.

## Working dirs, and the disk ceiling

Build in the profile scratch dir, never inside the forma repo:
your scratch dir (`$TMPDIR` or `<task-scratch>/`)
Publish finished artifacts to `.../cache/forma-test-output/` when the user should look at them.

**That C: path is only for scripts, briefs and small outputs.** C: is a 192 GB drive that
runs near-full, and this pipeline is disk-hungry: a 192-frame 720p run with passes and
propagation caches costs ~8 GB, and a full C: does NOT report out-of-space — it surfaces as
`OSError: <n> requested and 0 written`, `libpng error: Write Error`, or a render that dies
mid-sequence. Put frame sequences, texture sets, HDRIs and caches on `D:`; land only the
final PNGs/MP4 on C:. `df -h /c /d` before a long render, and again after a write error
before re-running anything.

**The renderer's scene JSON is the source of truth, not the exported `.glb`.** The `.glb`
holds the shell (walls, floor, ceiling); furniture, windows and lights live as separate
asset references plus transforms in the scene JSON. Handing the user `house.glb` to open
in Blender gets them an empty house and a "nothing inside it" complaint. To let them
inspect it in Blender, assemble the scene: parse the JSON, import the shell and every
referenced asset at its transform, save one `.blend`. Say this up front when they ask to
look at the model.

**Never leave reusable pipeline code in a `tmp_*` directory.** Packer, per-room builders,
camera solvers and the animated-tour script are the actual product of a furnishing run; a
scratch dir named `tmp_*` invites deletion and the next room re-derives everything. Copy
them, with the scene JSONs, into a named project folder (e.g.
`scripts/`, `scenes/` and `examples/` in this repo) plus a README recording the work order,
the measured render times and the traps already paid for. That README is what makes the
second room cheaper than the first.
