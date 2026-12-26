# World Settings editor

This guide covers the unreleased Update 2 branch. Select **World Settings** in Setup and install into a fresh managed copy. Food, Bug Fixes, Culture Buildings, Navy and Local-host multiplayer remain optional.

The current combined installation builds the same editor and tile discovery for single-player and the local host. The host chooses the shared world in the game. Everyone needs matching builds and mods. Existing room restrictions still apply. In particular, eight human slots require standard visibility, no AI opponents and no custom starts, including New World. **Multiplayer gameplay has not been tested for these updates.**

## Start a world

Choose a single-player endless game and a flag. Pick **Original game** to use Anno's own generator, **Custom world** to see a chart or **Terra Incognita** to start with a covered chart. The blind choice hides the map before the first preview appears. Campaigns and tutorials keep their usual flow.

**Overview** gives you the main choices on one page. Choose **Advanced mode** for detailed settings. **Simple mode** brings you back. Both views use the same controls, so your settings carry over. An advanced choice still applies while its page is hidden. For example, a saved climate range can affect the island count on Overview.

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

### Give the first ship a captain

With **Navy Overhaul** installed, open **Advanced mode → Start → Captain of the lead ship**. Choose **No captain** (the default) or level 1–10. Only the lead ship gets an officer. Spend earned points through the normal Navy controls. A preset with a captain needs Navy installed.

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

A covered chart hides resource matches, starting markers, island details and generated counts. Opening a revealed map from history, a preset or a pasted code asks first. Update 2 reads Update 1 presets and world codes with the new options set to defaults. New codes and presets include the island edits and require the newer editor.

## Explore in two layers

With **Unexplored**, land and sea start dark. Your ships, scouts and settlements uncover each tile when its centre comes into sight. The edge follows your sight radius even when only part of an island is visible. Navy captain bonuses extend sight when installed.

With **Strict line of sight**, visited areas turn grey on the main map when your observers leave, retaining about 60% of their original colour at normal brightness. Buildings retain their last seen appearance and moving enemies disappear. Sail back or move a scout into range to restore full colour and current information.

**Strict line of sight** hides wild animals, birds, whales and dolphins beyond your observers' range in all three map modes. Animals continue to move while hidden. Known resource markers remain on the chart.

**Reveal all activity** keeps charted terrain in full colour and leaves unknown areas covered. Geography revealed and Fully explored keep their earlier rendering. The minimap follows discovery at its own resolution and keeps its usual colours.

### Returning to an older save

Previously discovered 8×8 blocks stay fully charted. New exploration is recorded tile by tile. The game recalculates current sight from your observers on load.

**Save under a new name** if you may want to play that world in an earlier build. A save containing partial blocks needs this build or a later version that supports tile discovery. The extra exploration data uses up to 512 KiB on a Huge world.

## What was checked for Update 2

The [Windows editor test](../tests/test_world_geo_editor.py) runs the actual controls in a hidden window with the single-player planner. It checks dragging, rotation, replacement, locks across regeneration, undo, failed moves, hidden maps and the Navy option. The [format tests](../tests/test_world_geo_formats.py) exercise old presets, world codes and both preview sizes. The [Navy save test](../tests/test_navy_save.py) emulates the ship reader and writer for all ten captain levels.

All 12 current single-player build variants generated the same geography in an offline comparison with seed `123456789`, 24 islands and zero spacing. Each variant generated all 13 layouts, replayed each seed and generated each layout again with one locked island. These 468 plans check the DLL output before starting a game.

The 12 current combined builds and their menu adapters compiled. No multiplayer tests or live game sessions were run for Update 2. Multiplayer exploration remains local to each renderer. Network saves still use the game's own save path.
