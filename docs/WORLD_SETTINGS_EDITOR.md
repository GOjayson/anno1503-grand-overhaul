# World Settings editor

This guide covers the unreleased Update 4 branch. Select **World Settings** in Setup and install into a fresh managed copy. Food, Bug Fixes, Culture Buildings, Navy and Local-host multiplayer remain optional.

The current combined installation builds the same editor and tile discovery for single-player and the local host. The host chooses the shared world in the game. Everyone needs matching builds and mods. Existing room restrictions still apply. In particular, eight human slots require standard visibility, no AI opponents and no custom starts, including New World. **Multiplayer gameplay has not been tested for these updates.**

## Start a world

Choose a single-player endless game and a flag. Pick **Original game** to use Anno's own generator, **Custom world** to see a chart or **Terra Incognita** to start with a covered chart. The blind choice hides the map before the first preview appears. Campaigns and tutorials keep their usual flow.

**Overview** gives you the main choices on one page. Choose **Advanced mode** for detailed settings. **Simple mode** brings you back. Both views use the same controls, so your settings carry over. An advanced choice still applies while its page is hidden. For example, a saved climate range can affect the island count on Overview.

## Living World

Open **Advanced mode** in a custom game. The defaults keep the previous schedules, prices and sight ranges. A preset or world code from an earlier editor starts with those defaults. Update 4 writes version 9 presets and codes beginning with `A1503-4.`. Use this version for new saves, especially after naming islands. Keep a separate save before going back to an older version.

| Open in the game | What you can change |
| --- | --- |
| [Players → Pirates and trade](U4_FACTIONS.md) | Choose pirate appearance, patrol size, reinforcements, aggression, range and targets. Set Venetian fleet size and trade prices. |
| Players → Pirates and trade | Prefer central, remote or trade-lane ports. Choose one or two towns per selected culture and favour small or large settlements. |
| [Disasters → Timing and warnings](U4_DISASTERS.md) | Set a grace period, recovery time, frequency progression, active disaster limit, regional risk, advance warnings and fire or plague outbreak severity. |
| [Explore → Charts and sight](U4_EXPLORATION.md) | Adjust three sight ranges, the initial chart, the colour of unexplored terrain and last-seen markers. **Ctrl + Shift + L** opens the chart log during play. |
| [Players → Match rules](U4_MATCH.md) | In the multiplayer host editor, choose starting positions, gold, fleet presets and groups for scenario seats. Request map approval and reserve clearance from pirates. |

Settlement size ranks intact templates by the number of placed structures, including roads. It does not resize buildings or draw a new town. Island size limits, locked positions, quotas and navigable water take priority over a preferred location. A second town requires another eligible island per culture, so increase the island count if the map cannot fit them. Pirates and Venetians still have one settlement each.

## Plan your islands

Open **Advanced mode → Islands**. Each row represents one climate. The columns set the small, medium and large island counts and their combined total. The last column shows how many of each size actually generated.

| Input | Effect |
| --- | --- |
| `Any` or `*` | Leave this count to the generator. |
| `3` | Require exactly three. |
| `2-5` | Allow two through five. |
| `0` | Exclude a particular size. Every climate still needs at least one island. |
| Grey dash | No eligible template for this combination. Try Mixed on Map, more space or different factions. |

For example, enter `4` in the Northern total, `1` under Large, `1-2` under Medium and `Any` under Small. You'll get four Northern islands with one large island. All inhabited islands count. Island sizes are based on the longest template dimension.

- **Fit island count** brings the requested count within the permitted range. If every row has an exact total, this sets the count to their sum.
- Select a source row and choose **Copy to all rows** to reuse its values where both sizes are available. **Reset** clears one row. **Reset rows** clears the grid.
- **Clear old paired limits** removes the extra climate constraints carried by older presets.
- A valid range can still fail to fit the physical map. Try more space, fewer islands or smaller gaps. The generator still validates spacing, starting positions and resources.

### Choose where climates appear

Open **Advanced mode → Geography**. Climate distribution guides placement. The counts still come from **Islands**.

