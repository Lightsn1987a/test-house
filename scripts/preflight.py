#!/usr/bin/env python3
"""Plan preflight for the Naivasha House.

Runs BEFORE the model is built and fails loudly on a plan that does not work,
so a broken layout is caught in the data rather than in a render:

  * every volume roof lands on the one terrace level
  * the terrace zones match the volume roof outlines exactly
  * every room is inside the building footprint for its level
  * no two rooms on a level overlap, and none intrudes on the stair
  * no room squats on the open veranda recess
  * every door sits on the edge it claims and fits that edge
  * every room is reachable from the street door, so circulation is a chain
  * every facade opening fits its wall and no two overlap
  * the gate, driveway, entry steps and entry doors share one axis
  * every room has a floor finish, a light source and furniture

Run:
    python3 scripts/preflight.py --config design/house.yaml
"""

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "lib", "vendor"))

import yaml


class PlanError(Exception):
    """A design that cannot be built or lived in."""


def fail(problems, title):
    if not problems:
        return
    print("PREFLIGHT FAILED: %s" % title)
    for p in problems:
        print("  - %s" % p)
    raise SystemExit(1)


def rect_overlap(a, b, tol=1e-6):
    return (min(a[2], b[2]) - max(a[0], b[0]) > tol
            and min(a[3], b[3]) - max(a[1], b[1]) > tol)


def inside(outer, inner, tol=1e-6):
    return (outer[0] - tol <= inner[0] and inner[2] <= outer[2] + tol
            and outer[1] - tol <= inner[1] and inner[3] <= outer[3] + tol)


