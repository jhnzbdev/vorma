# Raster drawing -> watertight 3D model

Applies to floor plans, elevations, sections, site plans — any 2D architectural raster that
must become a solid model. forma builds the geometry; this is the front half: getting real
numbers out of pixels.

Order of work matters. Each step below catches a class of error the next step cannot undo.

## 1. Calibrate the raster before believing anything

Never adopt a written coordinate list as truth. State the calibration explicitly: pixels per
unit, and the pixel rectangle of the overall envelope.

To find the envelope without guessing, erode the dark mask so 1-2 px furniture and leader
lines disappear and only thick wall strokes survive, then take long runs per row and column.

```python
import numpy as np
from PIL import Image
a = np.array(Image.open(path).convert("L"))
m = (a < 175)                      # threshold; 150-200 all work on line art

def erode(mask, k):                # keep features >= 2k+1 px thick
    out = mask.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            out &= np.roll(np.roll(mask, dy, 0), dx, 1)
    return out

w = erode(m, 3)                    # walls only; furniture lines are gone
```

Because the erosion is slow, restrict it to the envelope's bounding box rather than the
whole canvas. Then dump horizontal wall bands (rows whose long runs exceed a threshold) and
vertical bands (same, per column). Each band gives a position AND a thickness in px — the
thickness is what tells you exterior (thicker) from partition (thinner).

When you take a wall's extent with `.any()` across its band, a wall reads continuous
through its door gaps - jamb lines and swing arcs cross the band. Measure per-position
COVERAGE (mean dark fraction over the band) instead: a stretch below ~0.5 is an opening,
and that is where the doors actually are (section 3 classifies them).

```python
def runs1(v, minlen):
    out, i = [], 0
    while i < len(v):
        if v[i]:
            j = i
            while j + 1 < len(v) and v[j + 1]: j += 1
            if j - i + 1 >= minlen: out.append((i, j))
            i = j + 1
        else: i += 1
    return out
```

## 1b. Read the room labels, then tie each label to a wall-bounded rectangle

Room names and their printed sizes are text on the raster. Use the vision model first,
cropping tight regions (one room, one dimension string) so the small digits render at full
resolution instead of being read off a shrunken whole sheet.

**A `Request timed out` from vision is not `no vision model`.** Retry once before changing
method: the identical call usually succeeds on the second attempt, and falling back to OCR
on a single timeout silently downgrades every later label read (that is exactly how closets
and small rooms end up mislabelled). Only fall back after two failures, and say in the
report that you did.

OCR is the fallback. Fastest route on Windows: `winocr` (`uv pip install winocr pillow
numpy`), upscaling the raster 3x first because small plan text is otherwise missed - the
full snippet and the `IAsyncOperation` pitfall are in the `ocr-and-documents` skill.

The longer `winsdk` route drives the same Windows engine with more plumbing, for
line-level control (`uv pip install winsdk pillow numpy`):

```python
import asyncio, io
from PIL import Image
from winsdk.windows.media.ocr import OcrEngine
from winsdk.windows.graphics.imaging import BitmapDecoder
from winsdk.windows.storage.streams import InMemoryRandomAccessStream, DataWriter

SCALE = 3                      # upscale small plan text before OCR
img = Image.open(path).convert("L")
img = img.resize((img.width * SCALE, img.height * SCALE), Image.LANCZOS)
buf = io.BytesIO(); img.save(buf, "PNG"); data = buf.getvalue()

async def main():
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream.get_output_stream_at(0))
    writer.write_bytes(data)
    await writer.store_async(); await writer.flush_async(); stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    engine = OcrEngine.try_create_from_user_profile_languages()
    result = await engine.recognize_async(bitmap)
    for line in result.lines:
        w = list(line.words)[0].bounding_rect
        print(f"({w.x/SCALE:.0f},{w.y/SCALE:.0f}) {line.text}")

asyncio.run(main())
```

Assign every label to a room rectangle and CHECK the containment numerically (label px ->
world with the calibration). A label landing in the wrong room is a mapping error that no
render will show you.

