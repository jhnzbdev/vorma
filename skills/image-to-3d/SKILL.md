---
name: image-to-3d
description: Turn a floor-plan photo, a hand sketch or a room list into a checked plan and a furnished 3D house. Runs an interview, reads the drawing into exact numbers, lays rooms out, validates the plan and draws it back over the sketch before anything is built - then hands the plan to the builder skill (forma + Vork) to model and render.
---

# Image to 3D

A floor plan, a sketch or just a room list goes in; a checked plan and a furnished 3D house come
out. This is the front half of the pipeline: it is where reading the image, laying out the rooms,
validating the numbers and drawing the plan back over the sketch happen. The back half - exact
solids with forma, renders and the walkthrough with Vork - is in `skills/builder`.

Adapted from [dream-house](https://github.com/ranahaani/dream-house) by ranahaani (MIT). Its
Blender rendering engine is not part of this repo; here the build is forma + Vork. See
`CREDITS.md` for the full notice.

The quality bar: a plan the owner recognises as theirs, with nothing that could not be built -
no wardrobe door hitting a counter, no bed blocking a door.

## The four stages

Each stage ends in something the user can check, so mistakes surface while they are cheap.

1. **Interview** (one sitting): what is being built, where, in what style, at what size.
2. **Plan**: the image read into numbers, checked against the drawing, confirmed once.
3. **Validate and draw**: the plan checked for what makes a house unlivable, then drawn back
   over the sketch and scored.
4. **Build and render**: hand the plan to the builder skill (forma solids, Vork renders).

## Stage 1: the interview

Read `references/intake.md` and follow it: a few grouped questions with sensible defaults
(home type, country - it sets style, usual rooms and units -, sketch or room list, sizes,
colours per room, furniture, gate and garden), ending in one confirmation sheet so the build
lands in one go.

- **Drawing with measurements**: read the labels; they beat pixels every time (drawings are
  never to scale).
- **Drawing without measurements**: ask for the outer size and each room's size (offer feet or
  metres). If the user does not know, derive room sizes from the drawing's proportions and
  confirm them.
- **No drawing**: ask for the room list with sizes, offering typical sizes for their region
  (`references/styles.md`), and the plot size.

## Stage 2: the plan

Write `spec.json` (format in `references/spec.md`), then:

```
python scripts/spec_to_plan.py examples/roomlist_spec.json        # -> plan.json + walls.json
python scripts/validate_plan_port.py examples/roomlist_plan.json  # errors must be zero
python scripts/draw_plan.py examples/roomlist_plan.json examples/roomlist_walls.json --out output/plan.png [--sketch sketch.jpg]
```

Reading a drawing into the spec, in this order:

1. Orient it so the street (gate, main entrance) is at the bottom; the engine puts the front at
   the largest y.
2. Find the outer wall box in pixels and its labelled size: that gives px per metre on each axis
   separately (hand sketches stretch one axis more than the other).
3. Write every room as the rectangle of its clear floor, every door and window by where it sits
   along its wall, angled or curved walls as `diag` segments, and the voids where square walls
   must not be.
4. Put the calibration in `spec.sketch` (`origin_px`, `px_per_m`), run `draw_plan.py --sketch`,
   and read the match score and the overlay. Precision below about 0.8 means walls drawn where
   the sketch has none; recall below about 0.7 means sketch walls you missed. Two or three
   rounds is normal.
5. Show the user the clean drawing (sizes in metres and feet) and the overlay. One yes, then build.

## Stage 3: validate and draw

`scripts/validate_plan_port.py` catches what makes a render look wrong or a house unlivable:
overlapping rooms, a room with no way in, a room unreachable from the entrance, a door that
leads nowhere, furniture through a wall, furniture in a door swing, a bed with no walking space.
Fix every error; read every warning and decide. `scripts/plan_gate.py` is the same check as a
build gate: a room build calls `gate(plan, label)` and refuses to write its scene when it fails.

## Stage 4: build and render

Read `skills/builder/SKILL.md`. In short: model the house as exact solids with forma
(`forma eval --strict --out house.glb house.forma`), then render the scenes in `scenes/` with
Vork (`vork render scene.json --profile std/previs --out preview.png`). The room builds in
`scripts/` (`build_kitchen.py`, `build_bedroom.py`, `build_hall.py`) place furniture into a
scene and gate their plan before writing it; `scripts/resolve_scene.py` turns the `$PLACEHOLDER`
paths in `scenes/` into your local asset dirs.

## Things that cost a day each to learn

- Sketch labels beat pixels; ask when a label is missing rather than guessing a size.
- A door beside a room corner cannot open past 90 degrees: plan furniture for that.
- Wardrobe doors sweep a quarter circle as wide as the door: keep counters and mirrors out of it.
- Spinning ceiling fans strobe on every frame: keep them still.
- A point light near a mirror shows as a white disc in the glass: set its specular to 0.
- Images the user brings stay with the user: never put their sketch, photos or address in a
  shared place.
