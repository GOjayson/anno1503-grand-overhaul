# Venetian water cities

**Opt-in single-player prototype.** The regular catalogue and installer
keep their existing decorative piers and bridges. In a separate test copy,
research the stone bridge and open **Cultures → Functional → Venetian**.
The last two buttons use distinct IDs reserved for this experiment.

| Choice | Size | Coins | Bricks | Wood | Tools |
|---|---:|---:|---:|---:|---:|
| Venetian foot quay (1477) | 1×1 | 200 | 3 | 2 | 1 |
| Foundation survey (1478) | 4×4 | 3,200 | 48 | 32 | 16 |

The quay uses the Venetian stone model and the player pier's walking
mask. The prototype extends the native pier height and road checks for
1477 on two reviewed world modules. This keeps the original pier IDs
and reuses the existing stone bridge technology.

The survey uses a temporary Venetian warehouse façade. It has no storage
or workers. Place one survey in clear shallows with an entire side next
to level, owned land. Keep ships away and save under a separate name.
Run `commission` on the finished save. It removes the survey and raises
the shore in a **new save**. Reload that save before placing roads or
buildings. The resulting block is permanent terrain with no additional
fertility. Keep the pre-conversion save to undo it. There is no live
terrain editor or second building layer here.

Use the matching clean donor for each Food setting. Run these commands
from the repository root with the original and donor paths set.

```powershell
$env:PYTHONPATH = "$PWD/src"
$copy = "$PWD/.local/game-copies/Venice off"
python -B -m anno1503_overhaul.culture_buildings build --venetian-water --original-game "$env:ANNO_ORIGINAL" --donor "$env:ANNO_CULTURE_STOCK" --food-overhaul off --copy "$copy"
python -B -m anno1503_overhaul.culture_buildings launch --copy "$copy"
python -B -m anno1503_overhaul.culture_buildings commission --copy "$copy" --save "$saveFolder/survey.sav" --output "$saveFolder/new-shore.sav" --title "New shore"
```

Set `$saveFolder` to the dedicated test profile directory and substitute
the actual survey filename. For Food Overhaul on, use a different copy,
`ANNO_CULTURE_FOOD` and `--food-overhaul on`. Use separate test saves.
The converter expects a single-player Add-On game, one human city on
the target island, matching goods, completed research, one survey in one
building sector and room for the underwater banks. It refuses to overwrite
a file. Keep prototype saves separate from ordinary campaigns and multiplayer.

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

## Prototype checks

The archive tests check the separate menu entries, prices, masks, technology
and original NPC entries in all three archives for each Food profile.
The native replays check placement on shallow, dry and deep tiles. The
converter tests cover all four shore orientations, exactly 16 newly level
tiles, unchanged surrounding buildings, and refusal of invalid surveys.
Both managed test copies converted a prepared survey save with a synthetic
marker. These checks do not measure traffic.

For the in-game check, compare isolated households and lumberyards with
stone, wood, Venetian and dry road connections. Leave an unbridged plot
as a control. Check supplies and timber transfers before and after reload.
At a second site, place a survey, reload it, convert the save and try a
Venetian house and street on the new ground. Ship routes, fires, multiplayer,
new University research and long campaigns need separate investigation.

## Reproduce the checks

Point `ANNO_CULTURE_STOCK` at a World Settings copy containing Mercoli
with original building archives. Point `ANNO_CULTURE_FOOD` at a Food 0.6
copy before installing Culture Buildings. The optional native replays
require Unicorn. These commands do not start Anno or write game files.

```powershell
python -B tools/check_venetian_water.py --world-root "$env:ANNO_CULTURE_STOCK" --food-root "$env:ANNO_CULTURE_FOOD"
python -B -m unittest discover -s tests -p "test_culture*.py" -v
```