| Distribution | Placement preference |
| --- | --- |
| Random | Follow the layout without favouring a particular climate region. |
| Realistic or Reversed | Order climates in bands, with polar islands in the north or south respectively. |
| Equatorial | Favour warmer climates near the centre and colder climates near the top and bottom. |
| Regional | Group the six climates into separate areas around the map. |
| Scattered | Spread each climate across the chart. |
| Custom regions | Choose one of nine regions for each climate, or leave it at Any. |

### Shape the ocean

Choose **Layout** on Overview or **Layout style** on Map. Then use **Geography** to adjust distances in tiles. Zero selects automatic values. The effective border and group gap are always at least the island spacing. A shipping lane reserves a clear north–south passage through the centre. Trade crossroads adds an east–west passage too.

| Layout | Result |
| --- | --- |
| Evenly spread | Distribute islands across the chart. |
| Grouped archipelagos or Remote archipelagos | Set 1–16 groups, the gap between groups and the minimum and maximum islands in each. Remote favours groups farther from the centre. |
| Central ocean or Inland sea | Reserve a central square of open water. Set its side length on Geography. Inland sea brings the shore closer. |
| Continents or Central continent | Gather separate islands around several large land masses or a central group. |
| Island chains | Arrange two winding lines of islands. |
| Twin worlds | Split land between two sides of a central passage. |
| New World | Start fleets in the west and leave at least one ordinary eastern island to discover. Choose a western coast for a preferred start. |
| Trade crossroads | Form four regions around crossing shipping lanes. |
| Symmetrical | Place islands in opposing pairs where their sizes, locks and reserved waters permit. Different shapes can offset the pairs. |
| Ring of fire | Favour volcanic islands in a ring. Use Terrain to require a specific number. |

**For a small world**, start with Small islands and zero spacing. Wide shipping lanes, large borders and exact group sizes can leave too little room for all six climates, even at low counts. In the single-player planner, seed `123456789` fit 12 Small islands in 512 × 512 with four groups of three, no AI, no native cultures and both Pirates and Venetians enabled. A map that fails validation cannot be started.

### Set terrain and uninhabited island limits

On **Advanced mode → Terrain**, choose mountain, river and coastline preferences. These favour existing island shapes, so a request for more rivers may yield fewer than expected if few matching shapes fit. Use **Volcanic islands** for a required count or range.

The second grid counts only islands without a native settlement, Pirates or Venetians. These islands are included in the overall **Islands** totals. For example, set Northern to four on Islands, then require two uninhabited Northern islands on Terrain. The other two need eligible settlements. If the combination cannot be built, change the ranges or inhabitants before starting.

## Resources and farming

Open **Advanced mode → Map → Resource options**. Leave **Custom resource limits** unchecked for automatic distribution. A revealed chart shows counts for uninhabited islands. A covered chart hides them.

New worlds favour a mix of climates and mountains on islands you can settle. The generator tries to put at least one source of each crop bonus and mineral on these islands before adding duplicates. At Medium fertility it aims for at least half the eligible islands for each resource, rounded up. Very fertile targets every eligible island. Low and Mixed keep their original rolls with a fallback for missing resources. Locks, climate limits, mountain space and starting guarantees can still leave a resource available only through trade. Specialised regions can concentrate several resources on one island.

With the checkbox enabled, use **Crops** or **Minerals** to adjust one resource at a time. The counts cover uninhabited islands only. Native settlements, Pirates and Venetians keep their resources. A mountain with several deposits still counts as one island for each mineral it contains.

- Set **Availability** to Automatic to follow the selected fertility. Rare, Uncommon, Common and Abundant aim for one eighth, one quarter, half or all eligible islands, rounded up. Space in mountains, climate, other resources and starting needs can limit the result.
- Enter `Any`, an exact number or a range under **Island limits**. For example, choose Rare and enter `2-3` for Gold. An accepted preview must have two or three uninhabited gold islands. The editor rejects impossible limits and preserves essential resources across the world.
- Set a separate cap per island for crop bonuses and mineral types. Auto uses the island's natural limits. Reset limits to clear these overrides. Whale grounds are part of island templates. Mine depletion is unchanged.
- Set the limits before picking your starting island. A new minimum can change which island shapes fit. Changing ranges or toggling the overrides clears an unlocked island selection. Lock the island in **Details** first to keep it.

