#!/usr/bin/env python3
"""validate_plan_port.py -- geometric plan checks for OUR plan representation.

Adapted from scripts/validate_plan.py in ranahaani/dream-house (MIT licence). The checks are
theirs in spirit; the geometry is rewritten for our schema and stricter in two places:
door swings are tested as the real quarter disc (a polar polygon) instead of its bounding
square, and room reachability is a graph walk from the entrance, so a door into a room that
itself has no way out is still caught.

Our plan (JSON, metres; we use Y+ north with the origin at the SW outside corner, but every
check here is orientation-agnostic -- it only compares rectangles):

{
  "house": [x0, y0, x1, y1],
  "rooms": {"living": {"x0": 0, "y0": 0, "x1": 5, "y1": 4, "type": "living"},
            "bed":    {"x0": 5.2, "y0": 0, "x1": 9.8, "y1": 4}},
  "openings": [{"kind": "door", "name": "d1",
                "x0": 4.8, "y0": 1.0, "x1": 5.2, "y1": 1.9,      # the hole in the wall
                "hinge": [5.2, 1.0], "to": [6.1, 1.0]}]           # leaf: hinge, open tip
}

Optional: per opening "axis" ("x"|"y", inferred from the hole), "leaf"/"leaves" instead of
hinge/to, "kind" (door|arch|entrance|window, default door). Top level: "furniture":
[{"type": "bed", "x0": .., "y0": .., "x1": .., "y1": ..}], "doors"/"windows" lists (merged
into openings), and "room_types" if rooms carry no "type".

Errors (a plan is not buildable):
  room outside the house, two rooms overlapping, a room with no door/arch/entrance,
  a door that touches no room, a door swing that leaves its room or opens through a wall,
  furniture crossing a room's wall or outside every room, furniture in a door's swing.
Warnings (worth a look):
  a room smaller than its type needs, a narrow door, a bed with no 0.5 m walking space,
  a wardrobe with less than 0.9 m in front, two pieces of furniture overlapping.

Run: python3 validate_plan_port.py plan.json     -> report, exit 1 when there are errors
     python3 validate_plan_port.py --selftest     -> PASS/FAIL per check on a synthetic plan

No third-party imports: runs anywhere, including a bare Windows python.
"""
import json
import math
import sys

DOOR_KINDS = ("door", "arch", "entrance")
SOFT = ("rug", "paint", "panel_wall", "moulding", "picture", "ac", "fan", "chandelier", "pendant", "curtain", "drape", "dressing_master")
MIN_AREA = {"bed": 7.5, "master": 11.0, "bath": 2.2, "kitchen": 5.0, "living": 10.0, "dining": 7.0, "dress": 2.0}

# ------------------------------------------------------------------ geometry


def as_rect(r):
    """dict or [x0,y0,x1,y1] -> normalised {'x0','y0','x1','y1'}"""
    if isinstance(r, dict):
        d = {k: float(r[k]) for k in ("x0", "y0", "x1", "y1")}
    else:
        d = dict(zip(("x0", "y0", "x1", "y1"), (float(v) for v in r)))
    return {"x0": min(d["x0"], d["x1"]), "y0": min(d["y0"], d["y1"]),
            "x1": max(d["x0"], d["x1"]), "y1": max(d["y0"], d["y1"])}


def inside(r, x, y, tol=0.0):
    return r["x0"] - tol <= x <= r["x1"] + tol and r["y0"] - tol <= y <= r["y1"] + tol


def overlap(a, b, tol=0.0):
    return (min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]) > tol
            and min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]) > tol)


def grow(r, t):
    return {"x0": r["x0"] - t, "y0": r["y0"] - t, "x1": r["x1"] + t, "y1": r["y1"] + t}


def area(r):
    return max(0.0, r["x1"] - r["x0"]) * max(0.0, r["y1"] - r["y0"])


def point_in_poly(x, y, poly):
    c = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def seg_hit(a, b, c, d):
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2 = orient(a, b, c), orient(a, b, d)
    o3, o4 = orient(c, d, a), orient(c, d, b)
    return (o1 * o2 < 0) and (o3 * o4 < 0)


