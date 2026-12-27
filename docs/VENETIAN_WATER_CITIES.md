# Venetian water cities

**Research only.** Existing Culture Buildings piers and bridge sections
remain decorative. The first proposed prototype is a pedestrian quay
connected to an owned shore. A buildable platform needs a separate test.

## What the original town does

The [Mercoli template](../legacy/world_settings/developer/source/engine_resume/ai_food/experiment_runtime/world_catalogue.h#L447)
uses an 80×80 height grid. The [audit](../tools/check_venetian_water.py)
verified the template and all three building archives with Food Overhaul
off and on. It decoded 600 production records, counted three repeated
anchors once each and compared every rotated footprint with the height
vertices around all its tiles.

| Mercoli building group | Distinct plots | Entirely at height 48 | Touching lower terrain |
|---|---:|---:|---:|
| Residential type, including the two shoemaker models | 46 | 46 | 0 |
| Cobblestone street | 182 | 182 | 0 |
| Market stall | 14 | 14 | 0 |
| Pier | 251 | 50 | 201 |

No other building occupies a pier tile. Twenty-two street tiles share
28 edges with piers. Only **one** pier has all four vertices below 48.
Mercoli provides a precedent for quays around flat ground. Adjacency alone
cannot establish whether shoppers or carts cross those edges.

## Why an ordinary façade swap is insufficient

- The game help in `Help/Holzpier.htm` describes pedestrian travel over
  wooden piers. `Help/Steinbruecke.htm` describes cart traffic over river
  bridges. Open-water crossings and cart service on piers need live tests.
- Player piers 2509 and 2529 and Venetian piers 3974 and 3996 are 1×1
  `PIER` models with clear walk and ownership masks. The two player entries
  use surface flags `0x4087` and a model offset of −1.35. The Venetian
  entries use `0x2087` and zero offset. Pieces 3981 and 3988 also obstruct
  some walk subcells.
- The [native replay](../tests/test_culture_water_research.py) on both
  reviewed AnnoWelt hosts observed a dedicated height decision at RVA
  `0x3D208`. For 2509 and 2529, a corner below 48 caused the command
  height to become 48. IDs 3974 and 3996 went to other height logic.
  This is a command field. It does not show a change to the island terrain.
- Road processing at RVA `0x3E2EC` normalized test IDs 2501, 2520 and
  2521 to 2500, and 2529 to 2509. IDs 3964 and 3996 stayed unchanged in
  this step. Cobblestone 2500 uses a type 5 model, while Venetian paving
  3964 uses type 2. A new road needs tests of its corners, slopes and
  automatic joins.

## Proposed test order

1. Compare stock piers against a separate Venetian stone quay using 3996
   artwork. Check the deck height at all rotations, pedestrian travel,
   cart routes, removal and reload. Keep decorative and paid tiles separate.
2. Try a shore-connected 4×4 block in owned shallows. Reserve a 3×3 home,
   a 1×1 stall and connected roads. First determine whether the engine can
   store a foundation independently of a building. If it cannot, evaluate
   flat reclaimed ground with quay edges or a combined structure that
   restores paid tiles when demolished. Reject removal under occupied plots.
3. Before expanding, verify shopping, upgrades, fires, island ownership,
   ship navigation, save and restart on both Food profiles. Test synchronized
   placement and demolition separately in multiplayer.
4. For an economic prototype, the existing stone bridge requires
   `STEIN_BRUECKE` research and the grand bridge uses the 250-Merchant
   threshold. New University research still needs a feasibility check.
   At a proposed 200 coins, 3 bricks, 2 wood and 1 tool per tile, the pilot
   costs 3,200 coins, 48 bricks, 32 wood and 16 tools before roads and buildings.

## Reproduce the checks

Point `ANNO_CULTURE_STOCK` at a World Settings copy containing Mercoli
with original building archives. Point `ANNO_CULTURE_FOOD` at a Food 0.6
copy before installing Culture Buildings. The optional native replays
require Unicorn. These commands do not start Anno or write game files.

```powershell
python -B tools/check_venetian_water.py --world-root "$env:ANNO_CULTURE_STOCK" --food-root "$env:ANNO_CULTURE_FOOD"
python -B -m unittest discover -s tests -p test_culture_water_research.py -v
```