**Reading the icons.** On a revealed chart, click land to see **Details** or choose the **Staple crops** overlay. Grain, potatoes and hemp (flax for rope) can grow on suitable soil even when the island's icon strip shows only other crops. The ten adjustable crops are tobacco, spices, sugar cane, cotton, grapes, cocoa, hops, silk, indigo and herbs. Their icons indicate favourable conditions. Missing a bonus can reduce effective fertility.

In a custom world, point at a discovered, nonpolar island. **Grain, potatoes and hemp** appear beside the other crops in the bottom bar. Their full green gauges show the island's staple crop suitability and stay steady as the pointer moves. On narrow screens the icons can appear to the left of the original group.

Hold **Ctrl + Shift** to check local soil from 0 to 15 and see the island bonus names. This shortcut also works if the installed artwork cannot be read.

The reading uses the ground plane, so slopes can shift the sampled spot. The game still decides where a farm can be built. Water, uncharted tiles and islands you have yet to discover give no reading.

### Food Overhaul

When Food is installed, **Resource options** offers separate starting needs even with custom limits off. Select potatoes on the starting island, a potential fishing coast, nearby grain, hops or sugar cane. Check **All players** to apply those choices to every start. Otherwise they apply to the first player. The existing nearby basics option remains independent.

Nearby means at most one quarter of the world width, with a minimum radius of 128 tiles measured between island edges. The coast check looks for a continuous flat shore with deep water. Obstacles and paths can still prevent a fishery from working. These choices do not supply goods to your houses.

## Fleet and cargo

Open **Advanced mode → Start → Fleet and cargo**. Keep the existing fleet preset or enable **Custom fleet**. Pick a trade ship to lead and up to two escorts. You can repeat a ship type. Use the second slot before the third. Set cannons separately for each vessel. The starting gold box accepts 1–100,000 or 0 to use the normal Start selection.

| Ship | Cargo holds | Maximum cannons |
| --- | ---: | ---: |
| Small trade | 4 | 0 |
| Medium trade | 6 | 4 |
| Large trade | 8 | 6 |
| Small warship | 2 | 6 |
| Medium warship | 3 | 8 |
| Large warship | 4 | 12 |

Enable **Individual cargo** with either a preset or a custom fleet. Each ship has its own tools, wood, food and bricks. The Food module labels food as Fish. Each hold carries up to 50 tons of one good. For example, 75 tons of tools and 25 tons of wood need three holds. Watch **Holds used** as you type. An overloaded ship blocks Start.

Without individual loads, shared custom cargo still goes to trade ships. With neither cargo option enabled, a custom lead ship gets the usual single-ship supplies. Trade escorts get 40 tons each of tools and wood. War escorts start empty.

### Give ships captains

With **Navy Overhaul** installed, **Start → Captain of the lead ship** applies to the lead ship of a preset fleet. For a custom fleet, choose **No captain** or level 1–10 on each ship separately. Spend earned points through the normal Navy controls. A preset with a captain needs Navy installed.

## Read the chart

The mouse wheel zooms around the pointer. The **+** and **−** buttons zoom around the centre, up to 8×. Drag to move around and choose **Fit** to see the whole world again. Click land to open **Details**, then use the preferred start button to choose an eligible island.

Use the menu above the chart to highlight matching islands in gold. Select **All climates** to restore normal colours and markers. The layers include crops, minerals, iron and salt together, whales, rivers, volcanoes, settlements, terrain estimates and safe fleet starts. A broad coast or a high count of flat tiles is a planning aid. Obstacles and construction rules can still block a warehouse.

### Edit individual islands

Click land to open **Details**. These controls are available on a revealed chart.

