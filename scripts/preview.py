#!/usr/bin/env python3
"""Massing preview renderer — renders the house WITHOUT Blender.

This installs a minimal stub of Blender's API, loads build.py, runs the real
geometry builder, and draws the resulting boxes with Pillow. Because it uses
the same builder, whatever you see here is the same geometry Blender will get.

Output is a massing study, not a final render: flat-shaded boxes, a sun
direction for depth, no materials beyond base colour.

Usage:
    python3 scripts/preview.py                       # all views
    python3 scripts/preview.py --view front
    python3 scripts/preview.py --out renders/preview
"""

import argparse
import math
import os
import sys
import types

from PIL import Image, ImageDraw


# ---------------------------------------------------------------------------
# Blender API stub. Only what build.py touches.
# ---------------------------------------------------------------------------

def install_bpy_stub():
    bpy = types.ModuleType("bpy")

    class Collection:
        def __init__(self):
            self.items = []

        def link(self, obj):
            self.items.append(obj)

    class Mesh:
        def __init__(self, name):
            self.name = name
            self.verts = []
            self.faces = []
            self.materials = []
            self.loop_triangles = []
            self.vertices = types.SimpleNamespace(extend=lambda it: None)

        def from_pydata(self, verts, edges, faces):
            self.verts = list(verts)
            self.faces = list(faces)

        def update(self):
            pass

        def calc_loop_triangles(self):
            self.loop_triangles = [None] * len(self.faces)

    class Material:
        def __init__(self, name):
            self.name = name
            self.node_tree = types.SimpleNamespace(nodes={})

    class Modifiers:
        def new(self, name, kind=None):
            return types.SimpleNamespace(name=name, thickness=0.0, offset=0.0)

    class Object:
        def __init__(self, name, mesh=None):
            self.name = name
            self.data = mesh
            self.type = "MESH"
            self.modifiers = Modifiers()

    class Data:
        def __init__(self):
            self.meshes = types.SimpleNamespace(new=lambda n: Mesh(n))
            self.objects = types.SimpleNamespace(new=lambda n, m=None: Object(n, m))
            self.materials = types.SimpleNamespace(
                get=lambda n: None,
                new=lambda *a, **k: Material(k.get("name") or (a[0] if a else "m")))
            self.lights = types.SimpleNamespace(
                new=lambda *a, **k: types.SimpleNamespace(energy=0.0, angle=0.0))
            self.cameras = types.SimpleNamespace(
                new=lambda *a, **k: types.SimpleNamespace(lens=0.0))
            self.worlds = types.SimpleNamespace(
                new=lambda *a, **k: types.SimpleNamespace(
                    use_nodes=False, node_tree=types.SimpleNamespace(nodes={})))

    class Scene:
        def __init__(self):
            self.unit_settings = types.SimpleNamespace()
            self.render = types.SimpleNamespace(
                engine=None, resolution_x=0, resolution_y=0, resolution_percentage=100,
                filepath="", image_settings=types.SimpleNamespace(file_format=None))
            self.camera = None
            self.cycles = types.SimpleNamespace(samples=0, use_denoising=False)
            self.eevee = types.SimpleNamespace(taa_render_samples=0)
            self.world = None

    bpy.data = Data()
    bpy.context = types.SimpleNamespace(scene=Scene(),
                                        collection=types.SimpleNamespace(objects=Collection()))
    bpy.ops = types.SimpleNamespace(
        wm=types.SimpleNamespace(read_factory_settings=lambda **k: None,
                                 save_as_mainfile=lambda **k: None),
        render=types.SimpleNamespace(render=lambda **k: None))
    sys.modules["bpy"] = bpy

    mathutils = types.ModuleType("mathutils")

    class Vector(tuple):
        def __new__(cls, v):
            return super().__new__(cls, v)

        def __sub__(self, other):
            return Vector(tuple(a - b for a, b in zip(self, other)))

        def to_track_quat(self, track, up):
            return types.SimpleNamespace(to_euler=lambda: (0.9, 0.1, -0.7))

    mathutils.Vector = Vector
    sys.modules["mathutils"] = mathutils


# ---------------------------------------------------------------------------
# Colour lookup. build.py attaches a material name to each object; we map it
# back to the RGBA in house.yaml.
# ---------------------------------------------------------------------------

def material_colours(config):
    out = {}
    for spec in config.get("materials", {}).values():
        out[spec.get("name", "Material")] = spec.get("color", [0.7, 0.7, 0.7, 1.0])
    for view in config.get("roof", {}).values():
        if isinstance(view, dict) and "parapet_color" in view:
            out["parapet"] = view["parapet_color"]
    return out


def shade(rgb, factor):
    return tuple(max(0, min(255, int(255 * c * factor))) for c in rgb[:3])


# ---------------------------------------------------------------------------
# A tiny software renderer. Projects 3D boxes to 2D with a simple camera and
# draws them back-to-front so nearer boxes occlude farther ones.
# ---------------------------------------------------------------------------

