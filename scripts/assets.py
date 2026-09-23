"""Load BlenderKit assets (downloaded by scripts/fetch_blenderkit.py) into a scene.

Assets arrive as one-material .blend files. They are appended rather than linked
so a saved house.blend stays portable, and their image textures are packed so
the file does not depend on assets/downloads being present.

Every loader is tolerant: if the asset is missing the caller gets None and the
build falls back to the flat palette colour, so a fresh clone still builds.
"""

from __future__ import annotations

import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOADS = os.path.join(ROOT, "assets", "downloads")
PACKED = os.path.join(ROOT, "assets", "blenderkit")


def _pack_images(material):
    """Resolve and pack every image a material uses.

    The source .blend stores paths relative to its own download folder, which
    does not exist here, so each image is repointed at assets/blenderkit before
    packing.
    """
    os.makedirs(PACKED, exist_ok=True)
    for node in material.node_tree.nodes:
        if node.type != "TEX_IMAGE" or node.image is None:
            continue
        image = node.image
        if image.packed_file:
            continue
        name = os.path.basename(image.filepath) or image.name
        candidate = os.path.join(PACKED, name)
        if os.path.exists(candidate):
            image.filepath = candidate
            try:
                image.reload()
            except Exception:
                pass
        try:
            image.pack()
        except Exception as exc:
            print("  asset: could not pack %s (%s)" % (image.name, exc))


def load_material(filename, mat_name, new_name):
    """Append one material out of an asset .blend and rename it."""
    path = os.path.join(DOWNLOADS, filename)
    if not os.path.exists(path):
        print("  asset: missing %s" % path)
        return None
    existing = bpy.data.materials.get(new_name)
    if existing is not None:
        return existing
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        if mat_name not in list(src.materials):
            print("  asset: %s has no material %r" % (filename, mat_name))
            return None
        dst.materials = [mat_name]
    material = dst.materials[0]
    if material is None:
        return None
    material.name = new_name
    _pack_images(material)
    return material


def load_paving():
    """Interlocking concrete block paving (the Cabro pattern)."""
    return load_material("paver_interlocking_1K.blend",
                         "Interlocking Paver Blocks", "CabroPaving")


def load_stone_cladding():
    return load_material("stone_cladding_1K.blend",
                         "Irregular Stone Wall Cladding", "StoneCladdingKit")


def load_wire_fence():
    """Wire mesh with an opacity map, so the boundary fence renders see-through."""
    return load_material("wirefence_mat_1K.blend",
                         "Metal wire fence", "WireMesh")


def uv_box_project(obj, scale=1.0):
    """Give every face of a box mesh UVs projected from world coordinates.

    Prism meshes are built as flat quad lists, so a plain 'cube projection'
    would smear the paving on the top face. Choosing the projection axis per
    face by its dominant normal keeps the joints square to the slab edges.
    """
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv = mesh.uv_layers.active.data
    for poly in mesh.polygons:
        normal = poly.normal
        axis = max(range(3), key=lambda i: abs(normal[i]))
        for loop_index in poly.loop_indices:
            co = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            if axis == 2:            # horizontal face -> plan projection
                u, v = co[0], co[1]
            elif axis == 0:          # east/west face
                u, v = co[1], co[2]
            else:                    # north/south face
                u, v = co[0], co[2]
            uv[loop_index].uv = (u * scale, v * scale)
    return obj