Do NOT probe room bounds by ray-casting from the label to the nearest dark pixel: a doorway
is a gap in the wall, so a single ray escapes into the next room and returns a room twice
its real size (a 10 ft bedroom measured 20 ft). Cast several parallel rays and take the
nearest hit, or simply take the wall bands from step 1 and test which rectangle contains the
label.

## 1c. Seeing the plan as text (no vision model)

Render the wall mask on a character grid - 1 char per foot for the whole plan, 0.25 ft for
one band - and overlay OCR labels at their converted positions. This is how you check
adjacency, which rectangle a label belongs in, and where porch/garage steps are, entirely
in the terminal:

```python
for fy in range(41):                      # 1 row = 1 ft from north
    row = ''
    for fx in range(52):                 # 1 col = 1 ft from west
        cell = dark[int(fy*sy):int((fy+1)*sy), int(fx*sx):int((fx+1)*sx)]
        d = cell.mean()
        row += '#' if d > .5 else ('+' if d > .2 else ('-' if d > .05 else '.'))
    print(row)
```

`#` wall, `+` furniture/text, `-` light lines, `.` empty. Furniture reads as short runs
inside rooms; walls as full-length `#` bands.

Two label traps: read every room NAME off the sheet, closets included, and never infer
identity from size or adjacency (a label unreadable at 800 px can be plain at 2048 px -
`WIC` was). And a sheet may print a label twice (`PRIMARY BATH`, then `BATH` on the next
line): transcribe as printed and note the duplication rather than silently dropping it.

## 2. Cross-check every stated dimension against the drawn walls

**Resolution decides legibility, so ask for a better source before trusting small text.**
On an ~800 px sheet the same dimension came back as `9'x8'`, `9'x6'` and `9'-2"x8'` on
different passes; a 2048 px version of the same plan confirmed every printed room size
exactly and settled the closets and WIC. When numbers disagree between passes, that is the
signal to request a sharper image or the PDF (vector text is exact) rather than to average
the readings. Transcribe dimensions exactly as printed, feet and inches preserved, and keep
whole-foot rounding out of the spec.

When the sharper sheet arrives, do not re-derive from scratch: prove it is the same drawing
first (downscale to the old resolution and diff - a few grey levels means identical content,
just sharper), carry the coordinates over by the resolution ratio, and re-run the wall
extraction only as VERIFICATION (expect < 0.1 ft deviation). Deliver v2 with an explicit DIFF
against v1 that includes rows saying "no change": silence is not evidence of checking.

**Never hand a coordinate list derived from looking at the image to a build worker, or into
a build, as if it were the plan.** Reading a floor plan by eye and writing out wall
positions produces numbers that are confident, self-consistent, and wrong by feet — the
reader paraphrases room labels instead of measuring the strokes, and nothing about the
output signals that it was invented. Vision reading is fine for ORIENTATION (which corner
the deck is on, which wall the entry is in) and for naming rooms. It is not a source of
dimensions.

If you must seed a build before measuring, label it in the brief as a hypothesis to be
overwritten, and require the worker to report every boundary it changed and why. The five
plausible-looking splits below came out wrong when measured, each by 2-6 ft: closet depth,
kitchen depth, bathroom depth, deck position (skipped the south wall entirely), and entry
position (sat west of centre).

This is the step that decides whether the drawing is usable. A plan is "to scale" only if
every dimension printed on it reconciles with the wall positions you measured. Convert each
stated dimension from feet-inches to decimal feet (`13'-4"` = 13.333) and compare with the
measured span.

- **All stated dims reconcile within ~0.3 ft** -> the drawing is to scale; the raster is now
  the authority and any written coordinate list is demoted to a hypothesis.
- **Some reconcile and some do not** -> first re-read which run belongs to which room; a
  mis-assigned wall looks exactly like this. But if the overall envelope and a real feature
  (a garage door, a tub) still agree at one scale, the scale is right and only some rooms
  are drawn loose: that is a partially-to-scale plan, not a reading error.
- **None reconcile at any single scale** -> the raster is a marketing or not-to-scale
  drawing. Say so and do not present measurements as dimensions.

Convert with ONE scale taken from the sheet's overall dimension line, then report every
room's drawn size next to its printed size. Do not silently "fix" the drawing to match its
labels, and do not silently follow the labels over the walls.

