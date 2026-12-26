# Disaster progression in World Settings Update 4

Enable disasters and select the individual hazards in the in-game editor. Open **Disaster progression** to tune how those hazards can begin. Leaving the new controls at their defaults preserves the existing schedules. These rules apply to automatic hazards in generated games. They leave scripted scenarios and original games alone.

| Setting | What changes |
|---|---|
| Grace period | Suppresses new automatic disasters for the first 0–120 game minutes. |
| Recovery time | Requires 0–120 game minutes between admitted outbreak attempts anywhere in the world. The timer begins at admission. |
| Frequency progression | Fixed uses your selected frequencies throughout. A 60-minute ramp starts one frequency step lower, reaches your selected frequency after 30 minutes and rises one step higher after 60 minutes. A 120-minute ramp doubles those times. The ramp starts after the grace period. |
| Simultaneous disasters | Unlimited or 1–5. Each town with burning buildings counts once for fire. Each town with infected buildings counts once for plague. Each island with a drought and each active earthquake or eruption counts separately. An existing outbreak can still spread. |
| Regional risk | Increases fire and drought risk in Prairie and Steppe climates and plague risk in Jungle. Polar and Tundra reduce those risks. Earthquake and eruption checks still use their global schedules. |
| Advance warning | Holds qualifying outbreaks for 30 game seconds. A short in-game forecast lists hazard types. Foreign town fires and plagues do not generate alerts for you. |
| Fire and plague severity | Mild suppresses further automatic starts of the same kind in a town while an outbreak continues. Normal uses the original building selector once. Severe requests a second ignition or infection. The game still controls target eligibility, spread, damage, mortality and recovery. |

Progression and regional adjustments combine on the existing Rare, Normal and Frequent scale. A disabled type stays disabled. The game still rolls for events and chooses eligible targets, so expiry of a timer never guarantees an outbreak. The simultaneous limit and recovery time apply across all islands, including inhabited ones.

Only one forecast per hazard can be pending. Additional candidates of that type are skipped until it resolves. At dispatch, the game checks the target, active limit and recovery period again. An ineligible forecast can expire without causing damage. A forecast may arrive or expire while the player is away from the game window. The optional display never controls simulation time.

## Compatibility and evidence

The single-player Living World checkpoint carries the selected rules, recovery deadline and five pending records. The records use simulation seconds, island and city indices, owners and positions. The game resolves live objects again after loading. Existing saves without this extension remain on their previous settings.

The new scheduler uses the existing eight History Edition disaster hooks. The World clock getter in AnnoWelt at RVA `0xd196e` returns the saved base plus the current simulation counter divided by 500. The corresponding save and load sites are `0xe1742` and `0xe0e7d`. The two city selection calls at `0xb1c6b` and `0xb1d5f` lead to the fire and plague routines. The city building list uses the native count and indexing layouts at `0xa63a3` and `0xa6330`. The island event scan follows the tick at `0x37820` and excludes the separate removal queue from its traversal.

[Automated checks](../tests/test_world_disasters4.py) compare read-only instruction bytes with the pinned History Edition world module and run the staged callbacks against synthetic Windows records. The tests replace the final native creation calls with counters and exercise checkpoint encoding and restoration. Actual outbreak pacing, warnings on screen, severity in a populated town and long-session save compatibility still need in-game verification. No multiplayer testing was performed.