def poly_hits_rect(poly, r, tol=0.03):
    rr = grow(r, tol)
    for p in poly:
        if inside(rr, *p):
            return True
    corners = ((rr["x0"], rr["y0"]), (rr["x1"], rr["y0"]), (rr["x1"], rr["y1"]), (rr["x0"], rr["y1"]))
    for c in corners:
        if point_in_poly(c[0], c[1], poly):
            return True
    edges = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        for c, d in edges:
            if seg_hit(a, b, c, d):
                return True
    return False


def poly_grid(poly, step=0.05):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    out, x = [], min(xs)
    while x <= max(xs):
        y = min(ys)
        while y <= max(ys):
            if point_in_poly(x, y, poly):
                out.append((x, y))
            y += step
        x += step
    return out


def swing_box(o, lf):
    """Bounding square of a door leaf's quarter disc, shrunk a little (from dream-house, MIT).

    Kept for furnish.py, which trims furniture against it; the checks above use the exact
    quarter disc instead. o is a raw opening dict with axis and x0..y1, lf is {"hinge","to"}.
    """
    (hx, hy), (tx, ty) = lf["hinge"], lf["to"]
    r = math.hypot(tx - hx, ty - hy)
    if o["axis"] == "x":
        jx = o["x1"] if abs(hx - o["x0"]) < abs(hx - o["x1"]) else o["x0"]
        xs, ys = sorted((hx, jx)), sorted((hy, ty))
    else:
        jy = o["y1"] if abs(hy - o["y0"]) < abs(hy - o["y1"]) else o["y0"]
        xs, ys = sorted((hx, tx)), sorted((hy, jy))
    # a disc does not reach its square's far corner: shrink by 0.15 r
    k = 0.15 * r
    return {"x0": xs[0] + (k if xs[0] != hx else 0), "y0": ys[0] + (k if ys[0] != hy else 0),
            "x1": xs[1] - (k if xs[1] != hx else 0), "y1": ys[1] - (k if ys[1] != hy else 0)}


# ------------------------------------------------------------------ plan model


class Opening:
    def __init__(self, o, i):
        self.kind = (o.get("kind") or "door").lower()
        self.name = o.get("name") or o.get("room") or f"{self.kind}#{i}"
        self.r = as_rect({k: o[k] for k in ("x0", "y0", "x1", "y1")})
        self.axis = o.get("axis") or ("x" if (self.r["x1"] - self.r["x0"]) >= (self.r["y1"] - self.r["y0"]) else "y")
        self.raw = o

    def width(self):
        return max(self.r["x1"] - self.r["x0"], self.r["y1"] - self.r["y0"]) if self.axis == "x" else max(self.r["x1"] - self.r["x0"], self.r["y1"] - self.r["y0"])

    def leaves(self):
        o = self.raw
        if "leaves" in o:
            return o["leaves"]
        if "leaf" in o:
            return [o["leaf"]]
        if "hinge" in o and "to" in o:
            return [{"hinge": o["hinge"], "to": o["to"]}]
        return []

    def swing_poly(self, lf, steps=16):
        hx, hy = lf["hinge"]
        tx, ty = lf["to"]
        r = math.hypot(tx - hx, ty - hy)
        if r <= 1e-6:
            return None
        a_open = math.atan2(ty - hy, tx - hx)
        if self.axis == "x":
            jx = self.r["x1"] if abs(hx - self.r["x0"]) < abs(hx - self.r["x1"]) else self.r["x0"]
            jy = hy
        else:
            jy = self.r["y1"] if abs(hy - self.r["y0"]) < abs(hy - self.r["y1"]) else self.r["y0"]
            jx = hx
        a_closed = math.atan2(jy - hy, jx - hx)
        d = (a_open - a_closed + math.pi) % (2 * math.pi) - math.pi
        poly = [(hx, hy)]
        for i in range(steps + 1):
            a = a_closed + d * i / steps
            poly.append((hx + r * math.cos(a), hy + r * math.sin(a)))
        return poly


