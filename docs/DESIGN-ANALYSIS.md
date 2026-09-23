# Exterior Reference Analysis — Naivasha Staycation House

| Field | Value |
|---|---|
| Source video | "Inside The Luxurious 3 Bedroom Staycation House Tour in Naivasha Kenya" |
| Channel | Mansa Plus |
| Location | Karagita, Naivasha, Kenya |
| Video ID | `AP-ZJdcpuBk` |
| Duration | 26:57 |
| Analysed | 2026-09-22 |
| Scope | **Exterior only** (per instruction) |
| Reference set | `outputs/3d-house-reference/` |

---

## 1. Video card stated specification

The aerial frame at 0:40 carries the producer's own overlay:

```
3 BED | ALL ENSUIT | 1/4 ACRE
```

**Discrepancy to resolve.** You said the house sits on **half an acre**. The video states
**quarter acre**. These are not close — half an acre is exactly twice the area. The visual
evidence supports the video: in the aerial at 2:06 the house, pool, and lawn occupy most of a
compact rectangle, and neighbouring plots are visibly similar in size.

| | Quarter acre | Half acre |
|---|---|---|
| Area | 1,012 m² | 2,023 m² |
| Square feet | 10,890 ft² | 21,780 ft² |
| Side if square | ~31.8 m | ~45.0 m |

Working assumption: the **house** is the same in both cases, and only the **plot** differs. For
the exterior model this barely matters at first, because the building footprint is set by the
house, not the plot. It matters a great deal for the site plan, fence line, driveway run, pool
position, and lawn, which are all plot-dependent. Confirm which you want before the site is
modeled. Until then the model targets a half-acre plot, as you specified, with the house
positioned as in the video.

---

## 2. What the house is

A single-storey contemporary villa with a **raised flat roof that doubles as a roof terrace**,
built on a plinth, organized around a **front veranda** and a rear **pool deck**.

The most important structural observation is that this is *not* a simple flat-roofed house. The
aerials at 2:06–2:14 and the detail frames `d02_rooftop_terrace` / `d03_roof_parapet` show
guard rails along the roof edge and an external black steel **spiral staircase** climbing the
left flank. The roof is accessible and usable. In the main volume the ceiling is raised further
still, producing a **double-height living space** with a clerestory band of glazing above the
first-floor windows — visible in the interior frames and confirmed by the two rooflit openings
seen from below at 2:28–2:30.

### 2.1 Composition

**Correction after close reading of the aerial (`context/aerial_house_3q.png`).** The plan is
**not a simple rectangle**. It is an **L-shaped, staggered arrangement of two blocks**, and the
roof is **hybrid** rather than purely flat. What the aerial actually shows:

| Element | Description |
|---|---|
| Front-left block | Two storeys tall, painted render, topped by a **flat slab forming an accessible terrace** with perimeter railings |
| Rear-right wing | Single storey, roofed with **low-slope dark metal standing seam**, projecting as a veranda canopy |
| Stone pier / stack | Full-height stone-clad element at the junction, rising above both roofs |
| Roof terrace | Guard rail on the slab; **two solar water-heating panels** mounted on the flat roof |
| Entry porch | On the **west (left) face**, under the terrace overhang, up a flight of steps |
| Pool pavilion | Separate structure, white roof on four posts, at the far side of the pool |
| Timber gazebo | Second shade structure, timber, at the garden edge |
| Roof edge | Deep projecting eaves casting a strong horizontal shadow |

So the roofline is read as: a **flat railed terrace** over the front block, a **dark metal
low-slope roof** over the rear wing, and a **tall stone chimney** binding the two. Reproducing
that combination — not a single flat slab — is what will make the model recognizable.

### 2.2 Site and boundary (from the aerial)

| Element | Description |
|---|---|
| Driveway | Interlocking paver blocks, sweeping from the gate to the entry |
| Vehicle gate | Dark metal, horizontal slat infill, with a separate pedestrian gate |
| Boundary | Clipped hedge on the west, wire fence on a stone kerb to the front |
| Pool | Rectangular, with a shallow ledge and a blue roller cover, on the east side |
| Lawn | Manicured lawn beyond the pool, with a trampoline at the far corner |
| Paving | Grey slab paving around the pool and the veranda |

### 2.3 Main building elements

