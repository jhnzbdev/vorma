"""plan_gate.py -- run the plan validator as a gate before a build writes its scene.

`gate(plan, label)` calls validate_plan_port's own API (`check`, which returns a list of
(code, message) with codes starting E- for errors and W- for warnings), prints every finding
under the build's label, and returns False when there is at least one error. A caller that
gets False must not write its scene and must exit non-zero.

The helpers below build the plan from what a room script already knows:
  plan_of(room, label, ...)   room rectangle -> a one-room plan
  room_door(room, wall, ...)  a door / arch hole through one wall, with its leaf
  furn(name, rect)           one furniture footprint

Axis note: Vork is Y-up and the floor plane is (x, z); the validator is 2D (x, y). Every
rect passed in here is a floor-plane rect, so room (RX0, RZ0, RX1, RZ1) goes in as
(x0, y0, x1, y1) and a west-wall door z-range becomes a hole at x=RX0 spanning that range.

Run: python plan_gate.py scene.json      -> gate one plan, exit 1 when it fails
"""
import json
import sys

from validate_plan_port import check

WALL_T = 0.25  # thickness used for an opening's hole when the script only knows a wall face


def gate(plan, label=""):
    """-> True when the plan has no errors (warnings are printed either way)."""
    tag = f"[plan gate: {label or 'plan'}]"
    res = check(plan)
    errs = [m for c, m in res if c.startswith("E-")]
    warns = [(c, m) for c, m in res if not c.startswith("E-")]
    for c, m in warns:
        print(f"{tag} warning {c}: {m}")
    for m in errs:
        print(f"{tag} ERROR: {m}")
    if errs:
        print(f"{tag} FAIL: {len(errs)} error(s), {len(warns)} warning(s) -- the scene was NOT written")
        return False
    print(f"{tag} PASS: 0 errors, {len(warns)} warning(s)")
    return True


def plan_of(room, label, room_type="room", openings=(), furniture=(), margin=WALL_T):
    """One-room plan. room = (x0, y0, x1, y1) clear floor; the house box is the room + walls."""
    x0, y0, x1, y1 = room
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    return {"house": [x0 - margin, y0 - margin, x1 + margin, y1 + margin],
            "rooms": {label: {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "type": room_type}},
            "openings": list(openings),
            "furniture": list(furniture)}


def room_door(room, wall, a0, a1, opens=None, hinge=None, kind="door", name=None):
    """An opening through one wall of the room.

    room:  (x0, y0, x1, y1) clear floor.
    wall:  'w' | 'e' | 'n' | 's'  (west/east/north/south side, i.e. x0/x1/y0/y1).
    a0, a1: the span along that wall -- z for w/e, x for n/s.
    opens: 'in' (leaf swings into the room) | 'out' | None (an arch: no leaf).
    hinge: where on the wall the hinge sits (default a0).
    """
    x0, y0, x1, y1 = room
    a0, a1 = min(a0, a1), max(a0, a1)
    w = a1 - a0
    h = a0 if hinge is None else hinge
    t = WALL_T
    if wall == "w":
        o = dict(x0=x0 - t, y0=a0, x1=x0, y1=a1, hinge=(x0, h), to=(x0 + (w if opens == "in" else -w), h))
    elif wall == "e":
        o = dict(x0=x1, y0=a0, x1=x1 + t, y1=a1, hinge=(x1, h), to=(x1 - (w if opens == "in" else -w), h))
    elif wall == "n":
        o = dict(x0=a0, y0=y0 - t, x1=a1, y1=y0, hinge=(h, y0), to=(h, y0 + (w if opens == "in" else -w)))
    elif wall == "s":
        o = dict(x0=a0, y0=y1, x1=a1, y1=y1 + t, hinge=(h, y1), to=(h, y1 - (w if opens == "in" else -w)))
    else:
        raise ValueError(f"wall must be one of w/e/n/s, not {wall!r}")
    out = {"kind": kind, "name": name or f"{kind}_{wall}{a0:.2f}", **o}
    if opens is None:
        out.pop("hinge")
        out.pop("to")
    return out


def furn(name, rect):
    """One furniture footprint: rect = (x0, y0, x1, y1) on the floor plane."""
    x0, y0, x1, y1 = rect
    return {"type": name, "x0": min(x0, x1), "y0": min(y0, y1), "x1": max(x0, x1), "y1": max(y0, y1)}


def aabb_xz(bounds, name):
    """Vork `ask` bounds [min, max] in (x, y, z) -> floor-plane footprint (x, z)."""
    mn, mx = bounds
    return furn(name, (mn[0], mn[2], mx[0], mx[2]))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 0
    plan = json.load(open(sys.argv[1]))
    return 0 if gate(plan, sys.argv[1]) else 1


if __name__ == "__main__":
    sys.exit(main())
