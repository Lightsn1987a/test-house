# Naivasha House - model handover

**To:** architect
**From:** parametric model, built from the reference video and the client brief
**Subject:** complete villa model - exterior, interior, site, drawings, renders

---

## What this is

A parametric model of the house at **true 1:1 scale** - one metre in the model is
one metre in the building, scene unit scale 1.0, no factor. It carries the
exterior, the full interior, the site, the measured drawing set, the render set
and the exports, and every number lives in one file, design/house.yaml.

## What this is not

**It is not a survey and it is not dimensionally reliable for construction.**
The source is a 1080p marketing video with no floor plan, no site plan and no
printed dimension of any kind, and part of the facade is obscured by a presenter.
Every dimension is an estimate scaled against the door height, assumed 2.10 m.

| | |
|---|---|
| Expected accuracy of plan dimensions | about +/- 0.15 m |
| Expected accuracy of levels | about +/- 0.15 m |
| Elements below about 0.1 m | not modelled |
| Anything the video never shows | inferred, and recorded in docs/ASSUMPTIONS.md |

## The two measurements that matter most

If you measure only two things before developing this further, measure these,
because the whole elevation grid follows from them:

1. **The overall footprint envelope**, both directions.
2. **The level at the top of the terrace slab** - the datum the railing, the
   screen parapet, the gable and the upper storey all sit on.

Give me those two and the model locks to them in minutes, because it is fully
parametric: change a number, rebuild, and the model, drawings, schedule and
renders all move together.

## What the model now is

A staggered L. A 10.00 x 10.00 m two-storey block projects south toward the
street with a 3.00 m veranda recess; an 11.20 x 12.00 m single-storey wing
shares the block's east wall and runs north-east toward the pool. Both roofs land
at +4.15, so the terrace is a single continuous ring with one 1.00 m white screen
wall and one 0.95 m railing family. The upper storey covers the entrance band
only, leaving the living room double height through a real opening in the slab,
and carries the white street-facing gable.

The interior is a 3-bed, all-ensuite staycation villa: 20 rooms, each with a
name, a net area, a door, a light source, a floor finish and a furniture layout,
with circulation continuous from the gate to every room.

## What holds the model honest

Two scripts, both of which fail loudly rather than warn:

- **scripts/preflight.py** runs before anything is built and checks the plan
  itself: that the two roofs share one level, that rooms are enclosed and do not
  overlap, that every door fits the edge it declares, that every room is
  reachable from the street door, and that the gate, driveway, entry steps and
  entry doors are collinear within 0.10 m.
- **scripts/audit.py** runs inside Blender after a build and checks the finished
  geometry against the config within 5 mm on dimensions and 10 mm on levels: the
  datum chain, the volume footprints, the single railing height, the entry axis,
  the gazebo placement on the pool deck, and the scene unit scale.

Both caught real errors during this pass, including a wall builder that placed
every volume shell half a wall length outside its declared footprint and an upper
roof measured without its storey's base offset. Those are recorded in
docs/DESIGN-ANALYSIS.md section 11.2.

## Files

| File | What it is |
|---|---|
| design/house.yaml | the parametric definition - the single source of truth |
| scripts/build.py | the builder: reads the YAML, emits the whole model |
| scripts/preflight.py | plan validation, before the build |
| scripts/audit.py | dimensional audit, after the build |
| scripts/verify_export.py | re-imports the GLB and checks every manifest element is present |
| scripts/drawings.py | orthographic elevations, the two plans, the schedule |
| drawings/sheet_ortho_*.png | dimensioned sheets with a 1 m grid |
| drawings/schedule.txt | the schedule of levels, elements, site and rooms |
| exports/house.blend | editable Blender model, all cameras |
| exports/house.glb | portable mesh for any viewer or CAD import |
| renders/ | lit EEVEE renders: exterior, pool and interior cameras |
| renders/overlay/ | model blended over the reference frames |
| renders/compare/ | model beside the video frame, same view |
| docs/ASSUMPTIONS.md | every inference, its basis and its confidence |
| docs/DESIGN-ANALYSIS.md | the full analysis, including section 11 on this pass |

## Regenerating

    python3 scripts/preflight.py --config design/house.yaml
    blender --background --factory-startup --python scripts/build.py -- \
      --config design/house.yaml --render --all-cameras --render-dir renders \
      --save exports/house.blend --export-glb exports/house.glb \
      --schedule drawings/interior.json
    blender --background --factory-startup --python scripts/drawings.py -- \
      --config design/house.yaml --out drawings
    blender --background --factory-startup --python scripts/audit.py -- \
      --config design/house.yaml
    blender --background --factory-startup --python scripts/verify_export.py -- \
      --glb exports/house.glb --out exports/export-verification.json
    python3 scripts/overlay.py
    python3 scripts/compare.py

The site materials are fetched from BlenderKit; without them the build still runs
and falls back to the flat palette colours, so the pipeline is never blocked.