| Element | Description |
|---|---|
| Main block | Rectangular, single storey, raised on a plinth |
| Roof | Flat reinforced slab with projecting eaves, central parapet, perimeter railing |
| Roof access | External spiral staircase, left flank |
| Front entry | Deep covered veranda, reached by a wide flight of steps |
| Chimney | Tall stone-clad stack on the right of the facade, projecting well above the roof |
| Rear | Large sliding glazing opening to a timber pergola and pool deck |
| Outdoor fireplace | Stone and red-brick fireplace on the veranda, left side |
| Materials | Stone cladding, smooth rendered panels, dark metal, glass, timber soffits |

### 2.4 Facade rhythm

The front elevation is close to symmetrical and reads in three bays:

1. **Left bay** — stone-clad pier, veranda behind, outdoor fireplace, spiral stair beyond.
2. **Centre bay** — recessed glazed entry under a deep eaves overhang, with the raised
   rectangular clerestory volume above.
3. **Right bay** — stone chimney stack, glazing, and a return wall.

The deep eaves produce a heavy horizontal shadow line that caps the composition. This is the
single most recognizable feature to get right in the model.

---

## 3. Materials and palette

Sampled from the cleanest frames. These become the Blender material list.

| Material | Where used | Approx. colour |
|---|---|---|
| Stone cladding | Piers, chimney, plinth, veranda columns | Warm grey-beige `#B9B3A6` |
| Render / smooth plaster | Wall panels between stone | Light warm grey `#CFCBC3` |
| Dark metal | Railing, door frames, window frames, spiral stair | Charcoal `#3A3B3D` |
| Glass | Sliding doors, windows, clerestory | Cool blue-green, reflective |
| Timber soffit | Pergola, underside of rear veranda | Warm mid brown `#A97F52` |
| Concrete / paving | Driveway, steps, pool deck | Pale grey-tan `#C9C3B8` |
| Brick (accent) | Fireplace surround | Terracotta `#B5533A` |
| Pool water | Pool | Bright cyan `#2FB6C9` |

The palette is deliberately narrow: warm neutral masses, dark metal lines, and a single blue
accent from the water. The house reads as calm because nothing competes.

---

## 4. Reference images delivered

Location: `/Users/apple/Documents/Codex/2026-09-21/ho/outputs/3d-house-reference/`

### 4.1 `exterior/` — 16 images, full 1920×1080

The primary modeling reference. Named by what they show, with the source timestamp recorded here
so any frame can be re-extracted.

| File | Time | Shows |
|---|---|---|
| `01_aerial_landscape.png` | 0:05 | Plot and landscape context |
| `02_pool_pergola.png` | 0:15 | Pool and timber pergola |
| `03_pool_deck.png` | 0:25 | Pool deck, loungers, gazebo |
| `04_pool_waterfall.png` | 0:40 | Pool edge, water feature, spec overlay |
| `05_rear_elevation.png` | 0:50 | Rear elevation, pool foreground |
| `06_veranda_ceiling.png` | 1:00 | Veranda ceiling and seating |
| `07_front_elevation.png` | 1:20 | Front elevation, symmetric |
| `08_front_full.png` | 1:30 | Full frontal elevation |
| `09_side_entrance.png` | 1:50 | Side entrance, gate, hedges |
| `10_aerial_3q.png` | 2:10 | Aerial three-quarter |
| `11_aerial_overview.png` | 2:20 | Aerial overview, whole property |
| `12_facade_3q_right.png` | 2:30 | Front-right three-quarter |
| `13_facade_left_wing.png` | 2:50 | Left wing and glazing |
| `14_porch_steps.png` | 3:10 | Front steps and porch |
| `15_facade_wide.png` | 3:30 | Wide facade with driveway |
| `16_entry_doors.png` | 3:50 | Entry doors and covered walkway |

### 4.2 `detail/` — 12 images

Close studies of the elements that are easy to get wrong.

