# Update 4 exploration

Choose a **Custom world** and open **Charts and sight** in the advanced in-game editor. The original options still control whether the world begins unexplored, with geography known or fully explored. Enemy activity remains a separate choice.

## Sight and starting charts

Enter **0** for the usual 48 tiles or **8–128** for a custom range. Ship, troop and scout, and settlement ranges can differ. The building setting extends the settlement's occupied bounds. Military sight uses living land units and excludes embarked troops. In Terra Incognita, the Navy captain's chart bonus of 8, 16 or 24 tiles adds to that ship's chosen range. For example, 32 tiles with a 16-tile bonus gives 48 tiles of sight.

The **Initial chart** setting applies to Unexplored worlds.

| Choice | Geography known at the beginning |
| --- | --- |
| Unexplored | Only the normal observation of your fleet and other observers. |
| Starting region | The starting island's rectangle and a 16-tile margin. If there is no assigned island, the chart uses the closest island rectangle to the first ship. |
| Partial chart | A region expanding in square rings around your fleet, rounded to the closest 8 × 8 chart block. Choose 1–90%. Zero selects 10%. |

Partial chart size is the starting allowance. Normal sight can add more terrain immediately. Sailing continues to uncover individual tiles. Initial charts grant geography only. They do not survey minerals, establish contact or provide live enemy sightings beyond strict sight. Loading a single-player save keeps its chart and does not issue a new allowance.

## Reading the chart

- **Black**, **Dark blue** and **Parchment** cover unknown terrain and sea in the main view. The minimap keeps its existing palette.
- Buildings outside your sight stay visible as you last saw them, under the grey fog. When a ship, unit or settlement brings the area back into view, the buildings update. Earlier Update 4 saves, presets and world codes still load and their old highlight choice is ignored.
- During play, press **Ctrl + Shift + L** to open the exploration log. It shows the percentage of terrain and sea charted and how many islands you have discovered through contact. The list excludes islands with no known land. Point at an island when opening the log to select it where the native status bar can identify it.
- Choose an island and enter a chart name of up to 23 characters. Select **Record name** to keep it. Clear the field and record again to remove it. Hold **Ctrl + Shift** over discovered land to see the name alongside the soil reading. Chart annotations leave the game's actual settlement names alone.

## Saves and team play

Single-player chart names are stored in the checksummed `WSCHART` record. Earlier charts remain readable. A save containing names requires a reader that understands the `NMS1` extension. Keep a separate save before returning to an older version.

The combined build uses explicit vision groups from the match settings. Shared charts add geography observed by members of that group. Shared sight also includes their current observations. A trade relationship or alliance alone does not grant sight. The renderer keeps this information locally. Network saves still follow the native path and do not include local chart names or single-player settlement memory.

## Verification

The [single-player fixtures](../tests/test_world_explore4.py) exercise the chart and observer code on synthetic terrain, including a simulated captain bonus, once-only initial charts, legacy chart loading, Unicode names and rejection of malformed records. These checks do not establish live rendering, keyboard interaction, equipment transfers, save compatibility with older readers or multiplayer behaviour.