def load_plan(plan):
    H = as_rect(plan["house"])
    rooms = plan.get("rooms") or {}
    if isinstance(rooms, list):
        rooms = {r.get("name", f"room{i}"): r for i, r in enumerate(rooms)}
    types = plan.get("room_types") or {}
    rooms = {n: as_rect(r) for n, r in rooms.items()}
    for n, r in rooms.items():
        r["type"] = (plan.get("rooms", {}).get(n, {}) or {}).get("type") or types.get(n, n) if isinstance(plan.get("rooms"), dict) else n
    raw_ops = list(plan.get("openings") or []) + list(plan.get("doors") or []) + list(plan.get("windows") or [])
    ops = [Opening(o, i) for i, o in enumerate(raw_ops)]
    seen = {}
    for o in ops:  # names are often the room's: make them unique so nothing is keyed away
        if o.name in seen:
            seen[o.name] += 1
            o.name = f"{o.name}#{seen[o.name]}"
        else:
            seen[o.name] = 0
    furn = []
    for f in plan.get("furniture") or []:
        if "x0" in f:
            furn.append({"type": f.get("type", "item"), **as_rect(f)})
        elif "at" in f:  # point-placed item: give it a nominal footprint
            x, y = f["at"]
            h = 0.22 if f.get("type") == "nightstand" else 0.25
            furn.append({"type": f.get("type", "item"), "x0": x - h, "y0": y - h, "x1": x + h, "y1": y + h})
    return H, rooms, ops, furn


# ------------------------------------------------------------------ the checks


