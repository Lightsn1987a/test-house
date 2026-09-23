#!/usr/bin/env python3
"""Build the Naivasha House in Blender from design/house.yaml.

Run headless:
    blender --background --factory-startup --python scripts/build.py -- \
        --config design/house.yaml --render --all-cameras --render-dir renders \
        --save exports/house.blend --export-glb exports/house.glb \
        --schedule drawings/interior.json

Design rules enforced here:
  * metres, Z up, ground at Z = 0.00, scene unit scale 1.0, no scale factor
  * the plan is a staggered L: a 3.40 m two-storey block projecting south
    against a single-storey wing that shares the block's east wall
  * the roof of both volumes lands on ONE level, +4.15, so the terrace ring is
    a single continuous assembly with one parapet and one railing family
  * the entry axis is derived from the veranda, so gate, driveway, steps and
    entry doors are collinear by construction
  * interiors are built from the room rectangles in the config: walls, doors,
    floors, ceilings, furniture and lights
  * every wall shared between two volumes is built once, not twice
"""

import argparse
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import assets  # noqa: E402  (needs the path above)


DEFAULTS = {
    "plinth": {"enabled": True, "height": 0.45, "margin": 1.10},
    "volumes": [],
    "terrace": {"enabled": True},
    "walls": {"exterior_thickness": 0.25, "interior_thickness": 0.12},
    "interior": {"enabled": True, "wall_thickness": 0.12, "door_height": 2.05,
                 "rooms": []},
    "materials": {},
    "scene": {},
    "output": {"resolution_x": 1600, "resolution_y": 1200},
    "cameras": [],
}


def deep_merge(base, override):
    out = {}
    for key, value in base.items():
        out[key] = deep_merge(value, {}) if isinstance(value, dict) else value
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _import_yaml():
    """Import PyYAML from Blender, the system, or the vendored copy."""
    try:
        import yaml  # noqa: F401
        return yaml
    except ImportError:
        pass
    vendor = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "lib", "vendor")
    if os.path.isdir(vendor) and vendor not in sys.path:
        sys.path.append(vendor)
    try:
        import yaml  # noqa: F811
        return yaml
    except ImportError:
        return None


def load_config(path):
    """Load the design YAML and merge it over the built-in defaults.

    The design file is the single source of truth, so a missing or unreadable
    config is a hard error. Silently falling back to DEFAULTS once produced a
    whole stage of renders built from the wrong geometry.
    """
    if not path:
        raise SystemExit("no config path given")
    if not os.path.exists(path):
        raise SystemExit("config not found: %s" % path)
    yaml = _import_yaml()
    if yaml is None:
        raise SystemExit(
            "PyYAML is required to read %s and is not importable.\n"
            "Install it for Blender Python:\n"
            "  /Applications/Blender.app/Contents/Resources/5.2/python/bin/"
            "python3.13 -m pip install --target scripts/lib/vendor pyyaml" % path)
    with open(path, "r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle) or {}
    config = deep_merge(DEFAULTS, loaded)
    if not config.get("volumes"):
        raise SystemExit("config %s defines no volumes" % path)
    return config


# ---------------------------------------------------------------------------
# Mesh helpers. Everything is built from axis-aligned boxes, slabs and prisms.
# ---------------------------------------------------------------------------

def box(x0, y0, z0, x1, y1, z1):
    """Normalize an axis-aligned box so minima come first."""
    return (min(x0, x1), min(y0, y1), min(z0, z1),
            max(x0, x1), max(y0, y1), max(z0, z1))


def _mesh(name, verts, faces, material=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material is not None:
        obj.data.materials.append(material)
    return obj


def ensure_uvs(obj, scale=0.5):
    """Give a mesh UVs if it has none, so textured materials have something
    to sample. Scale is UV units per metre."""
    if obj is None or obj.type != "MESH" or obj.data.uv_layers:
        return obj
    return assets.uv_box_project(obj, scale=scale)


def mesh_from_boxes(name, boxes, material=None):
    """Build one mesh object from a list of axis-aligned boxes."""
    verts = []
    faces = []
    for (x0, y0, z0, x1, y1, z1) in boxes:
        if (x1 - x0) < 1e-6 or (y1 - y0) < 1e-6 or (z1 - z0) < 1e-6:
            # a degenerate box has no volume and only adds noise to the mesh
            # and a zero-area face to the render; drop it here, once.
            continue
        b = len(verts)
        verts.extend([
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ])
        faces.extend([
            (b + 0, b + 3, b + 2, b + 1),
            (b + 4, b + 5, b + 6, b + 7),
            (b + 0, b + 1, b + 5, b + 4),
            (b + 1, b + 2, b + 6, b + 5),
            (b + 2, b + 3, b + 7, b + 6),
            (b + 3, b + 0, b + 4, b + 7),
        ])
    return ensure_uvs(_mesh(name, verts, faces, material))


def mesh_from_slab(name, top_corners, thickness, material=None):
    """Extrude a flat quad downward by thickness to give it solidity."""
    n = len(top_corners)
    verts = list(top_corners) + [(x, y, z - thickness) for (x, y, z) in top_corners]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return _mesh(name, verts, faces, material)


def mesh_from_prism_y(name, x0, x1, y0, y1, z0, rise, material=None):
    """A gable prism with the ridge running along Y.

    This one presents triangular gable ENDS to the south and north, which is
    what the reference facade shows over the set-back upper storey.
    """
    xm = (x0 + x1) / 2.0
    zr = z0 + rise
    verts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (xm, y0, zr), (xm, y1, zr)]
    faces = [(0, 3, 2, 1), (0, 1, 4), (2, 3, 5), (3, 0, 4, 5), (1, 2, 5, 4)]
    return _mesh(name, verts, faces, material)


def srgb_to_linear(value):
    """Convert an sRGB 0-1 channel to the linear space Blender stores.

    Colour values typed into the YAML are sRGB, because that is how they read
    on screen and how a reference photograph is sampled. Blender node sockets
    want linear.
    """
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def linear_color(rgba):
    """Convert an sRGB 4-tuple to linear, leaving alpha alone."""
    r, g, b = (float(rgba[0]), float(rgba[1]), float(rgba[2]))
    a = float(rgba[3]) if len(rgba) > 3 else 1.0
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), a)


def make_material(spec, fallback_name="Material"):
    """Build a material, or load a BlenderKit asset for it when named.

    A palette entry may point at a downloaded BlenderKit asset. The asset
    already carries its own PBR node graph, so it is loaded, its UV scale
    corrected to land a real block module, and its colour pulled toward the
    palette so it reads as the reference does.
    """
    if not spec:
        spec = {}
    name = spec.get("name", fallback_name)
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    asset_spec = spec.get("asset")
    if asset_spec:
        loaded = assets.load_material(asset_spec["file"], asset_spec["material"], name)
        if loaded is not None:
            uv_scale = float(asset_spec.get("uv_scale", 1.0))
            if uv_scale > 0 and abs(uv_scale - 1.0) > 1e-9:
                for node in loaded.node_tree.nodes:
                    if node.type == "MAPPING" and "Scale" in node.inputs:
                        current = node.inputs["Scale"].default_value
                        node.inputs["Scale"].default_value = (
                            current[0] * uv_scale, current[1] * uv_scale, current[2])
            hsv = asset_spec.get("hsv")
            if hsv:
                hue, sat, val = hsv
                for node in loaded.node_tree.nodes:
                    if node.type != "HUE_SAT":
                        continue
                    if sat is not None and "Saturation" in node.inputs:
                        node.inputs["Saturation"].default_value = float(sat)
                    if val is not None and "Value" in node.inputs:
                        node.inputs["Value"].default_value = float(val)
                    if hue is not None and "Hue" in node.inputs:
                        node.inputs["Hue"].default_value = float(hue)
            mix = asset_spec.get("mix")
            if mix and mix.get("color"):
                factor = float(mix.get("factor", 0.5))
                for node in loaded.node_tree.nodes:
                    if node.type != "BSDF_PRINCIPLED":
                        continue
                    socket = node.inputs.get("Base Color")
                    if socket is None or not socket.is_linked:
                        continue
                    tree = loaded.node_tree
                    source = socket.links[0].from_socket
                    tree.links.remove(socket.links[0])
                    blender = tree.nodes.new("ShaderNodeMix")
                    blender.data_type = "RGBA"
                    blender.blend_type = "MIX"
                    blender.inputs[0].default_value = factor
                    tree.links.new(source, blender.inputs[6])
                    blender.inputs[7].default_value = linear_color(mix["color"])
                    tree.links.new(blender.outputs[2], socket)
            bsdf = asset_spec.get("bsdf") or {}
            if bsdf:
                for node in loaded.node_tree.nodes:
                    if node.type != "BSDF_PRINCIPLED":
                        continue
                    for key, socket in (("base_color", "Base Color"),
                                        ("metallic", "Metallic"),
                                        ("roughness", "Roughness")):
                        if key not in bsdf or socket not in node.inputs:
                            continue
                        value = bsdf[key]
                        for link in list(node.inputs[socket].links):
                            loaded.node_tree.links.remove(link)
                        if key == "base_color":
                            node.inputs[socket].default_value = linear_color(value)
                        else:
                            node.inputs[socket].default_value = float(value)
            loaded.name = name
            return loaded
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = None
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            bsdf = node
            break
    if bsdf is not None:
        color = spec.get("color", [0.8, 0.8, 0.8, 1.0])
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = linear_color(color)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = float(spec.get("roughness", 0.7))
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = float(spec.get("metallic", 0.0))
        transmission = float(spec.get("transmission", 0.0))
        if transmission and "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = transmission
            mat.blend_method = "BLEND"
        emission = spec.get("emission")
        if emission:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = linear_color(emission)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(
                    spec.get("emission_strength", 1.0))
    return mat


def material_set(config):
    return {key: make_material(spec, key)
            for key, spec in config.get("materials", {}).items()}


def tinted(mats, key, name, color, roughness=0.6, metallic=0.0):
    """A material that reuses a palette entry but overrides its colour."""
    if not color:
        return mats.get(key)
    return make_material({"name": name, "color": color,
                          "roughness": roughness, "metallic": metallic})


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return scene


# ---------------------------------------------------------------------------
# Derived geometry: the entry axis and the shared-wall map.
# ---------------------------------------------------------------------------

def derive_entry_axis(config):
    """The x of the entry axis, taken from the centre of the primary veranda.

    Gate, driveway, steps and the entry doors all read from this one number,
    so they cannot be authored apart from each other. A config value overrides
    it, and is then checked against the veranda extent by scripts/preflight.py.
    """
    entry = config.get("entry") or {}
    override = entry.get("axis_x")
    vols = config["volumes"]
    primary = next((v for v in vols if v.get("role") == "primary"), vols[0])
    porch = primary.get("porch") or {}
    x0 = primary["origin"][0] + float(porch.get("x_start", 0.0))
    x1 = primary["origin"][0] + float(porch.get("x_end", primary["size"][0]))
    if override is not None:
        return float(override), (x0, x1), primary
    return (x0 + x1) / 2.0, (x0, x1), primary


def shared_wall_edges(config):
    """Edges two volumes share, so a party wall is built once and not twice.

    Two coincident walls mean two coplanar faces, which z-fight in every
    render. Returning the shared edge lets the wall builder skip the second
    copy and the party wall reads as one wall.
    """
    vols = config["volumes"]
    shared = set()
    for i in range(len(vols)):
        for j in range(i + 1, len(vols)):
            a, b = vols[i], vols[j]
            ax0, ay0 = a["origin"]
            ax1, ay1 = ax0 + a["size"][0], ay0 + a["size"][1]
            bx0, by0 = b["origin"]
            bx1, by1 = bx0 + b["size"][0], by0 + b["size"][1]
            ov_y = min(ay1, by1) - max(ay0, by0)
            ov_x = min(ax1, bx1) - max(ax0, bx0)
            if ov_y > 1e-6:
                if abs(ax0 - bx1) < 1e-6:
                    shared.add((a["id"], "west"))
                    shared.add((b["id"], "east"))
                elif abs(ax1 - bx0) < 1e-6:
                    shared.add((a["id"], "east"))
                    shared.add((b["id"], "west"))
            if ov_x > 1e-6:
                if abs(ay0 - by1) < 1e-6:
                    shared.add((a["id"], "south"))
                    shared.add((b["id"], "north"))
                elif abs(ay1 - by0) < 1e-6:
                    shared.add((a["id"], "north"))
                    shared.add((b["id"], "south"))
    return shared


# ---------------------------------------------------------------------------
# Plinth, walls, openings
# ---------------------------------------------------------------------------

