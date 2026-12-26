# World Settings in single-player

This branch updates the single-player editor. Install World Settings in a fresh managed copy with **Local-host multiplayer** unchecked. The previous beta download and the combined LAN installation still use the previous editor. Food, Bug Fixes, Culture Buildings and Navy remain optional.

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

## Read the chart

The mouse wheel zooms around the pointer. The **+** and **−** buttons zoom around the centre, up to 8×. Drag to move around and choose **Fit** to see the whole world again. Click land to open **Details**, then use the preferred start button to choose an eligible island.

Use the menu above the chart to highlight matching islands in gold. Select **All climates** to restore normal colours and markers. The layers include crops, minerals, iron and salt together, whales, rivers, volcanoes, settlements, terrain estimates and safe fleet starts. A broad coast or a high count of flat tiles is a planning aid. Obstacles and construction rules can still block a warehouse.

**Regenerate map** rolls another seed. **Previous** and **Next** restore up to ten maps during the current visit to the editor. Edits to the same seed update the current entry. Rolling a new map after going back replaces the forward history. Use a preset to keep a favourite beyond this session.

## Share a world

Open **Presets → Copy world code**. Send the copied text to another player. They can copy it and choose **Paste world code** in their own editor. This includes the generator version, seed, starting selection and world rules. A code contains no saved game or map assets. Use matching generator versions and compatible game features. Copy seed alone leaves the other settings out.

A covered chart hides resource matches, starting markers, island details and generated counts. Opening a revealed map from history, a preset or a pasted code asks first.

## Explore in two layers

With **Unexplored** and **Strict line of sight**, unexplored land and sea stay dark. Previously visited areas turn grey on the main map when your observers leave, retaining 37.5% of their original colour. Buildings retain their last seen appearance and moving enemies disappear. Sail back or move a scout into range to restore full colour and current information. Settlements also provide sight. Navy captain bonuses extend sight when installed.

**Strict line of sight** hides wild animals, birds, whales and dolphins beyond your observers' range in all three map modes. Animals continue to move while hidden. Known resource markers remain on the chart.

**Reveal all activity** keeps charted terrain in full colour. It leaves unknown areas covered. Geography revealed and Fully explored keep their earlier rendering. The grey layer uses current observers and the existing saved exploration chart. It adds no new save data and does not change the minimap palette.
