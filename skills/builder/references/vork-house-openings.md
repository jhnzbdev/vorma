# Openings: real windows and doors in an existing shell

Use when a house shell already exists as a GLB and the render shows **frameless holes** -
the "windows" are gaps in the wall mesh with no frame, glass, sill or casing, and the
doorways are bare gaps with no leaf.

## 1. Extract the real openings - never guess them

The wall mesh is the source of truth. Rasterise each wall part at height steps and invert
the covered intervals:

```python
# for each wall mesh, for y in 0.05 .. 2.70 step 0.05:
#   slice the triangles at that height, project to the span axis,
#   merge the covered intervals, invert inside the wall's own extent -> gaps
# group consecutive y bands that share the same gap interval -> one opening rectangle
```

On a 28x32 ft plan this returned 11 windows (all y 0.90..2.10) and 6 doorways
(floor..2.10), including a 2.14 m slider and a 0.75 m entry - numbers no eyeballing would
have produced. Wall thickness comes from `vork ask house/<part>` bounds.

## 2. Classify

`y0 < 0.2` is a doorway; anything starting around 0.9 is a window. Full-height openings
are doors or sliders (width decides).

## 3. Build each opening from boxes

`{"std":"box","size":[w,h,d]}` is CENTRED on its translation, so compute the centre of
every bar. Frame bars ~0.055 wide spanning the full wall thickness, a mullion when the span
exceeds ~0.75 m, glass 0.012 thick centred in the wall.

```json
"glass_pane": {"program":"std/openpbr","inputs":{
  "base_color":[0.92,0.96,0.95],"specular_roughness":0.03,
  "transmission_weight":1.0,"transmission_color":[0.88,0.94,0.92],
  "geometry_thin_walled":true}}
```

## 4. Verify with bounds, not with a render

`vork ask` one frame bar per wall and compare against the measured gap - e.g. a bottom bar
returning exactly the gap's span and `y 0.90..0.955` proves the frame sits in the opening.
Check the glass sits between the wall's two faces, and the casing proud of the interior one.

## Pitfalls

- **Interior face = the face with the smaller |coordinate|.** Sills and casings project into
the ROOM, so derive the direction from that face, not from which number is larger.
- **A doorway casing must not run below the floor.** A shared casing helper with a bottom
  bar put door trim at `y -0.08`; pass `bottom=False` for doors and start the sides at 0.
- **`color_space` is `sRGB` or `Non-Color`.** `linear` is rejected: *unknown value*.
- **Hang things only on SOLID wall spans.** A wall with a doorway gap will leave a picture
  frame floating in the opening - check the gap intervals at the hanging height first.
- **Wall-hung items need vertical separation, not just horizontal.** Two frames on the same
  wall at overlapping heights report an AABB overlap even when they look apart in plan; lay
  a gallery out in rows and re-run the pairwise check.
- **A vision critique of "frameless windows" is a real defect; "warped wall" is not.**
  Confirm the second by dumping the mesh's unique plane coordinates before rebuilding.
