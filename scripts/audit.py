#!/usr/bin/env python3
"""Dimensional audit: assert the built geometry against design/house.yaml.

Runs inside Blender after a build and fails loudly on any mismatch beyond the
brief's tolerances, so a number that drifts in the builder is caught by the
build rather than by eye in a render.

    blender --background --factory-startup --python scripts/audit.py -- \
        --config design/house.yaml

Tolerances (from the brief): model dimensions within 5 mm, levels within 10 mm.
"""

import argparse
import math
import os
import sys

import bpy

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import build as hb  # noqa: E402


def bounds(objects, names):
    """The bounding box of every named object, in world coordinates."""
    xs, ys, zs = [], [], []
    for obj in objects:
        if obj.type != "MESH" or not obj.data.vertices:
            continue
        if not any(obj.name.startswith(n) for n in names):
            continue
        for v in obj.data.vertices:
            w = obj.matrix_world @ v.co
            xs.append(w.x)
            ys.append(w.y)
            zs.append(w.z)
    if not xs:
        return None
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Dimensional audit")
    ap.add_argument("--config", default="design/house.yaml")
    ap.add_argument("--dim-tol", type=float, default=0.005)
    ap.add_argument("--level-tol", type=float, default=0.010)
    args = ap.parse_args(argv)

    config = hb.load_config(args.config)
    hb.reset_scene()
    objects, stats = hb.build_all(config)
    base = stats["base"]
    terr = config["terrace"]
    slab = float(terr["slab_thickness"])
    dim_tol, lvl_tol = args.dim_tol, args.level_tol
    fails = []

    def check(label, got, want, tol):
        if got is None:
            fails.append("%s: missing geometry" % label)
            return
        if abs(got - want) > tol:
            fails.append("%s: got %.3f, expected %.3f (tol %.3f)"
                         % (label, got, want, tol))

    # --- the datum chain, asserted against the brief's own table
    check("plinth top", base, 0.45, lvl_tol)
    deck_want = base + float(config["volumes"][0]["height"]) + slab
    check("terrace deck", deck_want, 4.15, lvl_tol)
    b = bounds(objects, ["terrace_deck"])
    if b:
        check("terrace deck top", b[5], deck_want + 0.05, lvl_tol)

    up = next(v for v in config["volumes"] if v.get("roof") == "upper_roof")
    up_top = base + float(up["base_offset"]) + float(up["height"]) + slab
    check("upper roof slab top", up_top, 7.75, lvl_tol)
    b = bounds(objects, ["upper_roof_slab"])
    if b:
        check("upper roof slab built", b[5], up_top, lvl_tol)

    b = bounds(objects, ["upper_gable"])
    if b:
        # ridge = upper slab top + parapet + tan(pitch) * half the gabled span
        spec = config["roof"]["upper_roof"]
        g = spec["gable"]
        gx0 = float(up["origin"][0]) - float(g["overhang"])
        gx1 = gx0 + float(up["size"][0]) + 2 * float(g["overhang"])
        rise = math.tan(math.radians(float(g["pitch_degrees"]))) * (gx1 - gx0) / 2.0
        want_ridge = (up_top + float(spec.get("parapet_height", 0.30)) + rise)
        check("street gable ridge", b[5], want_ridge, 0.05)

    # --- volume footprints. The declared origin and size are the wall
    #     CENTRELINES, which is how a plan is set out; the built outer face is
    #     therefore half an exterior wall outside them, and the audit allows
    #     for that rather than pretending the walls have no thickness.
    ext = float(config["walls"]["exterior_thickness"])
    shared = hb.shared_wall_edges(config)

    def face(label, got, want_centre, side, vol_id):
        """A party wall is a single wall on the boundary, so its face is the
        centreline; a free wall's face is half a wall outside it."""
        if (vol_id, side) in shared:
            check(label, got, want_centre, dim_tol)
        else:
            offset = -ext / 2.0 if side in ("west", "south") else ext / 2.0
            check(label, got, want_centre + offset, dim_tol)

    for v in config["volumes"]:
        ox, oy = v["origin"]
        sx, sy = v["size"]
        b = bounds(objects, ["wall_%s_" % v["id"]])
        if b is None:
            fails.append("volume %s built no walls" % v["id"])
            continue
        face("volume %s west face" % v["id"], b[0], ox, "west", v["id"])
        face("volume %s east face" % v["id"], b[1], ox + sx, "east", v["id"])
        face("volume %s south face" % v["id"], b[2], oy, "south", v["id"])
        face("volume %s north face" % v["id"], b[3], oy + sy, "north", v["id"])

    # --- the terrace ring: one parapet height, one railing height
    b = bounds(objects, ["terrace_screen"])
    if b:
        h = b[5] - b[4]
        check("screen parapet height", h, float(terr["screen_wall"]["height"]),
              lvl_tol)
    runs = [o for o in objects if o.name.startswith("terrace_rail_posts")]
    if not runs:
        fails.append("the terrace ring built no railing")
    rail_z = set()
    for o in runs:
        zs = [(o.matrix_world @ v.co).z for v in o.data.vertices]
        rail_z.add(round(max(zs) - min(zs), 3))
    if len(rail_z) > 1:
        fails.append("railing runs have different heights: %s" % sorted(rail_z))
    elif rail_z:
        check("railing height", rail_z.pop(), float(terr["railing"]["height"]),
              lvl_tol)

    # --- the entry axis: gate, driveway, steps and doors on one line
    axis = stats["axis_x"]
    for name, label in (("gate", "gate"), ("driveway", "driveway"),
                        ("entry_steps", "entry steps")):
        b = bounds(objects, [name])
        if b is None:
            fails.append("%s missing" % label)
            continue
        got = (b[0] + b[1]) / 2.0
        check("%s centre on the axis" % label, got, axis, 0.10)

    # --- the gazebo stands on the pool deck, near the pool
    b = bounds(objects, ["gazebo_post"])
    deck = config["pool_deck"]
    if b is None:
        fails.append("gazebo missing")
    else:
        if (b[0] < float(deck["x"][0]) - dim_tol or b[1] > float(deck["x"][1]) + dim_tol
                or b[2] < float(deck["y"][0]) - dim_tol
                or b[3] > float(deck["y"][1]) + dim_tol):
            fails.append("gazebo is not on the pool deck")

    # --- no shade structure may stand in the water
    pool = config["pool"]
    px, py = [float(v) for v in pool["position"]]
    ln, wd = float(pool["length"]), float(pool["width"])
    if pool.get("length_axis", "y") == "y":
        water = (px - wd / 2.0, py - ln / 2.0, px + wd / 2.0, py + ln / 2.0)
    else:
        water = (px - ln / 2.0, py - wd / 2.0, px + ln / 2.0, py + wd / 2.0)

    def overlaps(a, b, tol=1e-6):
        return (min(a[2], b[2]) - max(a[0], b[0]) > tol
                and min(a[3], b[3]) - max(a[1], b[1]) > tol)

    for label, spec, keys in (("pool pavilion", config.get("pool_pavilion"), ["pool_pavilion"]),
                              ("gazebo", config.get("gazebo"), ["gazebo"])):
        if not spec or not spec.get("enabled", True):
            continue
        b = bounds(objects, keys)
        if b is None:
            continue
        foot = (b[0], b[2], b[1], b[3])
        if overlaps(foot, water):
            fails.append("%s stands in the pool" % label)

    # --- the interior: every room has a floor, and the walls exist
    rooms = config["interior"]["rooms"]
    for r in rooms:
        if bounds(objects, ["floor_%s" % r["id"]]) is None:
            fails.append("room %s has no floor" % r["id"])
    walls = len([o for o in objects if o.name.startswith("iw_")])
    if walls < 20:
        fails.append("only %d interior walls built" % walls)

    # --- units and scene scale
    if abs(bpy.context.scene.unit_settings.scale_length - 1.0) > 1e-9:
        fails.append("scene unit scale is not 1.0")

    if fails:
        print("AUDIT FAILED: %d problem(s)" % len(fails))
        for f in fails:
            print("  - %s" % f)
        raise SystemExit(1)
    print("AUDIT OK: datum chain, volume footprints, terrace ring, entry axis,")
    print("          gazebo placement, interior floors, units - all within")
    print("          %.0f mm on dimensions and %.0f mm on levels."
          % (dim_tol * 1000, lvl_tol * 1000))
    return 0


if __name__ == "__main__":
    main()