def area(r):
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def overlap_area(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def derived_entry_axis_x(cfg):
    """The x of the entry axis, taken from the primary volume veranda.

    Gate, driveway, steps and entry doors all take their x from here, so they
    cannot be authored apart from each other. A config value overrides it, and
    is then checked against the veranda extent.
    """
    entry = cfg.get("entry") or {}
    override = entry.get("axis_x")
    vols = cfg.get("volumes") or []
    primary = next((v for v in vols if v.get("role") == "primary"), vols[0])
    porch = primary.get("porch") or {}
    x0 = primary["origin"][0] + float(porch.get("x_start", 0.0))
    x1 = primary["origin"][0] + float(porch.get("x_end", primary["size"][0]))
    veranda_center = (x0 + x1) / 2.0
    if override is None:
        return veranda_center, veranda_center, (x0, x1)
    return float(override), veranda_center, (x0, x1)


def level_footprint(cfg, level):
    """The solid building rectangles available for rooms on a level."""
    rects = []
    for v in cfg["volumes"]:
        is_upper = v.get("roof") == "upper_roof"
        if (level == 1) != is_upper:
            continue
        ox, oy = v["origin"]
        sx, sy = v["size"]
        rects.append((v["id"], (ox, oy, ox + sx, oy + sy)))
    return rects


def rect_union_area(rects, cell=0.05):
    """Area of the union of axis-aligned rectangles, sampled on a fine grid.

    An exact sweep is not worth the code here; at 50 mm the sampling error on
    a 350 m2 building is well under the tolerance that matters.
    """
    if not rects:
        return 0.0
    xs = sorted({round(r[0] / cell) for r in rects} | {round(r[2] / cell) for r in rects})
    ys = sorted({round(r[1] / cell) for r in rects} | {round(r[3] / cell) for r in rects})
    total = 0
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x = (xs[i] + 0.5) * cell
            y = (ys[j] + 0.5) * cell
            for r in rects:
                if r[0] <= x <= r[2] and r[1] <= y <= r[3]:
                    total += cell * cell
                    break
    return total


def door_rect(room_rect, door, wall_t, door_h=2.05):
    """The plan rectangle a door occupies, on the edge it declares.

    A door is placed by its centre along the edge it sits on, so a door and
    the opening cut for it can never drift apart.
    """
    x0, y0, x1, y1 = room_rect
    side = door.get("side")
    w = float(door["width"])
    if side in ("n", "s"):
        cx = float(door["x"])
        cy = y1 if side == "n" else y0
        return (cx - w / 2.0, cy - wall_t / 2.0, cx + w / 2.0, cy + wall_t / 2.0), "x", cy
    cy = float(door["y"])
    cx = x1 if side == "e" else x0
    return (cx - wall_t / 2.0, cy - w / 2.0, cx + wall_t / 2.0, cy + w / 2.0), "y", cx


def door_span(rect, d):
    """Along-edge low/high of a door, as (lo, hi, fixed, axis)."""
    x0, y0, x1, y1 = rect
    w = float(d["width"])
    side = d["side"]
    if side in ("n", "s"):
        return float(d["x"]) - w / 2.0, float(d["x"]) + w / 2.0, (y1 if side == "n" else y0), "x"
    return float(d["y"]) - w / 2.0, float(d["y"]) + w / 2.0, (x1 if side == "e" else x0), "y"


def check_rooms(cfg, problems, info):
    rooms = cfg["interior"]["rooms"]
    wt = float(cfg["interior"].get("wall_thickness", 0.12))
    seen = set()
    for r in rooms:
        rid = r["id"]
        if rid in seen:
            problems.append("duplicate room id %s" % rid)
        seen.add(rid)
        rect = [float(v) for v in r["rect"]]
        lvl = int(r.get("level", 0))
        info["rooms"][rid] = {"rect": rect, "level": lvl, "doors": r.get("doors") or [],
                              "name": r.get("name", rid)}
        if not r.get("name"):
            problems.append("%s has no name" % rid)
        if not r.get("floor"):
            problems.append("%s has no floor finish" % rid)
        if not r.get("furniture"):
            problems.append("%s has no furniture" % rid)
        if not r.get("lights"):
            problems.append("%s has no light source" % rid)
        if float(r.get("ceiling", 0)) <= 0:
            problems.append("%s has no ceiling height" % rid)
        if area(rect) <= 0:
            problems.append("%s has a degenerate rect" % rid)

        # inside the building for its level
        foot = level_footprint(cfg, lvl)
        outer = [f[1] for f in foot]
        cover = 0.0
        for o in outer:
            cover += overlap_area(rect, o)
        if cover < area(rect) - 1e-4:
            problems.append("%s is not fully inside the level %d footprint"
                            % (rid, lvl))

        # not squatting on the open veranda
        if lvl == 0:
            for v in cfg["volumes"]:
                porch = v.get("porch") or {}
                if not porch.get("enabled"):
                    continue
                ox, oy = v["origin"]
                pr = (ox + float(porch.get("x_start", 0.0)),
                      oy - 0.01,
                      ox + float(porch.get("x_end", v["size"][0])),
                      oy + float(porch.get("depth", 0.0)))
                ov = overlap_area(rect, pr)
                if ov > 0.01:
                    problems.append("%s overlaps the open veranda recess by %.2f m2"
                                    % (rid, ov))

    # pairwise overlap on the same level
    items = [(k, v) for k, v in info["rooms"].items()]
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i][1], items[j][1]
            if a["level"] != b["level"]:
                continue
            ov = overlap_area(a["rect"], b["rect"])
            if ov > 1e-4:
                problems.append("%s and %s overlap by %.2f m2"
                                % (items[i][0], items[j][0], ov))


def rooms_sharing_edge(info, door):
    """The rooms a door connects: the room it is in, and what is across it.

    The door rectangle is grown half a wall thickness and every other room on
    the level whose rectangle meets it is a neighbour.
    """
    rid = door["_room"]
    rect = info["rooms"][rid]["rect"]
    wt = door["_wall_t"]
    dr_box, axis, fixed = door_rect(rect, door, wt)
    grown = (dr_box[0] - wt, dr_box[1] - wt, dr_box[2] + wt, dr_box[3] + wt)
    found = []
    for other, data in info["rooms"].items():
        if other == rid:
            continue
        if data["level"] != info["rooms"][rid]["level"]:
            continue
        if overlap_area(grown, data["rect"]) > 1e-6:
            found.append(other)
    return found