def build_plinth(config, mats):
    """The paved plinth the house stands on, carrying the entrance terrace."""
    spec = config.get("plinth", {})
    if not spec.get("enabled", True):
        return [], 0.0
    height = float(spec.get("height", 0.45))
    margin = float(spec.get("margin", 1.10))
    vols = config["volumes"]
    x0 = min(v["origin"][0] for v in vols) - margin
    y0 = min(v["origin"][1] for v in vols) - margin
    x1 = max(v["origin"][0] + v["size"][0] for v in vols) + margin
    y1 = max(v["origin"][1] + v["size"][1] for v in vols) + margin
    x1 += float(spec.get("terrace_extension", 0.0))
    y0 -= float(spec.get("terrace_depth_south", 0.0))
    y1 += float(spec.get("terrace_depth_north", 0.0))
    obj = mesh_from_boxes("plinth", [box(x0, y0, 0.0, x1, y1, height)],
                          mats.get(spec.get("material", "terrace_stone")))
    return [obj], height


def build_steps(config, mats, base, axis_x):
    """Wide entry flight up the front of the plinth, centred on the axis."""
    spec = config.get("steps", {})
    if not spec.get("enabled", True):
        return []
    vols = config["volumes"]
    primary = next((v for v in vols if v.get("role") == "primary"), vols[0])
    ox, oy = primary["origin"]
    width = float(spec.get("width", 8.0))
    risers = int(spec.get("risers", 3))
    rh = float(spec.get("riser_height", 0.15))
    td = float(spec.get("tread_depth", 0.34))
    margin = float(config.get("plinth", {}).get("margin", 1.10))
    depth_south = float(config.get("plinth", {}).get("terrace_depth_south", 0.0))
    front = oy - margin - depth_south
    boxes = []
    for i in range(risers):
        yf = front - (i + 1) * td
        yb = front - i * td
        boxes.append(box(axis_x - width / 2.0, yf, 0.0,
                         axis_x + width / 2.0, yb, risers * rh - i * rh))
    mat = mats.get(spec.get("material", "terrace_stone"), mats.get("terrace_stone"))
    return [mesh_from_boxes("entry_steps", boxes, mat)]


def resolve_openings(config, wall, vol_id, span0, span1, base, floor_height):
    """Turn placement entries into (center, width, z0, z1, kind, glazed)."""
    specs = config["openings"]
    out = []
    for p in specs.get("placements", []):
        if p.get("wall") != wall:
            continue
        if p.get("volume", vol_id) != vol_id:
            continue
        kind = p.get("type", "window")
        spec = specs.get(kind, specs.get("window", {}))
        width = float(p.get("width", spec.get("width", 1.2)))
        height = float(p.get("height", spec.get("height", 1.4)))
        sill = float(p.get("sill", spec.get("sill", 0.9)))
        offset = float(p.get("offset", 0.5))
        level = int(p.get("level", 0))
        center = span0 + offset * (span1 - span0)
        if center - width / 2.0 < span0 - 1e-6 or center + width / 2.0 > span1 + 1e-6:
            raise SystemExit("opening %s does not fit wall %s"
                             % (p.get("id", kind), wall))
        z0 = base + level * floor_height + sill
        glazed = bool(p.get("glazed", spec.get("glazed", True)))
        out.append((center, width, z0, z0 + height, p.get("id", kind), glazed))
    return sorted(out)


def wall_boxes(length, height, thickness, openings):
    """Split a wall into solid boxes around its openings.

    The frame is 0..length, matching the openings the caller passes, which are
    measured from the start of the wall. An earlier centred frame plus a
    half-length shift silently placed every wall half its own length too far
    east or north, which is what put the volume shells outside their declared
    footprints.
    """
    boxes = []
    half_t = thickness / 2.0
    lo, hi = 0.0, length
    cursor = lo
    for (center, width, sill, top, _id, _g) in openings:
        start, end = center - width / 2.0, center + width / 2.0
        if start > cursor + 1e-9:
            boxes.append(box(cursor, -half_t, 0.0, start, half_t, height))
        if sill > 1e-9:
            boxes.append(box(start, -half_t, 0.0, end, half_t, sill))
        if top < height - 1e-9:
            boxes.append(box(start, -half_t, top, end, half_t, height))
        cursor = max(cursor, end)
    if cursor < hi - 1e-9:
        boxes.append(box(cursor, -half_t, 0.0, hi, half_t, height))
    return boxes


def build_wall(name, axis, plane, span0, span1, z0, z1, thickness, openings, material):
    """Build a wall along axis at plane, carving real openings into it."""
    length = span1 - span0
    local = wall_boxes(length, z1 - z0, thickness,
                       [(c - span0, w, s - z0, t - z0, i, g)
                        for (c, w, s, t, i, g) in openings])
    half = thickness / 2.0
    world = []
    for b in local:
        if axis == "x":
            world.append(box(span0 + b[0], plane - half, z0 + b[2],
                             span0 + b[3], plane + half, z0 + b[5]))
        else:
            world.append(box(plane - half, span0 + b[0], z0 + b[2],
                             plane + half, span0 + b[3], z0 + b[5]))
    return mesh_from_boxes(name, world, material)


def build_openings_detail(name, span0, span1, base, floor_height, openings,
                          axis, plane, thickness, mats, wall_mat):
    """Add the glass pane and the dark frame that make an opening read as one.

    An unglazed cased opening gets only a lining, not a pane and a leaf: the
    reference shows wide cased openings between the living room and the day
    rooms that are clearly not glazed."""
    half = thickness / 2.0
    glass = mats.get("glass")
    frame = mats.get("metal_dark")
    objs = []
    panes = []
    frames = []
    for (center, width, z0, z1, _id, glazed) in openings:
        f = 0.07
        g = 0.05
        if axis == "x":
            if glazed:
                panes.append(box(center - width / 2 + f, plane - g / 2, z0 + f,
                                 center + width / 2 - f, plane + g / 2, z1 - f))
            frames.extend([
                box(center - width / 2, plane - 0.09, z0, center + width / 2,
                    plane + 0.09, z0 + f),
                box(center - width / 2, plane - 0.09, z1 - f, center + width / 2,
                    plane + 0.09, z1),
                box(center - width / 2, plane - 0.09, z0, center - width / 2 + f,
                    plane + 0.09, z1),
                box(center + width / 2 - f, plane - 0.09, z0, center + width / 2,
                    plane + 0.09, z1),
            ])
        else:
            if glazed:
                panes.append(box(plane - g / 2, center - width / 2 + f, z0 + f,
                                 plane + g / 2, center + width / 2 - f, z1 - f))
            frames.extend([
                box(plane - 0.09, center - width / 2, z0, plane + 0.09,
                    center + width / 2, z0 + f),
                box(plane - 0.09, center - width / 2, z1 - f, plane + 0.09,
                    center + width / 2, z1),
                box(plane - 0.09, center - width / 2, z0, plane + 0.09,
                    center - width / 2 + f, z1),
                box(plane - 0.09, center + width / 2 - f, z0, plane + 0.09,
                    center + width / 2, z1),
            ])
    if panes:
        objs.append(mesh_from_boxes("glazing_%s" % name, panes, glass))
    if frames:
        objs.append(mesh_from_boxes("frames_%s" % name, frames, frame))
    return objs


def build_volume_shell(config, vol, mats, base, shared):
    """Build one volume as a shell of walls, not a solid box.

    The shell skips any edge another volume shares with it, so a party wall is
    built once. A volume with a porch also opens its ground-floor front into
    the veranda recess, which is what makes the entry frontage read as a deep
    porch rather than a flat wall.
    """
    vid = vol["id"]
    ox, oy = vol["origin"]
    sx, sy = vol["size"]
    height = float(vol["height"])
    thickness = float(config["walls"]["exterior_thickness"])
    floor_height = float(vol.get("floor_height", 2.90))
    render = tinted(mats, "render", "RenderFacade",
                    config.get("walls", {}).get("render_color"), roughness=0.70)
    objs = []

    south = resolve_openings(config, "south", vid, ox, ox + sx, base, floor_height)
    north = resolve_openings(config, "north", vid, ox, ox + sx, base, floor_height)
    east = resolve_openings(config, "east", vid, oy, oy + sy, base, floor_height)
    west = resolve_openings(config, "west", vid, oy, oy + sy, base, floor_height)

    porch = vol.get("porch", {}) or {}
    enabled = bool(porch.get("enabled"))
    recess = float(porch.get("depth", 0.0)) if enabled else 0.0
    split = base + float(porch.get("upper_floor_at", height))

    if enabled and recess > 0.0 and not present([vid, "south"], shared):
        ps = max(ox, min(ox + float(porch.get("x_start", 0.0)), ox + sx))
        pe = max(ps, min(ox + float(porch.get("x_end", sx)), ox + sx))
        ground = [o for o in south if o[2] < split - 1e-6]
        upper = [o for o in south if o[2] >= split - 1e-6]
        west_ops = [o for o in ground if o[0] < ps - 1e-6]
        east_ops = [o for o in ground if o[0] > pe + 1e-6]
        mid_ops = [o for o in ground if ps - 1e-6 <= o[0] <= pe + 1e-6]
        if ps > ox + 1e-6:
            objs.append(build_wall("wall_%s_south_west" % vid, "x", oy, ox, ps,
                                   base, split, thickness, west_ops, render))
        if pe < ox + sx - 1e-6:
            objs.append(build_wall("wall_%s_south_east" % vid, "x", oy, pe, ox + sx,
                                   base, split, thickness, east_ops, render))
        objs.append(build_wall("wall_%s_south_recessed" % vid, "x", oy + recess,
                               ps, pe, base, split, thickness, mid_ops, render))
        objs.append(build_wall("wall_%s_south" % vid, "x", oy, ox, ox + sx,
                               split, base + height, thickness, upper, render))
        objs.append(mesh_from_boxes("porch_%s_west" % vid,
                                    [box(ps, oy, base, ps + thickness, oy + recess, split)],
                                    render))
        objs.append(mesh_from_boxes("porch_%s_east" % vid,
                                    [box(pe - thickness, oy, base, pe, oy + recess, split)],
                                    render))
        soffit_spec = config.get("veranda", {})
        objs.append(mesh_from_boxes("porch_%s_ceiling" % vid,
                                    [box(ps, oy, split - 0.22, pe, oy + recess, split)],
                                    mats.get(soffit_spec.get("soffit", "timber"),
                                             mats.get("timber"))))
    elif not present([vid, "south"], shared):
        objs.append(build_wall("wall_%s_south" % vid, "x", oy, ox, ox + sx,
                               base, base + height, thickness, south, render))

    if not present([vid, "north"], shared):
        objs.append(build_wall("wall_%s_north" % vid, "x", oy + sy, ox, ox + sx,
                               base, base + height, thickness, north, render))
    if not present([vid, "east"], shared):
        objs.append(build_wall("wall_%s_east" % vid, "y", ox + sx, oy, oy + sy,
                               base, base + height, thickness, east, render))
    if not present([vid, "west"], shared):
        objs.append(build_wall("wall_%s_west" % vid, "y", ox, oy, oy + sy,
                               base, base + height, thickness, west, render))

    objs.append(mesh_from_boxes("floor_%s" % vid,
                                [box(ox, oy, base - 0.06, ox + sx, oy + sy, base)],
                                mats.get("concrete")))

    if not present([vid, "south"], shared) and not (enabled and recess > 0.0):
        pass
    # glazing and frames, so every opening reads as an opening
    for wall, ops, axis, plane in (
            ("south", south, "x", oy), ("north", north, "x", oy + sy),
            ("east", east, "y", ox + sx), ("west", west, "y", ox)):
        if present([vid, wall], shared):
            continue
        if wall == "south" and enabled and recess > 0.0:
            # the recessed face carries the mid openings; the outer wall the rest
            ps = max(ox, min(ox + float(porch.get("x_start", 0.0)), ox + sx))
            pe = max(ps, min(ox + float(porch.get("x_end", sx)), ox + sx))
            west_ops = [o for o in ops if o[0] < ps - 1e-6]
            east_ops = [o for o in ops if o[0] > pe + 1e-6]
            mid_ops = [o for o in ops if ps - 1e-6 <= o[0] <= pe + 1e-6]
            objs.extend(build_openings_detail("%s_sw" % vid, ox, ps, base,
                                              floor_height, west_ops, "x", oy,
                                              thickness, mats, render))
            objs.extend(build_openings_detail("%s_se" % vid, pe, ox + sx, base,
                                              floor_height, east_ops, "x", oy,
                                              thickness, mats, render))
            objs.extend(build_openings_detail("%s_sr" % vid, ps, pe, base,
                                              floor_height, mid_ops, "x",
                                              oy + recess, thickness, mats, render))
            continue
        objs.extend(build_openings_detail("%s_%s" % (vid, wall), ox, ox + sx,
                                          base, floor_height, ops, axis, plane,
                                          thickness, mats, render))
    return objs


# ---------------------------------------------------------------------------
# The terrace ring: ONE slab, ONE screen wall, ONE railing family.
# ---------------------------------------------------------------------------

def rect_edges(rect):
    """The four edges of a rectangle, as (axis, fixed, lo, hi)."""
    x0, y0, x1, y1 = rect
    return [("y", x0, y0, y1), ("y", x1, y0, y1),
            ("x", y0, x0, x1), ("x", y1, x0, x1)]