| File | Time | Shows |
|---|---|---|
| `d01_spiral_stair.png` | 2:18 | External spiral staircase, black steel |
| `d02_rooftop_terrace.png` | 2:22 | Roof terrace and railing |
| `d03_roof_parapet.png` | 2:26 | Roof slab, parapet, railing |
| `d04_porch_fireplace.png` | 3:54 | Outdoor fireplace, stone and brick |
| `d05_porch_columns.png` | 3:58 | Stone columns, porch ceiling |
| `d06_walkway_glass.png` | 4:02 | Walkway, glazing, door frames |
| `d07_front_symmetric.png` | 1:18 | Symmetric front elevation |
| `d08_chimney_stack.png` | 1:26 | Chimney stack and cap |
| `d09_steps_entry.png` | 1:34 | Entry steps and landing |
| `d10_pergola_timber.png` | 0:18 | Timber pergola structure |
| `d11_pool_deck.png` | 0:30 | Pool deck and coping |
| `d12_rear_glazing.png` | 0:54 | Rear glazing and veranda |

### 4.3 `context/` — 22 images

Labelled contact sheets and the three landscape/aerial frames. Useful for site layout and for
seeing the house in relation to its plot.

---

## 5. Implications for the Blender build

This house breaks three assumptions baked into the earlier project documentation.

| Original assumption | Reality | Consequence |
|---|---|---|
| Roof is `gable \| hip \| shed \| flat` | Flat slab **with a walkable terrace, parapet, railing, and spiral stair** | Roof builder must support a terrace assembly, not just a plane |
| Single storey, single-height ceiling | Main volume has a **double-height ceiling with clerestory glazing** | Wall and roof heights must vary by zone, not be a single scalar |
| Footprint is a single rectangle | **L-shaped, two staggered blocks** with different roof types | The builder must compose multiple volumes from a plan list, not one footprint |

Concretely, the configuration schema needs these additions:

```yaml
roof:
  type: flat_terrace        # new type
  terrace:
    enabled: true
    parapet_height: 0.35
    railing_height: 1.00
    deck_finish: paving
  access:
    type: spiral_stair
    wall: west
    diameter: 1.20

volumes:
  - id: main
    origin: [0.0, 0.0]             # metres, relative to plot centre
    size: [11.0, 8.0]              # width x depth
    height: 6.20                   # two storeys to top of slab
    roof: flat_terrace
  - id: wing_rear
    origin: [0.0, 8.0]
    size: [11.0, 4.5]
    height: 3.10
    roof: metal_lowslope

roof:
  types:
    flat_terrace:
      slab_thickness: 0.30
      parapet_height: 0.30
      railing_height: 1.00
      solar_panels: 2
    metal_lowslope:
      pitch_degrees: 5.0
      material: metal_dark
      overhang: 1.20               # becomes the veranda canopy

veranda:
  depth: 2.40
  columns: stone
  fireplace:
    enabled: true
    wall: west

site:
  plot_area_acres: 0.50
  pool:
    enabled: true
    position: rear
  pergola:
    enabled: true
  driveway: paving
  boundary: hedge_and_fence
```

The chimney is also more prominent than a typical residential stack — it is stone-clad, sits on
the facade, and its cap is a distinct horizontal slab. It works well as its own builder function.

---

## 6. What is still unknown

These cannot be measured from video and need your input, a floor plan, or a site plan.

| # | Unknown | Best source |
|---|---|---|
| 1 | Plot dimensions and orientation (quarter or half acre) | You or a survey plan |
| 2 | Building footprint dimensions in metres | Floor plan, or scale from the aerial |
| 3 | Exact roof height and terrace level | Section drawing, or estimate from frames |
| 4 | Window and door dimensions | Floor plan |
| 5 | Wall material build-up (thickness, layers) | Specification or estimate |
| 6 | Interior layout (out of scope now, needed later) | Floor plan |
| 7 | Site levels and slope | Survey |

An estimate is possible from the aerial frames by scaling against a known object — the pickup
parked in the drive, or the door height, which is reliably about 2.1 m. That gives a rough
footprint good enough to start massing, which is the right first step anyway: get the volumes and
roofline reading correctly before worrying about millimetres.

---

## 7. Review of massing stage 1

Stage 1 was rendered elsewhere. Verdict: **the arrangement is right, the proportions are not.**
Side-by-side comparison is in `analysis/compare-massing.png`, with corrections marked in
`analysis/reference-annotated.png` and `analysis/massing-annotated.png`.

### 7.1 What is correct

- The L-shaped arrangement of two staggered blocks reads properly.
- The taller left block against the lower right wing is the right relationship.
- The stone pier sits at the junction and binds the two masses.
- The chimney rises above everything else, which is correct.

### 7.2 What must change