**Read the dimension lines' tick positions, not just the text above them.** Ticks are where
the draftsman actually measured, and the text can contradict them (one sheet's top line had
ticks at 10.8 / 26.0 / 15.3 ft under text reading 12'-0" / 28'-0" / 12'-0"). Find ticks by
scanning the band a few px either side of the line for runs longer than the line itself:

```python
for x in range(x0, x1):
    col = m[y0:y1, x]                    # band around the horizontal dim line
    best = cur = 0
    for v in col:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    if best >= 5: print("tick at", x)     # ignore the 1-px line itself
```

When printed dims are mutually inconsistent but the envelope is exact, the raster is the
only self-consistent authority: build from it and publish the drawn-vs-printed table so the
discrepancy is visible instead of hidden.

**Check that the segment labels SUM to the overall before trusting any one of them.** A
bottom string reading 12' + 28' + 22' under a 52' overall is 10 ft over, and that is the
mechanism behind a porch labelled 28 ft while its slab edge, side lines and all four posts
are drawn at 21.9 ft. When the sum disagrees with the overall, every segment in that
string is suspect: measure the region from the drawing, keep what is drawn, and report the
contradiction rather than picking the label that sounds most plausible.

A written "first-pass" split list is the single most likely thing to be wrong, and wrong in a
way that still looks plausible (rooms swap, one zone's partition gets pushed, a closet
inherits space that belongs to the kitchen below it). Report every boundary you changed,
with the measured value and the reason — the user needs to see which authority you followed.

## 3. Read openings from the wall's own thickness profile

Do not eyeball doors and windows off a screenshot. Sample each exterior wall as a band a few
px deep across its full length and classify every sample by dark fraction:

| dark fraction of the band | reads as |
|---|---|
| > 0.55 | solid wall |
| 0.15 - 0.55 | window (thin double line / glazing) |
| < 0.15 | open (door, cased opening, or a genuine gap) |

Run this per wall, in units, and you get every opening's start, end and width at once. A
window reads consistently as the middle band, which is what separates it from a doorway
(zero) and from solid wall — that distinction is the whole reason to measure darkness
rather than width.

Swing arcs tell you which side a door is hinged, but on a 45-50 px/ft scan the arc is often
too coarse to resolve the hinge with confidence. Cut the opening to its measured width and
state that leaf direction and swing are undetermined; do not invent them.

## 4. Cut each wall, then assemble

Build every wall as its own box with its own openings cut BEFORE assembly. Never build a
hollow box and boolean it as a whole — cutters sized for the overall envelope miss real
openings and leave walls where a partition should be.

```
wall_south = box(28, 0.5, 9, at=(0, -15.75, 4.5))
  | cut(box(2.45, 1.6, 7.8, at=(-1.975, -15.75, 3.40)))   # door
  | cut(box(3.97, 1.6, 4.0, at=(-8.475, -15.75, 4.90)))   # window
  | mat("wall_ext", color=(0.86,0.84,0.80), roughness=0.9)
```

Rules that keep the acceptance test green:

- **Cutters must be TALLER than the wall** (9 ft wall -> cutter height 9-12, centred so it
  clears both faces) or the cut leaves a lid.
- **Door cutters must reach below the floor** — a door starts at z=0, so a cutter centred at
  z=1.5 with height 3 leaves a 0-ft sill. Centre the cutter so its bottom is negative.
- **Windows need a sill and a header**, so their cutter is centred above the floor and does
  not reach z=0. Give windows a 3-4 ft sill and a 7-8 ft head; a window cut from the floor
  reads as a doorway in every render.
- **Merge partitions into few named parts** with chained `| add(...)`. Each merged part is one
  clean WT/NM report and one glTF node — better than 40 single-box nodes.
- **Two collinear walls must overlap or be one box.** Runs that start and end at the same X
  with a small gap create two coplanar faces that flex to slivers.

## 5. The model is a massing shell, not a finished house

Deliver roofless walls with real voids. That is the correct output for a plan-to-3D task:
it makes the layout legible and keeps every part watertight. Do not add a roof, glazing,
door leaves or textures unless asked — they add nodes, break the plan read, and a vision
review of a correct massing shell will always complain the roof is missing. Say up front
that it is a roofless massing model so the critique is understood as scope, not defect.