- **Lock island** keeps its template, position and rotation when you regenerate. Gold outlines mark locks. **Unlock island** and **Unlock all** release them for the next roll.
- **Replace island** looks for a different shape with the same climate, footprint and occupants. Some islands have no compatible replacement.
- **Rotate 90 deg.** turns an eligible island by one quarter turn. Islands with unsupported terrain or settlement data cannot rotate.
- Enable **Move by dragging** and drag land. The white outline snaps to eight-tile steps. Release to check the new position. Dragging water still pans a zoomed chart.

A successful move, rotation or replacement locks that island. The other islands stay in place during the edit. Invalid edits restore the previous chart. If a lock prevents a new layout, use **Unlock all** or return to an earlier chart. Switching to Unexplored clears island edits and hides the chart.

**Regenerate map** rolls another seed. **Previous** and **Next** restore up to ten maps during the current visit to the editor. Individual island edits get their own history entries. Other settings changes on the same seed update the current entry. Rolling a new map after going back replaces the forward history. Use a preset to keep a favourite beyond this session.

## Share a world

Open **Presets → Copy world code**. Send the copied text to another player. They can copy it and choose **Paste world code** in their own editor. This includes the generator version, seed, starting selection and world rules. A code contains no saved game or map assets. Use matching generator versions and compatible game features. Copy seed alone leaves the other settings out.

A covered chart hides resource matches, starting markers, island details and generated counts. Opening a revealed map from history, a preset or a pasted code asks first. Update 4 reads presets and world codes from Updates 1–3. Earlier automatic presets retain the previous distribution. Use **Reset limits** to switch them to the new automatic distribution. Earlier custom limits use the new distribution when regenerated. Existing saves keep their original islands and resources. Older editors cannot read Update 4 codes. Use matching Food and Navy modules when your settings depend on them.

## Explore in two layers

With **Unexplored**, land and sea start dark. Your ships, scouts and settlements uncover each tile when its centre comes into sight. The edge follows your sight radius even when only part of an island is visible. Navy captain bonuses extend sight when installed.

With **Strict line of sight**, visited areas turn grey on the main map when your observers leave, retaining about 60% of their original colour at normal brightness. Buildings retain their last seen appearance and moving enemies disappear. Sail back or move a scout into range to restore full colour and current information.

**Strict line of sight** hides wild animals, birds, whales and dolphins beyond your observers' range in all three map modes. Animals continue to move while hidden. Known resource markers remain on the chart.

**Geography revealed** shows all land and sea from the start. With **Strict line of sight**, terrain outside current sight keeps about 60% of its colour. **Reveal all activity** keeps charted terrain in full colour and leaves unknown areas covered. **Fully explored** retains its original terrain display. The minimap follows discovery at its own resolution and keeps its usual colours.

In new **Geography revealed** and **Unexplored** worlds, finding a mountain and discovering its mineral deposit are separate. A scout or a captain with the Navy Survey skill can discover the mineral. Its symbol stays visible after discovery. Older saves keep any discoveries they already recorded, including flags inherited from earlier island templates.

### Returning to an older save

Previously discovered 8×8 blocks stay fully charted. New exploration is recorded tile by tile. The game recalculates current sight from your observers on load.

**Save under a new name** if you may want to play that world in an earlier build. A save containing partial blocks needs this build or a later version that supports tile discovery. The extra exploration data uses up to 512 KiB on a Huge world.

## What was checked for Update 4

The [hidden editor checks](../tests/test_world_menu4.py) exercise real Windows controls in single-player mode with the game closed or in a separate process. They cover four display scales, disabled inputs, v8 preset import and v9 round trips. The feature guides describe the native fixtures and their limitations.

All 12 single-player runtimes compiled and reproduced the same offline plans, including directed ports, two settlements per culture, old defaults and all 13 layouts. The multiplayer-enabled runtimes and adapters compiled only. Multiplayer remains untested.

