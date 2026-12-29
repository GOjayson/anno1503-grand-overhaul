# Venetian cargo boat · Phase 23B

Refit an existing small merchant at a working Venetian warehouse. The
[commissioning tool](../src/anno1503_overhaul/culture_buildings/venetian_vessel.py)
writes a separate single-player Add-On save with Food Overhaul off. The
boat keeps its name, number, owner and position. Only the selected hull ID
and the save's display title change.

## Cost and access

The original small merchant pays for the refit. Both stock figures have
the same construction cost of **1,500 gold, 15 t of timber, 8 t of cloth
and 5 t of rope**. The refit consumes the merchant with no second charge.
The shipyard keeps all six original choices and their unlock requirements.
The tool adds a requirement to bring the ship within 16 tiles of your own
Venetian Warehouse I, II or III.

| Add-On figure | Holds | Unit berths | Base sailing coefficient |
|---|---|---|---|
| Small merchant 1502 | 4 × 50 t | 2 | 0.036 |
| Houseboat 1509 | 4 × 50 t | 2 | 0.030 |

The houseboat has about 17% less base speed. Voyage times also depend on
route, wind, damage and load. The two unit berths are for military units.
Civilian ferry service remains outside this prototype.

## Refit a ship in a test save

1. Use a single-player Add-On game with Food Overhaul off. Sail an unarmed
   small merchant close to your working Venetian warehouse. Unload the ship,
   clear its route and pending orders, and wait until it is idle.
2. Save under a new name. Work on a copy of that save. From the repository
   root, run the inspection command below. Replace the sample path with
   your own copy.
3. Find your merchant in the output by its name and hull 1502. Substitute
   its ship number for 180 in the second command. Choose a new filename.

```powershell
$env:PYTHONPATH = "src"
$save = ".local/phase22b23/canal-ui.sav"
python -m anno1503_overhaul.culture_buildings.freight inspect $save
python -m anno1503_overhaul.culture_buildings.venetian_vessel $save --ship 180 --output my-boat.sav
```

The output goes to `.local/phase22b23/my-boat.sav`. The tool refuses
existing output files, unverified profiles, other players' ships, missing
or distant Venetian warehouses, and incompatible hulls or orders. It
leaves installed game files and profile folders alone.

4. Put the new save in the matching isolated test profile under a free
   filename. Load **Venetian cargo boat 180** or the matching ship number.
   Select the ship and assign a [native trade route](VENETIAN_WATER_TRANSPORT.md).
   Check a pickup, a delivery and a reload before keeping that branch of
   your game.

## Verification

The [vessel tests](../tests/test_culture_venetian_vessel.py) check the
Add-On figure header and both figure archives. They replay the stock
figure loader and the methods that report cargo space, passenger berths
and shipyard cost. The two View selector tables and the world order table
all use the same six hulls. Adding the houseboat to those tables would
require another shipyard option. The refit leaves those tables unchanged.

The private canal comparison restores the original trade order and
waypoints to an idle refit to compare two ships on exactly the same run.
Normal commissioning requires a ship with no assigned route. See
[water transport](VENETIAN_WATER_TRANSPORT.md) for gameplay evidence.