Undetermined measurements to declare rather than invent: door swing direction, window
sash count when a wide opening shows one mullion, total stair rise when only treads and a
break line are drawn, and the height of any symbol (stove, fixture) drawn only in plan.

## 6. Verify against the drawing, not just against the manifold count

A watertight model can still be wrong. Render a true top-down view, then check orientation
explicitly: the deck, entry and any asymmetric feature must land on the same side as in the
source. Ask the checking model to confirm specific rooms in specific corners rather than
"does this look right" — a vague question gets a vague answer that hides a mirrored model.

State the calibration number in the report (px per unit, and the envelope's pixel rect).
It is the evidence that the model's dimensions came from the drawing rather than from a
guess, and it lets anyone re-derive any wall you report.

**When no vision model is available, verify numerically instead of skipping the check:**
convert each OCR label position to world coordinates and assert it lies inside the room
rectangle you assigned it; audit the exported GLB node names against your intended part
list; compare each built part's bbox from the forma eval against the wall band it came from.
Those three catch a mirrored or mis-mapped layout without a rendered image.

## 6b. After the build: audit the footprint and the marked regions

**Every part's bbox against the overall footprint, not just the manifold count.** An
exterior wall centred on a measured pixel band can sit a few cm OUTSIDE the boundary:
the drawn wall strokes and the dimension-line ticks do not end at the same pixel, so a
face calibrated from one lands past the other (a wall face at 15.88 m on a 15.85 m
footprint). Snap each exterior wall's centre so its OUTER face is exactly on the
boundary (`centre = thickness/2` or `W - thickness/2`), re-run the acceptance test (a
3 cm move does not change WT/NM) and report every part moved with was -> now. Slabs
and posts define the footprint exactly, so diff walls against them.

**The user's red circles on a marked copy are the brief.** Locate them by colour, not by
eye: high R with G and B low, connected components, take each cluster's centre. Map the
centres onto the sharp image by the resolution ratio, then re-read each region there at
2-4 px/char and list what is drawn - walls, opening width, door leaf and swing,
fixtures - comparing it with the built part's numbers in metres. The low-res marked
copy LOCATES the marks; it is never the measuring source.

## 6c. Room boundaries: the wall that CLOSES the space, not the nearest wall

The boundary in each direction is the wall that closes the space containing the label.
A stub spanning only part of a room's width (2.4 of 7.3 ft) is a partition or counter
INSIDE the room - adopting it as the boundary silently shortens the room (a 7x6 laundry
measured 5.5 ft deep). Prefer the wall that runs across the full width or pairs with the
garage/exterior wall, and cross-check against the printed size when two candidates both
exist. The inverse error: an open recess is not a room - a porch is where its slab edge
line, side lines and posts are drawn, not the whole area between the nearest two walls
(assuming the recess gave 31.5 ft for a 21.9 ft porch). When a parallel worker's spec
disagrees, re-measure that exact region at 2 px/char and answer per room with the
evidence, not by averaging.

## Splitting a plan build across parallel workers

When the user asks for 2-3 workers "if not overlapped", do not start N geometry
workers on the same house from zero. Every wall depends on one coordinate frame, so
N workers produce N different houses, and merging them costs more than the time saved.

Fix the shared convention IN EVERY BRIEF before dispatch, in exactly these terms:

- Origin (0,0,0) = south-west OUTSIDE corner of the overall footprint.
- X+ = east = right on the sheet; Y+ = north = up on the sheet; Z+ = up.
- Metres, converted with exactly 1 ft = 0.3048 m (carry the feet values too).
- Floor at Z=0, ceiling height stated, exterior and interior wall thickness stated.
- If the sheet's north arrow does not point up, record that separately; do NOT rotate
the layout, which stays in sheet orientation.

Then split so the two jobs cannot collide. The only genuinely non-overlapping pair
at the start is:

1. **Shell worker** (geometry): all walls, floor, ceiling, openings, exported with
   `--scene` and the `WT=ok NM=0 B=0` acceptance test, plus a room table
   `room -> x0,y0,x1,y1` in metres.
2. **Spec worker** (no geometry): the same plan measured independently into
   `spec.json` + a `check.py` that validates rooms inside the footprint, no room
   overlap, and every stated room size against its measured rectangle.

Both must be given the plan image and told to LOOK at it (vision) as well as measure.
A spec produced from pixels + OCR alone is usable but its label reading is the weak
link; re-check it visually once vision is available rather than trusting it.

A third worker (furnishing per wing) only starts AFTER the shell exists, because
furnishing needs the shell's room bounds.

**Parallelise by ARTIFACT, never by room into the same file.** One scene JSON has exactly
one writer: two workers placing furniture in different rooms of the same scene still
overwrite each other's nodes, and the corruption is silent (a room simply loses its
contents). When a job must be split, give each worker its own output file - a per-zone
fragment, a separate spec, a separate render - and merge afterwards. If there is only one
output file, run one worker and accept the serial time; that is cheaper than debugging a
merged scene.