def union_edges(rects, shared_tol=1e-6):
    """The boundary of the union of rectangles, as disjoint edge runs.

    An edge segment that lies inside another rectangle is not on the boundary,
    so the union outline can be walked and the railing, parapet and slab edge
    all follow the same single outline. This is what makes the terrace one
    assembly instead of one assembly per volume.
    """
    segs = []
    for r in rects:
        for axis, fixed, lo, hi in rect_edges(r):
            segs.append([axis, fixed, lo, hi])
    xs = sorted({r[0] for r in rects} | {r[2] for r in rects})
    ys = sorted({r[1] for r in rects} | {r[3] for r in rects})
    out = []
    for axis, fixed, lo, hi in segs:
        cuts = sorted({lo, hi} | {v for v in (xs if axis == "x" else ys)
                                  if lo < v < hi})
        for a, b in zip(cuts, cuts[1:]):
            if b - a <= shared_tol:
                continue
            mid = (a + b) / 2.0
            px, py = (mid, fixed) if axis == "x" else (fixed, mid)
            covered = 0
            for r in rects:
                if r[0] - shared_tol <= px <= r[2] + shared_tol and                         r[1] - shared_tol <= py <= r[3] + shared_tol:
                    covered += 1
            if covered == 1:
                out.append((axis, fixed, a, b))
    return out


def boundary_edges(rects, voids=()):
    """The union outline, with any void rectangles punched out of the edges."""
    edges = union_edges(rects)
    if not voids:
        return edges
    # A void wholly inside the outline does not cut any boundary edge: the
    # slab still runs past it on every side, so there is nothing to trim.
    inside_voids = [v for v in voids if _void_is_interior(rects, v)]
    if not inside_voids:
        return edges
    voids = inside_voids
    kept = []
    for axis, fixed, lo, hi in edges:
        cuts = [lo, hi]
        for v in voids:
            vx0, vy0, vx1, vy1 = v
            if axis == "x" and vx0 - 1e-6 <= fixed <= vx1 + 1e-6:
                cuts.extend([vy0, vy1])
            if axis == "y" and vy0 - 1e-6 <= fixed <= vy1 + 1e-6:
                cuts.extend([vx0, vx1])
        cuts = sorted({c for c in cuts if lo - 1e-6 <= c <= hi + 1e-6})
        for a, b in zip(cuts, cuts[1:]):
            if b - a <= 1e-6:
                continue
            mid = (a + b) / 2.0
            px, py = (mid, fixed) if axis == "x" else (fixed, mid)
            in_void = any(v[0] - 1e-6 <= px <= v[2] + 1e-6
                          and v[1] - 1e-6 <= py <= v[3] + 1e-6 for v in voids)
            if not in_void:
                kept.append((axis, fixed, a, b))
    return kept


def build_railing_run(name, axis, fixed, lo, hi, z, height, spacing,
                      post_size, tube_size, mid_frac, mat):
    """One straight railing run: posts, a top tube and a mid tube, one family."""
    parts = []
    tubes = []
    post_half = post_size / 2.0
    tube_half = tube_size / 2.0
    n = max(1, int(round((hi - lo) / spacing)))
    for i in range(n + 1):
        p = lo + (hi - lo) * (i / n)
        if axis == "x":
            parts.append(box(p - post_half, fixed - post_half, z,
                             p + post_half, fixed + post_half, z + height))
        else:
            parts.append(box(fixed - post_half, p - post_half, z,
                             fixed + post_half, p + post_half, z + height))
    for zz in (z + height, z + height * mid_frac):
        if axis == "x":
            tubes.append(box(lo, fixed - tube_half, zz - tube_half,
                             hi, fixed + tube_half, zz + tube_half))
        else:
            tubes.append(box(fixed - tube_half, lo, zz - tube_half,
                             fixed + tube_half, hi, zz + tube_half))
    objs = []
    if parts:
        objs.append(mesh_from_boxes("%s_posts" % name, parts, mat))
    if tubes:
        objs.append(mesh_from_boxes("%s_tubes" % name, tubes, mat))
    return objs


def edge_outward(axis, fixed, lo, hi, rects):
    """+1 when the edge faces +X/+Y, -1 when it faces -X/-Y."""
    mid = (lo + hi) / 2.0
    px, py = (mid, fixed) if axis == "x" else (fixed, mid)
    step = 0.05
    ax, ay = (step, 0.0) if axis == "x" else (0.0, step)
    plus = any(r[0] <= px + ax <= r[2] and r[1] <= py + ay <= r[3] for r in rects)
    return -1 if plus else 1


def build_terrace(config, mats, base):
    """The one terrace ring: slab, deck, screen wall and railing, as one unit."""
    spec = config.get("terrace", {})
    if not spec.get("enabled", True):
        return []
    zones = [[float(v) for v in z["rect"]] for z in spec["zones"]]
    voids = [[float(v) for v in z["rect"]] for z in spec.get("voids") or []]
    slab_t = float(spec.get("slab_thickness", 0.30))
    band = float(spec.get("edge_band", 0.30))
    fascia = float(spec.get("fascia_depth", 0.55))
    sw = spec.get("screen_wall", {})
    sw_h = float(sw.get("height", 1.00))
    sw_t = float(sw.get("thickness", 0.20))
    rail = spec.get("railing", {})
    rail_h = float(rail.get("height", 0.95))
    spacing = float(rail.get("post_spacing", 1.40))
    post_size = float(rail.get("post_size", 0.045))
    tube_size = float(rail.get("tube_size", 0.050))
    mid_frac = float(rail.get("mid_rail_at", 0.42))

    # The deck level comes from the volumes, not from a second authored number.
    tops = [base + float(v["height"]) for v in config["volumes"]
            if v.get("roof") == "flat_terrace"]
    if not tops or max(tops) - min(tops) > 1e-6:
        raise SystemExit("flat-roofed volumes must share one roof level, got %s" % tops)
    struct = tops[0]
    deck = struct + slab_t

    objs = []
    slab_boxes = []
    for r in zones:
        pieces = subtract_rects([r], voids)
        if not pieces:
            pieces = [r]
        slab_boxes.extend(box(p[0], p[1], struct, p[2], p[3], deck) for p in pieces)
    objs.append(mesh_from_boxes("terrace_slab", slab_boxes, mats.get("concrete")))

    edges = boundary_edges(zones, voids)
    band_boxes = []
    fascia_boxes = []
    for axis, fixed, lo, hi in edges:
        if axis == "x":
            band_boxes.append(box(lo, fixed - 0.02, deck - band, hi, fixed + 0.02, deck))
            fascia_boxes.append(box(lo, fixed - 0.06, deck - band - fascia, hi,
                                    fixed + 0.06, deck - band))
        else:
            band_boxes.append(box(fixed - 0.02, lo, deck - band, fixed + 0.02, hi, deck))
            fascia_boxes.append(box(fixed - 0.06, lo, deck - band - fascia,
                                    fixed + 0.06, hi, deck - band))
    objs.append(mesh_from_boxes("terrace_edge_band", band_boxes, mats.get("slab_white")))
    objs.append(mesh_from_boxes("terrace_fascia", fascia_boxes, mats.get("metal_dark")))

    deck_mat = mats.get(spec.get("deck", {}).get("material", "terrace_stone"),
                        mats.get("terrace_stone"))
    deck_boxes = []
    for r in zones:
        shrunk = [r[0] + 0.02, r[1] + 0.02, r[2] - 0.02, r[3] - 0.02]
        for p in (subtract_rects([shrunk], voids) or [shrunk]):
            deck_boxes.append(box(p[0], p[1], deck, p[2], p[3], deck + 0.05))
    objs.append(mesh_from_boxes("terrace_deck", deck_boxes, deck_mat))

    # The double-height void has to stay open right through the parapet zone,
    # so the railing and screen skip any run that would cross it.
    guard = [(_void_guard(v)) for v in voids]
    # ONE screen wall and ONE railing, both following the same union outline.
    sw_mat = tinted(mats, "slab_white", "TerraceScreen",
                    sw.get("color"), roughness=0.60)
    rail_mat = tinted(mats, "metal_rail", "TerraceRail",
                      rail.get("color"), roughness=0.45, metallic=0.80)
    wall_boxes_list = []
    z0 = deck + 0.05
    for axis, fixed, lo, hi in edges:
        for a, b in _split_around(axis, fixed, lo, hi, guard):
            if axis == "x":
                wall_boxes_list.append(box(a, fixed - sw_t / 2, z0, b,
                                           fixed + sw_t / 2, z0 + sw_h))
            else:
                wall_boxes_list.append(box(fixed - sw_t / 2, a, z0,
                                           fixed + sw_t / 2, b, z0 + sw_h))
    objs.append(mesh_from_boxes("terrace_screen", wall_boxes_list, sw_mat))

    # The double-height void gets a glass balustrade instead of the solid
    # screen, so the living room's clerestory slot stays glazed at deck level.
    glass_wall = []
    for axis, fixed, lo, hi in edges:
        for a, b in _split_around(axis, fixed, lo, hi, guard, invert=True):
            if axis == "x":
                glass_wall.append(box(a, fixed - 0.02, z0, b, fixed + 0.02, z0 + 1.10))
            else:
                glass_wall.append(box(fixed - 0.02, a, z0, fixed + 0.02, b, z0 + 1.10))
    if glass_wall:
        objs.append(mesh_from_boxes("terrace_void_screen", glass_wall,
                                    mats.get("glass")))

    if rail.get("enabled", True):
        zr = z0 + sw_h
        for axis, fixed, lo, hi in edges:
            for a, b in _split_around(axis, fixed, lo, hi, guard):
                objs.extend(build_railing_run("terrace_rail", axis, fixed, a, b,
                                              zr, rail_h, spacing, post_size,
                                              tube_size, mid_frac, rail_mat))
    return objs


def _split_around(axis, fixed, lo, hi, guards, invert=False, tol=1e-6):
    """Split a run at the guard rectangles that cross it.

    With invert False this returns the spans clear of every guard, which is
    what a parapet or railing needs. With invert True it returns the spans
    inside the guards, which is where a glazed balustrade replaces the solid
    screen across the double-height void.
    """
    hits = []
    for g in guards:
        if axis == "x" and g[0] - tol <= fixed <= g[2] + tol:
            hits.extend([g[1], g[3]])
        elif axis == "y" and g[1] - tol <= fixed <= g[3] + tol:
            hits.extend([g[0], g[2]])
    if not hits:
        return [(lo, hi)] if not invert else []
    cuts = sorted({c for c in hits + [lo, hi] if lo - tol <= c <= hi + tol})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        if b - a <= tol:
            continue
        mid = (a + b) / 2.0
        px, py = (mid, fixed) if axis == "x" else (fixed, mid)
        inside = any(g[0] - tol <= px <= g[2] + tol and g[1] - tol <= py <= g[3] + tol
                     for g in guards)
        if inside == invert:
            out.append((a, b))
    return out


def _void_is_interior(rects, void, tol=1e-6):
    """True when a void sits wholly inside the union of the zone rectangles.

    An interior void needs no trimming of the boundary outline. A void that
    reaches an edge does, because it opens the outline.
    """
    x0, y0, x1, y1 = void
    for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        if not any(r[0] - tol <= x <= r[2] + tol
                   and r[1] - tol <= y <= r[3] + tol for r in rects):
            return False
    return True


def subtract_rects(rects, voids):
    """Subtract rectangles from rectangles exactly, splitting on void edges.

    This is what actually opens the double-height slot through the terrace:
    the slab and the deck are emitted as the pieces that remain, so the hole
    is real geometry rather than a hidden face.
    """
    if not voids:
        return [list(r) for r in rects]
    xs = sorted({r[0] for r in rects} | {r[2] for r in rects} |
                {v[0] for v in voids} | {v[2] for v in voids})
    ys = sorted({r[1] for r in rects} | {r[3] for r in rects} |
                {v[1] for v in voids} | {v[3] for v in voids})
    out = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx = (xs[i] + xs[i + 1]) / 2.0
            cy = (ys[j] + ys[j + 1]) / 2.0
            if not any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in rects):
                continue
            if any(v[0] <= cx <= v[2] and v[1] <= cy <= v[3] for v in voids):
                continue
            out.append([xs[i], ys[j], xs[i + 1], ys[j + 1]])
    return out


def _void_guard(void, pad=0.12):
    """A void as a guard rectangle, so no parapet or railing crosses it."""
    return [void[0] - pad, void[1] - pad, void[2] + pad, void[3] + pad]


def present(edge, shared):
    """True when this volume edge is a party wall another volume builds."""
    return tuple(edge) in shared


# ---------------------------------------------------------------------------
# Upper roof, canopy, chimney, veranda, solar, spiral stair
# ---------------------------------------------------------------------------