def check(plan):
    """-> list of (code, message); code starts with E- (error) or W- (warning)."""
    H, rooms, ops, furn = load_plan(plan)
    out = []
    E = lambda c, m: out.append(("E-" + c, m))
    W = lambda c, m: out.append(("W-" + c, m))

    names = list(rooms)
    for n, r in rooms.items():
        if not (inside(H, r["x0"], r["y0"], 0.01) and inside(H, r["x1"], r["y1"], 0.01)):
            E("ROOM-OUTSIDE", f"room {n} reaches outside the house box")
        need = next((v for k, v in MIN_AREA.items() if k in str(r["type"]).lower()), 0)
        if need and area(r) < need:
            W("ROOM-SMALL", f"room {n} is {area(r):.1f} m2; a {r['type']} usually needs {need} m2 or more")
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if overlap(rooms[a], rooms[b], 0.02):
                E("ROOM-OVERLAP", f"rooms {a} and {b} overlap by {area({'x0': max(rooms[a]['x0'], rooms[b]['x0']), 'y0': max(rooms[a]['y0'], rooms[b]['y0']), 'x1': min(rooms[a]['x1'], rooms[b]['x1']), 'y1': min(rooms[a]['y1'], rooms[b]['y1'])}):.2f} m2")

    # which rooms each opening touches (a band of the wall thickness around the room)
    touch = {}
    for o in ops:
        touch[o.name] = [n for n, r in rooms.items() if overlap(grow(r, 0.45), o.r, 0.0)]

    # a room needs a way in
    for n in names:
        if not any(n in v and o.kind in DOOR_KINDS for o, v in ((o, touch[o.name]) for o in ops)):
            E("ROOM-NO-ENTRY", f"room {n} has no door, arch or entrance")

    # a door must lead somewhere, and must sit in a wall, not in the middle of a room
    for o in ops:
        if o.kind in DOOR_KINDS and not touch[o.name]:
            E("DOOR-ORPHAN", f"opening '{o.name}' ({o.kind}) touches no room: it is a hole in nothing")
        for n, r in rooms.items():
            inner = {"x0": r["x0"] + 0.1, "y0": r["y0"] + 0.1, "x1": r["x1"] - 0.1, "y1": r["y1"] - 0.1}
            if inner["x0"] < inner["x1"] and inner["y0"] < inner["y1"] and all(
                    inside(inner, x, y) for x, y in ((o.r["x0"], o.r["y0"]), (o.r["x1"], o.r["y0"]),
                                                     (o.r["x1"], o.r["y1"]), (o.r["x0"], o.r["y1"]))):
                E("OPENING-IN-ROOM", f"opening '{o.name}' ({o.kind}) sits inside room {n}, not in its wall")
        if o.kind == "door" and not o.leaves():
            W("DOOR-NO-LEAF", f"door '{o.name}' has no leaf (hinge/to): its swing was not checked")
        if o.kind == "door":
            w = o.width()
            if w < 0.7:
                W("DOOR-NARROW", f"door '{o.name}' is {w:.2f} m wide; under 0.7 m is cramped")
            elif w > 1.6:
                W("DOOR-WIDE", f"door '{o.name}' is {w:.2f} m wide; a single leaf that wide is unusual")

    # door swings: inside exactly one room, not through a wall
    swings = []
    for o in ops:
        for lf in o.leaves():
            poly = o.swing_poly(lf)
            if not poly:
                continue
            swings.append((o, poly, poly_grid(poly)))
            pts = swings[-1][2]
            if not pts:
                continue
            hits = {}
            outside = 0
            for x, y in pts:
                host = next((n for n, r in rooms.items() if inside(r, x, y, 0.05)), None)
                if host is None:
                    outside += 1
                else:
                    hits[host] = hits.get(host, 0) + 1
            if not hits:
                E("SWING-OUTSIDE", f"the swing of door '{o.name}' lies outside every room")
                continue
            host = max(hits, key=hits.get)
            others = {k: v for k, v in hits.items() if k != host and v / len(pts) > 0.05}
            if others:
                E("SWING-THROUGH-WALL", f"the swing of door '{o.name}' opens out of {host} into {', '.join(others)}: the leaf passes through a wall")
            if outside / len(pts) > 0.15:
                E("SWING-LEAVES-ROOM", f"{100 * outside / len(pts):.0f}% of the swing of door '{o.name}' is outside {host}")

    # furniture: inside one room, not through a wall, out of every swing
    kept = []
    for k, f in enumerate(furn):
        if f["type"] in SOFT:
            continue
        cx, cy = (f["x0"] + f["x1"]) / 2, (f["y0"] + f["y1"]) / 2
        host = next((n for n, r in rooms.items() if inside(r, cx, cy)), None)
        if host is None:
            if inside(H, cx, cy):
                E("FURN-NO-ROOM", f"furniture #{k} {f['type']} at ({cx:.2f}, {cy:.2f}) is not inside any room")
            else:
                E("FURN-OUTSIDE", f"furniture #{k} {f['type']} at ({cx:.2f}, {cy:.2f}) is outside the house")
            continue
        r = rooms[host]
        if not all(inside(r, x, y, 0.03) for x, y in ((f["x0"], f["y0"]), (f["x1"], f["y0"]), (f["x1"], f["y1"]), (f["x0"], f["y1"]))):
            E("FURN-WALL", f"furniture #{k} {f['type']} in {host} crosses the room's wall")
        for o, poly, pts in swings:
            if not poly_hits_rect(poly, f):
                continue
            blocked = [(x, y) for x, y in pts if f["x0"] - 0.03 <= x <= f["x1"] + 0.03 and f["y0"] - 0.03 <= y <= f["y1"] + 0.03]
            frac = len(blocked) / max(1, len(pts))
            hx, hy = o.leaves()[0]["hinge"]
            near = min((math.hypot(x - hx, y - hy) for x, y in blocked), default=9.0)
            rad = math.hypot(o.leaves()[0]["to"][0] - hx, o.leaves()[0]["to"][1] - hy)
            if frac > 0.10 or near < rad * 0.5:
                E("FURN-BLOCKS-SWING", f"furniture #{k} {f['type']} in {host} blocks {100 * frac:.0f}% of the swing of door '{o.name}' (nearest {near:.2f} m from the hinge)")
            else:
                W("FURN-GRAZES-SWING", f"furniture #{k} {f['type']} in {host} grazes the swing of door '{o.name}' ({100 * frac:.1f}%): the door will not open fully")
        kept.append((k, f, host, r))
        if "bed" in f["type"]:
            gaps = [f["x0"] - r["x0"], r["x1"] - f["x1"], f["y0"] - r["y0"], r["y1"] - f["y1"]]
            if max(gaps) < 0.5:
                W("BED-CLEARANCE", f"the bed in {host} has no 0.5 m walking space beside it")
        if "wardrobe" in f["type"]:
            thin = min(f["x1"] - f["x0"], f["y1"] - f["y0"])
            room_d = min(r["x1"] - r["x0"], r["y1"] - r["y0"])
            if room_d - thin < 0.9:
                W("WARDROBE-CLEARANCE", f"the wardrobe in {host} leaves less than 0.9 m in front of it")

    for i in range(len(kept)):
        for j in range(i + 1, len(kept)):
            k1, f1, _, _ = kept[i]
            k2, f2, _, _ = kept[j]
            if f1["type"] == f2["type"] == "rug":
                continue
            if overlap(f1, f2, 0.02):
                W("FURN-OVERLAP", f"furniture #{k1} {f1['type']} overlaps #{k2} {f2['type']} by {area({'x0': max(f1['x0'], f2['x0']), 'y0': max(f1['y0'], f2['y0']), 'x1': min(f1['x1'], f2['x1']), 'y1': min(f1['y1'], f2['y1'])}):.2f} m2")

    # reachability: walk the door graph from the entrance
    if rooms:
        graph = {n: set() for n in names}
        roots = set()
        for o in ops:
            if o.kind not in DOOR_KINDS:
                continue
            t = touch[o.name]
            for a in range(len(t)):
                for b in range(a + 1, len(t)):
                    graph[t[a]].add(t[b])
                    graph[t[b]].add(t[a])
            if o.kind == "entrance":
                roots.update(t)
        if not roots:
            roots = {max(names, key=lambda n: len(graph[n]))}
            W("NO-ENTRANCE", f"no entrance opening: reachability checked from '{next(iter(roots))}' instead")
        seen, stack = set(roots), list(roots)
        while stack:
            n = stack.pop()
            for m in graph[n]:
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        for n in names:
            if n not in seen:
                E("ROOM-UNREACHABLE", f"room {n} cannot be reached from the entrance through doors")

    # sanity on the whole box
    tot = sum(area(r) for r in rooms.values())
    if tot > area(H) + 0.01:
        E("ROOMS-EXCEED-HOUSE", f"the rooms total {tot:.1f} m2, more than the house box {area(H):.1f} m2")
    return out


