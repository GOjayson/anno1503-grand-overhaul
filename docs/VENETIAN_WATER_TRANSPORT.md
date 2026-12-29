# Venetian water transport · Phase 23

**Venetian houseboats can now run trade routes between owned towns.**
Keep a walkable connection for residents and carts. For a prepared route
with separate goods and three ports, use the [planner](#plan-several-shipments).

Phase 23A adds paired freight orders for several goods and towns. Phase
23B covers the [Venetian cargo boat](VENETIAN_CARGO_BOAT.md). Phase 23C
adds route comparisons, inventory warnings and raised canal test cases.
The editing commands below create separate saves. Players can also use
the native route editor without leaving the game.

## Set up a route in the game

1. Choose two towns with separate inventories. Give each a working warehouse
   with deep water in front. For Venice, use **Harbour buildings** and
   Warehouse III. Leave at least 5 t of tools in the exporting town and
   room for them at the receiving town.
2. Select your merchant in Info mode. Open **Automatic trade route**.
   Add a route point by clicking the exporting warehouse. Repeat for the
   destination. The list identifies each stop by town name.
3. Use the first loading slot at the source. Pick tools and set the
   quantity to 5 t with the arrow beside the goods field. At the destination,
   pick tools in the first unloading slot and set 5 t. The first two slots
   load goods and the last two unload them.
4. Activate the route. Check the holds at departure and the destination's
   stock on arrival. The ship skips an action it cannot complete. Check
   availability and storage first. Click the route line or ship to show
   buoys and adjust the approach if needed.

The stock help page `Help/AH_festlegen.htm` describes these controls. In the
Dutch interface use the bottom arrow in the ship menu, **Routepunt instellen**
(the buoy), and the anchor button to start. For unloading, select the third
operation before choosing a good. The planner uses one good per action.
The in-game editor can also group goods within an action.

## Phase 23A–C · Live checks with Food Overhaul off

In the Dutch single-player Add-On game, the refitted houseboat **Voyager**
ran native orders with one load for each of two different towns. The
prepared route reused existing sea legs. The engine handled the stock,
ship movement and unloading. The two other departing ships were active.

| Checkpoint | Cargo on Voyager | Feria tools | Caetra bricks |
|---|---|---:|---:|
| Before loading | Empty | 40 t | 46 t |
| Outbound from Hypatia | 5 t tools, 4 t bricks | 40 t | 46 t |
| Leaving Feria | 4 t bricks | 45 t | 46 t |
| Reloaded on the next leg | 4 t bricks | 45 t | 46 t |
| Leaving Caetra | Empty | 45 t | 50 t |
| Following departure from Hypatia | 5 t tools, 4 t bricks | 45 t | 50 t |

A separate run started with an idle refit, no orders and two Venetian
Warehouse III terminals. Both were selectable in the game's route editor.
Select the water-facing base of each building. The first leg after
activation was empty. On returning to Hypatia, Voyager loaded 15 t of
tools and stock fell from 58 to 43 t. A reload at sea kept the entire
shipment. After arrival the hold was empty and Feria had 55 t, up from
40 t. The editor marks fresh orders with a temporary flag. The route
comparison ignores this changing flag and still checks the order itself.

### Channel width and route choice

In the raised-bridge replay, the ship carrying both loads was at
(52.5, 356.587) under the centre span, building ID 1424. Reloading at
that point left the orders active. The boat continued to (52.164, 380.5)
with both holds intact. A large merchant had cleared the same approach
earlier. With the same orders and a low causeway, Voyager took a western
detour via (42.5, 354.947) and continued beyond the banks.

On this straight approach the houseboat also cleared raised crossings
of six, four and three tiles including the two ramps. At three tiles it
passed below the only middle span, ID 1423, at (52.5, 355.293). Leave
room on both sides for ships to turn. A straight transit does not establish
a minimum width for larger ships or corners. Use ten tiles as a planning
allowance for a busy crossing and test the actual approach.

Stockouts, full warehouses, removed terminals and changes to a saved
route have automated coverage. A planner warning never moves stock or
automatically sends a ship to a different warehouse.

## Earlier small merchant tests with Food Overhaul off

The Phase 19–20 Add-On build used an existing automatic route between Hypatia
and Feria. The [fixture builder](../src/anno1503_overhaul/culture_buildings/freight.py)
assigned the unarmed small merchant Voyager (1502) to carry tools instead
of tobacco. It kept the 40 original sea waypoints and replaced Feria's
ordinary warehouse with its Venetian equivalent. Neither town received
extra stock. All quantities below are tonnes of tools from the game saves.

| Sample | Hypatia | Voyager | Feria | Ship location | Route entry |
|---|---:|---:|---:|---|---:|
| Before loading | 70 | 0 | 40 | 56.5, 335.5 | Start |
| First departure | 65 | 5 | 40 | 53.5, 350.5 | 2 |
| Next outbound trip, saved | 66 | 5 | 45 | 136.2, 485.2 | 10 |
| After reload | 66 | 5 | 45 | 160.9, 497.9 | 12 |
| Further south | 66 | 5 | 45 | 214.4, 542.4 | 15 |
| Approaching Feria | 68 | 5 | 45 | 231.7, 645.3 | 22 |
| Unloaded, saved | 68 | 0 | 50 | 234.3, 657.7 | 24 |
| After reload, heading home | 68 | 0 | 50 | 235.5, 630.6 | 25 |

Feria gained exactly 10 t. Reloading underway kept the second load
aboard. Reloading after delivery kept Feria at 50 t and Voyager empty.
Hypatia's stock rose between some samples, so its net change alone cannot count
deliveries. The warehouse IDs, stop coordinates, orders and waypoint IDs
remained stable. The game adjusted intermediate waypoint coordinates
as it sailed. The comparison tool reports those separately.

For a separate docking control, a copy of the loaded departure checkpoint
placed Voyager 14 tiles north of Feria with its next stop set to the
ordinary warehouse. The ship delivered the 5 t already aboard and headed
back empty. This checks only the final approach to Warehouse III **1306**.

### Changing the order to 8 t

The combined Phase 21–23 build (revision 2) used the quantity adapter
below on the original empty Voyager. Both native orders were set to
8 t. Reloading after departure preserved the load. Voyager continued
south and delivered all 8 t to Feria. The seven distinct saves shared the
same route and both warehouses kept their identities.

| Sample | Hypatia | Voyager | Feria | Ship location | Route entry |
|---|---:|---:|---:|---|---:|
| Before loading | 70 | 0 | 40 | 56.5, 335.5 | Start |
| Departure, saved | 62 | 8 | 40 | 54.0, 350.0 | 2 |
| After reload | 62 | 8 | 40 | 50.5, 383.4 | 4 |
| Underway | 63 | 8 | 40 | 153.8, 496.5 | 11 |
| Further south | 63 | 8 | 40 | 229.2, 556.2 | 16 |
| Approaching Feria | 63 | 8 | 40 | 235.5, 628.1 | 21 |
| Unloaded, heading home | 66 | 0 | 48 | 235.5, 639.8 | 25 |

## Inspect an existing save or change a shipment size

Use the source checkout and a local copy of a single-player Add-On save
with Food Overhaul off. In PowerShell from the repository root, run

```powershell
$env:PYTHONPATH = 'src'
$freight = 'anno1503_overhaul.culture_buildings.freight'
python -m $freight inspect .local/my-town.sav
```

`inspect` reads the player's owned terminals, town inventories, small
and large merchants and houseboats saved as `SCHIFF`, cargo and native orders.
For each terminal, use `point` for the warehouse coordinates. Several
warehouses with the same town centre share one inventory. The output
lists nonzero quantities by goods ID in `stock_t`. Tools are **41**,
timber **42** and bricks **43**. Match the desired merchant by name,
number, hull and position.

The optional [route adapter](../src/anno1503_overhaul/culture_buildings/freight_routes.py)
changes the quantity on a copy of an existing route. It needs one active,
empty merchant with `can_adapt` set to true and a matching load/unload pair
between two owned towns. Other cargo pairs stay intact. Take the ship
number, good ID and both terminal
coordinates from the output. This example changes Voyager's two orders
from 5 t to 8 t in the private trial.

```powershell
python -m $freight adapt .local/phase2123/freight.sav --ship 180 --good 41 --load 62,347 --unload 228,669 --tons 8 --output freight-eight.sav
```

The range is 1–50 t. The command creates a new file under
`.local/phase2123/` and refuses to overwrite an existing one. Only the
display title and the two amounts change. Ship selection, terminal
selection, commodity and activation happen in the game. The tool leaves
the original save, profiles, stocks and ship cargo alone.

## Plan several shipments

The [planner](../src/anno1503_overhaul/culture_buildings/freight_plan.py)
replaces **all** loading and unloading instructions for one active, empty
merchant on a copy. Start from a route with at least two owned terminals
in different towns. Look for `can_plan` in the inspection. Each `--pair`
specifies the loading point, unloading point, goods ID and number of tonnes,
in that order. This example sends 5 t of tools and 4 t of bricks together.

```powershell
$source = '.local/phase22b23/canal.sav'
python -m $freight plan $source --ship 180 --pair 62,347 228,669 41 5 --pair 62,347 228,669 43 4 --output two-goods.sav
```

For three towns, start with a three-stop route or use two existing
two-stop routes that share the home port and an exact sea waypoint.
The `two_port_routes` list supplies candidates. Before the selected ship
leaves home, `--via-ship` can reuse the second ship's recorded sea legs.
The second ship keeps its orders. In this example Voyager keeps its
original run to Feria, then retraces its return leg to a buoy on ship
11's route to Caetra and follows that route home.

```powershell
python -m $freight plan $source --ship 180 --via-ship 11 --pair 62,347 228,669 41 5 --pair 62,347 737,889 43 4 --output three-ports.sav
```

- Every stop must participate. Assign each good to one pair only. Allow
  one hold per pair and at most two loading and two unloading actions at
  each stop. The prototype bounds new routes at 127 commands including
  sea waypoints. Keep the existing route if the proposed loop is too long.
- Check that each source has a full shipment and each destination has
  room for it. The planner refuses shortages and missing terminals. It
  preserves all stocks and cargo. Its new save goes into
  `.local/phase22b23/` and existing files stay untouched.
- To catch an intervening route edit, pass `--expect-route` with the
  selected ship's `route` signature from `inspect`. When changing a
  running loop, the planner keeps the current waypoint and adjusts the
  cursor for inserted orders. Wait for any current transfer to finish.

### Check a route after reloading

Copy the checkpoints into the working folder. Supply them in the order
they were saved. The command also works for a single checkpoint.

```powershell
python -m $freight verify --ship 180 .local/phase22b23/three-ports.sav .local/phase22b23/after-reload.sav
```

`verify` rejects a different world, hull, route, missing warehouse or
changed terminal. It reports the ship position, cargo, town stocks,
moving buoy coordinates as a separate path signature, and any building
IDs at the ship's map tile. `inspect` and `verify` flag an empty source,
a short shipment, a full warehouse or too little free space. These checks
use the signed `WARE` quantities and the settlement's per-good capacity
in `HEAD2`. Demand and competing traders can change both towns' stocks
between checks. If a port has disappeared, use `inspect` to identify
the old stop and repair the route in the game.

### Raised canal trial

The private `canal.sav` starts with two stone banks and a raised crossing
on the first leg south of Hypatia. Its ten cells run from (48,355) to
(57,355). The middle eight are elevated spans. `canal-wide.sav` uses the
three-lane raised bridge at map rows 355–357. Both pass the crossing
planner's depth and clearance checks. Two idle ships were moved west
to clear the new banks. No cargo or town inventories changed.

The `canal-wide-multi.sav` variant adds Caetra as above. The
`canal-wide-multi-houseboat.sav` variant puts the same orders on figure
1509. The `canal-wide-ui.sav` variant leaves Voyager idle without a
route and places a Venetian warehouse nearby at (62,347) for a manual
editor check. To distinguish sailing underneath from going around the
quay, capture a loaded ship on an interior span and again beyond it,
then verify the receiving inventory. A valid route file or a moving
ship on its own cannot establish the path taken.

### Reproduce the private test

The exact donor and live saves stay local. `build` accepts only the pinned
VP Hypatia OFF donor. Add `--control` for a standard receiving warehouse.
`report` checks the dedicated Voyager trial and expects copies of its
checkpoints in chronological order. Check `distinct_saves` to catch stale
quicksave copies. The deltas include any other changes to town inventories.

```powershell
python -m $freight build .local/phase4/before/venlaboff/vp-hypatia-off.sav
python -m $freight report .local/phase2123/freight.sav .local/phase2123/freight-d.sav .local/phase2123/freight-i.sav
python -m $freight report .local/phase2123/freight-eight.sav .local/phase2123/freight-8c.sav .local/phase2123/freight-8g.sav
python -m unittest discover -s tests -p 'test_culture_freight*.py'
```

## What the district already supports

The [Plantau checks](VENETIAN_WATER_CITIES.md#in-game-results) recorded a
cart delivering 5 t of timber over a raised bridge. Across the same crossing,
a household stocked food and salt and grew to eight residents. Without a
crossing, the deep-water control lost residents. Voyager sailed beneath
eight raised spans and continued after reload. Low spans and ramps obstruct
ships. [Raised-span navigation](../src/anno1503_overhaul/culture_buildings/bridge_navigation.py)
preserves the underlying depth check. It cannot open a shallow approach.

In the earlier Food Overhaul off build, cargo landing **1353** survived
reload. In both `Anlagen.addon` and `Anlagen.dat`, its definition matches
warehouse III **1306** (`KONTOR`) except for the art and colours from
**3978**. The [building definition](../src/anno1503_overhaul/culture_buildings/district_catalog.py)
provides no boat dispatch. Phase 19 keeps **1353** for saved buildings
only. Whether a ship consistently docks at one specific berth when a
town has several warehouses remains unproven.

## Which boats can carry a load?

The licensed test copy's `Figuren.addon` and `Figuren.dat` agree with the
[pinned figure header](../src/anno1503_overhaul/navy.py) for these boats.
An offline replay of the stock [figure loader](../tests/test_navy_combat.py)
covered all 12 `SHIP` entries. Capacities below exclude Navy bonuses.

| Add-On figure | Cargo holds | Unit berths | Candidate use |
|---|---:|---:|---|
| 1502 small merchant | 4 × 50 t | 2 | Control vessel |
| 1509 `Schiffe\Hausboot` | 4 × 50 t | 2 | Freight prototype |
| 1510 `Venezianer_Schiffe` | 0 | 0 | Inspect its appearance and movement |
| 343 canoe and 391 paddler | 0 | 0 | Alternative scenery |

No figure path explicitly names a gondola. Verify 1510 visually before
calling it one. Classic uses Venetian art at 1509, so the houseboat finding
applies to the Add-On. The working fishing hut sends out a dedicated
`FISCHER` worker (142). Its fishing trip demonstrates movement only.

The Dutch scenario scripts in `Languages/Nl/Scenes` offer three precedents.
`single30.sze` assigns houseboat *Laluna* to the human player.
`single34.sze` moves a small merchant carrying 20 t of tools before
transferring it. `S01_11_01.sze` chains `MOVE_UNIT` orders at waypoints.
Those are predefined actors and destinations. [Passenger tests](../tests/test_navy_quarters.py)
cover soldiers. The figure catalogue assigns separate routes to shoppers
(`EINKAUF`) and carts (`MARKTLER`). No reviewed script had either take a
ferry and finish an errand after disembarking. Such a service would need
route selection through both stops, boarding queues and saved trip state.

## Roadmap

The next water-city implementation after Phase 23C is **Phase 25**.
Phase 24 belongs to Knowledge Overhaul and has no implementation or
dependency in this submod. Multiplayer validation remains a release task.

## Research only · Phases 23D–F

**D · Market collection across water.** The bundled help pages
`Kontor.htm` and `Markthaupthaus.htm` describe one settlement inventory.
In Hypatia both warehouses have separate production anchors but refer
to the same `STADT2` stock table. A shipment between them cannot measure
delivery to a disconnected street. The [unbridged control](VENETIAN_WATER_CITIES.md#in-game-results)
left a yard's timber uncollected. First test an isolated pocket with
its own market building, a local road, one producing yard and a stocked
stall. Compare the yard, cart, town stock and household before and after
reload. A real boat collector would need to reserve the pickup, store the
load exactly once in transit and cancel it safely if a landing disappears.

**E · Gondolas and passenger ferries.** The game's
`IH_Pionier_Verladen_Wie.htm` describes boarding a scout near shore.
Start with that controlled passenger and a reload aboard a stationary
houseboat. Test disembarkation at another shore. A shopper would also
need to keep its home, destination and goods request through both boat
and walking legs. A decorative paddler can illustrate a route but has
no passenger berths. No civilian boarding code is included.

**F · Independent islands without walking bridges.** Distinct existing
towns can exchange goods by ship. A freestanding quay in a town's
territory still belongs to that town. Building separate warehouse art
does not create another settlement or a new coverage map. Test an
offshore pocket with local shops, homes and public services through
several shopping and upgrade cycles, then remove its only landing and
reload. A genuinely independent settlement would need its own founding,
territory, stock, services and recovery rules. The prototypes leave those
systems unchanged.
