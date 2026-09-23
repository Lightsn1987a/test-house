#!/usr/bin/env python3
"""Build side-by-side comparison sheets: model render beside the video frame.

The design analysis asks for renders matched to the angles the video gives
cleanly, so proportions can be judged directly rather than from memory.

Usage:
    python3 scripts/compare.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAIRS = [
    ("front_elevation", "reference/exterior/08_front_full.png",
     "Front elevation - model vs video frame at 1:30"),
    ("aerial_3q", "reference/context/aerial_house_3q.png",
     "Aerial three-quarter - model vs video frame at 2:10"),
]


def load_font(size):
    for path in ("/System/Library/Fonts/Supplemental/Arial.ttf",
                 "/System/Library/Fonts/Helvetica.ttc"):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def fit(img, width, height):
    """Scale to fit inside the box, preserving aspect ratio."""
    scale = min(width / img.width, height / img.height)
    size = (max(1, int(img.width * scale)), max(1, int(img.height * scale)))
    return img.resize(size, Image.LANCZOS)


def build(render_id, ref_rel, caption, cell_w=1400, cell_h=860):
    render_path = os.path.join(ROOT, "renders", "%s.png" % render_id)
    ref_path = os.path.join(ROOT, ref_rel)
    if not (os.path.exists(render_path) and os.path.exists(ref_path)):
        print("skip %s: missing input" % render_id)
        return None

    sheet = Image.new("RGB", (cell_w * 2 + 40, cell_h + 90), (28, 30, 34))
    draw = ImageDraw.Draw(sheet)
    title_font = load_font(30)
    tag_font = load_font(24)

    for i, (path, tag) in enumerate([(ref_path, "REFERENCE (video)"),
                                     (render_path, "MODEL (Blender)")]):
        img = fit(Image.open(path).convert("RGB"), cell_w, cell_h)
        x = 20 + i * (cell_w + 0) + (cell_w - img.width) // 2
        y = 70 + (cell_h - img.height) // 2
        sheet.paste(img, (x, y))
        draw.text((20 + i * cell_w, 24), tag, fill=(235, 235, 235), font=tag_font)

    draw.text((20, cell_h + 66), caption, fill=(190, 190, 195), font=title_font)

    out_dir = os.path.join(ROOT, "renders", "compare")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "compare-%s.png" % render_id)
    sheet.save(out)
    print("wrote %s" % out)
    return out


def main():
    made = 0
    for render_id, ref_rel, caption in PAIRS:
        if build(render_id, ref_rel, caption):
            made += 1
    print("comparison sheets: %d" % made)
    return 0 if made else 1


if __name__ == "__main__":
    raise SystemExit(main())

