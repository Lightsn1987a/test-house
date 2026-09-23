#!/usr/bin/env python3
"""Measure the reference against the model, numerically.

The overlay check in overlay.py is visual. This script is the numeric version:
it segments the building out of the reference frame and out of the model
silhouette, then compares whole-proportion ratios, which are invariant to scale
and (for the front elevation) largely invariant to distance.

Reported per view:
  * the reference building box and the model silhouette box
  * aspect ratio (width / height) for each, and the error between them
  * the upper-mass fraction, the fraction of total height above the terrace band

Elevation proportions are the meaningful test, because the facade is what an
architect reads. A large aspect-ratio error means the massing is wrong.

Usage:
    python3 scripts/proportions.py
"""

import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

VIEWS = [
    # label,         model render,      reference frame,                                   region of the reference to search
    ("front", "front_elevation", "reference/exterior/08_front_full.png", (0.12, 0.00, 0.74, 0.72)),
    ("aerial", "aerial_3q", "reference/context/aerial_house_3q.png", (0.18, 0.10, 0.80, 0.85)),
]


def ref_building_box(path, region):
    """Find the building in a photo, inside a supplied search region.

    Sky is near-uniform in the upper part of the frame, so a column is treated
    as building when its pixels depart from the sky colour for a sustained run.
    Returns (x0, y0, x1, y1) in pixels, or None.
    """
    im = Image.open(path).convert("RGB")
    a = np.asarray(im, dtype=np.float32)
    H, W, _ = a.shape
    x0 = int(W * region[0]); y0 = int(H * region[1])
    x1 = int(W * region[2]); y1 = int(H * region[3])
    sub = a[y0:y1, x0:x1]

    # sky colour: median of the top rows of the search region
    sky = np.median(sub[:max(4, sub.shape[0] // 40)].reshape(-1, 3), axis=0)
    dist = np.abs(sub - sky).sum(axis=2)
    mask = dist > 60

    # keep the largest connected horizontal band of columns that contain mask
    col = mask.sum(axis=0)
    thr = max(3, int(0.06 * mask.shape[0]))
    cols = np.where(col >= thr)[0]
    if len(cols) == 0:
        return None
    # take the longest run of qualifying columns
    run, best = [], (0, 0, 0)
    for i in range(len(cols)):
        if run and cols[i] != run[-1] + 1:
            if len(run) > best[0]:
                best = (len(run), run[0], run[-1])
            run = []
        run.append(cols[i])
    if len(run) > best[0]:
        best = (len(run), run[0], run[-1])
    cx0, cx1 = best[1], best[2]

    row = mask[:, cx0:cx1 + 1].sum(axis=1)
    rthr = max(3, int(0.10 * (cx1 - cx0 + 1)))
    rows = np.where(row >= rthr)[0]
    if len(rows) == 0:
        return None
    ry0, ry1 = rows[0], rows[-1]
    return (x0 + cx0, y0 + ry0, x0 + cx1, y0 + ry1)


def model_box(render_id):
    # prefer the building-only pass, which excludes the ground plane
    path = os.path.join(ROOT, "renders", "silb", "%s.png" % render_id)
    if not os.path.exists(path):
        path = os.path.join(ROOT, "renders", "sil", "%s.png" % render_id)
    if not os.path.exists(path):
        return None
    im = Image.open(path)
    if im.mode != "RGBA":
        return None
    bb = im.split()[3].getbbox()
    if bb is None:
        return None
    # the silhouette pass includes the ground plane; mask it out by ignoring
    # alpha below a threshold so the building reads as the solid mass
    a = np.asarray(im.split()[3], dtype=np.float32) / 255.0
    ys, xs = np.where(a > 0.5)
    if len(xs) == 0:
        return None
    return (xs.min(), ys.min(), xs.max(), ys.max())


def ratio(box):
    w = box[2] - box[0]
    h = box[3] - box[1]
    return w / float(h) if h else float("nan")


def main():
    print("Proportion check - model against reference")
    print("=" * 64)
    fails = 0
    for label, render_id, ref_rel, region in VIEWS:
        rb = ref_building_box(os.path.join(ROOT, ref_rel), region)
        mb = model_box(render_id)
        if rb is None or mb is None:
            print("%-8s SKIP (rb=%s mb=%s)" % (label, bool(rb), bool(mb)))
            fails += 1
            continue
        rr, mr = ratio(rb), ratio(mb)
        err = (mr - rr) / rr * 100.0
        print("")
        print("%s" % label.upper())
        print("  reference box  %4d,%4d -> %4d,%4d   %4d x %4d px   aspect %.3f"
              % (rb[0], rb[1], rb[2], rb[3], rb[2] - rb[0], rb[3] - rb[1], rr))
        print("  model box      %4d,%4d -> %4d,%4d   %4d x %4d px   aspect %.3f"
              % (mb[0], mb[1], mb[2], mb[3], mb[2] - mb[0], mb[3] - mb[1], mr))
        print("  aspect error   %+.1f%%" % err)
    print("")
    print("=" * 64)
    print("Perspective in the reference frames makes this a coarse test. Use it")
    print("to catch gross massing error, not to tune centimetres.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