def build_upper_roof(config, vol, mats, base):
    """The flat slab, band and street gable over the set-back upper storey."""
    spec = dict(config["roof"].get("upper_roof", {}) or {})
    # The upper storey stands on the terrace slab, so its roof is measured
    # from base plus the storey's own base offset. Omitting the offset put the
    # whole upper roof, its parapet and the street gable 3.70 m too low.
    top = base + float(vol.get("base_offset", 0.0)) + float(vol["height"])
    ox, oy = vol["origin"]
    sx, sy = vol["size"]
    over = float(spec.get("overhang", 0.55))
    slab_t = float(config["roof"]["flat_terrace"]["slab_thickness"])
    band = float(spec.get("edge_band", 0.30))
    x0, x1 = ox - over, ox + sx + over
    y0, y1 = oy - over, oy + sy + over
    objs = []
    objs.append(mesh_from_boxes("upper_roof_slab",
                                [box(x0, y0, top, x1, y1, top + slab_t)],
                                mats.get("concrete")))
    objs.append(mesh_from_boxes("upper_roof_band",
                                [box(x0, y0, top + slab_t - band, x1, y1, top + slab_t)],
                                mats.get("slab_white")))
    par = float(spec.get("parapet_height", 0.30))
    t = 0.18
    pz0, pz1 = top + slab_t, top + slab_t + par
    parapet_mat = tinted(mats, "slab_white", "ParapetUpper",
                         spec.get("parapet_color"), roughness=0.60)
    if par > 0:
        objs.append(mesh_from_boxes("upper_roof_parapet",
                                    [box(x0, y0, pz0, x1, y0 + t, pz1),
                                     box(x0, y1 - t, pz0, x1, y1, pz1),
                                     box(x0, y0, pz0, x0 + t, y1, pz1),
                                     box(x1 - t, y0, pz0, x1, y1, pz1)],
                                    parapet_mat))
    gable = spec.get("gable") or {}
    if gable.get("enabled"):
        gx = float(gable.get("overhang", 0.40))
        pitch = math.radians(float(gable.get("pitch_degrees", 24.0)))
        gx0, gx1 = ox - gx, ox + sx + gx
        gy0, gy1 = oy - gx, oy + sy + gx
        rise = math.tan(pitch) * ((gx1 - gx0) / 2.0)
        base_z = pz1
        objs.append(mesh_from_prism_y("upper_gable", gx0, gx1, gy0, gy1, base_z,
                                      rise, mats.get("slab_white")))
        dark = mats.get("metal_dark")
        objs.append(mesh_from_boxes("upper_gable_eave",
                                    [box(gx0 - 0.04, gy0 - 0.04, base_z - 0.18,
                                         gx1 + 0.04, gy0 + 0.04, base_z + 0.02),
                                     box(gx0 - 0.04, gy1 - 0.04, base_z - 0.18,
                                         gx1 + 0.04, gy1 + 0.04, base_z + 0.02)],
                                    dark))
    return objs


def build_canopy(config, mats, base):
    """A shallow dark standing-seam sheet on slender posts over the terrace."""
    spec = config.get("canopy", {})
    if not spec.get("enabled", True):
        return []
    x0, x1 = [float(v) for v in spec.get("x", [4.0, 9.0])]
    y0, y1 = [float(v) for v in spec.get("y", [0.0, 6.0])]
    h = float(spec.get("height", 3.30))
    pitch = math.radians(float(spec.get("pitch_degrees", 6.0)))
    over = float(spec.get("overhang", 0.55))
    drop = float(spec.get("high_side_drop", 0.35))
    posts = int(spec.get("posts", 4))
    post_size = float(spec.get("post_size", 0.13))
    mat = tinted(mats, "metal_roof", "CanopyMetal", spec.get("color"),
                 roughness=0.32, metallic=0.90)
    trim = mats.get("metal_dark")
    objs = []
    z_high = base + h
    rise = math.tan(pitch) * (y1 - y0)
    ax0, ax1 = x0 - over, x1 + over
    ay0, ay1 = y0 - over, y1 + over
    objs.append(mesh_from_slab("canopy_sheet",
                               [(ax0, ay0, z_high - drop - rise),
                                (ax1, ay0, z_high - drop - rise),
                                (ax1, ay1, z_high - drop),
                                (ax0, ay1, z_high - drop)], 0.07, mat))
    objs.append(mesh_from_boxes("canopy_fascia_low",
                                [box(ax0, ay0 - 0.06, z_high - drop - rise - 0.20,
                                     ax1, ay0, z_high - drop - rise + 0.02)], trim))
    objs.append(mesh_from_boxes("canopy_fascia_high",
                                [box(ax0, ay1, z_high - drop - 0.26, ax1, ay1 + 0.07,
                                     z_high - drop + 0.02)], trim))
    objs.append(mesh_from_boxes("canopy_soffit",
                                [box(ax0 + 0.10, ay0 + 0.10,
                                     z_high - drop - rise - 0.20,
                                     ax1 - 0.10, ay1 - 0.10,
                                     z_high - drop - rise - 0.14)],
                                mats.get(spec.get("soffit", "timber"), mats.get("timber"))))
    boxes = []
    for i in range(posts):
        py = ay0 + (ay1 - ay0) * (i / max(1, posts - 1))
        for px in (ax0 + 0.16, ax1 - 0.16 - post_size):
            top = z_high - drop - rise * (1.0 - (py - ay0) / max(1e-6, ay1 - ay0))
            boxes.append(box(px, py - post_size / 2, base,
                             px + post_size, py + post_size / 2, top))
    objs.append(mesh_from_boxes("canopy_posts", boxes, trim))
    return objs


def build_chimney(config, mats, base):
    """A wide stone pier at the junction of the two masses."""
    spec = config.get("chimney", {})
    if not spec.get("enabled", True):
        return []
    cx, cy = [float(v) for v in spec.get("position", [0.0, 3.0])]
    w = float(spec.get("width", 1.50)) / 2.0
    d = float(spec.get("depth", 1.00)) / 2.0
    levels = [base + float(v.get("base_offset", 0.0)) + float(v["height"])
              for v in config["volumes"]]
    roof_spec = config["roof"]["flat_terrace"]
    top = max(levels) + float(roof_spec["slab_thickness"]) + float(
        spec.get("height_above_terrace", 1.60))
    stone = mats.get(spec.get("material", "stone_cladding"), mats.get("stone_cladding"))
    objs = [mesh_from_boxes("chimney_shaft",
                            [box(cx - w, cy - d, 0.0, cx + w, cy + d, top)], stone)]
    cap = spec.get("cap", {})
    if cap.get("enabled", True):
        o = float(cap.get("overhang", 0.10))
        t = float(cap.get("thickness", 0.12))
        objs.append(mesh_from_boxes("chimney_cap",
                                    [box(cx - w - o, cy - d - o, top,
                                         cx + w + o, cy + d + o, top + t)],
                                    mats.get("slab_white")))
    return objs


def build_veranda(config, mats, base):
    """Stone columns, capitals, timber soffit, eave beam and the fireplace."""
    spec = config.get("veranda", {})
    if not spec.get("enabled", True):
        return []
    primary = next((v for v in config["volumes"] if v.get("role") == "primary"),
                   config["volumes"][0])
    ox, oy = primary["origin"]
    sx = primary["size"][0]
    porch = primary.get("porch", {}) or {}
    depth = float(porch.get("depth", spec.get("depth", 3.00)))
    split = base + float(porch.get("upper_floor_at", primary["height"]))
    ps = ox + float(porch.get("x_start", 0.0))
    pe = ox + float(porch.get("x_end", sx))
    cols = spec.get("columns", {})
    count = int(cols.get("count", 2))
    size = float(cols.get("size", 0.85))
    inset = float(cols.get("inset", 0.90))
    stone = mats.get(cols.get("material", "stone_cladding"), mats.get("stone_cladding"))
    objs = []
    for i in range(count):
        cx = ps + inset + (pe - ps - 2 * inset) * (i / max(1, count - 1))
        objs.append(mesh_from_boxes("veranda_column_%d" % (i + 1),
                                    [box(cx - size / 2, oy + 0.05, base,
                                         cx + size / 2, oy + 0.05 + size, split)],
                                    stone))
        cap = size * 1.28
        objs.append(mesh_from_boxes("veranda_cap_%d" % (i + 1),
                                    [box(cx - cap / 2, oy + 0.05 - (cap - size) / 2,
                                         split - 0.30, cx + cap / 2,
                                         oy + 0.05 + size + (cap - size) / 2, split)],
                                    mats.get("concrete")))
    eave = float(spec.get("eave_depth", 0.0))
    if eave > 0.0:
        eave_mat = tinted(mats, "metal_dark", "VerandaEave", spec.get("eave_color"),
                          roughness=0.40, metallic=0.30)
        objs.append(mesh_from_boxes("veranda_eave",
                                    [box(ps - 0.25, oy - eave, split + 0.02,
                                         pe + 0.25, oy + 0.02, split + 0.30)],
                                    eave_mat))
    else:
        timber = mats.get(spec.get("soffit", "timber"), mats.get("timber"))
        objs.append(mesh_from_boxes("veranda_soffit",
                                    [box(ps, oy, split - 0.16, pe, oy + depth, split)],
                                    timber))
    fp = spec.get("fireplace", {}) or {}
    if fp.get("enabled", True):
        fw = float(fp.get("width", 2.10))
        fd = float(fp.get("depth", 1.35))
        fh = float(fp.get("height", 3.10))
        if fp.get("position", "east") == "east":
            fx = pe - float(fp.get("inset", 0.90)) - fw
        else:
            fx = ps + float(fp.get("inset", 0.90))
        fy0 = oy + depth - fd
        objs.append(mesh_from_boxes("veranda_fireplace",
                                    [box(fx, fy0, base, fx + fw, oy + depth,
                                         base + fh)], stone))
        objs.append(mesh_from_boxes("veranda_fireplace_lintel",
                                    [box(fx - 0.10, fy0 - 0.08, base + 1.75,
                                         fx + fw + 0.10, oy + depth + 0.02,
                                         base + 1.98)], stone))
        objs.append(mesh_from_boxes("veranda_firebox",
                                    [box(fx + 0.32, fy0 - 0.04, base + 0.18,
                                         fx + fw - 0.32, fy0 + 0.12, base + 1.30)],
                                    mats.get("brick")))
        objs.append(mesh_from_boxes("veranda_hearth",
                                    [box(fx + 0.15, fy0 - 0.55, base,
                                         fx + fw - 0.15, fy0, base + 0.12)], stone))
    return objs


def build_solar(config, mats, base):
    """The solar water-heating array: two horizontal cylinders, each with a
    flat collector tilted in front of it."""
    spec = config["roof"]["flat_terrace"].get("solar", {})
    if not spec.get("enabled", True):
        return []
    px, py = [float(v) for v in spec.get("position", [0.0, 0.0])]
    slab = float(config["roof"]["flat_terrace"]["slab_thickness"])
    tops = [base + float(v["height"]) for v in config["volumes"]
            if v.get("roof") == "flat_terrace"]
    top = max(tops) + slab + 0.05
    count = int(spec.get("heaters", 2))
    tank_r = float(spec.get("tank_radius", 0.30))
    tank_len = float(spec.get("tank_length", 2.40))
    panel_len = float(spec.get("collector_length", 2.20))
    panel_w = float(spec.get("collector_width", 0.90))
    gap = float(spec.get("gap", 1.30))
    pitch = math.radians(float(spec.get("pitch_degrees", 20.0)))
    tanks, legs = [], []
    panels = []
    x_start = px - (count - 1) * gap / 2.0
    for i in range(count):
        cx = x_start + i * gap
        tanks.append(box(cx - panel_w / 2, py - tank_len / 2 + 0.20,
                         top + 0.45, cx + panel_w / 2, py + tank_len / 2 + 0.20,
                         top + 0.45 + 2 * tank_r))
        rise = math.tan(pitch) * panel_len
        panels.append(mesh_from_slab("solar_collector_%d" % (i + 1),
                                     [(cx - panel_w / 2, py - panel_len / 2, top),
                                      (cx + panel_w / 2, py - panel_len / 2, top),
                                      (cx + panel_w / 2, py + panel_len / 2, top + rise),
                                      (cx - panel_w / 2, py + panel_len / 2, top + rise)],
                                     0.06, mats.get("metal_dark")))
        for dx in (-panel_w / 2 + 0.05, panel_w / 2 - 0.05):
            legs.append(box(cx + dx - 0.04, py + panel_len / 2 - 0.06, top,
                            cx + dx + 0.04, py + panel_len / 2 + 0.02,
                            top + rise + 0.10))
    objs = [mesh_from_boxes("solar_tanks", tanks, mats.get("slab_white"))]
    objs.extend(panels)
    objs.append(mesh_from_boxes("solar_legs", legs, mats.get("metal_dark")))
    return objs


