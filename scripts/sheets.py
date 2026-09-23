#!/usr/bin/env python3
"""Compose dimensioned drawing sheets from the orthographic renders.

Takes drawings/ortho_*.png and produces, for each view, a sheet with:
  * a 1 m / 5 m grid tied to the model origin
  * overall and principal dimension strings
  * a title block naming the view and the model revision

Also produces drawings/plan-with-grid.png and a combined A3-style set.

Dimensions come from the same design/house.yaml the model is built from, so
the drawing and the geometry cannot disagree.

Usage:
    python3 scripts/sheets.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "lib", "vendor"))

import yaml  # noqa: E402  (resolved from the vendored copy above)
from PIL import Image, ImageDraw, ImageFont

DRAW = os.path.join(ROOT, "drawings")


def font(size, bold=False):
    cands = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold
             else "/System/Library/Fonts/Supplemental/Arial.ttf",
             "/System/Library/Fonts/Helvetica.ttc"]
    for p in cands:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def load_projection():
    path = os.path.join(DRAW, "projection.json")
    if not os.path.exists(path):
        return {}
    with open(path) as fh:
        return json.load(fh)


def grid_geometry(view_id, proj):
    """Pixels per metre and the pixel of model x=0 / z=0, from the probe.

    Returns (pps_h, origin_h, pps_v, origin_v, unit_h, unit_v) where the
    horizontal unit is metres along the view and vertical is metres of height.
    """
    p = proj.get(view_id)
    if not p:
        return None
    pts = p["points"]
    # horizontal: x0 and x1 are 40 m apart along the view for front/rear,
    # and y0..y1 for the side views
    if view_id in ("ortho_front", "ortho_rear"):
        a, b = pts["x0"], pts["x1"]
        zero = pts["z0"] if False else None
        unit_h = 40.0
        origin_h = a[0] + (0.0 - (-20.0)) / unit_h * (b[0] - a[0])
    elif view_id in ("ortho_east", "ortho_west"):
        a, b = pts["y0"], pts["y1"]
        unit_h = 40.0
        origin_h = a[0] + (0.0 - (-20.0)) / unit_h * (b[0] - a[0])
    else:
        a, b = pts["x0"], pts["x1"]
        unit_h = 40.0
        origin_h = a[0] + (0.0 - (-20.0)) / unit_h * (b[0] - a[0])
    pps_h = (b[0] - a[0]) / unit_h
    z0, z1 = pts["z0"], pts["z1"]
    pps_v = (z0[1] - z1[1]) / 10.0
    origin_v = z0[1]
    if pps_v < 1e-6:
        # a plan view has no vertical extent, so no level grid is possible
        return pps_h, origin_h, 0.0, 0.0, unit_h, 0.0
    return pps_h, origin_h, pps_v, origin_v, unit_h, 1.0


def load_config():
    with open(os.path.join(ROOT, "design", "house.yaml")) as fh:
        return yaml.safe_load(fh)


def plan_bbox(cfg):
    xs, ys = [], []
    for v in cfg["volumes"]:
        ox, oy = v["origin"]
        sx, sy = v["size"]
        xs += [ox, ox + sx]
        ys += [oy, oy + sy]
    for block in cfg["volumes"]:
        if block.get("boxes"):
            for b in block["boxes"]:
                xs += [b[0], b[2]]
                ys += [b[1], b[3]]
    return min(xs), max(xs), min(ys), max(ys)


def elev_extents(cfg):
    base = float(cfg.get("plinth", {}).get("height", 0.0))
    slab = float(cfg["roof"]["flat_terrace"]["slab_thickness"])
    top = 0.0
    for v in cfg["volumes"]:
        t = base + float(v.get("base_offset", 0.0)) + float(v["height"]) + slab
        top = max(top, t)
    ch = cfg.get("chimney", {})
    if ch.get("enabled"):
        top = max(top, top + float(ch.get("height_above_terrace", 0.0)))
    return base, top


def px_per_metre(img, cam):
    """Pixels per metre for an orthographic render of known ortho_scale."""
    # Blender fits ortho_scale across the larger image dimension
    return img.width / float(cam["ortho_scale"])


def dim_line(d, x0, y0, x1, y1, text, fnt, colour=(24, 24, 28), tick=8):
    d.line([(x0, y0), (x1, y1)], fill=colour, width=2)
    d.line([(x0, y0 - tick), (x0, y0 + tick)], fill=colour, width=2)
    d.line([(x1, y1 - tick), (x1, y1 + tick)], fill=colour, width=2)
    tw = d.textlength(text, font=fnt)
    mx = (x0 + x1) / 2.0
    d.rectangle([mx - tw / 2 - 4, y0 - 13, mx + tw / 2 + 4, y0 + 13],
                fill=(255, 255, 255))
    d.text((mx - tw / 2, y0 - 9), text, fill=colour, font=fnt)


def silhouette_bbox(png):
    """Tight box of a transparent-background render, or None."""
    im = Image.open(png)
    if im.mode != "RGBA":
        return None
    return im.split()[3].getbbox()


def make_sheet(view_id, title, cfg):
    src = os.path.join(DRAW, "%s.png" % view_id)
    if not os.path.exists(src):
        print("skip %s" % view_id)
        return None
    sil = os.path.join(DRAW, "sil", "%s.png" % view_id)
    crop = silhouette_bbox(sil) if os.path.exists(sil) else None
    if os.path.exists(sil):
        # draw on white: the transparent pass, laid on a white sheet, gives the
        # flat light-grey massing and crisp dark openings a drawing wants
        rgba = Image.open(sil).convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, rgba).convert("RGB")
    else:
        img = Image.open(src).convert("RGB")
    if crop:
        # grow the crop a little so the eaves and railings are not clipped
        m = 40
        img = img.crop((max(0, crop[0] - m), max(0, crop[1] - m),
                        min(img.width, crop[2] + m), min(img.height, crop[3] + m)))
    cam = next((c for c in cfg["cameras"] if c["id"] == view_id), None)
    proj = load_projection()
    if cam is None or not cam.get("ortho_scale"):
        print("skip %s: no ortho camera" % view_id)
        return None

    pad_top, pad_bottom, pad_side = 150, 210, 90
    # extra width on the right for the vertical dimension string
    pad_right = 120
    sheet = Image.new("RGB", (img.width + pad_side + pad_right,
                              img.height + pad_top + pad_bottom), (255, 255, 255))
    sheet.paste(img, (pad_side, pad_top))
    d = ImageDraw.Draw(sheet)
    f_small = font(17)
    f_dim = font(19)
    f_tiny = font(15, bold=True)
    f_title = font(30, bold=True)
    f_sub = font(20)

    # grid on real coordinates, using the projection probe so lines land on
    # whole metres of the model rather than on the image edge
    g = grid_geometry(view_id, proj)
    # the drawn image is the original crop grown by the margin used in make_sheet,
    # so map original-image pixels into sheet pixels through that same window
    margin = 40
    crop_x = max(0, crop[0] - margin) if crop else 0
    crop_y = max(0, crop[1] - margin) if crop else 0
    scale_factor = 1.0
    if crop:
        src_w = float(img.width)
        scale_factor = 1.0
    if g:
        pps_h, origin_h, pps_v, origin_v, _, _ = g
        has_levels = pps_v > 1e-6
        pps_h *= scale_factor
        pps_v *= scale_factor
        ox = pad_side + (origin_h - crop_x)
        oz = pad_top + (origin_v - crop_y)
        # vertical grid lines at whole metres of the horizontal coordinate
        k0 = int((pad_side - ox) / pps_h) - 1
        k1 = int((pad_side + img.width - ox) / pps_h) + 2
        for k in range(k0, k1 + 1):
            x = ox + k * pps_h
            if x < pad_side - 1 or x > pad_side + img.width + 1:
                continue
            heavy = (k == 0)
            every5 = (k % 5 == 0)
            d.line([(x, pad_top), (x, pad_top + img.height)],
                   fill=(200, 30, 30) if heavy else ((255, 120, 120) if every5
                         else (255, 215, 215)),
                   width=3 if heavy else (2 if every5 else 1))
            if every5:
                d.text((x + 3, pad_top + 4), "%d" % k, fill=(190, 20, 20), font=f_tiny)
        # horizontal grid lines at whole metres of level (elevations only)
        if has_levels:
            j0 = int((pad_top - oz) / pps_v) - 1
            j1 = int((pad_top + img.height - oz) / pps_v) + 2
            for j in range(j0, j1 + 1):
                # levels increase upward, so pixels decrease as j grows
                y = oz - j * pps_v
                if y < pad_top - 1 or y > pad_top + img.height + 1:
                    continue
                heavy = (j == 0)
                every5 = (j % 5 == 0)
                d.line([(pad_side, y), (pad_side + img.width, y)],
                       fill=(20, 90, 200) if heavy else ((120, 170, 255) if every5
                             else (215, 230, 255)),
                       width=3 if heavy else (2 if every5 else 1))
                d.text((pad_side + 4, y + 3), "%+d" % j, fill=(20, 70, 180),
                       font=f_tiny)
    else:
        pps = px_per_metre(img, cam)
    if g:
        pps = g[0]
    else:
        pps = px_per_metre(Image.open(src), cam)

    # overall dimension strings, measured off the drawn silhouette so the
    # numbers describe what is actually on the sheet
    bb = plan_bbox(cfg)
    base, top = elev_extents(cfg)
    if crop:
        drawn_w = (crop[2] - crop[0]) / pps
        drawn_h = (crop[3] - crop[1]) / pps
    else:
        drawn_w = bb[1] - bb[0]
        drawn_h = top
    if view_id in ("ortho_front", "ortho_rear"):
        span = abs(drawn_w)
        dim_line(d, pad_side, pad_top + img.height + 44,
                 pad_side + span * pps, pad_top + img.height + 44,
                 "%.2f m overall width" % span, f_dim)
        dim_line(d, pad_side + img.width + 34, pad_top + img.height,
                 pad_side + img.width + 34, pad_top + img.height - drawn_h * pps,
                 "%.2f m" % abs(drawn_h), f_dim)
    elif view_id == "ortho_plan":
        span_x = abs(drawn_w)
        span_y = abs(drawn_h)
        dim_line(d, pad_side, pad_top + img.height + 44,
                 pad_side + img.width, pad_top + img.height + 44,
                 "%.2f m" % span_x, f_dim)
        dim_line(d, pad_side - 34, pad_top, pad_side - 34,
                 pad_top + img.height, "%.2f m" % span_y, f_dim)
    else:
        span = abs(drawn_h)
        dim_line(d, pad_side, pad_top + img.height + 44,
                 pad_side + span * pps, pad_top + img.height + 44,
                 "%.2f m overall depth" % span, f_dim)

    d.text((pad_side, 30), title, fill=(16, 16, 18), font=f_title)
    d.text((pad_side, 74),
           "Naivasha House  |  exterior model  |  grid 1.0 m, heavy 5.0 m"
           "  |  dimensions from design/house.yaml",
           fill=(90, 90, 100), font=f_sub)
    d.text((pad_side, sheet.height - 70),
           "Levels: ground +0.00, plinth +%.2f, highest roof +%.2f"
           % (base, top), fill=(90, 90, 100), font=f_small)
    d.text((pad_side, sheet.height - 44),
           "All dimensions in metres. Estimates scaled from the reference"
           " video against a 2.10 m door.", fill=(140, 140, 150), font=f_small)

    out = os.path.join(DRAW, "sheet_%s.png" % view_id)
    sheet.save(out)
    print("wrote %s" % out)
    return out


def main():
    cfg = load_config()
    views = [("ortho_front", "FRONT (SOUTH) ELEVATION"),
             ("ortho_rear", "REAR (NORTH) ELEVATION"),
             ("ortho_east", "EAST ELEVATION"),
             ("ortho_west", "WEST ELEVATION"),
             ("ortho_plan", "ROOF PLAN")]
    n = 0
    for vid, title in views:
        if make_sheet(vid, title, cfg):
            n += 1
    print("sheets: %d" % n)
    return 0 if n else 1


if __name__ == "__main__":
    raise SystemExit(main())