def report(plan):
    res = check(plan)
    for code, msg in res:
        print(("ERROR  " if code.startswith("E-") else "warning"), f"[{code}]", msg)
    ne = sum(c.startswith("E-") for c, _ in res)
    nw = len(res) - ne
    print(f"{ne} errors, {nw} warnings")
    return ne


# ------------------------------------------------------------------ selftest


def base_plan():
    return {
        "house": [0, 0, 10, 8],
        "rooms": {
            "living": {"x0": 0.2, "y0": 0.2, "x1": 4.8, "y1": 7.8, "type": "living"},
            "bed": {"x0": 5.2, "y0": 0.2, "x1": 9.8, "y1": 4.0, "type": "bedroom"},
            "bath": {"x0": 5.2, "y0": 4.4, "x1": 9.8, "y1": 7.8, "type": "bath"},
        },
        "openings": [
            {"kind": "entrance", "name": "front", "x0": 1.0, "y0": 0.0, "x1": 2.0, "y1": 0.4},
            {"kind": "door", "name": "d1", "x0": 4.8, "y0": 1.0, "x1": 5.2, "y1": 1.9,
             "hinge": [5.2, 1.0], "to": [6.1, 1.0]},
            {"kind": "door", "name": "d2", "x0": 4.8, "y0": 5.0, "x1": 5.2, "y1": 5.9,
             "hinge": [5.2, 5.9], "to": [6.1, 5.9]},
        ],
        "furniture": [
            {"type": "sofa", "x0": 0.5, "y0": 3.0, "x1": 1.5, "y1": 5.0},
            {"type": "bed", "x0": 6.5, "y0": 1.5, "x1": 8.0, "y1": 3.5},
        ],
    }


def codes_of(plan):
    return [c for c, _ in check(plan)]