def build_spiral_stair(config, mats, base):
    """External black steel spiral stair against the west flank, giving access
    to the terrace."""
    spec = config["roof"]["flat_terrace"].get("access", {})
    if spec.get("type") != "spiral_stair":
        return []
    slab = float(config["roof"]["flat_terrace"]["slab_thickness"])
    tops = [base + float(v["height"]) for v in config["volumes"]
            if v.get("roof") == "flat_terrace"]
    top = max(tops) + slab
    px, py = [float(v) for v in spec.get("position", [-11.0, 3.0])]
    radius = float(spec.get("diameter", 1.30)) / 2.0
    risers = 18
    boxes = []
    for i in range(risers):
        ang = math.radians(i * (360.0 / risers) * 1.4 + 90.0)
        z = base + ((top - base) / risers) * i
        sx = px + radius * math.cos(ang)
        sy = py + radius * math.sin(ang)
        boxes.append(box(sx - 0.32, sy - 0.14, z, sx + 0.32, sy + 0.14, z + 0.05))
    boxes.append(box(px - 0.08, py - 0.08, base, px + 0.08, py + 0.08, top + 1.05))
    stair_mat = tinted(mats, "metal_rail", "StairMetal", spec.get("color"),
                       roughness=0.45, metallic=0.80)
    return [mesh_from_boxes("spiral_stair", boxes, stair_mat)]


# ---------------------------------------------------------------------------
# Site: ground, decks, driveway, boundary, pool, pavilion, waterfall, gazebo
# ---------------------------------------------------------------------------

def build_ground(config, mats):
    half = float(config.get("boundary", {}).get("half_extent", 22.5))
    return [mesh_from_boxes("lawn", [box(-half, -half, 0.0, half, half, 0.06)],
                            mats.get("lawn"))]


def build_pool_deck(config, mats):
    spec = config.get("pool_deck", {})
    if not spec.get("enabled", True):
        return []
    x0, x1 = [float(v) for v in spec.get("x", [0.0, 1.0])]
    y0, y1 = [float(v) for v in spec.get("y", [0.0, 1.0])]
    top = float(spec.get("top", 0.10))
    joint = 2.5
    mat = mats.get(spec.get("material", "paving"), mats.get("paving"))
    nx = max(1, int(round((x1 - x0) / joint)))
    ny = max(1, int(round((y1 - y0) / joint)))
    gap = 0.005
    boxes = []
    for i in range(nx):
        ax0 = x0 + (x1 - x0) * i / nx
        ax1 = x0 + (x1 - x0) * (i + 1) / nx
        for j in range(ny):
            ay0 = y0 + (y1 - y0) * j / ny
            ay1 = y0 + (y1 - y0) * (j + 1) / ny
            boxes.append(box(ax0 + gap, ay0 + gap, 0.06, ax1 - gap, ay1 - gap, top))
    obj = mesh_from_boxes("pool_deck", boxes, mat)
    assets.uv_box_project(obj, scale=1.0)
    return [obj]


def build_driveway(config, mats, axis_x):
    """Cabro block apron on the entry axis, flaring from the house to the gate.

    Laid as separate pours on a grid rather than one slab, so the joints read
    as real block joints even when the paving texture fails to load.
    """
    spec = config.get("driveway", {})
    if not spec.get("enabled", True):
        return []
    y0, y1 = [float(v) for v in spec.get("y", [-22.5, -8.6])]
    w_house = float(spec.get("width_house", 4.0))
    w_street = float(spec.get("width_street", 6.0))
    ztop = float(spec.get("top", 0.11))
    joint = float(spec.get("joint_spacing", 2.5))
    mat = mats.get(spec.get("material", "paving"), mats.get("paving"))
    ny = max(1, int(round((y1 - y0) / joint)))
    gap = 0.005
    boxes = []
    for j in range(ny):
        ay0 = y0 + (y1 - y0) * j / ny
        ay1 = y0 + (y1 - y0) * (j + 1) / ny
        t = ((ay0 + ay1) / 2.0 - y0) / max(1e-6, (y1 - y0))
        w = w_street + (w_house - w_street) * t
        boxes.append(box(axis_x - w / 2, ay0 + gap, 0.0,
                         axis_x + w / 2, ay1 - gap, ztop))
    obj = mesh_from_boxes("driveway", boxes, mat)
    assets.uv_box_project(obj, scale=1.0)
    return [obj]


def build_boundary(config, mats, axis_x):
    """Street frontage: stone kerb, piers, wire mesh panels and a sliding gate.

    The reference frontage is not a solid wall. It is a low stone kerb carrying
    wire mesh panels between stone piers, with a slatted sliding gate between
    the two central piers, so the house reads from the street.
    """
    spec = config.get("boundary", {})
    if not spec.get("enabled", True):
        return []
    half = float(spec.get("half_extent", 22.5))
    h = float(spec.get("height", 2.0))
    t = float(spec.get("hedge_thickness", 0.60))
    gx = axis_x
    gw = float(spec.get("gate_width", 5.0))
    fh = float(spec.get("front_fence_height", 1.15))
    kerb_h = float(spec.get("kerb_height", 0.35))
    kerb_t = float(spec.get("kerb_thickness", 0.22))
    pier = float(spec.get("pier_size", 0.60))
    pier_h = float(spec.get("pier_height", 1.85))
    pitch = float(spec.get("pier_spacing", 5.6))
    stone = mats.get("stone_cladding")
    pier_mat = mats.get("boundary_pier") or stone
    wire = mats.get("wire_fence")
    dark = mats.get("metal_dark")
    objs = []

    hedge = [
        box(-half, half - t, 0.0, half, half, h),
        box(-half, -half, 0.0, -half + t, half, h),
        box(half - t, -half, 0.0, half, half, h),
    ]
    objs.append(mesh_from_boxes("boundary_hedge", hedge, mats.get("lawn")))

    ky0, ky1 = -half, -half + kerb_t
    kerb_obj = mesh_from_boxes("boundary_kerb",
                               [box(-half, ky0, 0.0, gx - gw / 2, ky1, kerb_h),
                                box(gx + gw / 2, ky0, 0.0, half, ky1, kerb_h)],
                               stone)
    assets.uv_box_project(kerb_obj, scale=1.0)
    objs.append(kerb_obj)

    # Piers are placed from the gate outward on a fixed pitch, so the mesh
    # panels are equal and the gate sits in a bay defined by real piers.
    piers = [box(gx - gw / 2 - pier, ky0, 0.0, gx - gw / 2, ky0 + pier, pier_h),
             box(gx + gw / 2, ky0, 0.0, gx + gw / 2 + pier, ky0 + pier, pier_h)]
    n = 1
    while gx + gw / 2 + pier + n * pitch + pier < half - 1e-6:
        a = gx + gw / 2 + pier + (n - 1) * pitch
        piers.append(box(a, ky0, 0.0, a + pier, ky0 + pier, pier_h))
        n += 1
    n = 1
    while gx - gw / 2 - pier - n * pitch - pier > -half + 1e-6:
        a = gx - gw / 2 - pier - n * pitch
        piers.append(box(a, ky0, 0.0, a + pier, ky0 + pier, pier_h))
        n += 1
    piers.append(box(-half, ky0, 0.0, -half + pier, ky0 + pier, pier_h))
    piers.append(box(half - pier, ky0, 0.0, half, ky0 + pier, pier_h))
    objs.append(mesh_from_boxes("boundary_piers", piers, pier_mat))

    caps, lamps = [], []
    for p in piers:
        caps.append(box(p[0] - 0.06, p[1] - 0.06, pier_h, p[3] + 0.06,
                        p[4] + 0.06, pier_h + 0.10))
    for p in piers[:2]:
        cx = (p[0] + p[3]) / 2.0
        cy = (p[1] + p[4]) / 2.0
        z0 = pier_h + 0.10
        lamps.append(box(cx - 0.09, cy - 0.09, z0, cx + 0.09, cy + 0.09, z0 + 0.26))
    objs.append(mesh_from_boxes("boundary_pier_caps", caps, mats.get("slab_white")))
    objs.append(mesh_from_boxes("boundary_pier_lamps", lamps, dark))

    # wire mesh panels: every bay between two piers, on the kerb
    pane = 0.05
    panels = []
    xs = sorted([p[0] for p in piers] + [p[3] for p in piers])
    for a, b in zip(xs, xs[1:]):
        if b - a < 0.20:
            continue
        if gx - gw / 2 - 1e-6 <= a <= gx + gw / 2 + 1e-6:
            continue
        if gx - gw / 2 - 1e-6 <= b <= gx + gw / 2 + 1e-6:
            continue
        panels.append(box(a, ky0, kerb_h, b, ky0 + pane, fh))
    if panels:
        wire_obj = mesh_from_boxes("boundary_wire", panels, wire)
        assets.uv_box_project(wire_obj, scale=1.0)
        objs.append(wire_obj)

    gh = float(spec.get("gate_height", 1.70))
    slat_n = int(spec.get("gate_slats", 9))
    frame = 0.07
    gy0 = ky0 + 0.02
    gy1 = gy0 + 0.07
    lx0, lx1 = gx - gw / 2, gx + gw / 2
    parts = [
        box(lx0, gy0, 0.04, lx0 + frame, gy1, gh),
        box(lx1 - frame, gy0, 0.04, lx1, gy1, gh),
        box(lx0, gy0, gh - frame, lx1, gy1, gh),
        box(lx0, gy0, 0.04, lx1, gy1, 0.04 + frame),
    ]
    span = gh - 2.0 * frame - 0.04
    p = span / slat_n
    for k in range(slat_n):
        sz = 0.04 + frame + k * p
        parts.append(box(lx0 + frame, gy0, sz, lx1 - frame, gy1, sz + p * 0.62))
    objs.append(mesh_from_boxes("gate", parts, dark))
    return objs


def build_pool(config, mats):
    """Rectangular pool with white coping and a blue roller cover."""
    spec = config.get("pool", {})
    if not spec.get("enabled", True):
        return []
    cx, cy = [float(v) for v in spec.get("position", [0.0, 0.0])]
    length = float(spec.get("length", 11.0))
    width = float(spec.get("width", 4.5))
    depth = float(spec.get("depth", 1.60))
    if spec.get("length_axis", "y") == "y":
        x0, x1 = cx - width / 2.0, cx + width / 2.0
        y0, y1 = cy - length / 2.0, cy + length / 2.0
    else:
        x0, x1 = cx - length / 2.0, cx + length / 2.0
        y0, y1 = cy - width / 2.0, cy + width / 2.0
    zt = 0.10
    objs = []
    water_mat = tinted(mats, "water", "PoolWaterCfg", spec.get("water_color"),
                       roughness=0.02)
    cope_mat = tinted(mats, "slab_white", "PoolCoping", spec.get("coping_color"),
                      roughness=0.60)
    objs.append(mesh_from_boxes("pool_water",
                                [box(x0 + 0.10, y0 + 0.10, zt - depth + 0.05,
                                     x1 - 0.10, y1 - 0.10, zt + 0.02)],
                                water_mat))
    objs.append(mesh_from_boxes("pool_basin",
                                [box(x0, y0, zt - depth, x0 + 0.10, y1, zt),
                                 box(x1 - 0.10, y0, zt - depth, x1, y1, zt),
                                 box(x0, y0, zt - depth, x1, y0 + 0.10, zt),
                                 box(x0, y1 - 0.10, zt - depth, x1, y1, zt),
                                 box(x0, y0, zt - depth, x1, y1, zt - depth + 0.06)],
                                mats.get("concrete")))
    t = 0.35
    objs.append(mesh_from_boxes("pool_coping",
                                [box(x0 - t, y0 - t, zt - 0.10, x1 + t, y0, zt + 0.12),
                                 box(x0 - t, y1, zt - 0.10, x1 + t, y1 + t, zt + 0.12),
                                 box(x0 - t, y0, zt - 0.10, x0, y1, zt + 0.12),
                                 box(x1, y0, zt - 0.10, x1 + t, y1, zt + 0.12)],
                                cope_mat))
    if spec.get("cover") == "roller":
        objs.append(mesh_from_boxes("pool_cover",
                                    [box(x0 - 0.10, y1 + 0.05, zt + 0.05,
                                         x1 + 0.10, y1 + 0.42, zt + 0.30)],
                                    mats.get("water")))
    return objs


def build_pool_pavilion(config, mats):
    """The poolside pavilion: charcoal posts carrying open timber slats."""
    spec = config.get("pool_pavilion", {})
    if not spec.get("enabled", True):
        return []
    cx, cy = [float(v) for v in spec.get("position", [0.0, 0.0])]
    sx, sy = [float(v) for v in spec.get("size", [5.0, 4.0])]
    h = float(spec.get("height", 3.0))
    post = float(spec.get("post_size", 0.14))
    slats = int(spec.get("slats", 13))
    x0, x1 = cx - sx / 2.0, cx + sx / 2.0
    y0, y1 = cy - sy / 2.0, cy + sy / 2.0
    dark = mats.get("metal_dark")
    wood = mats.get(spec.get("material", "timber"), mats.get("timber"))
    objs = []
    for i, (px, py) in enumerate([(x0, y0), (x1 - post, y0),
                                  (x1 - post, y1 - post), (x0, y1 - post)]):
        objs.append(mesh_from_boxes("pavilion_post_%d" % (i + 1),
                                    [box(px, py, 0.10, px + post, py + post, h)], dark))
    o = 0.22
    objs.append(mesh_from_boxes("pavilion_frame",
                                [box(x0 - o, y0 - o, h, x1 + o, y0 - o + 0.10, h + 0.30),
                                 box(x0 - o, y1 + o - 0.10, h, x1 + o, y1 + o, h + 0.30),
                                 box(x0 - o, y0 - o, h, x0 - o + 0.10, y1 + o, h + 0.30),
                                 box(x1 + o - 0.10, y0 - o, h, x1 + o, y1 + o, h + 0.30)],
                                dark))
    step = (y1 - y0 + 2 * o) / max(1, slats)
    boxes = []
    for i in range(slats):
        yy = y0 - o + i * step + step * 0.18
        boxes.append(box(x0 - o, yy, h + 0.30, x1 + o, yy + step * 0.64, h + 0.38))
    objs.append(mesh_from_boxes("pavilion_slats", boxes, wood))
    return objs


