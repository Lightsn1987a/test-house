#!/usr/bin/env python3
"""Overlay the model on the reference frame to measure fidelity.

Uses a transparent-background render pass so the model building silhouette is
exact rather than guessed: the render is scaled and translated until the
tight bounding box of the model matches the building box in the reference,
then the two are blended. Any proportion error then shows as a visible
mismatch instead of being hidden by framing.

Usage:
    python3 scripts/overlay.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "renders", "overlay")

# tag, render id, reference frame, building box in the reference (fractions)
PAIRS = [
    ("air", "aerial_3q", "reference/context/aerial_house_3q.png",
     (0.215, 0.215, 0.760, 0.780)),
    ("front", "front_elevation", "reference/exterior/08_front_full.png",
     (0.160, 0.020, 0.680, 0.620)),
]


def font(size):
    try:
        return ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def alpha_box(img):
    """Tight bounding box of the non-transparent pixels."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    return img.split()[3].getbbox()


def build(tag, render_id, ref_rel, box_frac):
    rp = os.path.join(ROOT, "renders", "sil", "%s.png" % render_id)
    fp = os.path.join(ROOT, ref_rel)
    if not (os.path.exists(rp) and os.path.exists(fp)):
        print("skip %s: missing %s" % (tag, rp if not os.path.exists(rp) else fp))
        return None

    ref = Image.open(fp).convert("RGB")
    sil = Image.open(rp).convert("RGBA")
    sb = alpha_box(sil)
    if sb is None:
        print("skip %s: empty silhouette" % tag)
        return None
    sil = sil.crop(sb)

    rw, rh = ref.size
    tx0, ty0, tx1, ty1 = (int(rw * box_frac[0]), int(rh * box_frac[1]),
                          int(rw * box_frac[2]), int(rh * box_frac[3]))
    tw, th = tx1 - tx0, ty1 - ty0

    scale = tw / float(sil.width)
    mod = sil.resize((tw, max(1, int(sil.height * scale))), Image.LANCZOS)
    dx = tx0
    dy = ty1 - mod.height

    canvas = Image.new("RGB", (rw, rh), (26, 28, 32))
    canvas.paste(mod.convert("RGB"), (dx, dy), mod)

    blend = Image.blend(ref, canvas, 0.45)
    ghost = ref.copy()
    ghost.paste((60, 120, 255), (dx, dy, dx + mod.width, dy + mod.height),
                mod.split()[3].point(lambda a: a // 3))
    ghost = Image.blend(ref, ghost, 0.60)

    strip = Image.new("RGB", (rw * 2, rh), (26, 28, 32))
    strip.paste(ref, (0, 0))
    strip.paste(canvas, (rw, 0))

    os.makedirs(OUT, exist_ok=True)
    made = []
    for suffix, image in (("side", strip), ("blend", blend), ("ghost", ghost)):
        path = os.path.join(OUT, "%s-%s.png" % (tag, suffix))
        image.save(path)
        made.append(path)
        print("wrote %s" % path)
    print("   model box %s -> target %dx%d at (%d,%d)  scale %.3f"
          % (sb, tw, th, dx, dy, scale))
    return made


def main():
    n = 0
    for tag, render_id, ref_rel, box_frac in PAIRS:
        if build(tag, render_id, ref_rel, box_frac):
            n += 1
    print("pairs: %d" % n)
    return 0 if n else 1


if __name__ == "__main__":
    raise SystemExit(main())

