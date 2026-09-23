#!/usr/bin/env python3
"""Verify the exported GLB: it opens, it is whole, and it is the right model.

Run AFTER an export, from the same Blender that produced it:

    blender --background --factory-startup --python scripts/verify_export.py -- \
        --glb exports/house.glb --out exports/export-verification.json

It re-reads the GLB from disk into an empty scene, so the report describes the
file that exists rather than the scene that produced it. A file that fails to
import, has no meshes, or is missing an element the manifest requires is a hard
failure.
"""

import argparse
import json
import os
import sys

import bpy


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Verify the exported GLB")
    ap.add_argument("--glb", default="exports/house.glb")
    ap.add_argument("--out", default="exports/export-verification.json")
    args = ap.parse_args(argv)

    path = os.path.abspath(args.glb)
    if not os.path.exists(path):
        print("VERIFY FAILED: %s does not exist" % path)
        raise SystemExit(1)
    size = os.path.getsize(path)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.import_scene.gltf(filepath=path)
    except Exception as exc:
        print("VERIFY FAILED: the GLB did not import: %s" % exc)
        raise SystemExit(1)

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        print("VERIFY FAILED: the GLB imported no meshes")
        raise SystemExit(1)

    triangles = 0
    missing_materials = []
    names = []
    for o in meshes:
        o.data.calc_loop_triangles()
        triangles += len(o.data.loop_triangles)
        names.append(o.name)
        if not o.data.materials:
            missing_materials.append(o.name)

    xs, ys, zs = [], [], []
    for o in meshes:
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            xs.append(w.x)
            ys.append(w.y)
            zs.append(w.z)

    report = {
        "file": path,
        "file_bytes": size,
        "mesh_objects": len(meshes),
        "triangles": triangles,
        "materials": len(bpy.data.materials),
        "material_names": sorted(m.name for m in bpy.data.materials),
        "all_meshes_have_materials": not missing_materials,
        "meshes_missing_materials": missing_materials,
        "bounds": {"x": [round(min(xs), 3), round(max(xs), 3)],
                   "y": [round(min(ys), 3), round(max(ys), 3)],
                   "z": [round(min(zs), 3), round(max(zs), 3)]},
        "required_elements": {},
    }

    # The manifest from section 7 of the brief: an element is either present in
    # the export or the export is incomplete.
    required = {
        "gate": ["gate", "Gate"],
        "front fence": ["boundary_wire", "boundary_kerb"],
        "driveway": ["driveway"],
        "lawn": ["lawn"],
        "pool": ["pool_water", "pool_coping"],
        "pool pavilion": ["pavilion_post", "pavilion_slats"],
        "waterfall wall": ["pool_wall"],
        "gazebo": ["gazebo_post", "gazebo_slats"],
        "terrace ring": ["terrace_slab", "terrace_screen", "terrace_rail"],
        "street gable": ["upper_gable"],
        "chimney": ["chimney_shaft"],
        "veranda columns": ["veranda_column"],
        "spiral stair": ["spiral_stair"],
        "solar": ["solar_tanks"],
        "canopy": ["canopy_sheet"],
        "interior walls": ["iw_"],
        "interior floors": ["floor_"],
        "furniture": ["furn_"],
    }
    merged = " ".join(names)
    for label, needles in required.items():
        found = any(n.lower() in merged.lower() for n in needles)
        report["required_elements"][label] = bool(found)

    fails = []
    if missing_materials:
        fails.append("%d meshes have no material" % len(missing_materials))
    for label, present in report["required_elements"].items():
        if not present:
            fails.append("%s is missing from the export" % label)
    if report["triangles"] < 1000:
        fails.append("only %d triangles: the export looks empty" % report["triangles"])

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    if fails:
        print("VERIFY FAILED: %d problem(s)" % len(fails))
        for f in fails:
            print("  - %s" % f)
        raise SystemExit(1)
    print("VERIFY OK: %s" % path)
    print("  %.2f MB, %d meshes, %d triangles, %d materials"
          % (size / 1e6, len(meshes), triangles, len(bpy.data.materials)))
    print("  every manifest element present, every mesh carries a material")
    print("  report: %s" % args.out)
    return 0


if __name__ == "__main__":
    main()