def build_pool_wall(config, mats):
    """The stone-faced waterfall wall standing in the pool, with two spouts."""
    spec = config.get("pool_wall", {})
    if not spec.get("enabled", True):
        return []
    cx, cy = [float(v) for v in spec.get("position", [0.0, 0.0])]
    sx, sy = [float(v) for v in spec.get("size", [0.85, 4.0])]
    h = float(spec.get("height", 1.25))
    lifts = int(spec.get("spouts", 2))
    x0, x1 = cx - sx / 2.0, cx + sx / 2.0
    y0, y1 = cy - sy / 2.0, cy + sy / 2.0
    z0 = 0.10
    stone = mats.get(spec.get("material", "stone_cladding"), mats.get("stone_cladding"))
    objs = [mesh_from_boxes("pool_wall", [box(x0, y0, z0, x1, y1, z0 + h)], stone)]
    objs.append(mesh_from_boxes("pool_wall_coping",
                                [box(x0 - 0.06, y0 - 0.06, z0 + h, x1 + 0.06,
                                     y1 + 0.06, z0 + h + 0.10)], mats.get("slab_white")))
    boxes = []
    for i in range(lifts):
        by = y0 + (y1 - y0) * (i + 1) / (lifts + 1.0)
        boxes.append(box(x0 - 0.22, by - 0.13, z0 + h - 0.22, x0, by + 0.13,
                         z0 + h - 0.04))
    objs.append(mesh_from_boxes("pool_spouts", boxes, mats.get("slab_white")))
    return objs


def build_gazebo(config, mats):
    """Timber shade structure, standing on the pool deck beside the pavilion."""
    spec = config.get("gazebo", {})
    if not spec.get("enabled", True):
        return []
    cx, cy = [float(v) for v in spec.get("position", [0.0, 0.0])]
    sx, sy = [float(v) for v in spec.get("size", [3.6, 3.6])]
    h = float(spec.get("height", 2.60))
    x0, x1 = cx - sx / 2.0, cx + sx / 2.0
    y0, y1 = cy - sy / 2.0, cy + sy / 2.0
    timber = mats.get(spec.get("material", "timber"), mats.get("timber"))
    objs = []
    for i, (px, py) in enumerate([(x0, y0), (x1 - 0.16, y0),
                                  (x1 - 0.16, y1 - 0.16), (x0, y1 - 0.16)]):
        objs.append(mesh_from_boxes("gazebo_post_%d" % (i + 1),
                                    [box(px, py, 0.10, px + 0.16, py + 0.16, h)],
                                    timber))
    objs.append(mesh_from_boxes("gazebo_beams",
                                [box(x0 - 0.18, y0 - 0.18, h - 0.18, x1 + 0.18,
                                     y0 - 0.18 + 0.12, h),
                                 box(x0 - 0.18, y1 + 0.18 - 0.12, h - 0.18,
                                     x1 + 0.18, y1 + 0.18, h),
                                 box(x0 - 0.18, y0 - 0.18, h - 0.18, x0 - 0.18 + 0.12,
                                     y1 + 0.18, h),
                                 box(x1 + 0.18 - 0.12, y0 - 0.18, h - 0.18,
                                     x1 + 0.18, y1 + 0.18, h)], timber))
    span = (y1 - y0 + 0.36)
    n = 9
    step = span / n
    boxes = []
    for i in range(n):
        yy = y0 - 0.18 + i * step + step * 0.15
        boxes.append(box(x0 - 0.18, yy, h, x1 + 0.18, yy + step * 0.70, h + 0.10))
    objs.append(mesh_from_boxes("gazebo_slats", boxes, timber))
    return objs


# ---------------------------------------------------------------------------
# Interiors: floors, ceilings, stud walls, doors, furniture, lights
# ---------------------------------------------------------------------------

FURNITURE_SIZES = {
    "console": (1.20, 0.42, 0.80), "bench": (1.20, 0.45, 0.45),
    "rug": (2.00, 1.40, 0.02), "coat_cupboard": (0.55, 1.20, 2.10),
    "sideboard": (1.20, 0.42, 0.85), "stair_tread": (0.95, 0.30, 0.05),
    "sofa": (2.20, 0.95, 0.80), "coffee_table": (1.20, 0.60, 0.42),
    "armchair": (0.80, 0.80, 0.80), "side_table": (0.45, 0.45, 0.55),
    "bookshelf": (1.60, 0.35, 1.90), "tv_unit": (0.45, 1.80, 0.50),
    "plant": (0.60, 0.60, 1.10), "art_panel": (1.40, 0.05, 1.00),
    "dining_table": (2.20, 1.00, 0.75), "chair": (0.45, 0.45, 0.90),
    "kitchen_run": (0.62, 2.40, 0.92), "island": (1.70, 0.90, 0.92),
    "tall_unit": (0.62, 1.20, 2.20), "sink": (0.55, 0.60, 0.02),
    "hob": (0.60, 0.55, 0.02), "wash_basin": (0.50, 0.40, 0.85),
    "laundry_sink": (0.60, 0.55, 0.85), "counter": (1.20, 0.55, 0.92),
    "washer": (0.62, 0.62, 0.88), "dryer": (0.62, 0.62, 0.88),
    "chest_freezer": (0.65, 0.65, 0.90), "cylinder": (0.55, 0.55, 1.20),
    "shelving": (0.40, 1.60, 2.00), "wardrobe": (0.62, 1.40, 2.20),
    "bed_double": (1.60, 2.00, 0.55), "bed_king": (1.80, 2.10, 0.60),
    "nightstand": (0.45, 0.45, 0.55), "desk": (0.55, 1.20, 0.75),
    "dresser": (0.50, 1.20, 0.85), "window_seat": (0.62, 1.20, 0.45),
    "wc": (0.55, 0.70, 0.75), "basin": (0.55, 0.50, 0.85),
    "shower": (1.00, 0.90, 2.10), "bath": (0.80, 1.55, 0.58),
    "mirror": (0.60, 0.05, 1.20), "linen_cupboard": (0.40, 1.20, 2.00),
    "void_guard": (1.60, 0.12, 1.05), "stair_rail": (1.60, 0.10, 1.05),
    "reading_chair": (0.80, 0.80, 0.80), "plan_cabinet": (1.00, 0.55, 0.90),
    "pendant_lamp": (0.35, 0.35, 0.30),
}

FURNITURE_MATERIAL = {
    "rug": "fabric_grey", "sofa": "fabric_linen", "armchair": "fabric_linen",
    "reading_chair": "fabric_linen", "bed_double": "fabric_linen",
    "bed_king": "fabric_linen", "chair": "furniture_wood",
    "dining_table": "furniture_wood", "coffee_table": "furniture_wood",
    "side_table": "furniture_wood", "desk": "furniture_wood",
    "console": "furniture_wood", "sideboard": "furniture_wood",
    "dresser": "furniture_wood", "wardrobe": "furniture_wood",
    "bookshelf": "furniture_wood", "shelving": "furniture_wood",
    "coat_cupboard": "furniture_wood", "linen_cupboard": "furniture_wood",
    "bench": "fabric_linen", "window_seat": "fabric_linen",
    "wc": "fixture_white", "basin": "fixture_white", "bath": "fixture_white",
    "shower": "glass", "mirror": "fixture_white",
    "washer": "fixture_white", "dryer": "fixture_white",
    "laundry_sink": "fixture_white", "sink": "fixture_white",
    "hob": "metal_dark", "tall_unit": "metal_dark",
    "kitchen_run": "furniture_wood", "island": "furniture_wood",
    "counter": "furniture_wood", "chest_freezer": "fixture_white",
    "cylinder": "metal_dark", "plant": "lawn", "art_panel": "fabric_grey",
    "rug_backing": "fabric_grey", "stair_tread": "metal_dark",
    "void_guard": "metal_rail", "stair_rail": "metal_rail",
    "tv_unit": "furniture_wood", "plan_cabinet": "furniture_wood",
    "pendant_lamp": "lamp_glow",
}


def furniture_box(kind, x, y, sx, sy, rot, floor_z):
    """One furniture item as a box, sitting on the floor.

    Size is taken from the YAML when given, otherwise from the catalogue, so a
    room can fine-tune a piece without the catalogue having to change.
    """
    cat = FURNITURE_SIZES.get(kind, (0.60, 0.60, 0.80))
    sx = float(sx) if sx else cat[0]
    sy = float(sy) if sy else cat[1]
    h = cat[2]
    x0, y0 = x - sx / 2.0, y - sy / 2.0
    x1, y1 = x + sx / 2.0, y + sy / 2.0
    return box(x0, y0, floor_z, x1, y1, floor_z + h)


def room_floor_material(room, mats):
    key = {"tile": "floor_tile", "timber": "floor_timber",
           "carpet": "floor_carpet"}.get(room.get("floor", "tile"), "floor_tile")
    return mats.get(key)


def _upper_voids(config, level, rect, tol=1e-6):
    """The terrace voids that fall inside a room, so the room can open through.

    Only level 1 is affected: the double-height volume is the space the
    terrace void belongs to, so the floor above it is the pieces around the
    void rather than a slab across it.
    """
    if level != 1:
        return []
    out = []
    for z in (config.get("terrace", {}).get("voids") or []):
        v = [float(t) for t in z["rect"]]
        if (rect[0] - tol <= v[0] and v[2] <= rect[2] + tol
                and rect[1] - tol <= v[1] and v[3] <= rect[3] + tol):
            out.append(v)
    return out