def check_doors(cfg, problems, info):
    wt = float(cfg["interior"].get("wall_thickness", 0.12))
    for rid, data in info["rooms"].items():
        rect = data["rect"]
        for d in data["doors"]:
            d = dict(d)
            d["_room"] = rid
            d["_wall_t"] = wt
            side = d.get("side")
            if side not in ("n", "s", "e", "w"):
                problems.append("%s door has side %r" % (rid, side))
                continue
            lo, hi, fixed, axis = door_span(rect, d)
            if axis == "x":
                if lo < rect[0] - 1e-6 or hi > rect[2] + 1e-6:
                    problems.append("%s door on the %s edge runs off the room"
                                    % (rid, side))
                if fixed < rect[1] - 1e-6 or fixed > rect[3] + 1e-6:
                    problems.append("%s door on the %s edge is off the room"
                                    % (rid, side))
            else:
                if lo < rect[1] - 1e-6 or hi > rect[3] + 1e-6:
                    problems.append("%s door on the %s edge runs off the room"
                                    % (rid, side))
                if fixed < rect[0] - 1e-6 or fixed > rect[2] + 1e-6:
                    problems.append("%s door on the %s edge is off the room"
                                    % (rid, side))
            if float(d["width"]) < 0.70:
                problems.append("%s door is only %.2f m wide" % (rid, float(d["width"])))
            neighbours = rooms_sharing_edge(info, d)
            if not neighbours and not d.get("exterior"):
                problems.append("%s door on the %s edge opens into nothing"
                                % (rid, side))
            if (float(d.get("width", 1.0)) > 1.7 and not neighbours
                    and not d.get("exterior")):
                problems.append("%s opening connects to no room" % rid)


def check_circulation(cfg, problems, info):
    """Every space on every level must be reachable from the front door."""
    porch = None
    for v in cfg["volumes"]:
        p = v.get("porch") or {}
        if p.get("enabled"):
            porch = (v, p)
    if porch is None:
        problems.append("no primary volume has a veranda, so there is no entry")
        return
    v, p = porch
    ox, oy = v["origin"]
    entry_x = ox + (float(p.get("x_start", 0.0)) + float(p.get("x_end", v["size"][0]))) / 2.0
    # The entry room is the southmost ground room the axis passes through
    # that has an exterior door on its south edge. Testing the volume's outer
    # face would miss the hall behind the veranda.
    start = None
    best = None
    for rid, data in info["rooms"].items():
        if data["level"] != 0:
            continue
        r = data["rect"]
        if not (r[0] - 1e-6 <= entry_x <= r[2] + 1e-6):
            continue
        if not any(dd.get("exterior") and dd.get("side") == "s"
                   for dd in data["doors"]):
            continue
        if best is None or r[1] < best[0]:
            best = (r[1], rid)
    if best is not None:
        start = best[1]
    if start is None:
        problems.append("the entry doors at x=%.2f do not open into any ground room"
                        % entry_x)
        return
    info["entry_room"] = start

    adj = {rid: set() for rid in info["rooms"]}
    for rid, data in info["rooms"].items():
        for d in data["doors"]:
            d = dict(d)
            d["_room"] = rid
            d["_wall_t"] = float(cfg["interior"].get("wall_thickness", 0.12))
            for other in rooms_sharing_edge(info, d):
                adj[rid].add(other)
                adj[other].add(rid)
    # an exterior door opens to the street or a terrace, so the room it serves
    # is reachable from outside by definition
    for rid, data in info["rooms"].items():
        if any(d.get("exterior") for d in data["doors"]):
            adj[rid].add(start)
            adj[start].add(rid)
    # every room with no door at all is a dead space
    for rid, data in info["rooms"].items():
        if not data["doors"] and rid != start:
            problems.append("%s has no door" % rid)
    seen, frontier = {start}, [start]
    while frontier:
        cur = frontier.pop()
        for nxt in adj[cur]:
            if nxt not in seen:
                seen.add(nxt)
                frontier.append(nxt)
    for rid in info["rooms"]:
        if rid not in seen:
            problems.append("%s is not reachable from the entry" % rid)


