# Naivasha House - inferences, their basis, and their confidence

Every number in design/house.yaml is either read off the reference frames or
stated by the client. This file records which is which, what the basis was, and
how much to trust it. Confidence is High (read directly and corroborated across
frames), Medium (read from one frame or scaled), or Low (inferred to make the
model buildable).

## Design read

A contemporary Kenyan staycation villa for a design-aware short-let audience,
with a calm, restrained, band-driven language - warm neutral masses, dark metal
lines, one blue accent from water - leaning toward a horizontal-band modernism
(deep eaves, slab edges, screen parapets) rather than ornament.

## Dials

| Dial | Value | Meaning |
|---|---|---|
| MASSING_VARIANCE | 6 | the reference is a controlled staggered L, not a sculpture |
| DETAIL_DENSITY | 9 exterior / 8 interior | 1:1 means real fascias, capitals, lintels, joinery |
| MATERIAL_RESTRAINT | 8 | a narrow palette is the design; nothing competes |
| BAND_STRENGTH | 10 | the horizontal shadow lines are the most recognisable feature |
| FIDELITY | 10 | 1:1 in both senses: scale and element-for-element |

## Scale anchor

The reference video is 1080p and carries no dimension of any kind. Everything is
scaled against the door height, assumed at **2.10 m** - a Kenyan standard door.
That single assumption propagates through the whole model, so if the real door is
2.05 m every dimension shifts by about 2.4 percent.

## Read directly off the frames (High confidence)

| Fact | Basis |
|---|---|
| Plan is a staggered L, not a rectangle | Aerial 3/4 and property overview frames both show the tall element south and the long low range running north-east |
| The tall block is two storeys with a flat railed terrace | Aerial and front elevation both show a set-back upper storey standing on a walkable roof |
| The terrace edge is a 1.00 m solid white screen wall with a railing on top | The front elevation at high zoom; the white screen dominates the upper facade |
| The roof over the set-back upper storey is a WHITE triangular gable facing the street | Front elevation, unambiguous; ridge runs N-S |
| The dark metal sheet is a canopy on posts over an open terrace, not an enclosed wing | Frames 05/06 and the aerial; an earlier pass read it as a wing roof and was wrong in kind |
| The frontage is a low stone kerb with wire-mesh panels between piers and a slatted sliding gate | Frame 09 side entrance and the street views |
| The veranda is a deep recessed porch under the first floor, on two chunky stone piers with grey concrete capitals | Frame 08 front full and the detail frames |
| The outdoor fireplace is a stone breast with a projecting lintel, a terracotta brick firebox and a stone hearth | Frame d04 porch fireplace, clear |
| There is an external black steel spiral stair on the west flank | Frame d01, clear |
| The pool has a stone-faced waterfall wall with spouts at one end | Frame 04 pool waterfall, clear |
| The poolside structures are a charcoal post frame with open timber slats | Frames 02, 03, d10; they are pergolas, not solid-roofed pavilions |
| The site is hedged on the three closed sides | Aerial and property overview |

## Scaled from the frames (Medium confidence)

| Value | Basis | Confidence |
|---|---|---|
| Main block 10.00 x 10.00 m | Scaled from the front elevation against the 2.10 m door and the entry step run | Medium |
| Wing 11.20 x 12.00 m | Scaled from the aerial against the block | Medium |
| Structural roof at +3.85, terrace deck at +4.15 | Scaled from the front elevation, floor to slab | Medium |
| Upper storey 8.00 x 5.00 m, upper roof slab at +7.75 | Scaled from the front elevation; the depth is the part not over the living void | Medium |
| Gable pitch 24 degrees | Measured off the front elevation | Medium |
| Railing 0.95 m on a 1.00 m screen wall | Measured off the front elevation and the detail frames | Medium |
| Pool 11.0 x 4.0 m | Scaled from the aerial against the wing | Medium |
| Openings: 1.40 x 1.50 windows, 2.60 x 2.40 sliders, 1.90 x 2.35 entry doors | Scaled from the elevations; the rhythm matches, the individual sizes are indicative | Medium |

## Inferred to make the model buildable (Low confidence)

| Inference | Why |
|---|---|
| **Plot is a 45 m square, 0.50 acre** | The client specified half an acre; the video overlay states a quarter acre. The larger figure is modelled, as instructed. This affects the site plan only. |
| **The upper storey covers only y <= 2.00, leaving the living room double height** | The reference shows a double-height main volume with a clerestory band. Making the upper floor cover only the entrance band is the arrangement that produces both a double-height volume and a railed terrace ring. |
| **Room layout, areas and circulation** | No floor plan exists in the source. The programme is a 3-bed all-ensuite staycation villa, so the plan is designed to that brief: the block holds the entry hall and the double-height living room, the wing holds the day rooms and the three ensuite bedroom suites off two corridors, and the upper storey holds the master suite. |
| **Interior finishes** | Not visible in the source. Neutral palette, no new accent, consistent with the exterior. |
| **Roof construction, falls and drainage** | Not visible. Not modelled; noted as an annotation only. |
| **Site levels** | Not visible. The plot is modelled flat at Z = 0.00 with the house on a 0.45 m plinth. |

## Deliberate departures from the previous pass

The owner rejected the previous model on five counts. Each is addressed in the
model, not only in the prose:

1. **The gate was at the corner.** The gate centre is no longer an authored
   value. It is derived from the centre of the veranda, and the driveway, the
   entry steps and the entry doors all read the same number, so they cannot
   drift apart. scripts/preflight.py asserts the four are collinear to within
   0.10 m and fails the build otherwise.
2. **The balconies did not match.** The two roof decks land on one level, and
   the terrace slab, screen wall and railing are generated from the single
   union outline of those decks. There is one parapet height and one railing
   family by construction, not by care.
3. **The gazebo was poorly placed.** The gazebo stands on the pool deck,
   inside the deck's paving envelope and within 6 m of the pool, beside the
   pavilion. The lawn is clear.
4. **The interior would have been worse.** The interior is now a first-class
   deliverable: 20 rooms, each with a name, a net area, a door, a light source,
   a floor finish and a furniture layout; circulation is continuous from the
   street door to every room; the areas are scheduled and reconcile with the
   geometry.
5. **1:1, one-shot, everything.** Units are metres at scene scale 1.0, and
   every dimensional assertion in the brief is checked by scripts/preflight.py
   before the model is built.

## Known residual uncertainty

The window and door rhythm matches the facade, but individual opening sizes and
positions are indicative. Any dimension to be used for construction must be
confirmed on site. If only one measurement is taken, take the overall footprint
envelope; if a second, the level of the top of the terrace slab. The model is
fully parametric, so locking either takes minutes.

