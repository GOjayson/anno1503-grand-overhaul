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

Use the quay for crossings. To build houses or roads over shallows, use
the survey to extend the shoreline.

1. **Save before paying for the survey.** The game charges at placement.
   The converter checks more conditions than the placement preview. Reload
   the earlier save to recover the cost if the site fails those checks.
2. Place one survey in clear shallows. All four tiles on one side must
   touch level, owned land. The city must also own the underwater banks.
   Leave room for the slopes and move nearby ships away. The temporary
   warehouse façade has no storage or workers.
3. Save again under a separate name. Wait for the save to finish, then
   run `commission`. It consumes the survey and raises the shore in a
   **new save**. It leaves the source file untouched.
4. Load the new save in the same test copy. Roads and buildings now use
   ordinary terrain. Reclamation adds no fertility and is permanent in
   that save. There is no live terrain editor or second building layer.

Use the matching clean donor for each Food setting. Run these commands
from the repository root with the original and donor paths set.

```powershell
$env:PYTHONPATH = "$PWD/src"
$copy = "$PWD/.local/game-copies/Venice off"
python -B -m anno1503_overhaul.culture_buildings build --venetian-water --original-game "$env:ANNO_ORIGINAL" --donor "$env:ANNO_CULTURE_STOCK" --food-overhaul off --copy "$copy"
python -B -m anno1503_overhaul.culture_buildings launch --copy "$copy"

# After placing the survey and saving in the dedicated test profile
$newSave = Join-Path $saveFolder "$([guid]::NewGuid()).sav"
python -B -m anno1503_overhaul.culture_buildings commission --copy "$copy" --save "$surveyFile" --output "$newSave" --title "New shore"
```

Set `$saveFolder` to the dedicated test profile directory and `$surveyFile`
to the full path of the saved survey. The in-game title can differ from
the filename. For Food Overhaul on, use a different copy,
`ANNO_CULTURE_FOOD` and `--food-overhaul on`. Use separate test saves.
The converter expects a single-player Add-On game, one human city on
the target island, matching goods, completed research, one survey in one
building sector and room for the underwater banks. It refuses to overwrite
a file. Keep prototype saves separate from ordinary campaigns and multiplayer.

## Compare the three waterfront designs

The `preview-waterfront` command stages a visual test in a **new save**.
It places three decorative 3×3 Venetian houses beside nine cobbled road
tiles on dry ground. A 9×5 apron of decorative pier pieces covers the
bank and extends into the water. The outer wall has two rounded corners
and two stairways. The command keeps the original elevations and textures.
It clears only ordinary grass on the plot.

| Model | Surface and waterline |
|---|---|
| `plain` | Light paving and a straight wall using Venetian pier 3974 |
| `stone` | Darker, rough masonry using stone pier 3996 |
| `mooring` | Light paving with striped mooring poles, bollards and a patterned edge |

Use the same empty coastal site in a dedicated single-player Add-On save
for all three outputs. Select a verified `--venetian-water` copy matching
the save's Food setting. The player must have researched stone bridges,
own the entire 9×9 plot and have the only city on the island. Move ships
at least six tiles clear. The origin is the first house's island-local
tile. The first four rows must be level at height 48, with the sea toward
increasing Y and the last row fully submerged at height 32 or lower.

Set `$inputSave` to the unmodified test save and `$saveFolder` to the
test profile's save directory. Replace the example island ID and local
coordinates with those of the selected site.

```powershell
foreach ($model in 'plain', 'stone', 'mooring') {
    $target = Join-Path $saveFolder "$([guid]::NewGuid()).sav"
    python -B -m anno1503_overhaul.culture_buildings preview-waterfront --copy "$copy" --save "$inputSave" --output "$target" --model $model --island 21 --x 110 --y 231
}
```

In the game, load each **Riva** save and inspect all four camera angles
with X. Save in a separate slot, reload it and repeat. In the Food
Overhaul off run, all three designs retained the same 57 object positions,
IDs, rotations and heights after reload. The island elevation grid was
unchanged. Natural shore still shows where the sides meet the bank.
The three designs also generated successfully with Food Overhaul on.
Only the off profile received this in-game visual check.

These are staged scenes for comparing the masonry. They add no build
menu entry, housing simulation, walking surface on the decorative piers
or support for building on top of them. The functional crossing and paid
survey remain separate experiments.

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
  bridges. The tests below cover short channels within one island.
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

## In-game results

Two isolated History Edition Add-On copies ran prepared single-player
scenarios with stone bridge research already complete. The checks used
F10 to save and F9 to reload, including a copy of the converted save in
the test profile's quickload slot. Readings come from the game's saves
before and after each reload. Automatic house upgrades were disabled.

| Check | Food Overhaul off | Food Overhaul on |
|---|---|---|
| Place the missing centre of a five-tile quay and reload | All five tiles retained | All five tiles retained |
| Connected Venetian house after reload and shopping | 8 residents, 4 goods | 8 residents, 6 goods |
| Unbridged house across the same channel | No goods | No goods |
| Timber delivered before saving, then reloaded | 25 t retained | 25 t retained |
| Survey placed from the menu, saved and reloaded | Marker retained | Marker retained |
| Converted 4×4 plot after building and reloading | 4 roads, 3×3 home, 8 residents, 4 goods | 4 roads, 3×3 home, 8 residents, 6 goods |

**Shoppers.** The first shallow channel was walkable even without a
crossing. The deeper control used heights 48, 32, 16, 16, 32, 48 across
five tiles. Filling the gap with a paid quay tile left terrain heights
unchanged. The connected household acquired food, leather, cloth and
salt with Food Overhaul off. With it on, fish, game and potatoes replaced
the single food supply. The unbridged control lost residents.

**Market carts.** Six lumberyards started with 5 t each. The two- and
five-tile Venetian crossings, standard stone and wood piers and dry road
each delivered 5 t. Only the disconnected yard kept its timber. Both
Venetian and standard markets gave the same results in both copies.

**Reloading a save made during a delivery can lose cargo.** Loading a
save made after all five pickups but before delivery left stock at 0 t across
both market types and Food settings. In a separate Food off run, only
the wood pier and dry road loads had left their yards at save time.
Continuing without reloading delivered 25 t. Reloading that same save
delivered 15 t from the other three yards, including both Venetian routes.
Only goods in transit were lost in these scenarios. Whether this also
happens in an unmodified game is unknown. Let deliveries finish before
saving for a reload or conversion.

**Foundation.** The game deducted 48 bricks, 32 wood and 16 tools. The
marker survived reload without changing the shore. After conversion all
25 corner heights of the 16 tiles were 48. All 95 previous placements
on the island were unchanged. Four unpaved road tiles joined two existing
stall roads. A Venetian Pioneer house placed entirely on the new ground
grew from five to eight residents after reload. A second reload preserved
the house, roads and all stocked goods. The bank still has a visible
texture seam. Only the north-facing land connection was played in-game.

Ship navigation, fires, multiplayer, new University research and long
campaigns need separate investigation.

## Reproduce the checks

Point `ANNO_CULTURE_STOCK` at a World Settings copy containing Mercoli
with original building archives. Point `ANNO_CULTURE_FOOD` at a Food 0.6
copy before installing Culture Buildings. The optional native replays
require Unicorn. These commands do not start Anno or write game files.

```powershell
python -B tools/check_venetian_water.py --world-root "$env:ANNO_CULTURE_STOCK" --food-root "$env:ANNO_CULTURE_FOOD"
python -B -m unittest discover -s tests -p "test_culture*.py" -v
```