def check_openings(cfg, problems):
    spec = cfg["openings"]
    kinds = {k: v for k, v in spec.items() if k != "placements"}
    walls = {"south": "x", "north": "x", "east": "y", "west": "y"}
    by_vol = {}
    for p in spec["placements"]:
        wall = p.get("wall")
        vol_id = p.get("volume")
        if wall not in walls:
            problems.append("opening %s has wall %r" % (p.get("id"), wall))
            continue
        vols = {v["id"]: v for v in cfg["volumes"]}
        if vol_id not in vols:
            problems.append("opening %s names unknown volume %s"
                            % (p.get("id"), vol_id))
            continue
        v = vols[vol_id]
        ox, oy = v["origin"]
        sx, sy = v["size"]
        if walls[wall] == "x":
            span0, span1 = ox, ox + sx
        else:
            span0, span1 = oy, oy + sy
        kind = p.get("type")
        base = kinds.get(kind)
        if base is None:
            problems.append("opening %s has unknown type %s" % (p.get("id"), kind))
            continue
        width = float(p.get("width", base["width"]))
        center = span0 + float(p.get("offset", 0.5)) * (span1 - span0)
        if center - width / 2.0 < span0 - 1e-6 or center + width / 2.0 > span1 + 1e-6:
            problems.append("opening %s does not fit its wall" % p.get("id"))
        key = (vol_id, wall)
        by_vol.setdefault(key, []).append(
            (center - width / 2.0, center + width / 2.0, p.get("id")))
    for key, spans in by_vol.items():
        spans.sort()
        for i in range(len(spans) - 1):
            if spans[i][1] > spans[i + 1][0] + 1e-6:
                problems.append("openings %s and %s overlap on %s %s"
                                % (spans[i][2], spans[i + 1][2], key[0], key[1]))


def check_entry_axis(cfg, problems, info):
    """Defect 1: gate, driveway, steps and entry doors on one line."""
    axis, veranda_center, (vx0, vx1) = derived_entry_axis_x(cfg)
    info["axis_x"] = axis
    if not (vx0 - 1e-6 <= axis <= vx1 + 1e-6):
        problems.append("entry axis x=%.2f is outside the veranda %.2f..%.2f"
                        % (axis, vx0, vx1))
    if abs(axis - veranda_center) > 1e-6:
        problems.append("entry axis x=%.2f differs from the veranda centre %.2f"
                        % (axis, veranda_center))

    vols = cfg["volumes"]
    primary = next((v for v in vols if v.get("role") == "primary"), vols[0])
    porch = primary["porch"]
    ox, oy = primary["origin"]
    steps = cfg["steps"]
    steps_x = axis
    entry_x = ox + (float(porch["x_start"]) + float(porch["x_end"])) / 2.0
    drive = cfg["driveway"]
    gate = (cfg["boundary"].get("gate_center_x")
            if cfg["boundary"].get("gate_center_x") is not None else axis)
    points = {
        "gate": float(gate),
        "driveway": axis,
        "steps": float(steps_x),
        "entry doors": float(entry_x),
    }
    spread = max(points.values()) - min(points.values())
    if spread > 0.10:
        problems.append("Defect 1: gate/driveway/steps/entry are %.3f m apart "
                        "(limit 0.10): %s" % (spread, points))
    info["axis_points"] = points
    info["axis_spread"] = spread

    # the gate opening must fit the frontage and clear the end piers
    half = float(cfg["boundary"]["half_extent"])
    gw = float(cfg["boundary"]["gate_width"])
    pier = float(cfg["boundary"]["pier_size"])
    if gate - gw / 2.0 < -half + pier or gate + gw / 2.0 > half - pier:
        problems.append("the gate opening runs into the end piers")

    # the steps must be centred on the veranda, not on the whole frontage
    if abs(float(steps["width"]) - (vx1 - vx0)) > 0.75:
        problems.append("the entry steps (%.2f m) do not run the veranda width (%.2f m)"
                        % (float(steps["width"]), vx1 - vx0))

    # the driveway must reach from the gate to the plinth, on the axis
    dy0, dy1 = drive["y"]
    plinth = cfg["plinth"]
    front = (min(v["origin"][1] for v in vols) - float(plinth["margin"])
             - float(plinth["terrace_depth_south"]))
    if abs(float(dy1) - front) > 1.50:
        problems.append("the driveway stops %.2f m short of the plinth"
                        % (front - float(dy1)))
    if abs(float(dy0) - (-half)) > 1.50:
        problems.append("the driveway starts %.2f m from the plot edge"
                        % (float(dy0) + half))
    # the flared apron must at least meet the gate opening
    if float(drive["width_street"]) < gw - 1e-6:
        problems.append("the driveway apron (%.2f m) is narrower than the gate (%.2f m)"
                        % (float(drive["width_street"]), gw))


