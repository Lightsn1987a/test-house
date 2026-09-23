#!/usr/bin/env python3
"""Dimensioned architectural drawings, generated from the built model.

This script is a Blender script: it builds the house from design/house.yaml,
then writes true orthographic elevations, a roof plan, and a schedule of the
key levels and overall dimensions. Because the drawings are produced from the
same geometry the model uses, they cannot drift from it.

Run:
    blender --background --factory-startup --python scripts/drawings.py -- \
        --config design/house.yaml --out drawings
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as hb


def scene_bounds(objects):
    xs, ys, zs = [], [], []
    for obj in objects:
        if obj.type != "MESH" or not obj.data.vertices:
            continue
        for v in obj.data.vertices:
            xs.append(v.co[0]); ys.append(v.co[1]); zs.append(v.co[2])
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def object_bounds(name):
    o = bpy.data.objects.get(name)
    if o is None:
        return None
    xs = [v.co[0] for v in o.data.vertices]
    ys = [v.co[1] for v in o.data.vertices]
    zs = [v.co[2] for v in o.data.vertices]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def write_schedule(config, path, stats=None):
    """The dimensioned schedule: volumes, levels, elements, site, and rooms.

    It is generated from the same config the model is built from, so the
    schedule and the geometry cannot disagree.
    """
    stats = stats or {}
    vols = config.get("volumes", [])
    terr = config.get("terrace", {})
    lines = []
    add = lines.append
    add("NAIVASHA HOUSE - SCHEDULE OF DIMENSIONS, LEVELS AND ROOMS")
    add("=" * 68)
    add("")
    add("All dimensions in metres. Levels are RL from ground = 0.00.")
    add("Scaled from the reference frames against a 2.10 m door unless a")
    add("survey or floor plan supersedes it. See docs/ASSUMPTIONS.md.")
    add("")
    add("-" * 68)
    add("1. ENTRY AXIS  (Defect 1: gate, driveway, steps and doors on one line)")
    add("-" * 68)
    axis = stats.get("axis_x")
    span = stats.get("veranda_span") or [0.0, 0.0]
    if axis is not None:
        add("")
        add("    entry axis x           %+.3f m" % axis)
        add("    veranda extent         %+.2f to %+.2f m" % (span[0], span[1]))
        add("    gate centre             x %+.3f m  (derived, not authored)" % axis)
        add("    driveway centre         x %+.3f m" % axis)
        add("    entry step centre       x %+.3f m" % axis)
        add("    entry doors centre      x %+.3f m" % axis)
    add("")
    add("-" * 68)
    add("2. VOLUMES")
    add("-" * 68)
    for v in vols:
        ox, oy = v["origin"]
        sx, sy = v["size"]
        add("")
        add("  %s" % v["id"].upper())
        add("    footprint        %.2f m (E-W) x %.2f m (N-S)" % (sx, sy))
        add("    plan extent      x %.2f to %.2f,  y %.2f to %.2f"
            % (ox, ox + sx, oy, oy + sy))
        add("    storeys          %d" % int(v.get("floor_count", 1)))
        add("    floor to floor   %.2f m" % float(v.get("floor_height", 2.90)))
        add("    height to slab   %.2f m" % float(v.get("height", 0.0)))
        add("    roof             %s" % v.get("roof"))
    add("")
    add("-" * 68)
    add("3. LEVELS  (the datum chain)")
    add("-" * 68)
    plinth = float(config.get("plinth", {}).get("height", 0.0))
    slab = float(terr.get("slab_thickness",
                          config["roof"]["flat_terrace"]["slab_thickness"]))
    add("")
    add("    ground                     +0.00")
    add("    plinth / deck top          +%.2f" % plinth)
    for v in vols:
        base = plinth + float(v.get("base_offset", 0.0))
        add("    %-10s structural top  +%.2f    slab top +%.2f"
            % (v["id"], base + float(v["height"]),
               base + float(v["height"]) + slab))
    deck = plinth + float(vols[0]["height"]) + slab
    add("    terrace deck               +%.2f" % deck)
    up = next((v for v in vols if v.get("roof") == "upper_roof"), None)
    if up:
        ub = plinth + float(up.get("base_offset", 0.0)) + float(up["height"])
        add("    upper roof slab            +%.2f" % (ub + slab))
    add("")
    add("-" * 68)
    add("4. TERRACE RING  (one assembly: one parapet, one railing family)")
    add("-" * 68)
    rail = terr.get("railing", {})
    add("")
    add("    slab thickness             %.2f m" % slab)
    add("    white edge band            %.2f m" % float(terr.get("edge_band", 0.30)))
    add("    dark fascia band           %.2f m" % float(terr.get("fascia_depth", 0.55)))
    add("    screen wall height         %.2f m"
        % float(terr.get("screen_wall", {}).get("height", 1.00)))
    add("    railing height             %.2f m" % float(rail.get("height", 0.95)))
    add("    railing post spacing       %.2f m" % float(rail.get("post_spacing", 1.40)))
    add("    railing posts              one size, %.0f mm"
        % (1000 * float(rail.get("post_size", 0.045))))
    for z in terr.get("zones", []):
        add("    zone %-20s x %.2f..%.2f  y %.2f..%.2f"
            % (z["id"], z["rect"][0], z["rect"][2], z["rect"][1], z["rect"][3]))
    for z in terr.get("voids") or []:
        add("    void %-20s x %.2f..%.2f  y %.2f..%.2f"
            % (z["id"], z["rect"][0], z["rect"][2], z["rect"][1], z["rect"][3]))
    add("")
    add("-" * 68)
    add("5. PRINCIPAL ELEMENTS")
    add("-" * 68)
    ch = config.get("chimney", {})
    if ch.get("enabled"):
        add("")
        add("  STONE PIER / CHIMNEY")
        add("    width            %.2f m" % float(ch.get("width", 0)))
        add("    depth            %.2f m" % float(ch.get("depth", 0)))
        add("    position         x %.2f, y %.2f" % tuple(ch.get("position", [0, 0])))
        add("    above terrace    %.2f m" % float(ch.get("height_above_terrace", 0)))
    for key, label in (("steps", "ENTRY STEPS"), ("veranda", "VERANDA"),
                       ("canopy", "CANOPY"), ("pool_pavilion", "POOL PAVILION"),
                       ("gazebo", "GAZEBO (on the pool deck)")):
        spec = config.get(key, {})
        if not spec.get("enabled", True):
            continue
        add("")
        add("  %s" % label)
        for k in ("width", "risers", "riser_height", "tread_depth", "depth",
                  "face", "height", "size", "position", "posts", "slats"):
            if k in spec:
                add("    %-16s %s" % (k, spec[k]))
    add("")
    add("-" * 68)
    add("6. SITE")
    add("-" * 68)
    site = config.get("site", {})
    add("")
    add("    plot                   %.2f acre" % float(site.get("plot_area_acres", 0.5)))
    add("    plot extents           %.1f m x %.1f m"
        % (2 * float(config.get("boundary", {}).get("half_extent", 22.5)),
           2 * float(config.get("boundary", {}).get("half_extent", 22.5))))
    pool = config.get("pool", {})
    if pool.get("enabled"):
        add("    pool                   %.1f x %.1f m, %.2f m deep"
            % (float(pool["length"]), float(pool["width"]), float(pool["depth"])))
        add("    pool position          x %.2f, y %.2f" % tuple(pool["position"]))
    deck_spec = config.get("pool_deck", {})
    if deck_spec.get("enabled", True):
        add("    pool deck              x %.2f..%.2f  y %.2f..%.2f"
            % (deck_spec["x"][0], deck_spec["x"][1],
               deck_spec["y"][0], deck_spec["y"][1]))
    dy = config.get("driveway", {}).get("y")
    if dy:
        add("    driveway run           y %.2f to %.2f" % (dy[0], dy[1]))
    bw = float(config.get("boundary", {}).get("gate_width", 5.0))
    add("    gate opening           %.2f m wide" % bw)
    add("")
    add("-" * 68)
    add("7. INTERIOR  (room schedule, net areas after wall build-up)")
    add("-" * 68)
    rooms = (stats.get("interior") or {}).get("rooms") or [
        {"id": r["id"], "name": r.get("name", r["id"]),
         "level": int(r.get("level", 0)), "rect": [float(v) for v in r["rect"]],
         "ceiling": float(r.get("ceiling", 0)), "floor": r.get("floor", "tile")}
        for r in config.get("interior", {}).get("rooms", [])]
    wt = float(config.get("interior", {}).get("wall_thickness", 0.12))
    ext = float(config["walls"]["exterior_thickness"])
    # Deduct half of every shared interior wall and half of every exterior
    # wall, so the area is what is actually left to stand on.
    total = 0.0
    add("")
    add("  %-22s %-6s %8s %8s %8s  %s"
        % ("room", "level", "gross m2", "net m2", "clg m", "floor"))
    for r in sorted(rooms, key=lambda x: (x["level"], x["id"])):
        x0, y0, x1, y1 = r["rect"]
        gross = (x1 - x0) * (y1 - y0)
        ded = 0.0
        for o in rooms:
            if o is r or o["level"] != r["level"]:
                continue
            ox0, oy0, ox1, oy1 = o["rect"]
            if abs(y1 - oy0) < 1e-6 or abs(y0 - oy1) < 1e-6:
                ded += (min(x1, ox1) - max(x0, ox0)) * wt / 2.0
            if abs(x1 - ox0) < 1e-6 or abs(x0 - ox1) < 1e-6:
                ded += (min(y1, oy1) - max(y0, oy0)) * wt / 2.0
        for v in vols:
            is_upper = v.get("roof") == "upper_roof"
            if (r["level"] == 1) != is_upper:
                continue
            vx0, vy0 = v["origin"]
            vx1, vy1 = vx0 + v["size"][0], vy0 + v["size"][1]
            if abs(x0 - vx0) < 1e-6 or abs(x1 - vx1) < 1e-6:
                ded += (y1 - y0) * ext / 2.0
            if abs(y0 - vy0) < 1e-6 or abs(y1 - vy1) < 1e-6:
                ded += (x1 - x0) * ext / 2.0
        net = gross - ded
        total += net
        add("  %-22s %-6d %8.2f %8.2f %8.2f  %s"
            % (r["id"], r["level"], gross, net, r["ceiling"], r["floor"]))
    add("")
    add("  %-22s %-6s %8s %8.2f" % ("TOTAL INTERNAL", "", "", total))
    add("")
    add("  discipline         %d rooms, %d stud walls, %d doors"
        % (len(rooms), (stats.get("interior") or {}).get("walls", 0),
           (stats.get("interior") or {}).get("doors", 0)))
    add("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(chr(10).join(lines) + chr(10))
    return lines


SITE_PREFIXES = ("lawn", "driveway", "boundary_", "gate", "pool",
                 "pavilion_", "gazebo_", "plinth")


def hide_site():
    """Hide the site, so elevations and plans show the building alone.

    A boundary fence or hedge between the camera and the house would otherwise
    mask the bottom of every elevation, which is useless as a drawing.
    """
    hidden = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if obj.name.startswith(SITE_PREFIXES):
            obj.hide_render = True
            obj.hide_viewport = True
            hidden += 1
    print("hidden site objects: %d" % hidden)
    return hidden


def render_ortho(config, objects, cams, out_dir):
    """Render each orthographic camera, plus a transparent pass for cropping."""
    sil_dir = os.path.join(out_dir, "sil")
    os.makedirs(sil_dir, exist_ok=True)
    made = []
    for cam in cams:
        bpy.context.scene.camera = bpy.data.objects["cam_%s" % cam["id"]]
        path = os.path.join(out_dir, "%s.png" % cam["id"])
        config["output"]["transparent"] = False
        hb.render_preview(config, path)
        config["output"]["transparent"] = True
        hb.render_preview(config, os.path.join(sil_dir, "%s.png" % cam["id"]))
        made.append((cam, path))
    return made


def projection_probe(config, ortho, out_dir):
    """Write, per view, the image position of known model coordinates.

    An architectural grid is only useful if its lines sit on real coordinates.
    Rather than re-deriving Blender camera maths here, project a few known
    world points and let the sheet code work out the phase and spacing.
    """
    import json
    from bpy_extras.object_utils import world_to_camera_view
    scene = bpy.context.scene
    probes = {}
    for cam in ortho:
        scene.camera = bpy.data.objects["cam_%s" % cam["id"]]
        res_x = scene.render.resolution_x
        res_y = scene.render.resolution_y
        pts = {
            "x0": (-20.0, 0.0, 0.0), "x1": (20.0, 0.0, 0.0),
            "y0": (0.0, -20.0, 0.0), "y1": (0.0, 20.0, 0.0),
            "z0": (0.0, 0.0, 0.0), "z1": (0.0, 0.0, 10.0),
        }
        measured = {}
        for key, (wx, wy, wz) in pts.items():
            co = world_to_camera_view(scene, scene.camera, Vector((wx, wy, wz)))
            # co is normalised, origin bottom-left
            measured[key] = [co.x * res_x, (1.0 - co.y) * res_y]
        probes[cam["id"]] = {"res": [res_x, res_y], "points": measured}
    path = os.path.join(out_dir, "projection.json")
    with open(path, "w") as fh:
        json.dump(probes, fh, indent=2)
    print("probe:     %s" % path)
    return probes


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="design/house.yaml")
    ap.add_argument("--out", default="drawings")
    ap.add_argument("--plans-only", action="store_true")
    args = ap.parse_args(argv)

    config = hb.load_config(args.config)
    hb.reset_scene()
    objects, stats = hb.build_all(config)
    hb.setup_world(config)
    hb.setup_sun(config)
    hb.build_interior_lights(config, {}, stats.get("base", 0.0))

    ortho = [c for c in config.get("cameras", []) if c["id"].startswith("ortho_")
             or c["id"].startswith("plan_") or c["id"] == "gate_axis_top"]
    for cam in ortho:
        hb.setup_camera(cam["id"], cam["position"], cam["target"],
                        cam.get("focal_length", 50.0), cam.get("ortho_scale"),
                        cam.get("clip_start"), cam.get("clip_end"))

    hide_site()
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)
    made = render_ortho(config, objects, ortho, out_dir)
    for cam, path in made:
        print("drew:      %s" % path)

    projection_probe(config, ortho, out_dir)
    sched = os.path.join(out_dir, "schedule.txt")
    lines = write_schedule(config, sched, stats)
    hb.write_schedule(config, stats, os.path.join(out_dir, "interior.json"))
    print("schedule:  %s (%d lines)" % (sched, len(lines)))

    fonts = []
    for p in ("/System/Library/Fonts/Supplemental/Arial.ttf",):
        if os.path.exists(p):
            fonts.append(p)
    return 0


if __name__ == "__main__":
    main()