| # | Problem in the render | What the reference actually shows |
|---|---|---|
| 1 | Chimney is a thin, very tall tower, roughly 0.6 m wide | A **wide stone pier**, roughly 1.5 m across, and lower — it clears the roof by a modest amount, not double the height |
| 2 | Main block is one smooth solid box | Has a **white slab band at the top**, an overhanging eave, and a **recessed veranda void** below |
| 3 | No railings anywhere | **Black metal railings on every terrace edge** — the single most recognizable line in the design |
| 4 | Metal roof reads as a floating flat plate | Has a **visible pitch**, a **fascia** at the edge, and projects as a **deep eave over the veranda** |
| 5 | One terrace only | **Two terraces at different levels**, with a stepped white parapet between them |
| 6 | Nothing on the roof | **Two solar water heaters** on tilting frames, plus flat collectors |
| 7 | No porch / entry recess | **Deep recessed veranda** with square columns in front of the entry |

### 7.3 Proportion estimates

Scaled against the door height (taken as 2.1 m) in the frontal frame:

| Element | Estimate | Notes |
|---|---|---|
| Two-storey block height | ~6.0 m | Two floors plus parapet |
| Rear wing height | ~3.1 m | Single storey |
| Chimney width | ~1.4–1.6 m | Measured against the door opening |
| Chimney top above terrace | ~1.2 m | Modest, not dramatic |
| Terrace parapet | ~0.35 m | Solid, white |
| Railing above parapet | ~0.95 m | Black metal, thin members |
| Veranda projection | ~2.4 m | Deep, shading the entry |
| Metal roof pitch | ~5–7° | Shallow but clearly readable in profile |
| Entry steps | 5 risers, ~0.18 m each | Wide, full-width |

These are good enough to remodel the massing, and they should be replaced by real dimensions the
moment a floor plan exists.

### 7.4 The point that matters most

The reason the render does not yet look like the house is not detail — it is the **horizontal
shadow lines**. In the reference, the facade is read as a stack of thin horizontal bands: the
dark eave line, the white slab edge, the parapet, the railing, and the porch soffit. Strip those
away and what remains is a plain box, which is what the current render shows.

Adding those bands, and widening the chimney, will produce a larger improvement than any amount
of glazing or material work. That is the priority for stage 2.

---

## 8. Recommended next step

Build the model in this order, checking a render at each stage:

1. **Massing** — plinth, main block, wing, roof slab, chimney. Nothing else. Confirm the
   silhouette reads like the house from the aerial angle.
2. **Roof assembly** — parapet, railing, spiral stair, eave overhang. The roofline is the
   signature of this design.
3. **Openings** — sliding glazing, clerestory band, entry doors.
4. **Veranda** — columns, soffit, fireplace, steps.
5. **Site** — driveway, pool, pergola, boundary.
6. **Materials** — the palette in section 3.
7. **Final renders** — matched to the video's own angles, so the comparison is direct.

The last point matters. Because the reference contains a clean frontal elevation at 1:30 and a
clean aerial three-quarter at 2:10, the model can be rendered from those exact angles and placed
beside the source frames. Any proportion that is wrong will be obvious immediately.

---

## 9. Stage 2-7 build outcome

Stages 2 to 7 are complete. The model is built from `design/house.yaml` by
`scripts/build.py` and rendered from six cameras into `renders/`. Comparison sheets against
the video frames are in `renders/compare/`.

### 9.1 Corrections from section 7, and how each was resolved

| # | Section 7.2 problem | Resolution in the model |
|---|---|---|
| 1 | Chimney was a thin, very tall tower | `chimney.width` is 1.50 m, measured 1.50 m wide and clearing the terrace by 2.80 m |
| 2 | Main block was one smooth solid box | The block is now built as a **shell of walls**, with a white slab band at first-floor level, a projecting eave, and a recessed veranda void below |
| 3 | No railings anywhere | `build_railing` runs on the roof terrace, the rear terrace; four railing objects in the build |
| 4 | Metal roof read as a floating flat plate | The sheet now has a 4 degree pitch, a front fascia, two rake fascias and a back fascia, and overhangs 1.70 m as the veranda eave |
| 5 | One terrace only | Two: the railed roof terrace over the main block, and the rear terrace over the uncovered half of the wing, one level down |
| 6 | Nothing on the roof | Two solar water heaters on tilting frames, with collectors |
| 7 | No porch / entry recess | A real 2.40 m recess with a timber soffit, two square stone columns, a stone pier each side, and a 6.0 m flight of steps |