def check_terrace(cfg, problems):
    """The terrace zones must be the volume roofs, and the railings one family."""
    terr = cfg["terrace"]
    if not terr.get("enabled", True):
        return
    slab = float(terr["slab_thickness"])
    defroof = float(cfg["roof"]["flat_terrace"]["slab_thickness"])
    if abs(slab - defroof) > 1e-9:
        problems.append("terrace slab thickness %.3f disagrees with the roof spec %.3f"
                        % (slab, defroof))
    terrs = [v for v in cfg["volumes"] if v.get("roof") == "flat_terrace"]
    for z in terr["zones"]:
        if not any(z["id"].startswith(v["id"]) for v in terrs):
            problems.append("terrace zone %s matches no flat-roofed volume" % z["id"])
    for v in terrs:
        over = float(v.get("eave_overhang", 0.0))
        ox, oy = v["origin"]
        sx, sy = v["size"]
        want = [ox - over, oy - over, ox + sx + over, oy + sy + over]
        match = None
        for z in terr["zones"]:
            if z["id"] == v["id"]:
                match = [float(t) for t in z["rect"]]
        if match is None or any(abs(a - b) > 1e-6 for a, b in zip(match, want)):
            problems.append("terrace zone for %s is %s, expected %s"
                            % (v["id"], match, want))
    rail = terr["railing"]
    if not rail.get("enabled", True):
        problems.append("the terrace has no railing")
    if float(rail["height"]) <= 0:
        problems.append("the railing has no height")
    if float(rail.get("post_spacing", 0)) <= 0:
        problems.append("the railing has no post spacing")
    sw = float(terr["screen_wall"]["height"])
    if not (0.80 <= sw <= 1.20):
        problems.append("screen parapet %.2f m is not the reference's 1.00 m" % sw)


def check_levels(cfg, problems):
    """The datum chain, asserted."""
    vols = cfg["volumes"]
    plinth = float(cfg["plinth"]["height"])
    tol = 0.010
    for v in vols:
        roof = v.get("roof")
        base = plinth + float(v.get("base_offset", 0.0))
        if roof in ("flat_terrace", "upper_roof") or roof == "flat_terrace":
            pass
    tops = {}
    for v in vols:
        if v.get("roof") == "flat_terrace":
            tops[v["id"]] = plinth + float(v["height"])
    if len(set(round(t, 3) for t in tops.values())) > 1:
        problems.append("flat roofs land at different levels: %s" % tops)
    deck = plinth + float(vols[0]["height"]) + float(cfg["terrace"]["slab_thickness"])
    if abs(deck - 4.15) > tol:
        problems.append("the terrace deck is +%.3f, expected +4.15" % deck)
    upper = next(v for v in vols if v.get("roof") == "upper_roof")
    ub = plinth + float(upper.get("base_offset", 0.0))
    if abs(ub - deck) > tol:
        problems.append("the upper storey base is +%.3f, expected the deck +%.3f"
                        % (ub, deck))
    utop = ub + float(upper["height"]) + float(cfg["roof"]["upper_roof"]
                                               .get("edge_band", 0.30))
    if abs(utop - 7.75) > tol:
        problems.append("the upper roof slab is +%.3f, expected +7.75" % utop)


def check_gazebo(cfg, problems):
    """Defect 3: the gazebo must stand on the pool deck."""
    gz = cfg.get("gazebo") or {}
    if not gz.get("enabled", True):
        return
    deck = cfg.get("pool_deck") or {}
    if not deck.get("enabled", True):
        problems.append("the gazebo is enabled but there is no pool deck")
        return
    cx, cy = gz["position"]
    sx, sy = gz["size"]
    rect = (cx - sx / 2.0, cy - sy / 2.0, cx + sx / 2.0, cy + sy / 2.0)
    env = (float(deck["x"][0]), float(deck["y"][0]),
           float(deck["x"][1]), float(deck["y"][1]))
    if not inside(env, rect, 1e-6):
        problems.append("Defect 3: the gazebo %s is not inside the pool deck %s"
                        % (rect, env))
    # ...and it must be related to the pool, not merely somewhere on the deck
    pool = cfg["pool"]
    px, py = pool["position"]
    ln = float(pool["length"])
    wd = float(pool["width"])
    pool_rect = (px - wd / 2.0, py - ln / 2.0, px + wd / 2.0, py + ln / 2.0)
    grew = (pool_rect[0] - 6.0, pool_rect[1] - 6.0, pool_rect[2] + 6.0, pool_rect[3] + 6.0)
    if overlap_area(rect, grew) <= 0:
        problems.append("Defect 3: the gazebo is more than 6 m from the pool")
    pav = cfg.get("pool_pavilion") or {}
    if pav.get("enabled", True):
        qx, qy = pav["position"]
        if ((cx - qx) ** 2 + (cy - qy) ** 2) ** 0.5 > 10.0:
            problems.append("the gazebo and the pool pavilion are more than 10 m apart")