### Diffing the two results (this is the accuracy check)

Match rooms by name but expect naming drift (`Closet 1` vs `Closet (Bed2)`,
`Two-Car Garage` vs `Garage`) and keep an alias map. Compare width, depth and origin
shift in feet:

- A **systematic offset** across most rooms of about half an exterior wall thickness
  (0.5 ft for 6" walls) is EXPECTED: one table holds wall bounds, the other room
  interiors. It is evidence the grids agree, not an error.
- Anything beyond that offset is a REAL mismatch. Report each with its magnitude and
  send it back to the geometry worker to reconcile against the plan; do not average
  the two numbers.
- Where one source merges open space into a single rectangle (kitchen/dining/living)
  and the other splits it, compare the UNION bbox of the split rooms against the
  merged one.

Both workers independently finding that printed room labels disagree with the drawn
walls is a finding about the DRAWING, not the build: keep the drawn geometry, record
the discrepancy, and never pull geometry toward the labels to make a table agree.

## 7. Validate the plan's numbers before building (a gate, not advice)

A plan that passes calibration can still be unbuildable: overlapping rooms, a room nobody can walk
into, a wardrobe inside a door's swing. Run the validator as a **gate** (non-zero exit stops the
build), fix every error, and read every warning. Port of the dream-house checks for our schema:

```
python scripts/validate_plan_port.py plan.json  # errors block, warnings inform
python scripts/validate_plan_port.py --selftest # 15 checks on a synthetic plan
```

The installed copy lives beside the build scripts, with `plan_gate.py` next to it so the room
builders call it automatically (see 'Wiring the gate into a build script' below).
The port is adapted from `ranahaani/dream-house` (MIT); see CREDITS.md.

What it checks, and why each one earns its place:

- **Room inside the house box, rooms not overlapping.** An overlap doubles floor area and hides
  behind a render that looks fine from one angle.
- **Every room has a way in, and is reachable.** "Has a door" is a local test; walk the **door graph
  from the entrance** instead, or a room whose only door opens into a sealed room passes.
- **A door touches a room and sits in a wall.** An opening floating in the middle of a room, or
  leading nowhere, is a hole in nothing.
- **The swing is the real quarter disc, not its bounding square.** A shrunk square is a tolerance
  choice that hides clashes: a wardrobe 10 cm inside a 0.9 m swing reads clean. Sample the disc and
  report the **blocked fraction** plus the **nearest blocked distance from the hinge** - a nightstand
  near the hinge is an error even at 5%, a wardrobe at the far arc is a warning.
- **Furniture is inside one room and out of every swing.** Corners inside the room with a stated
  tolerance (0.03 m), not just the centre.
- **Warnings worth reading:** room smaller than its type needs, bed with no 0.5 m beside it, wardrobe
  with under 0.9 m in front, two pieces overlapping, door under 0.7 m.
- **Key openings by identity, never by name.** Opening names are usually the room's (`master`,
  `kitchen`), so a window and a door in one room collide; a dict keyed by name keeps the last one
  and the door graph silently loses edges (rooms then report as unreachable). Dedupe names at
  load time, or key by index.