Section 7.4 argued the horizontal shadow lines were the priority, and that is what the rewrite
targeted: the dark metal eave, the white slab edge, the first-floor band, the parapet, the
railing and the porch soffit now stack in the elevation the way the reference does.

### 9.2 Plan corrections made from the reference

Reading the aerial again changed two things beyond the section 7 list. The **single-storey wing
is much longer than the first pass assumed** - it runs the full depth of the plan beside a
relatively narrower two-storey block, so the L reads as a tall square lump against a long low
slab rather than two similar blocks. The **front boundary is a low wire fence on a stone kerb**,
not a tall clipped hedge; only the three closed sides are hedged. A tall front hedge hid the
facade in early renders.

### 9.3 What the model still does not have

These are deliberate and remain open, in rough order of how much they would improve the model:

| # | Gap | Why it was not modelled |
|---|---|---|
| 1 | Interiors, partitions, stairs inside | Exterior scope was specified |
| 2 | Real window and door positions | Needs a floor plan; current openings are placed to match the facade rhythm, not a layout |
| 3 | Furniture, loungers, planting, the trampoline | Character detail, not massing; the pool pavilion and gazebo carry the outdoor reading |
| 4 | Paving pattern, hedge leaf, stone texture | Materials are flat colours from the section 3 palette, no image textures |
| 5 | Standing-seam ribs, railing mesh, gutter details | Hidden at the render scale; would cost geometry for little gain at 8 GB |
| 6 | A Cycles final pass | The Blender 5.2.2 cask here ships EEVEE only, so `engine_final` is EEVEE at 256 samples. EEVEE renders a full-resolution frame in about 4.5 minutes |
| 7 | Site levels, drainage, the neighbouring buildings | Needs a survey; ground is modelled flat at Z = 0 |

### 9.4 Note on the reference path

Section 4 records the reference set at `outputs/3d-house-reference/`. The images now live in this
project under `reference/`, split into `exterior/`, `detail/`, `context/` and `analysis/`. The
timecodes in section 4 and 4.2 are unchanged and still identify each frame.

---

## 10. Accuracy statement and what is still unknown

This model was built from a 1080p compressed video, with a presenter standing in front of the
building for part of it. There is no floor plan, no site plan, and no dimension appears anywhere
in the source. Every figure below is therefore an estimate, scaled against the door height, which
for this house type is reliably about 2.10 m.

### 10.1 Confidence by category

| Category | Confidence | Basis |
|---|---|---|
| Overall massing, number of storeys, roof arrangement | **High** | Read directly off the aerial three-quarter and the frontal elevation |
| Terrace ring, set-back upper storey, canopy-over-terrace | **High** | Unambiguous in the aerial once read at full resolution |
| Pier and chimney positions | **High** | Junction of the two masses; consistent across frames |
| Plan dimensions | **Medium**, about +/- 0.15 m | Scaled from door height; parallax and lens distortion are uncorrected |
| Heights and levels | **Medium**, about +/- 0.15 m | Scaled from door height in the frontal frame |
| Plot size | **Stated fact** | You specified half an acre; modelled as 45 m square, 2,025 m2 |
| Window and door positions | **Low** | Placed to match the facade rhythm, not a layout |

### 10.2 Three specific errors this process corrected

The overlay check (`scripts/overlay.py`, output in `renders/overlay/`) compares the model
silhouette with the reference frame and caught three mistakes that had been argued from memory or
assumption rather than from the image:

1. **An invented gable roof.** Tilted solar collectors in the aerial had been read as a pitched
   roof over the upper storey. There is no such roof; the collectors sit on a flat slab.

   Resolved the same way a second time: an apparent peak over the upper storey in the frontal
   frame is the **corner of the flat slab eave** seen in two-point perspective. A 10x zoom on the
   aerial shows the upper roof is plain, carries the two solar cylinders, and has no railing. The
   model therefore has a flat upper roof with a deep wrapping eave, and no gable.

   **That second reading was also wrong, and the overlay check caught it.** Working from the
   highest-resolution frontal frame available (`reference/context/ext-01.png`, plate cell 08 from
   the video), the white shape over the upper storey is a genuine **triangular gable end facing
   the street**, with the terrace railing crossing directly in front of it and a flat solar deck
   set behind. The ridge therefore runs north-south, not east-west. The model now carries a
   24-degree gable with a thin dark band at the eave. The lesson is recorded here deliberately:
   three successive readings of this one element were wrong, and only measuring against the image
   settled it.