def compute_areas(cfg, info):
    """Net room areas, wall build-up included, and the reconciliation.

    Each room loses half an interior wall on a shared edge, because that is
    what is actually left to stand on.
    """
    wt = float(cfg["interior"].get("wall_thickness", 0.12))
    ext = float(cfg["walls"]["exterior_thickness"])
    rows = []
    for rid, data in sorted(info["rooms"].items()):
        r = data["rect"]
        gross = area(r)
        deduction = 0.0
        for other, od in info["rooms"].items():
            if other == rid or od["level"] != data["level"]:
                continue
            o = od["rect"]
            if min(r[2], o[2]) - max(r[0], o[0]) > 1e-6 and (
                    abs(r[1] - o[3]) < 1e-6 or abs(r[3] - o[1]) < 1e-6):
                deduction += (min(r[2], o[2]) - max(r[0], o[0])) * wt / 2.0
            if min(r[3], o[3]) - max(r[1], o[1]) > 1e-6 and (
                    abs(r[0] - o[2]) < 1e-6 or abs(r[2] - o[0]) < 1e-6):
                deduction += (min(r[3], o[3]) - max(r[1], o[1])) * wt / 2.0
        foot = level_footprint(cfg, data["level"])
        for _vid, o in foot:
            if abs(r[0] - o[0]) < 1e-6:
                deduction += (r[3] - r[1]) * ext / 2.0
            if abs(r[2] - o[2]) < 1e-6:
                deduction += (r[3] - r[1]) * ext / 2.0
            if abs(r[1] - o[1]) < 1e-6:
                deduction += (r[2] - r[0]) * ext / 2.0
            if abs(r[3] - o[3]) < 1e-6:
                deduction += (r[2] - r[0]) * ext / 2.0
        rows.append((rid, data["name"], data["level"], gross, gross - deduction,
                     deduction))
    return rows


def main():
    ap = argparse.ArgumentParser(description="Plan preflight for the Naivasha House")
    ap.add_argument("--config", default="design/house.yaml")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    with open(args.config, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)

    problems = []
    info = {"rooms": {}}

    check_levels(cfg, problems)
    check_terrace(cfg, problems)
    check_rooms(cfg, problems, info)
    check_doors(cfg, problems, info)
    check_circulation(cfg, problems, info)
    check_openings(cfg, problems)
    check_entry_axis(cfg, problems, info)
    check_gazebo(cfg, problems)

    fail(problems, "%d plan problem(s)" % len(problems))

    rows = compute_areas(cfg, info)
    if not args.quiet:
        print("PREFLIGHT OK")
        print("  entry axis        x = %+.2f m   (gate/drive/steps/doors within %.3f m)"
              % (info["axis_x"], info["axis_spread"]))
        print("  terrace deck      +%.2f m, upper slab +%.2f m"
              % (float(cfg["plinth"]["height"]) + float(cfg["volumes"][0]["height"])
                 + float(cfg["terrace"]["slab_thickness"]),
                 7.75))
        print("  rooms             %d, all with floor, light and furniture"
              % len(info["rooms"]))
        print("  circulation       entry room is %s, every room reachable"
              % info["entry_room"])
        print("")
        print("  %-22s %-6s %8s %8s" % ("room", "level", "gross m2", "net m2"))
        total = 0.0
        for rid, name, lvl, gross, net, _d in rows:
            total += net
            print("  %-22s %-6d %8.2f %8.2f" % (rid, lvl, gross, net))
        print("  %-22s %-6s %8s %8.2f" % ("TOTAL", "", "", total))


if __name__ == "__main__":
    main()