def build_interior(config, mats, base):
    """The whole interior: floors, ceilings, stud walls, doors, furniture, lights.

    Interior walls come from the room rectangles. An edge shared with another
    room becomes a stud wall carrying the doors between them; an edge shared
    with the outside of the building is left to the volume shell, except where
    a room declares an exterior door, which is cut through that shell.
    """
    spec = config.get("interior", {})
    if not spec.get("enabled", True):
        return [], {"rooms": [], "walls": 0, "doors": 0}
    rooms = spec.get("rooms", [])
    wt = float(spec.get("wall_thickness", 0.12))
    door_h = float(spec.get("door_height", 2.05))
    ext_t = float(config["walls"]["exterior_thickness"])
    wall_mat = mats.get("interior_wall")
    trim_mat = mats.get("metal_dark")
    glass_mat = mats.get("glass")

    objs = []
    floors = {}
    ceilings = {}
    for r in rooms:
        rect = [float(v) for v in r["rect"]]
        lvl = int(r.get("level", 0))
        fz = base + (float(config["volumes"][0]["height"])
                     + float(config["terrace"]["slab_thickness"]) if lvl == 1 else 0.0)
        floors[r["id"]] = fz
        ceilings[r["id"]] = float(r.get("ceiling", fz + 2.8))
        # A room carved out of the upper floor by the double-height void gets
        # its floor emitted as the pieces around the hole, not as one slab.
        carved = _upper_voids(config, lvl, rect)
        pieces = subtract_rects([rect], carved) if carved else [rect]
        for p in pieces:
            objs.append(mesh_from_boxes(
                "floor_%s" % r["id"],
                [box(p[0], p[1], fz - 0.04, p[2], p[3], fz)],
                room_floor_material(r, mats)))
        if not r.get("double_height"):
            ch = float(r.get("ceiling", fz + 2.8))
            objs.append(mesh_from_boxes(
                "ceiling_%s" % r["id"],
                [box(rect[0], rect[1], ch, rect[2], rect[3], ch + 0.05)],
                mats.get("interior_wall")))

    # --- the room adjacency map, so an edge is built once from both sides
    def edges_of(rect):
        x0, y0, x1, y1 = rect
        return {"s": (y0, x0, x1, "x"), "n": (y1, x0, x1, "x"),
                "w": (x0, y0, y1, "y"), "e": (x1, y0, y1, "y")}

    def neighbour(room, side):
        rect = [float(v) for v in room["rect"]]
        lvl = int(room.get("level", 0))
        fx, lo, hi, axis = edges_of(rect)[side]
        for other in rooms:
            if other is room or int(other.get("level", 0)) != lvl:
                continue
            orc = [float(v) for v in other["rect"]]
            ofx, olo, ohi, _oax = edges_of(orc)[{"s": "n", "n": "s",
                                                 "w": "e", "e": "w"}[side]]
            if abs(fx - ofx) < 1e-6 and min(hi, ohi) - max(lo, olo) > 1e-6:
                return other
        return None

    def is_exterior(room, side):
        """True when this edge lies on the outside of the building."""
        rect = [float(v) for v in room["rect"]]
        lvl = int(room.get("level", 0))
        for v in config["volumes"]:
            is_upper = v.get("roof") == "upper_roof"
            if (lvl == 1) != is_upper:
                continue
            ox, oy = v["origin"]
            vx0, vy0 = ox, oy
            vx1, vy1 = ox + v["size"][0], oy + v["size"][1]
            if side in ("s", "n"):
                f = rect[1] if side == "s" else rect[3]
                want = vy0 if side == "s" else vy1
                if abs(f - want) < 1e-6 and rect[0] >= vx0 - 1e-6 and rect[2] <= vx1 + 1e-6:
                    return True
            else:
                f = rect[0] if side == "w" else rect[2]
                want = vx0 if side == "w" else vx1
                if abs(f - want) < 1e-6 and rect[1] >= vy0 - 1e-6 and rect[3] <= vy1 + 1e-6:
                    return True
        return False

    built = set()
    wall_count = 0
    door_count = 0

    for room in rooms:
        rect = [float(v) for v in room["rect"]]
        rid = room["id"]
        fz = floors[rid]
        for side, (fixed, lo, hi, axis) in edges_of(rect).items():
            doors_here = [d for d in room.get("doors") or []
                          if d.get("side") == side]
            ext_doors = [d for d in doors_here if d.get("exterior")]
            if ext_doors:
                # an exterior door is cut through the volume shell, which the
                # shell builder already walls over; carve it here
                for d in ext_doors:
                    w = float(d["width"])
                    c = float(d.get("x", d.get("y", (lo + hi) / 2.0)))
                    z0 = fz
                    boxes = [
                        box(c - w / 2, fixed - ext_t / 2 - 0.02, z0 + door_h,
                            c + w / 2, fixed + ext_t / 2 + 0.02, fz + 3.20),
                    ]
                    if axis == "x":
                        for b in boxes:
                            objs.append(mesh_from_boxes(
                                "lintel_%s_%s" % (rid, d.get("x")),
                                [box(b[0], b[1], b[2], b[3], b[4], b[5])],
                                mats.get("concrete")))
                    else:
                        for b in boxes:
                            objs.append(mesh_from_boxes(
                                "lintel_%s_%s" % (rid, d.get("y")),
                                [box(b[0], b[1], b[2], b[3], b[4], b[5])],
                                mats.get("concrete")))
                    door_count += 1
            if is_exterior(room, side):
                continue
            nb = neighbour(room, side)
            if nb is None:
                continue
            key = tuple(sorted([rid, nb["id"]])) + (side,)
            if key in built:
                continue
            built.add(key)
            # the shared edge, from this room's own geometry
            orc = [float(v) for v in nb["rect"]]
            ofx, olo, ohi, _ = edges_of(orc)[{"s": "n", "n": "s",
                                              "w": "e", "e": "w"}[side]]
            a, b = max(lo, olo), min(hi, ohi)
            openings = []
            for d in doors_here:
                c = float(d.get("x", d.get("y", (lo + hi) / 2.0)))
                openings.append((c, float(d["width"]), fz, fz + door_h,
                                 d.get("x", d.get("y")), True))
            # the neighbour's doors on the same physical edge
            opp = {"s": "n", "n": "s", "w": "e", "e": "w"}[side]
            for d in nb.get("doors") or []:
                if d.get("side") != opp or d.get("exterior"):
                    continue
                c = float(d.get("x", d.get("y", (lo + hi) / 2.0)))
                openings.append((c, float(d["width"]), fz, fz + door_h,
                                 d.get("x", d.get("y")), True))
            wall_count += 1
            door_count += len(openings)
            objs.append(build_wall("iw_%s_%s" % (rid, side), axis, fixed,
                                   a, b, fz, fz + 3.20, wt, openings, wall_mat))
            for (c, w, z0, z1, did, glazed) in openings:
                objs.extend(build_openings_detail(
                    "%s_%s_%s" % (rid, side, did), a, b, fz, 3.20,
                    [(c, w, z0, z1, did, False)], axis, fixed, wt, mats, wall_mat))

    # --- furniture and lights
    for room in rooms:
        rid = room["id"]
        rect = [float(v) for v in room["rect"]]
        fz = floors[rid]
        by_kind = {}
        for item in room.get("furniture") or []:
            kind = item.get("type", "box")
            at = item.get("at") or [ (rect[0] + rect[2]) / 2.0,
                                     (rect[1] + rect[3]) / 2.0 ]
            size = item.get("size") or []
            sx = size[0] if len(size) > 0 else None
            sy = size[1] if len(size) > 1 else None
            by_kind.setdefault(kind, []).append(
                furniture_box(kind, float(at[0]), float(at[1]), sx, sy,
                              float(item.get("rot", 0.0)), fz + 0.02))
        for kind, boxes in by_kind.items():
            mat_key = FURNITURE_MATERIAL.get(kind, "furniture_wood")
            objs.append(mesh_from_boxes("furn_%s_%s" % (rid, kind), boxes,
                                        mats.get(mat_key, mats.get("furniture_wood"))))
        for light in room.get("lights") or []:
            at = light.get("at") or [ (rect[0] + rect[2]) / 2.0,
                                      (rect[1] + rect[3]) / 2.0 ]
            ch = float(room.get("ceiling", fz + 2.8))
            lx, ly = float(at[0]), float(at[1])
            if light.get("type") == "pendant":
                objs.append(mesh_from_boxes(
                    "pendant_%s_%s" % (rid, lx),
                    [box(lx - 0.06, ly - 0.06, ch - 0.55, lx + 0.06, ly + 0.06, ch)],
                    trim_mat))
                objs.append(mesh_from_boxes(
                    "shade_%s_%s" % (rid, lx),
                    [box(lx - 0.18, ly - 0.18, ch - 0.78, lx + 0.18, ly + 0.18,
                         ch - 0.55)],
                    mats.get("lamp_glow")))
            else:
                objs.append(mesh_from_boxes(
                    "downlight_%s_%s" % (rid, lx),
                    [box(lx - 0.10, ly - 0.10, ch - 0.09, lx + 0.10, ly + 0.10, ch)],
                    mats.get("lamp_glow")))

    stats = {"rooms": [{"id": r["id"], "name": r.get("name", r["id"]),
                        "level": int(r.get("level", 0)),
                        "rect": [float(v) for v in r["rect"]],
                        "ceiling": float(r.get("ceiling", 0)),
                        "floor": r.get("floor", "tile")} for r in rooms],
             "walls": wall_count, "doors": door_count,
             "wall_thickness": wt, "door_height": door_h}
    return objs, stats


def build_internal_stair(config, mats, base):
    """A straight flight in the stair hall, up to the terrace deck."""
    spec = config.get("internal_stair", {})
    if not spec.get("enabled", True):
        return []
    px, py = [float(v) for v in spec.get("position", [0.0, 0.0])]
    width = float(spec.get("width", 0.90))
    risers = int(spec.get("risers", 20))
    td = float(spec.get("tread_depth", 0.26))
    deck = base + float(config["volumes"][0]["height"]) + float(
        config["terrace"]["slab_thickness"])
    rh = (deck - base) / risers
    boxes = []
    for i in range(risers):
        z = base + i * rh
        y0 = py + (i if spec.get("direction") == "north" else -i - 1) * td
        boxes.append(box(px - width / 2, y0, base, px + width / 2, y0 + td, z + rh))
    mat = mats.get("concrete")
    objs = [mesh_from_boxes("internal_stair", boxes, mat)]
    rail = mats.get("metal_rail")
    boxes = []
    for i in range(0, risers, 2):
        z = base + i * rh
        y0 = py + (i if spec.get("direction") == "north" else -i - 1) * td
        boxes.append(box(px + width / 2, y0 + td / 2, z, px + width / 2 + 0.04,
                         y0 + td / 2 + 0.05, z + 1.00))
    boxes.append(box(px + width / 2, py - (0 if spec.get("direction") == "north" else risers * td),
                     base + (risers * rh) * 0.5, px + width / 2 + 0.04,
                     py + (risers * td if spec.get("direction") == "north" else 0),
                     base + (risers * rh) * 0.5 + 0.05))
    objs.append(mesh_from_boxes("internal_stair_rail", boxes, rail))
    return objs


# ---------------------------------------------------------------------------
# Scene, camera, render
# ---------------------------------------------------------------------------

def setup_world(config):
    """Sky world.

    A single flat background colour washes every surface grey and kills the
    sense of open air, so the sky is built from a Sky Texture node set to
    Hosek-Wilkie, with the config colour kept as the fallback.
    """
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    scene_spec = config.get("scene", {})
    sky_spec = scene_spec.get("sky") or {}
    if sky_spec.get("enabled", True):
        nodes = world.node_tree.nodes
        links = world.node_tree.links
        for node in list(nodes):
            nodes.remove(node)
        output = nodes.new("ShaderNodeOutputWorld")
        background = nodes.new("ShaderNodeBackground")
        sky = nodes.new("ShaderNodeTexSky")
        for candidate in (sky_spec.get("model"), "HOSEK_WILKIE", "NISHITA",
                          "MULTIPLE_SCATTERING"):
            if not candidate:
                continue
            try:
                sky.sky_type = candidate
                break
            except TypeError:
                continue
        for attr, value in (("sun_elevation", sky_spec.get("sun_elevation")),
                            ("sun_rotation", sky_spec.get("sun_rotation")),
                            ("sun_intensity", sky_spec.get("sun_intensity"))):
            if value is None or not hasattr(sky, attr):
                continue
            try:
                setattr(sky, attr, math.radians(float(value))
                        if attr.startswith("sun_") and attr != "sun_intensity"
                        else float(value))
            except (TypeError, ValueError):
                pass
        background.inputs["Strength"].default_value = float(
            sky_spec.get("strength", 1.0))
        links.new(sky.outputs[0], background.inputs[0])
        links.new(background.outputs[0], output.inputs[0])
        return world
    for node in world.node_tree.nodes:
        if node.type == "BACKGROUND":
            node.inputs["Color"].default_value = linear_color(
                scene_spec.get("background_color", [0.52, 0.68, 0.85, 1.0]))
            node.inputs["Strength"].default_value = 1.0
            break
    return world


def setup_sun(config):
    sun = config["scene"]["sun"]
    azimuth = math.radians(float(sun["azimuth_degrees"]))
    elevation = math.radians(float(sun["elevation_degrees"]))
    data = bpy.data.lights.new(name="light_sun", type="SUN")
    data.energy = float(sun["energy"])
    data.angle = math.radians(float(sun.get("angle_degrees", 4.0)))
    obj = bpy.data.objects.new("light_sun", data)
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler = (math.pi / 2.0 - elevation, 0.0, azimuth)
    return obj


def resolve_interior_camera(cam, config, base):
    """Place an interior camera from the room it names, not by hand.

    A hand-authored interior camera position drifts the moment a wall moves,
    and an eye point that lands inside a wall renders as a flat colour. Naming
    the room instead and deriving the eye point from the room's own rectangle
    makes the two impossible to disagree: the camera is always inside the room
    it is looking at, at 1.55 m above that room's finished floor.
    """
    room_id = cam.get("room")
    if not room_id:
        return cam
    room = next((r for r in config["interior"]["rooms"] if r["id"] == room_id), None)
    if room is None:
        raise SystemExit("camera %s names unknown room %s" % (cam.get("id"), room_id))
    x0, y0, x1, y1 = [float(v) for v in room["rect"]]
    deck = base + float(config["volumes"][0]["height"]) + float(
        config["terrace"]["slab_thickness"])
    floor = deck if int(room.get("level", 0)) == 1 else base
    eye = floor + float(cam.get("eye_height", 1.55))
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    look = cam.get("look") or [1.0, 0.0]
    lx, ly = float(look[0]), float(look[1])
    norm = math.hypot(lx, ly) or 1.0
    lx, ly = lx / norm, ly / norm
    back = float(cam.get("back", 0.34)) * min(x1 - x0, y1 - y0)
    # An eye point inside a wardrobe or a bed renders as a flat colour, so the
    # camera is nudged off any furniture the room declares before it is placed.
    ex, ey = cx - lx * back, cy - ly * back
    ex, ey = clear_of_furniture(room, ex, ey)
    pos = [ex, ey, eye]
    aim = cam.get("aim")
    if aim:
        target = [float(aim[0]), float(aim[1]), eye + float(cam.get("aim_dz", -0.15))]
    else:
        reach = float(cam.get("reach", 0.42)) * max(x1 - x0, y1 - y0)
        target = [cx + lx * reach, cy + ly * reach,
                  eye + float(cam.get("aim_dz", -0.15))]
    out = dict(cam)
    out["position"] = pos
    out["target"] = target
    return out


