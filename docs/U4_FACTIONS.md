# Update 4 · Pirates and trade

Open **Players → Pirates and trade** in a custom world. Keep **Pirates** or **Venetians** checked on Players to enable that faction. Existing reinforcement frequency, cannon strength and merchant frequency still apply. The new controls below are for single-player games, including single-player in installations with the multiplayer module selected.

## Pirates

| Control | Effect |
| --- | --- |
| Appearance | Immediately requests the first ship at the first eligible controller update. Early, Normal and Late require one, three or six qualifying towns respectively, plus the reinforcement wait. |
| Starting patrol | Small patrol requests one opening vessel. Established fleet requests two. The opening patrol is independent of the town count and gets at most one ship per update. Normal leaves the opening to the appearance rule. |
| Fleet size | Small permits one active ship and Large permits four. Normal follows the native level, ship census and qualifying towns. The starting patrol raises the minimum fleet limit if needed. |
| Reinforcements | Disabled allows the initial fleet only. Limited allows up to three fleet allocations in total. Unlimited allows replacements without a lifetime cap. Native Normal also has no lifetime cap. Each respects the active fleet limit. |
| Aggression | Controls how often pirate captains reassess patrol areas. Defensive waits longer, Aggressive and Relentless consider new orders more often. Diplomacy, attacks and navigation remain under native control. |
| Patrol area | Local waters favours targets within 80 tiles of the pirate island centre and Regional within 224, using the game's weighted distance. The chart centre is the fallback if the pirates have no town. Entire world allows unrestricted search. |
| Preferred targets | Prioritises already eligible hostile owners with a trading vessel or warship in the selected area. The engine can still choose a different target. |

A qualifying town has more than 20 residents in native population tier index 2 or over 280 inhabitants in total. The reinforcement wait follows the [existing frequency and strength options](WORLD_FACTION_ACTIVITY.md). When a custom fleet is due, the game tries clear outer shipping lanes and defers the request if every candidate overlaps land or another vessel. Turning off pirates takes precedence over all patrol options.

The regular controller can centre its search on a preferred ship. The separate Classic-family controller uses owner priorities without that extra steering. Patrol areas are preferences. Ships can travel beyond them.

## Venice

**Small** caps the merchant fleet at one vessel, or two with Frequent trade. **Large** waits for native settlement demand to produce the first trader, then targets three, five or ten traders for Rare, Normal or Frequent trade. A larger fleet creates more opportunities to trade. Actual visits depend on ports, routes, travel and demand.

**Generous** settles qualifying trades at a 20% advantage to the other party. **Expensive** favours Venice by the same amount. The original trade screen shows the base quote. The credit or surcharge applies to actual cash exchanged after a successful transfer of at least one ton, rounded down to whole coins. It skips internal transfers, cannon exchanges, barter and adjustments that would leave a treasury negative or overflowing. With Navy enabled the registered Navy trade handler still runs first.

The existing hold capacities, lists of goods, routes and time between visits remain in the native game.

## Saves and verification

For a new custom-world save, the game records the reinforcement timer, creation count and up to ten surviving pirate ships with more than six cannons. When the original loader reduces a matching pirate hull to six guns, the mod restores its recorded armament through the original setter. Only recorded counts from seven through eighteen are accepted. Capture and restoration require a live pirate-owned hull of the correct type. Older saves without a record cannot recover equipment already lost.

The implementation verifies private controller identity and exchanges selected simulation dispatch pointers in memory. It leaves executable instructions and installed game files untouched. An unmatched world falls through to the original handlers.

[Offline tests](../tests/test_world_factions4.py) exercise synthetic controllers, opening fleets, reinforcement timing and limits, the town census, trade settlement and cannon restoration. Local module checks verify AMD64 dispatch slots for both controller families with and without Food, plus the ship setter and trade handler. These checks do not establish the frequency of actual raids, visits, ship creation or the appearance of the controls in a running game. No multiplayer testing was performed.
