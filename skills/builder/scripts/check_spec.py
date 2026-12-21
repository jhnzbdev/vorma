#!/usr/bin/env python3
"""Validate a dimension spec (spec.json) for a plan-to-3D project.

Expected spec.json shape (only the keys used here are required):
  overall.bbox_m {x0,y0,x1,y1}, overall.width_ft, overall.depth_ft,
  overall.footprint_area_m2,
  rooms  [{name, stated_ft [w,d] or null, measured_ft {w,d}, rect_m {x0,y0,x1,y1}, area_m2}],
  walls  [{id, rect_m {x0,y0,x1,y1}, centerline_m {x0,y0,x1,y1}}],
  openings [{id, wall, segment_m {x0,x1,y} | {y0,y1,x}}]

Checks (nothing is ever adjusted - mismatches are only reported):
  1. every room rectangle lies inside the overall footprint
  2. no two rooms overlap (shared edges are fine)
  3. sum of room areas <= footprint area; leftover reported as circulation / walls,
     plus the sum of STATED sizes against the footprint
  4. each stated room dimension matches its measured rectangle within 1 ft
  5. walls lie inside the footprint and each opening fits inside its wall

Usage:  python check_spec.py [spec.json]
Exit 0 = all hard checks pass; stated-vs-measured mismatches do not change the exit code.
"""
import json
import sys

TOL_M = 1e-6
MISMATCH_FT = 1.0


def overlap_area(a, b):
    dx = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    dy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    return dx * dy if dx > TOL_M and dy > TOL_M else 0.0


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "spec.json"
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    bbox = spec["overall"]["bbox_m"]
    rooms = spec["rooms"]
    failures = 0

    print(f"== {spec.get('project', path)} ==")
    print(f"footprint bbox (m): x {bbox['x0']}..{bbox['x1']}  y {bbox['y0']}..{bbox['y1']}")

    # 1. containment
    print("\n[1] room containment in the overall footprint")
    for r in rooms:
        rc = r["rect_m"]
        ok = (rc["x0"] >= bbox["x0"] - TOL_M and rc["y0"] >= bbox["y0"] - TOL_M
              and rc["x1"] <= bbox["x1"] + TOL_M and rc["y1"] <= bbox["y1"] + TOL_M
              and rc["x1"] > rc["x0"] and rc["y1"] > rc["y0"])
        if not ok:
            failures += 1
            print(f"  FAIL {r['name']}: {rc} not inside {bbox}")
    if failures == 0:
        print(f"  OK - all {len(rooms)} rooms inside the footprint")

    # 2. overlaps
    print("\n[2] room overlaps")
    f2 = 0
    for i in range(len(rooms)):
        for j in range(i + 1, len(rooms)):
            ov = overlap_area(rooms[i]["rect_m"], rooms[j]["rect_m"])
            if ov > 0.01:
                f2 += 1
                print(f"  FAIL {rooms[i]['name']} overlaps {rooms[j]['name']} by {ov:.3f} m2")
    failures += f2
    if f2 == 0:
        print(f"  OK - no overlapping pairs among {len(rooms)} rooms")

    # 3. area budget
    print("\n[3] area budget")
    fp = spec["overall"]["footprint_area_m2"]
    total = sum(r["area_m2"] for r in rooms)
    print(f"  footprint            {fp:9.3f} m2  ({fp / 0.3048**2:.0f} ft2)")
    print(f"  sum of room rects    {total:9.3f} m2  ({total / 0.3048**2:.0f} ft2)")
    stated = sum(r["stated_ft"][0] * r["stated_ft"][1] for r in rooms if r["stated_ft"])
    print(f"  sum of STATED sizes  {stated * 0.3048**2:9.3f} m2  ({stated:.0f} ft2)")
    if stated > spec["overall"]["width_ft"] * spec["overall"]["depth_ft"]:
        print("  FINDING: the stated room sizes alone exceed the footprint before any walls")
    print(f"  leftover = circulation + walls  {fp - total:9.3f} m2  ({(fp - total) / 0.3048**2:.0f} ft2, "
          f"{100 * (fp - total) / fp:.1f}%)")
    if total > fp + TOL_M:
        failures += 1
        print(f"  FAIL rooms exceed the footprint by {total - fp:.3f} m2")
    else:
        print("  OK - sum of room areas <= footprint area")

    # 4. stated vs measured
    print(f"\n[4] stated vs measured room dimensions (tolerance {MISMATCH_FT:.0f} ft)")
    mism = checked = 0
    for r in rooms:
        if not r["stated_ft"]:
            continue
        checked += 1
        sw, sd = r["stated_ft"]
        mw, md = r["measured_ft"]["w"], r["measured_ft"]["d"]
        dw, dd = mw - sw, md - sd
        bad = abs(dw) > MISMATCH_FT or abs(dd) > MISMATCH_FT
        mism += bad
        print(f"  {'MISMATCH' if bad else 'ok      '} {r['name']:18s} stated {sw:4.1f} x {sd:4.1f}  "
              f"measured {mw:6.2f} x {md:6.2f}  delta {dw:+5.2f} x {dd:+5.2f} ft")
    print(f"  -> {mism} of {checked} stated rooms differ by more than {MISMATCH_FT:.0f} ft "
          "(reported, not forced to agree)")

    # 5. walls and openings
    print("\n[5] walls inside footprint, openings inside their walls")
    f5 = 0
    for w in spec["walls"]:
        wr = w["rect_m"]
        if not (wr["x0"] >= bbox["x0"] - TOL_M and wr["y0"] >= bbox["y0"] - TOL_M
                and wr["x1"] <= bbox["x1"] + TOL_M and wr["y1"] <= bbox["y1"] + TOL_M):
            f5 += 1
            print(f"  FAIL wall {w['id']} outside footprint: {wr}")
    walls = {w["id"]: w for w in spec["walls"]}
    for o in spec["openings"]:
        w = walls[o["wall"]]
        seg, cl = o["segment_m"], w["centerline_m"]
        if "x" in seg:   # vertical wall, segment along y
            ok = (abs(seg["x"] - cl["x0"]) < 1e-6
                  and seg["y0"] >= min(cl["y0"], cl["y1"]) - TOL_M
                  and seg["y1"] <= max(cl["y0"], cl["y1"]) + TOL_M)
        else:            # horizontal wall, segment along x
            ok = (abs(seg["y"] - cl["y0"]) < 1e-6
                  and seg["x0"] >= min(cl["x0"], cl["x1"]) - TOL_M
                  and seg["x1"] <= max(cl["x0"], cl["x1"]) + TOL_M)
        if not ok:
            f5 += 1
            print(f"  FAIL opening {o['id']} not inside wall {o['wall']}: {seg} vs {cl}")
    failures += f5
    if f5 == 0:
        print(f"  OK - {len(spec['walls'])} walls inside footprint; {len(spec['openings'])} openings inside their walls")

    print("\n== RESULT ==")
    print(f"  hard checks: {'PASS' if failures == 0 else f'{failures} FAILURE(S)'}")
    print(f"  reported findings: {mism} stated-vs-measured room mismatches (> {MISMATCH_FT:.0f} ft), "
          f"{fp - total:.2f} m2 unaccounted (circulation + walls)")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