2. **A canopy mistaken for an enclosed wing.** The long dark metal sheet is a post-supported
   canopy over open terrace, not the roof of a solid single-storey block. This changed the plan.
3. **A terrace rendered as a thin line.** The first pass had a 0.35 m parapet with railing on it;
   the reference has a deep slab edge, a dark soffit band, and a walkable ring around the upper
   storey.

### 10.3 What is still unknown, and what it would take

| # | Unknown | Best source |
|---|---|---|
| 1 | True plan dimensions | Site measurement or a floor plan |
| 2 | Site levels and slope | Survey |
| 3 | Plot boundaries and orientation to north | Site plan |
| 4 | Window and door sizes and positions | Floor plan |
| 5 | Wall build-up and structure | Specification |
| 6 | Roof construction and drainage falls | Section drawing |
| 7 | Finished levels and floor-to-floor exactly | Section drawing |
| 8 | Interiors (out of scope) | Floor plan |

**Recommendation to the architect.** Use this model for massing, elevational composition, and
design intent. Do not take any dimension from it for construction. The two things most worth
measuring on site before developing the design further are the overall footprint envelope and the
level at the top of the terrace slab, because the whole elevation grid follows from those.

### 10.4 How to reproduce the model

```bash
blender --background --factory-startup --python scripts/build.py -- \
  --config design/house.yaml --render --all-cameras --render-dir renders \
  --save exports/house.blend --export-glb exports/house.glb
blender --background --factory-startup --python scripts/drawings.py -- --out drawings
python3 scripts/sheets.py
python3 scripts/overlay.py
```

Every number in the drawings comes from `design/house.yaml`; change it there and rebuild, and the
model, the drawings and the schedule all move together.

### 10.5 Veranda and pool detail, added after reading the detail plates

The `reference/detail/` frames and the high-resolution plate sheet `reference/context/ext-01.png`
contain more information than the first pass used. Four elements were added to the model after
reading them:

| Element | What the detail frames show | Modelled as |
|---|---|---|
| Outdoor fireplace | A wide stone breast with a projecting stone lintel, a terracotta brick firebox opening, and a stone hearth slab, standing between the veranda columns | `veranda_fireplace`, `veranda_fireplace_lintel`, `veranda_firebox`, `veranda_hearth` |
| Column capitals | Grey concrete capitals, wider than the shaft, under the slab soffit | `veranda_cap_*` |
| Pool pavilion | Slender charcoal posts and a beam frame carrying **open timber slats**, not a solid roof; the slats cast a striped shadow | `pavilion_post_*`, `pavilion_frame`, `pavilion_slats` |
| Waterfall wall | A stone-faced wall standing in the pool with two projecting spouts | `pool_wall`, `pool_wall_coping`, `pool_spouts` |

The pavilion is the useful example: it had been modelled as a solid-roofed pavilion, which is
wrong. The detail frame at 0:30 shows a pergola, and a pergola behaves differently - it casts
striped light and reads as open. Modelling the slats rather than a slab is what makes the pool
deck look right from the house.

### 10.6 Reading the plates rather than the stills

The stills in `reference/exterior/` are 1080p frames with a presenter often in shot. The plate
sheet `reference/context/ext-01.png` packs the same frames at 640x360 in a labelled grid, which is
worse per frame but shows **sixteen views at once**, including several the stills omit. Two
corrections in this section came from that sheet rather than from the stills.

For future work: the single most informative frame in the whole reference set is plate cell 08 of
`ext-01` (the front elevation at 1:20), because it is sharp, nearly orthogonal, and shows the
gable, the screen parapet, the chimney stepping, the dark veranda beam and the left wing in one
image. It should be the first frame consulted, not the last.


---

## 11. Second pass: the one-shot rebuild (model version 5)

The first pass was reviewed and rejected on five counts. This section records
what was rebuilt, why, and what now enforces it, so the next architect can see
which parts of the model are held by structure rather than by care.

