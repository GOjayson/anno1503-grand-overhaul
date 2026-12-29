# Venetian foundations near the island boundary

**Food Overhaul off, offline investigation.** Before Phase 1, the
game's placement preview could accept a paid marker where the completed
bank would have no land connection or no room for its underwater slope.
The measurements below used private copies of two Add-On saves whose
`WARETYPE` matched the off profile. All proposed layouts stayed in memory.
There was no game launch, save write or navigation test in this investigation.

| Private input | SHA-256 |
|---|---|
| Paid six-survey layout | `30c0591e7bdd07167d88d44fe032bb619f80f2ecee2e11bace7dbff77b516972` |
| Survey coast before placement | `253bb6a44002d01f25feba4e007d2b9673e572b0db8e8d8e3f15df9e25e12e73` |

## What happened to the six surveys

The test island starts at world coordinates (536, 240) and measures
256×256. All coordinates below are island-local. Increasing Y goes south.

| Layout | Upper-left X of each survey | Upper-left Y of each survey | Result |
|---|---|---|---|
| Paid 12×8 | 104, 108, 112 | 247, 251 | Rejected at the terrain boundary |
| Proposed 8×12 | 106, 110 | 239, 243, 247 | Passed the district and city checks in memory |

The last row of the paid layout ends at vertex 255. No stored surface
remains past it for the wall or the slope. The layout also straddles the
level strip at tile row 251. Only ten consecutive tiles there, X 105–114,
are level at 48. A twelve-tile bank cannot connect along that strip.
None of the four outside edges has a full level connection.

The narrower layout keeps all six surveys on the water side. Its southern
edge touches eight level tiles and its walls face north, east and west.
For this comparison only, the in-memory copy omitted the six survey records
before calling `_city_access` and `build_district` with the proposed anchors.
This tests geometry and occupancy. A player would still have to place the
new layout. Never move a paid survey automatically.

## What the boundary protects

[The island codec](../src/anno1503_overhaul/world_island_rotation.py)
distinguishes vertices from cells. An ordinary saved island stores W×H
height values. A cell needs four adjacent vertices. The rotation code
reconstructs an extra padded row and column in memory. Treating those
as persistent construction space would rely on data omitted by the save.

[The shore converter](../src/anno1503_overhaul/culture_buildings/reclamation.py)
raises deck vertices to 48. At distances one, two and three it raises
lower vertices to 32, 16 and 8. Each raised vertex affects four cells.
With a four-cell margin the outermost vertex can stay unchanged.
For a deck at (x, y) of size w×h, the four available margins are
`x`, `y`, `W − 1 − (x + w)` and `H − 1 − (y + h)`.
For example, the off-profile survey coast at (110, 235) accepted a 4×16
bank in memory. The final southward vertices were 48, 32, 16, 8, 0 at
Y 251–255. A fifth row of surveys would consume the entire slope.

## Possible improvement within the existing grid

On the survey coast save, a geometric scan of all 20 islands examined
straight four-tile-wide banks in all four orientations. Each candidate
had a full level approach, a depth divisible by four, at least one cell
entirely below 32, no level or elevated land under the deck and at least
one spare cell on each side. Different lengths at the same origin count
separately. Ownership, buildings and ships were excluded from this scan.

| Geometric check | Candidate layouts |
|---|---:|
| Four or more spare cells on every side | 12,104 |
| One to three spare cells at the seaward end | 1,240 |
| Of those, exactly three spare cells | 388 |
| Of those 388, passed the shorter slope check | 128 |
| Short of four cells on the landward or lateral sides | 0 |

For the shorter slope check, the last stored row or column stayed
unchanged. Only the seaward minimum of 8 at distance three was omitted.
A deep-water cross section can then drop from 48 to 32 to 16 to 0.
Every affected cell had to keep a corner range of at most 16 and no
additional level land or cliff could appear outside the deck. A geometric
pass still needs the ordinary checks. For example, an alternative 4×16
site at (114, 236) encountered object 1302 at (119, 236).

Try this only on a single rectangular bank first. Keep the existing
profile whenever it fits. Preserve the landward approach, all outer
vertices, ownership, production, resources and wall checks. If a landward
edge is ever tight, skip only heights already high enough and reject any
required change to an outer vertex. Bound every read before looking up
corners. [Canal dredging](../src/anno1503_overhaul/culture_buildings/district.py)
uses its own three-tile approaches and can affect cells beyond them.
Keep its four-cell guard until those bounds are tested independently.
Check both orientations of each axis, ships, roads, deliveries and a
second save/reload before offering the shorter slope in play.

## Beyond the stored island

The present converter has no supported way to extend an occupied island
into open ocean. Its 256-cell cap also appears in the
[world preview checks](../src/anno1503_overhaul/world_options_snapshot.py),
which enforce eight-cell position alignment, world bounds and spacing.
These are reviewed tooling limits. They do not establish an engine maximum.

Increasing the header alone would leave incomplete height, texture,
fertility and object sectors. Expansion west or north also shifts local
coordinates. [City ownership](../src/anno1503_overhaul/culture_buildings/foundation.py)
uses local 8×8 masks while city locations and ship positions use world
coordinates. Discovery, resources, town references and island events
would all need verification. The example island already uses 64 sectors
each for `HEIGHT`, `GFXID`, `GELAENDE` and `PROD2`.

A lower-risk experiment would start a new map with an unoccupied,
smaller island inside a larger supported template. Reserve a submerged
border before placing cities. Verify ownership reaches the new water,
terrain survives reload and ships route around the resulting coastline
before considering any migration of an existing city.
