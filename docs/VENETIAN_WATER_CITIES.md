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

Use the foot quay for pedestrian and cart crossings. For roads or houses,
place a survey for a **mooring quay** or ordinary shore. For a larger
deck or a canal, see [Join foundations](#join-foundations) before placing
the first survey.

1. **Save before paying for the survey.** The game charges at placement.
   The converter checks more conditions than the placement preview. Reload
   the earlier save to recover the cost if the site fails those checks.
2. Place one survey in clear shallows. All four tiles on one side must
   touch level, owned land. The city must also own the underwater banks.
   Leave room for the slopes and move nearby ships away. For moorings
   keep a one-tile border clear on the three sides facing water. The temporary
   warehouse façade has no storage or workers.
3. Save again under a separate name. Wait for the save to finish, then
   run `commission`. It consumes the survey and raises the shore in a
   **new save**. It leaves the source file untouched.
4. Load the new save in the same test copy. Use the normal construction
   menu on the 16 centre tiles. The supporting terrain change adds no
   fertility and is permanent in that save. There is no live terrain
   editor or second building layer.

Use the matching clean donor for each Food setting. Run these commands
from the repository root with the original and donor paths set.

```powershell
$env:PYTHONPATH = "$PWD/src"
$copy = "$PWD/.local/game-copies/Venice off"
python -B -m anno1503_overhaul.culture_buildings build --venetian-water --original-game "$env:ANNO_ORIGINAL" --donor "$env:ANNO_CULTURE_STOCK" --food-overhaul off --copy "$copy"
python -B -m anno1503_overhaul.culture_buildings launch --copy "$copy"

# After placing the survey and saving in the dedicated test profile
$newSave = Join-Path $saveFolder "$([guid]::NewGuid()).sav"
python -B -m anno1503_overhaul.culture_buildings commission --mooring --copy "$copy" --save "$surveyFile" --output "$newSave" --title "Venetian moorings"
```

Set `$saveFolder` to the dedicated test profile directory and `$surveyFile`
to the full path of the saved survey. The in-game title can differ from
the filename. For Food Overhaul on, use a different copy,
`ANNO_CULTURE_FOOD` and `--food-overhaul on`. Use separate test saves.
The converter expects a single-player Add-On game, one human city on
the target island, matching goods, completed research, the appropriate
surveys and room for the underwater banks. It refuses to overwrite
a file. Keep prototype saves separate from ordinary campaigns and multiplayer.

## Join foundations

Place **all the surveys in one save** on the same island. Select
`commission --district` instead of `--mooring` for that save. Each survey
costs the normal amount and adds 16 construction tiles. The converter
keeps the original player and inventory records, builds one wall around
each bank and leaves all internal edges free for roads and buildings.
Each bank needs one full edge against level, owned land. Survey a complete
rectangle, without staggering rows or leaving holes. Its outer rows may
extend beyond the shallows into owned water. Leave room for the submerged
slopes. An existing finished quay cannot be joined to a new survey.

| Layout | Survey placement |
|---|---|
| Larger deck | Place two or more 4×4 surveys edge to edge. Two give an 8×4 deck. Four in a square give an 8×8 deck. |
| Through canal | Face two banks toward one another from opposite shores. Align both ends and keep both entrances clear. |
| Harbor slip | Extend parallel banks from one straight shore. Each needs to project at least eight tiles. Align the seaward ends. Ships enter and leave at that end. |

Leave **at least ten unmarked water tiles** between survey rectangles.
Each wall occupies one, leaving at least eight tiles for water. The
converter checks the lane and the approaches up to three tiles beyond
the deck ends. It can lower submerged shoals along the middle. It refuses
to cut through beaches or dry land. Choose a site with a clear route to
open sea beyond the approaches. Keep ships at least six tiles outside
the entire work area while saving. Leave the water clear of bridges,
piers and other obstacles after construction.

The through canal tested below used four surveys for a total of 12,800
coins, 192 bricks, 128 wood and 64 tools. Each letter represents one 4×4
survey. The ten-tile gap is measured between the survey edges.

```text
                  North shore
                   [A][B]
                 stone wall
      West  <    open water    >  East
                 stone wall
                   [C][D]
                  South shore
```

```powershell
$newSave = Join-Path $saveFolder "$([guid]::NewGuid()).sav"
python -B -m anno1503_overhaul.culture_buildings commission --district --copy "$copy" --save "$surveyFile" --output "$newSave" --title "Canal district"
```

Load the new save in the same test copy. If any bank or channel fails
validation, no output is written. Return to the save from before payment
to reposition the surveys without paying twice.

## Build on the mooring quay

`commission --mooring` creates a level 4×4 stone deck surrounded on three
sides by Venetian piers. Omit `--mooring` for the earlier grassy shore.
The deck uses the existing Fels02 terrain texture, leaving each tile free
for construction. The wall, striped poles, bollards and stairs use native
`PIER` records at height 48. These outer tiles carry traffic and occupy
their own building slots. Keep boat routes clear of the foundation.

The diagram shows the tested layout with land to the north. The converter
rotates the edge pieces to face the water. A side can start one tile later
where the landward tip already contains level land or a fishing ground.
An obstruction anywhere else on the rim stops the conversion.

```text
                  Land
             ↓           ↓
         ·   =   =   =   =   ·
         B   H   H   H   =   P
         |   H   H   H   =   |
         P   H   H   H   F   B
         C   R   S   S   M   C
                  Sea
```

The deck starts empty. In this example a player built a 3×3 residence
(`H`), a food stall (`F`) and six paved road tiles (`=`). The two dots
mark the optional tips. The sides use plain walls, bollards (`B`) and
poles (`P`). The front has rounded corners (`C`), red and mixed poles
(`R`, `M`) and twin stairs (`S`).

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

These staged scenes compare masonry. They add no build menu entry,
housing simulation or walking surface on the decorative piers. For a
playable deck, start from a paid survey and use `commission --mooring`.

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
converter tests cover all four shore orientations, 16 newly level tiles
per survey, unchanged surrounding buildings, and refusal of invalid surveys.
Synthetic districts cover both canal axes, four slip orientations, deep
extensions, submerged shoals, occupied approaches and mismatched profiles.

## In-game results

### Joined foundations and navigation

The two History Edition test copies used separate single-player saves
with a prepared coastline at Plantau and stone bridge research complete.
I placed all four surveys through the Venetian menu in each game, saved,
commissioned the district and loaded the result. The game deducted 192
bricks, 128 wood and 64 tools in each run. Each 8×4 deck joined two
surveys. The walls left eight open water tiles between them.

| Observed in the test copies and verified from saves | Food off | Food on |
|---|---|---|
| In-game placement of eight paved tiles and three residences | Passed | Passed |
| Residents per connected home after reload | 8 | 8 |
| Stocked goods per connected home after reload | 4 | 6 |
| West to east passage with a reload in the canal | Passed | Passed |
| East to west passage on one ship order | Passed | Passed |
| Island placements retained after reloading the occupied district | 138 of 138 | 138 of 138 |
| Timber delivered and retained after reload in a separate cart test | 5 t | 5 t |
| Enter, reload, turn and exit in a separate harbor slip | Passed | Passed |

**Construction and shopping.** One north-bank home straddled the seam
between surveys. Both homes on that bank collected leather, cloth and
salt along with food (off) or fish, game and potatoes (on). A control
home on the isolated south bank used its starting food and never
stocked the other goods. The reload preserved the eight paved tiles,
three residences, 36 wall pieces and island height and texture grids.

**Ship orders.** Voyager started west of the district at local tile
(98, 242). I sailed to (110, 242), saved and reloaded there, then
continued to (123, 242). Voyager sailed back through the canal on one
order. After construction I returned the ship to the middle of the
channel and reloaded the occupied district. Its position and cargo
were unchanged.

**Controlled routes.** A separate scenario put 5 t of timber in each
of two lumberyards with the warehouse empty. Only the north yard had
a route across the deck to a market. The south yard kept its 5 t.
The reload was made after delivery. A second scenario used six
pre-positioned surveys to form two parallel 4×12 decks on one shore.
Voyager approached from (106, 251), entered the slip at (105, 238),
reloaded there and sailed back out to (106, 251). All 60 wall pieces
remained in place.

These runs cover one ship under manual orders in two prepared layouts.
The converter cannot guarantee clearance elsewhere on the map. Automatic
trade routes, passing traffic, other hull sizes and fleet orders remain
untested. Underwater texture boundaries can still be visible at the ends.

### Mooring quay

Both verified test copies used their own previously saved, paid survey
on the north-connected shore at Plantau. The conversion left 16 free
deck tiles and added 12 pier pieces. One side met level ground and the
other met a fish resource. All building and road placements on the deck
used the in-game construction menu.

| Observed after quicksave, quickload and a fresh save | Food Overhaul off | Food Overhaul on |
|---|---|---|
| Venetian Pioneer household | 8 residents, 4 goods | 8 residents, 6 goods |
| Added food stall after the first reload | Retained | Retained |
| Paved road tiles after the second reload | 6 | 6 |
| Pier pieces retained with original rotation and height | 12 of 12 | 12 of 12 |
| All island placements unchanged on the second reload | 115 of 115 | 115 of 115 |

Both homes started with five residents. Before adding the stall, the
residents obtained leather, cloth and salt on shore along with food
(off) or fish, game and potatoes (on). The second reload preserved the
household inventory categories, stall record, road junction and both the
height and texture grids of the commissioned island. The joins between
shallow textures and natural shoreline can still be visible.

**Separate routing checks.** Deep channels forced shoppers and market
carts across four different routes made from the same native pier IDs.
Three five-tile crossings used plain piers, the side with bollards and
poles, and the front with its stairs and striped poles. A seven-tile
detour tested four right-angle turns. There was also a dry-road control
and an unbridged channel. All five connected homes stocked all tested
goods with both Food settings. The unbridged home received none. In both
cart runs the five connected lumberyards delivered 5 t each. The sixth
retained its 5 t. All 25 t remained in storage after reload.

Corner orientation matters. In an additional Food off check, using
corner pieces as straight segments blocked both shoppers and carts.
The commissioned quay turns the corners to face outwards. Only the
north-connected deck was tested in-game. Synthetic saves cover all four
shore orientations.

### Foot quay and ordinary foundation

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

Fires, multiplayer, new University research and long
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