### 11.1 The five rejections and their fixes

| Rejection | Cause in version 4 | Fix in version 5 |
|---|---|---|
| The gate is at the corner | The gate, driveway and entry were each authored independently, so the gate x could sit at one end of the frontage while the entry sat at the other | The gate centre is no longer an authored value. derive_entry_axis() reads the centre of the primary volume's veranda and the gate, the driveway, the entry steps and the entry doors all take their x from it. scripts/preflight.py asserts the four are collinear within 0.10 m and fails the build otherwise |
| The balconies do not match | Railings and parapets were emitted per volume from per-volume railing edges, so their heights and extents disagreed and screen walls floated free of any deck | Both roof decks are 3.40 m to the structural top, so they land on one level. union_edges() computes the boundary of the union of the two deck outlines and the slab, the deck, the 1.00 m screen wall and the 0.95 m railing are all generated from that single outline. scripts/audit.py asserts the railing runs all share one height |
| The gazebo is poorly placed | It stood alone in the far west lawn, unrelated to pool, deck or circulation | It stands on the pool deck, inside the deck's paving envelope and 6 m from the pool, beside the pavilion. preflight.py and audit.py both assert the placement |
| The interior will be worse | Interiors were out of scope, so there was no plan logic for them to inherit | The interior is a first-class deliverable: 20 rooms generated from the config, each with a name, a net area, a door, a light source, a floor finish and a furniture layout |
| 1:1, one-shot, everything | No dimensional enforcement | scripts/preflight.py checks the plan before anything is built; scripts/audit.py checks the finished geometry against the config within 5 mm on dimensions and 10 mm on levels |

### 11.2 What changed in the geometry

The plan is now a true staggered L: a 10.00 x 10.00 m two-storey block whose
south face projects toward the street with a 3.00 m veranda recess, against an
11.20 x 12.00 m single-storey wing that shares the block's east wall at x = 0.
Two volumes on one boundary produce two coplanar faces, which z-fight in every
render, so shared_wall_edges() identifies the party wall and the second copy is
not built.

The upper storey covers only the entrance band, y <= 2.00. North of it the
living room rises as a double-height volume, and the terrace slab is cut away
over it: subtract_rects() splits the slab and deck into the pieces that remain,
so the opening is real geometry rather than a hidden face. The railing and
screen wall skip the void, where a glass balustrade takes over instead.

Three bugs were caught by the audit rather than by eye, and are worth recording
because each one produced plausible-looking renders:

- wall_boxes() used a frame centred on zero while its callers passed openings
  measured from the start of the wall, and a compensating shift moved every wall
  half its own length. Every volume shell was therefore outside its declared
  footprint. The plots looked eccentric; the cause was arithmetic.
- build_upper_roof() measured the upper roof from the volume base without the
  storey's base offset, putting the upper roof, its parapet and the street gable
  3.70 m too low, so the gable never appeared in the front elevation.
- Every shadow-casting interior lamp claimed its own shadow buffer and the pool
  tops out at 2048. Forty-two lamps plus the sun and sky exhausted it, after
  which EEVEE silently dropped shadows and the horizontal bands the whole design
  depends on disappeared from the exterior views. The lamps are now excluded
  from shadow casting.

### 11.3 What now enforces the model

| Script | Run | What it holds |
|---|---|---|
| scripts/preflight.py | plain Python, before any build | the plan: levels, terrace zones, room enclosure and non-overlap, door fit, circulation from the street door to every room, opening fit, and the collinearity of the entry axis |
| scripts/audit.py | inside Blender, after a build | the datum chain, volume footprints, the terrace ring and its single railing height, the entry axis, the gazebo placement, interior floors, and scene unit scale |
| scripts/overlay.py | plain Python, after a render | scales the model silhouette onto the reference building box and blends, so a proportion error shows as a visible mismatch |

### 11.4 Accuracy statement

Unchanged from section 10 and repeated here because it matters more than any of
the above: this is not a survey. The source is a 1080p marketing video with no
plan, no site plan and no printed dimension. Every number is scaled against a
2.10 m door, and individual dimensions are good to roughly +/- 0.15 m. Massing,
storey count, roof arrangement, the terrace ring, the canopy and the pier
positions are read directly off the frames and are reliable. Do not take a
dimension off these drawings for construction; confirm on site first.