In a separate single-player installation with Food and Navy, the in-game preview and generated world agreed on all 32 islands. The first save matched the terrain, crops, minerals and Living World rules. All eight selected cultures had structures on two islands apiece. The in-game reload preserved all 157,312 charted tiles (15% of the world), an island name entered in the exploration log, both captains at levels 8 and 3, their progress and the cargo. Two pirate vessels moved between saves and retained ten cannons each. All five player Food profiles matched in the running game. This check does not establish long-term raid frequency, Venetian prices or disaster pacing.

**Known issue with Venice in this combination.** In a 1024 × 1024 world with seed `1748712660`, the Venetian town lost all 46 households between 129 and 149 game seconds. After loading an earlier save, the town still had all households at 35 seconds. At 174 seconds, without another reload, ruins covered all 244 residential tiles. The trading post remained. Both runs were within the 15-minute disaster grace period.

The Venetian owner used the same Food profiles as the player. Its warehouse had Fish but none of the other four foods. The [combined household diet](FOOD_OVERHAUL.md#combined-food-and-housing-progression-in-0110-beta1) is a possible cause. Similar damage appears in older Food-enabled Update 3 saves. The cause and any impact on merchant visits remain unconfirmed.

## What was checked for Update 3

The [editor tests](../tests/test_world_menu3.py) exercise the new controls in hidden Windows dialogs. The [resource tests](../tests/test_world_resources3.py) cover disabled overrides, distribution, limits and Food guarantees. The [fleet tests](../tests/test_world_fleet3.py) check synthetic single-player scenes. The [soil tests](../tests/test_world_soil.py) use synthetic terrain, a display buffer and a hidden Windows crop strip at multiple scales. The [format tests](../tests/test_world_geo_formats.py) cover older presets, shared codes, history and the expanded preview.

An offline comparison of the 12 single-player runtimes used seed `3498395320`, 24 mixed islands and zero spacing. It reproduced the Update 2 Trade crossroads plan with the legacy automatic settings. The variants agreed on the customised resource plan and reproduced all 13 layouts with a custom fleet.

The Food and Navy planner also generated seeds 1–100 with 24 mixed islands, Medium fertility, all cultures, Pirates and Venetians. Each seed ran twice with automatic distribution and twice with custom limits. Both sets reproduced their plans and included all ten crop bonuses and all five minerals on uninhabited islands. Smaller worlds or tighter limits may give different results. The 12 combined runtime and menu adapter pairs were compiled only. No multiplayer tests were run.

In a single-player game with Food and Navy, we replayed seed `1748712660` with the same settings before and after the balance changes. Of 14 uninhabited islands, 11 had minerals (previously 3) and 10 had crop bonuses (previously 7). The save matched all 24 preview islands, both starting captains and their cargo.

With **Geography revealed** and **Strict line of sight**, all 21 deposits started undiscovered. The tint outside sight and the three extra crop icons with steady green gauges displayed correctly before and after an in-game reload. After the lead captain took Survey, the next save recorded one salt deposit known to the player. Both ships retained their captains and cargo. All five Food consumption profiles matched the expected values in the running game.

## What was checked for Update 2

The [Windows editor test](../tests/test_world_geo_editor.py) runs the actual controls in a hidden window with the single-player planner. It checks dragging, rotation, replacement, locks across regeneration, undo, failed moves, hidden maps and the Navy option. The [format tests](../tests/test_world_geo_formats.py) exercise old presets, world codes and both preview sizes. The [Navy save test](../tests/test_navy_save.py) emulates the ship reader and writer for all ten captain levels.

All 12 current single-player build variants generated the same geography in an offline comparison with seed `123456789`, 24 islands and zero spacing. Each variant generated all 13 layouts, replayed each seed and generated each layout again with one locked island. These 468 plans check the DLL output before starting a game.

In a subsequent Update 2 single-player check, the two saves from a Trade crossroads world matched its 24 islands and level 7 lead captain. All charted tiles survived the in-game reload. The 12 combined builds and their menu adapters compiled. No multiplayer tests were run. Multiplayer exploration remains local to each renderer. Network saves still use the game's own save path.