class Camera:
    def __init__(self, position, target, fov_deg=40.0):
        self.pos = position
        # build an orthonormal basis looking at the target
        fx, fy, fz = target[0] - position[0], target[1] - position[1], target[2] - position[2]
        n = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
        self.fwd = (fx / n, fy / n, fz / n)
        up = (0.0, 0.0, 1.0)
        rx = self.fwd[1] * up[2] - self.fwd[2] * up[1]
        ry = self.fwd[2] * up[0] - self.fwd[0] * up[2]
        rz = self.fwd[0] * up[1] - self.fwd[1] * up[0]
        rn = math.sqrt(rx * rx + ry * ry + rz * rz) or 1.0
        self.right = (rx / rn, ry / rn, rz / rn)
        self.up = (
            self.right[1] * self.fwd[2] - self.right[2] * self.fwd[1],
            self.right[2] * self.fwd[0] - self.right[0] * self.fwd[2],
            self.right[0] * self.fwd[1] - self.right[1] * self.fwd[0],
        )
        self.fov_deg = fov_deg

    def project(self, p, w, h):
        dx, dy, dz = p[0] - self.pos[0], p[1] - self.pos[1], p[2] - self.pos[2]
        cx = dx * self.right[0] + dy * self.right[1] + dz * self.right[2]
        cy = dx * self.up[0] + dy * self.up[1] + dz * self.up[2]
        cz = dx * self.fwd[0] + dy * self.fwd[1] + dz * self.fwd[2]
        if cz <= 0.01:
            return None, cz
        focal_px = (w / 2.0) / math.tan(math.radians(self.fov_deg) / 2.0)
        return ((cx / cz) * focal_px + w / 2.0,
                h / 2.0 - (cy / cz) * focal_px), cz


BOXFACES = [
    ((0, 1, 2, 3), (0, 0, -1)),   # bottom
    ((4, 5, 6, 7), (0, 0, 1)),    # top
    ((0, 1, 5, 4), (0, -1, 0)),   # -Y
    ((1, 2, 6, 5), (1, 0, 0)),    # +X
    ((2, 3, 7, 6), (0, 1, 0)),    # +Y
    ((3, 0, 4, 7), (-1, 0, 0)),   # -X
]


def corners(b):
    x0, y0, z0, x1, y1, z1 = b
    return [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]


def render(objects, colours, cam, w, h, sun=(0.4, -0.7, 0.6), bg=(150, 190, 225)):
    img = Image.new("RGB", (w, h), bg)
    dr = ImageDraw.Draw(img)

    faces = []
    for obj in objects:
        if obj.type != "MESH" or not obj.data.verts:
            continue
        col = (0.75, 0.75, 0.75)
        if obj.data.materials:
            col = colours.get(obj.data.materials[0].name, col)

        verts = [tuple(v) for v in obj.data.verts]
        nbox = len(verts) // 8
        for bi in range(nbox):
            base = bi * 8
            bverts = verts[base:base + 8]
            # depth = mean distance to camera
            depths = []
            proj = []
            ok = True
            for v in bverts:
                p, cz = cam.project(v, w, h)
                proj.append(p)
                depths.append(cz)
                if p is None:
                    ok = False
            if not ok:
                continue
            mean_depth = sum(depths) / len(depths)
            for idxs, normal in BOXFACES:
                pts = [proj[i] for i in idxs]
                # backface cull using the normal against the view direction
                nx, ny, nz = normal
                cxf = sum(bverts[i][0] for i in idxs) / 4.0
                cyf = sum(bverts[i][1] for i in idxs) / 4.0
                czf = sum(bverts[i][2] for i in idxs) / 4.0
                vx = cxf - cam.pos[0]
                vy = cyf - cam.pos[1]
                vz = czf - cam.pos[2]
                if nx * vx + ny * vy + nz * vz >= 0:
                    continue
                lam = max(0.0, nx * sun[0] + ny * sun[1] + nz * sun[2])
                fac = 0.55 + 0.45 * lam
                faces.append((mean_depth, pts, shade(col, fac)))
        # also record edges for a crisp outline
    faces.sort(key=lambda f: -f[0])
    for _depth, pts, col in faces:
        if all(p is not None for p in pts):
            dr.polygon(pts, fill=col)
    return img


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

def views_for(config):
    cams = config.get("cameras", [])
    out = []
    for c in cams:
        out.append((c.get("id", "cam"), tuple(c["position"]), tuple(c["target"]),
                    float(c.get("focal_length", 45.0))))
    return out


def focal_to_fov(focal_mm, sensor_mm=36.0):
    """Horizontal field of view for a 35 mm-format sensor."""
    return math.degrees(2.0 * math.atan(sensor_mm / (2.0 * focal_mm)))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)

    ap = argparse.ArgumentParser(description="Render a massing preview without Blender")
    ap.add_argument("--config", default=os.path.join(root, "design", "house.yaml"))
    ap.add_argument("--out", default=os.path.join(root, "renders", "preview"))
    ap.add_argument("--view", default=None)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=900)
    args = ap.parse_args()

    install_bpy_stub()

    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "house_build", os.path.join(root, "scripts", "build.py"))
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)

    config = build.load_config(args.config)
    objects, _volumes = build.build_all(config)
    colours = material_colours(config)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    wanted = [v for v in views_for(config) if args.view is None or v[0] == args.view]
    if not wanted:
        print("no matching view: %s" % args.view)
        return 1

    print("objects: %d   views: %d" % (len(objects), len(wanted)))
    for name, pos, tgt, focal in wanted:
        cam = Camera(pos, tgt, focal_to_fov(focal))
        img = render(objects, colours, cam, args.width, args.height)
        path = "%s-%s.png" % (args.out, name)
        img.save(path)
        print("  wrote %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