def selftest():
    checks = []

    def case(name, mutate, expect, absent=()):
        p = base_plan()
        mutate(p)
        got = codes_of(p)
        if expect is None:
            ok = not got and not any(a in got for a in absent)
        else:
            ok = expect in got and not any(a in got for a in absent)
        checks.append((name, ok, f"got {sorted(set(got))}" + (f", wanted {expect}" if not ok else "")))

    case("clean plan passes", lambda p: None, None, absent=("E-",))

    def m_overlap(p):
        p["rooms"]["bed"]["y1"] = 7.0
    case("overlapping rooms", m_overlap, "E-ROOM-OVERLAP")

    def m_no_entry(p):
        p["openings"] = [o for o in p["openings"] if o["name"] != "d2"]
    case("room with no way in", m_no_entry, "E-ROOM-NO-ENTRY")
    case("room unreachable behind it", m_no_entry, "E-ROOM-UNREACHABLE")

    def m_furn_wall(p):
        p["furniture"][1]["x1"] = 10.2
    case("furniture through a wall", m_furn_wall, "E-FURN-WALL")

    def m_furn_out(p):
        p["furniture"].append({"type": "plant", "x0": 20, "y0": 20, "x1": 21, "y1": 21})
    case("furniture outside the house", m_furn_out, "E-FURN-OUTSIDE")

    def m_block(p):
        p["furniture"].append({"type": "wardrobe", "x0": 5.4, "y0": 1.2, "x1": 5.8, "y1": 1.7})
    case("furniture in a door swing", m_block, "E-FURN-BLOCKS-SWING")

    def m_through(p):
        p["openings"][1]["hinge"] = [4.8, 1.0]
        p["openings"][1]["to"] = [5.7, 1.0]
    case("leaf through the wall", m_through, "E-SWING-THROUGH-WALL")

    def m_swing_out(p):
        p["openings"][0]["hinge"] = [1.0, 0.4]
        p["openings"][0]["to"] = [1.0, -0.6]
    case("exterior door swing partly outside", m_swing_out, "E-SWING-LEAVES-ROOM")

    def m_swing_fully_out(p):
        p["openings"].append({"kind": "door", "name": "yard", "x0": 9.0, "y0": 7.8, "x1": 9.8, "y1": 8.0,
                              "hinge": [9.0, 8.0], "to": [9.0, 9.0]})
    case("swing outside every room", m_swing_fully_out, "E-SWING-OUTSIDE")

    def m_orphan(p):
        p["openings"].append({"kind": "door", "name": "ghost", "x0": 11.0, "y0": 7.0, "x1": 11.2, "y1": 7.9})
    case("door touching no room", m_orphan, "E-DOOR-ORPHAN")

    def m_in_room(p):
        p["openings"].append({"kind": "door", "name": "floating", "x0": 4.0, "y0": 3.0, "x1": 4.2, "y1": 3.9})
    case("door in the middle of a room", m_in_room, "E-OPENING-IN-ROOM")

    def m_narrow(p):
        p["openings"][2]["y1"] = 5.55
        p["openings"][2]["to"] = [5.55, 5.55]
    case("narrow door warns", m_narrow, "W-DOOR-NARROW")

    # the quarter disc, not its square: a nightstand at the disc's far corner must NOT be flagged
    p = base_plan()
    p["furniture"].append({"type": "nightstand", "x0": 5.95, "y0": 1.75, "x1": 6.05, "y1": 1.85})
    ok = "E-FURN-BLOCKS-SWING" not in codes_of(p)
    checks.append(("disc corner is not the square's corner", ok, str(sorted(set(codes_of(p)))))) 

    # ... but one near the hinge is
    p = base_plan()
    p["furniture"].append({"type": "nightstand", "x0": 5.35, "y0": 1.1, "x1": 5.55, "y1": 1.3})
    ok = "E-FURN-BLOCKS-SWING" in codes_of(p)
    checks.append(("furniture near the hinge is flagged", ok, str(sorted(set(codes_of(p))))))

    bad = 0
    for name, ok, info in checks:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -- " + info))
        bad += not ok
    print(f"{len(checks) - bad}/{len(checks)} checks passed")
    return 1 if bad else 0


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "--selftest":
        return selftest()
    plan = json.load(open(a[0]))
    return 1 if report(plan) else 0


if __name__ == "__main__":
    sys.exit(main())