- **State the tolerance, and test the port on the source's own sample.** A validator tuned until
  its own sample passes is not a validator: a `0.15 * leaf` shrink hid a real 10 cm wardrobe clash.
  Write the tolerance into the rule (0.03 m), run the port on the upstream sample plan, and compare
  findings with upstream's own report - 0 errors plus a couple of honest warnings against their
  0/0 is the expected shape: same signal, fewer misses.

Two ideas from the same repo worth keeping next to it:

- **Layout by bands.** When only a room list exists: public rooms to the street, a corridor through
  the middle, private rooms (bedrooms with their baths) at the back, service next to the dining. It
  is a prior, not a solution - pack rooms exactly, never stretch them to fill a band.
- **Place furniture on the longest free run.** Per wall, subtract the spans of doors, windows and
  arches (plus a margin), take the longest remaining run, and put the bed/sofa there. Then trim the
  piece back out of any swing - never move the door to fit the furniture.
- **Draw the plan back over the sketch and score it.** Precision (plan wall pixels on sketch ink)
  and recall (sketch ink the plan explains), both within ~0.12 m. Read below ~0.8 precision as
  walls drawn where the sketch has none, and below ~0.7 recall as sketch walls missed. This is §2's
  reconciliation as a number instead of an opinion.
- **Reuse the door graph for the camera tour** (the reel): entrance first, then room to room
  through shared doorways, because that is the only path a person could actually walk.

### Wiring the gate into a build script

A gate run by hand is a gate that gets skipped. Each room build should derive its own one-room
plan from what it already knows - the room rectangle constants, the door opening, the measured
furniture AABBs - and call the gate before it writes its scene:

- **Fit into a scratch file, gate, then write.** Run the fitting loop against `<OUT>.fit.json`,
  gate the measured bounds, and write `<OUT>` only when the gate passes; on failure print the
errors and exit non-zero. A blocked build must leave no half-bad scene behind, and must not be
able to leave a stale scene that looks fresh.
- **A 2D plan cannot see height.** Gate only floor-standing pieces (min y under ~0.3 m): a pillow
  on a bed, a frame on a wall, a lamp on the ceiling and a kettle on a counter all overlap the
  floor footprint of what they sit on or under. Filter by measured min-y, not by a name list.
- **Asset bounds are not static.** A glb's AABB only exists once the scene is built, so gate the
  geometry you compute exactly (joinery, built-in appliances) and PRINT which assets were not
  gated - never guess their footprints to make the plan look complete.
- **Map the axes explicitly.** Vork is Y-up with the floor plane (x, z); the validator is 2D
  (x, y). Room `(RX0, RZ0, RX1, RZ1)` goes in as `(x0, y0, x1, y1)`, and a west-wall door spanning
  a z-range becomes a hole at `x = RX0` over that range. Write the mapping in one helper, not in
every call site.
- **Trust the room constants only after checking them against the built extent.** When a piece
  built from a room's constants sits outside the declared room (a fridge past the "room" z1), the
  constant is describing the main run, not the room: fix the room rectangle and say so, rather
  than gating against a box that the geometry never respected.
- **Prove a gate in both directions.** Show it PASSING on the real rooms, then move one piece
  into a wall or a door swing in a scratch copy, show it BLOCK, and delete the copy. A gate that
  has only ever passed is untested.

## Delegating this to a subagent

This front half is measurement, and measurement needs iteration — hand it off rather than
doing it in a chat turn. Put the whole thing in a brief file and have the worker read it, so
the procedure survives a context reset: source image path, coordinate system and which axis
is which, wall/partition thicknesses and wall height, the room schedule in the plan's own
words, the build rules from section 4, the acceptance test, and the render requirements.

Two things the brief must force the worker to do, because both were skipped when they were
left optional:

- **Reset the forma scene first.** The MCP scene is a live accumulator shared across
  sessions; earlier test parts (calibration boxes, discarded attempts) export alongside the
  real model. `tx reset`, then check the eval's `parts=N` against intent.
- **Report every boundary changed and every measurement undetermined.** Without this the
  worker silently substitutes its own numbers and the user is told a confident model is
  correct when half its partitions moved.

Publish the .forma source next to the .glb and the renders. The `.forma` file is the editable
artifact — a dimension correction is a one-line edit and a re-export — while the .glb is a
dead result. Never hand over only the glb for a drawing-derived model.