def clear_of_furniture(room, x, y, margin=0.30, step=0.20, tries=8):
    """Nudge an eye point off the room's furniture, in the room's own frame.

    Camera placement is derived from the plan, and furniture is placed from the
    same plan, so a camera landed inside a wardrobe the moment both existed.
    Walking the point back along the view axis until it clears every piece
    keeps the shot sensible without hand-tuning each one.
    """
    items = room.get("furniture") or []
    if not items:
        return x, y

    def clashes(px, py):
        for it in items:
            at = it.get("at") or [None, None]
            if at[0] is None:
                continue
            size = it.get("size") or []
            cat = FURNITURE_SIZES.get(it.get("type", ""), (0.6, 0.6, 0.8))
            sx = float(size[0]) if len(size) > 0 else cat[0]
            sy = float(size[1]) if len(size) > 1 else cat[1]
            if (abs(px - float(at[0])) < sx / 2.0 + margin
                    and abs(py - float(at[1])) < sy / 2.0 + margin):
                return True
        return False

    if not clashes(x, y):
        return x, y
    rect = [float(v) for v in room["rect"]]
    for i in range(tries):
        nx = x + step * (i + 1)
        ny = y + step * (i + 1)
        for cand in ((x, ny), (nx, y), (nx, ny), (x - step * (i + 1), y),
                     (x, y - step * (i + 1))):
            px, py = cand
            if not (rect[0] + 0.25 < px < rect[2] - 0.25
                    and rect[1] + 0.25 < py < rect[3] - 0.25):
                continue
            if not clashes(px, py):
                return px, py
    return x, y


def setup_camera(name, position, target, focal_length, ortho_scale=None,
                 clip_start=None, clip_end=None):
    data = bpy.data.cameras.new(name="%s_data" % name)
    if ortho_scale:
        data.type = "ORTHO"
        data.ortho_scale = float(ortho_scale)
    else:
        data.lens = float(focal_length)
    if clip_start is not None:
        data.clip_start = float(clip_start)
    if clip_end is not None:
        data.clip_end = float(clip_end)
    cam = bpy.data.objects.new("cam_%s" % name, data)
    bpy.context.collection.objects.link(cam)
    cam.location = Vector(position)
    direction = Vector(target) - Vector(position)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def configure_render(config, engine=None, samples=None):
    """Apply engine, sampling, colour management and resolution to the scene."""
    scene = bpy.context.scene
    out = config["output"]
    for candidate in (engine, "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        if not candidate:
            continue
        try:
            scene.render.engine = candidate
            break
        except TypeError:
            continue
    if samples is None:
        samples = int(out.get("samples_preview", 48))
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    elif hasattr(scene, "eevee"):
        try:
            scene.eevee.taa_render_samples = samples
        except AttributeError:
            pass
        eevee_spec = config.get("scene", {}).get("eevee", {})
        for attr, key, default in (("use_raytracing", "use_raytracing", True),
                                   ("use_fast_gi", "use_fast_gi", True)):
            if not hasattr(scene.eevee, attr):
                continue
            try:
                setattr(scene.eevee, attr, bool(eevee_spec.get(key, default)))
            except (TypeError, ValueError):
                pass
        # The scene is large enough to exhaust the default shadow pool, at
        # which point EEVEE silently stops casting shadows and the bands the
        # design depends on disappear. Size the pool from the config.
        for attr, key in (("shadow_pool_size", "shadow_pool_size"),
                          ("shadow_ray_count", "shadow_ray_count"),
                          ("shadow_step_count", "shadow_step_count")):
            if key not in eevee_spec or not hasattr(scene.eevee, attr):
                continue
            try:
                setattr(scene.eevee, attr, int(eevee_spec[key]))
            except (TypeError, ValueError):
                pass
    view = config.get("scene", {}).get("view_transform")
    if view:
        if view.get("exposure") is not None:
            try:
                scene.view_settings.exposure = float(view["exposure"])
            except (TypeError, ValueError):
                pass
        try:
            scene.view_settings.view_transform = view.get("transform", "AgX")
            if view.get("look"):
                scene.view_settings.look = view["look"]
        except (TypeError, ValueError):
            pass
    scene.render.resolution_x = int(out["resolution_x"])
    scene.render.resolution_y = int(out["resolution_y"])
    scene.render.resolution_percentage = 100
    return scene


def render_preview(config, out_path, final=False):
    scene = bpy.context.scene
    out = config["output"]
    transparent = bool(out.get("transparent", False))
    if final:
        engine = out.get("engine_final", "BLENDER_EEVEE")
        samples = int(out.get("samples_final", 256))
    else:
        engine = out.get("engine_preview", "BLENDER_EEVEE")
        samples = int(out.get("samples_preview", 48))
    configure_render(config, engine=engine, samples=samples)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.film_transparent = transparent
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)


def build_interior_lights(config, mats, base):
    """Dimmable point lights at every light fitting recorded in the interior
    schedule, so an interior camera has something to render by."""
    spec = config.get("scene", {}).get("interior_lights", {})
    if not spec.get("enabled", True):
        return []
    power = float(spec.get("power_watts", 10.0))
    size = float(spec.get("size", 0.16))
    objs = []
    for r in config["interior"].get("rooms", []):
        fz = base + (float(config["volumes"][0]["height"])
                     + float(config["terrace"]["slab_thickness"])
                     if int(r.get("level", 0)) == 1 else 0.0)
        ch = float(r.get("ceiling", fz + 2.8))
        for i, light in enumerate(r.get("lights") or []):
            at = light.get("at") or [0.0, 0.0]
            data = bpy.data.lights.new(
                name="int_%s_%d" % (r["id"], i), type="POINT")
            data.energy = power
            data.shadow_soft_size = size
            # Every shadow-casting lamp claims its own shadow buffer, and the
            # pool tops out at 2048. Forty-two interior lamps plus the sun and
            # the sky exhaust it, after which EEVEE drops shadows and the
            # horizontal bands the design depends on vanish from the exterior
            # views. The lamps light the interiors either way, so they are
            # excluded from shadow casting.
            data.use_shadow = False
            obj = bpy.data.objects.new("int_%s_%d" % (r["id"], i), data)
            bpy.context.collection.objects.link(obj)
            z = ch - 0.35 if light.get("type") == "pendant" else ch - 0.10
            obj.location = Vector((float(at[0]), float(at[1]), z))
            objs.append(obj)
    return objs


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------

def build_all(config):
    mats = material_set(config)
    objects = []
    stats = {}

    plinth_objects, base = build_plinth(config, mats)
    objects.extend(plinth_objects)
    axis_x, veranda_span, primary = derive_entry_axis(config)
    stats["axis_x"] = axis_x
    stats["veranda_span"] = list(veranda_span)
    stats["base"] = base

    shared = shared_wall_edges(config)
    stats["party_walls"] = sorted("%s.%s" % (a, b) for a, b in shared)
    for vol in config["volumes"]:
        objects.extend(build_volume_shell(config, vol, mats, base, shared))

    objects.extend(build_terrace(config, mats, base))
    for vol in config["volumes"]:
        if vol.get("roof") == "upper_roof":
            objects.extend(build_upper_roof(config, vol, mats, base))

    objects.extend(build_chimney(config, mats, base))
    objects.extend(build_canopy(config, mats, base))
    objects.extend(build_veranda(config, mats, base))
    objects.extend(build_steps(config, mats, base, axis_x))
    objects.extend(build_solar(config, mats, base))
    objects.extend(build_spiral_stair(config, mats, base))
    objects.extend(build_ground(config, mats))
    objects.extend(build_pool_deck(config, mats))
    objects.extend(build_driveway(config, mats, axis_x))
    objects.extend(build_boundary(config, mats, axis_x))
    objects.extend(build_pool(config, mats))
    objects.extend(build_pool_pavilion(config, mats))
    objects.extend(build_pool_wall(config, mats))
    objects.extend(build_gazebo(config, mats))

    interior_objects, interior_stats = build_interior(config, mats, base)
    stats["interior"] = interior_stats
    objects.extend(interior_objects)
    objects.extend(build_internal_stair(config, mats, base))

    if config.get("hide_site"):
        keep = []
        for o in objects:
            if o is None:
                continue
            if o.name.startswith(("lawn", "driveway", "boundary_", "gate",
                                  "pool", "pavilion_", "gazebo_", "plinth")):
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            keep.append(o)
        objects = keep
    return [o for o in objects if o is not None], stats


def report(objects, elapsed, stats):
    triangles = 0
    for obj in objects:
        if obj.type != "MESH":
            continue
        obj.data.calc_loop_triangles()
        triangles += len(obj.data.loop_triangles)
    xs, ys, zs = [], [], []
    for obj in objects:
        if obj.type != "MESH" or not obj.data.vertices:
            continue
        xs.extend(v.co[0] for v in obj.data.vertices)
        ys.extend(v.co[1] for v in obj.data.vertices)
        zs.extend(v.co[2] for v in obj.data.vertices)
    print("objects:   %d" % len(objects))
    print("triangles: %d" % triangles)
    if xs:
        print("bounds:    x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f"
              % (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
    interior = stats.get("interior", {})
    print("interior:  %d rooms, %d stud walls, %d doors"
          % (len(interior.get("rooms", [])), interior.get("walls", 0),
             interior.get("doors", 0)))
    print("entry axis: x = %+.3f  (veranda %.2f..%.2f)"
          % (stats.get("axis_x", 0.0), stats["veranda_span"][0],
             stats["veranda_span"][1]))
    print("build:     %.2f s" % elapsed)
    return triangles


def write_schedule(config, stats, path):
    """Write the machine-readable schedule the drawings and viewer read."""
    data = {"entry_axis_x": stats.get("axis_x"),
            "veranda_span": stats.get("veranda_span"),
            "plinth_top": stats.get("base"),
            "party_walls": stats.get("party_walls", []),
            "interior": stats.get("interior", {}),
            "volumes": [{"id": v["id"], "origin": v["origin"], "size": v["size"],
                         "height": v["height"], "roof": v.get("roof")}
                        for v in config["volumes"]]}
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    print("schedule:  %s" % path)
    return data


def parse_args(argv):
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build the Naivasha House")
    parser.add_argument("--config", default="design/house.yaml")
    parser.add_argument("--save", default=None)
    parser.add_argument("--export-glb", default=None)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--render-out", default="renders/preview.png")
    parser.add_argument("--camera", default=None)
    parser.add_argument("--all-cameras", action="store_true")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--render-dir", default="renders")
    parser.add_argument("--transparent", action="store_true")
    parser.add_argument("--hide-site", action="store_true")
    parser.add_argument("--schedule", default=None)
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args(argv)


def export_glb(path):
    """Write the portable GLB. scripts/verify_export.py re-imports it and
    checks every manifest element survived the export."""
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        bpy.ops.preferences.addon_enable(module="io_scene_gltf2")
    except Exception:
        pass
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
        print("exported:  %s" % path)
    except Exception as exc:
        print("glb export skipped: %s" % exc)


def main():
    args = parse_args(sys.argv)
    started = time.time()
    config = load_config(args.config)
    if args.transparent:
        config["output"]["transparent"] = True
    if args.hide_site:
        config["hide_site"] = True

    reset_scene()
    objects, stats = build_all(config)
    setup_world(config)
    setup_sun(config)
    build_interior_lights(config, {}, stats.get("base", 0.0))
    configure_render(config)
    if hasattr(bpy.context.scene, "eevee"):
        try:
            bpy.context.scene.eevee.taa_render_samples = int(
                config["output"].get("samples_preview", 48))
        except AttributeError:
            pass

    cams = [resolve_interior_camera(c, config, stats.get("base", 0.0))
            for c in (config.get("cameras") or [])]
    if args.all_cameras:
        chosen = cams
    else:
        chosen = [cams[0]] if cams else []
        if args.camera:
            for cam in cams:
                if cam.get("id") == args.camera:
                    chosen = [cam]
                    break

    cam_objects = {}
    for cam in cams:
        cid = cam.get("id", "cam")
        cam_objects[cid] = setup_camera(cid, cam["position"], cam["target"],
                                        cam.get("focal_length", 50.0),
                                        cam.get("ortho_scale"),
                                        cam.get("clip_start"),
                                        cam.get("clip_end"))
    if chosen:
        bpy.context.scene.camera = cam_objects[chosen[0].get("id", "cam")]

    elapsed = time.time() - started
    report(objects, elapsed, stats)

    if args.schedule:
        write_schedule(config, stats, args.schedule)

    if args.save:
        path = os.path.abspath(args.save)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=path)
        print("saved:     %s" % path)

    if args.export_glb:
        export_glb(args.export_glb)

    if args.render and args.all_cameras:
        out_dir = os.path.abspath(args.render_dir)
        os.makedirs(out_dir, exist_ok=True)
        for cam in chosen:
            bpy.context.scene.camera = cam_objects[cam.get("id", "cam")]
            out_path = os.path.join(out_dir, "%s.png" % cam.get("id", "cam"))
            render_preview(config, out_path, final=args.final)
            print("rendered:  %s" % out_path)
    elif args.render and chosen:
        path = os.path.abspath(args.render_out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        render_preview(config, path, final=args.final)
        print("rendered:  %s (camera %s)" % (args.render_out, chosen[0].get("id")))


if __name__ == "__main__":
    main()
