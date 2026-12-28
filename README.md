# Test House - 3D Model Project

Parametric model of a three-bedroom all-ensuite villa in Karagita, Naivasha, Kenya,
built to be handed to an architect: measured drawings, a schedule, the interior
programme, the site, renders, and a mesh.

| Field | Value |
|---|---|
| Project | Test House |
| Root | Repository root (directory containing design/house.yaml) |
| Status | Exterior, interior, site, drawings and exports complete |
| Toolchain | Blender 5.2.2 (headless) + Python bpy |
| Machine | MacBook Air M1, 8 GB, macOS 15.7.1 |
| Source | YouTube video AP-ZJdcpuBk, Mansa Plus |

---

## What is delivered

| I want... | Look at |
|---|---|
| Measured drawings | drawings/ - elevations, roof plan, ground and upper plans, 1 m grid |
| A dimension schedule | drawings/schedule.txt, drawings/interior.json |
| The 3D model | exports/house.blend, exports/house.glb |
| Lit EEVEE renders | renders/ - exterior, pool, and interior cameras |
| Proof it matches the video | renders/overlay/, renders/compare/ |
| To walk round the model | Open [exports/house.glb](exports/house.glb) in a glTF viewer |
| To change the design | design/house.yaml |

---

## Looking at the model

Finder has no application registered for .glb, so double-clicking exports/house.glb
only reports that nothing can open it. The file is fine - it imports as 531 meshes
and 20,864 triangles - it just needs something to open it with. Two options:

1. **Blender.** Open exports/house.blend. All 37 cameras are in the scene and the
   full interior, furniture and lighting are there; press 0 in the viewport to
   look through the active camera.
2. **Any glTF viewer.** exports/house.glb is a standard glTF 2.0 binary.

## The house

A villa that reads as single storey from the drive: a tall two-storey block
projecting south toward the street against a long low single-storey wing that
shares the block's east wall. Both roofs land on one level, so the railed
terrace is a single continuous ring around the set-back upper storey. The dark
metal sheet is a canopy over the open terrace, not a roof over an enclosed wing.

| Element | Description |
|---|---|
| Main block | 10.00 x 10.00 m two-storey, roof used as a walkable terrace |
| Upper storey | 8.00 x 9.00 m envelope, including the double-height living room void |
| Single-storey wing | 11.20 x 12.00 m of day rooms and two ensuite bedroom suites |
| Terrace ring | one slab, one 1.00 m white screen wall, one 0.95 m railing family |
| Canopy | 4.40 x 5.40 m shallow-pitch metal sheet on slender posts |
| Stone pier | one wide stone-clad mass at the junction, with a cap |
| Outdoor fireplace | stone breast, projecting lintel, terracotta firebox, stone hearth |
| Veranda | 3.00 m deep recess on two chunky stone piers with concrete capitals |
| Street gable | white triangular gable facing the street over the upper storey |
| Solar | two horizontal cylinders with flat collectors on the wing terrace |
| Spiral stair | external, black, west flank, giving access to the terrace |

The facade reads as a stack of thin horizontal bands - dark eave, white slab
edge, dark soffit, parapet, railing, porch soffit. Those bands are the design.

Site: interlocking-paver driveway on the entry axis, dark slatted gate between
stone piers in a low wire fence, clipped hedge on the three closed sides,
11.0 x 4.0 m pool with white coping and a waterfall wall, a pool pavilion and a
timber gazebo both standing on the pool deck, manicured lawn.

---

## The interior

A 3-bed, all-ensuite staycation villa, 20 rooms, designed with the plan rather
than after it. The tall block holds the entry hall and a double-height living
room; the wing holds the day rooms and the two ensuite bedroom suites off two
corridors; the upper storey holds the master suite, which opens onto the terrace.

Every room has a name, a net area, a door, a light source, a floor finish and a
furniture layout. Circulation runs continuously from the gate through the entry
to every room, and scripts/preflight.py fails the build if any room is
unreachable or if two rooms overlap.

---

## How accurate this is

Not a 1:1 survey. Every dimension is an estimate scaled from the reference video
against a 2.10 m door. The reference is a compressed 1080p video frame with a
person standing in front of the building, and no floor plan, site plan or
dimension anywhere in the source.

- Overall massing, the number of storeys, the roof arrangement, the terrace ring,
  the canopy and the pier positions are read off the frames and are reliable.
- Individual dimensions are good to roughly +/- 0.15 m.
- The plot size is a stated fact rather than a measurement.

See docs/ASSUMPTIONS.md for every inference, its basis and its confidence.

---

## Regenerating

Run from the repository root with Blender on PATH and Python 3 with Pillow
(for sheets, overlays and comparisons). PyYAML is included in scripts/lib/vendor/.
The two transparent renders below supply the inputs for scripts/overlay.py;
renders/sil/ is ignored by Git.

    python3 scripts/preflight.py --config design/house.yaml
    blender --background --factory-startup --python scripts/build.py -- \
      --config design/house.yaml --render --all-cameras --render-dir renders \
      --save exports/house.blend --export-glb exports/house.glb \
      --schedule drawings/interior.json
    blender --background --factory-startup --python scripts/drawings.py -- \
      --config design/house.yaml --out drawings
    python3 scripts/sheets.py
    blender --background --factory-startup --python scripts/audit.py -- \
      --config design/house.yaml
    blender --background --factory-startup --python scripts/verify_export.py -- \
      --glb exports/house.glb --out exports/export-verification.json
    mkdir -p renders/sil
    for camera in front_elevation aerial_3q; do
      blender --background --factory-startup --python scripts/build.py -- \
        --config design/house.yaml --render --camera "$camera" --transparent \
        --hide-site --render-out "renders/sil/$camera.png"
    done
    python3 scripts/overlay.py
    python3 scripts/compare.py

Change a number in design/house.yaml, rebuild, and the model, the drawings, the
schedule and the renders all move together.

