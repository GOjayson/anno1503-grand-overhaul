# Navy Overhaul

**Academy 0.2.0-dev.12 · Anno 1503 History Edition for 64-bit Windows · v0.13.0-beta.1 candidate**

Navy Overhaul adds transferable captains and **43 skills across eight tabs**. An Admiral can learn **10 regular skills and one legendary specialization**. The officer’s career travels with the save.

At your shipyard, recruit a new captain for **5,000 gold**, transfer or swap captains for **2,500 gold**, or [reset an officer’s skills](#resetting-a-captain) for **10,000 gold**. Sailing earns **1 XP per 16 tiles** until level 5. From level 5 onward, only damaging or sinking enemy ships earns XP. Earlier saves keep each officer’s level, training and progress toward promotion.

All three warship classes sail faster. Train **Pursuit** to close on a fleeing ship. Each ship-to-ship cannonball has a **70% chance to hit**, rising to **80%** with Aim and **90%** with Marksman.

The **v0.13.0-beta.1 candidate** includes Navy as an optional feature. The v0.12.0-beta.1 ZIP predates this integration. The separate development launchers remain available for earlier single-player trials.

[Setup](#navy-in-setup) · [Playing](#playing-the-development-build) · [Ranks and XP](#ranks-and-xp) · [Skill guide](#skill-guide) · [Speeds](#sailing-speeds) · [Cannon fire](#ship-to-ship-cannon-fire) · [Saving](#saving) · [Verification](#build-and-verification)

## Navy in Setup

Close Anno, open the current local **Anno1503OverhaulSetup.exe** and choose
a fresh modded copy. Select **Navy Overhaul**. Clear **World Settings** for
Navy alone, or combine Navy with any of the five other gameplay features.
Use **Check installation**, **Install selected features** and **Start Anno**.
The [installer guide](INSTALLER.md#navy-overhaul-in-development) covers
profiles, Help, language packs and restoration.

| Selection with Navy | What to expect |
| --- | --- |
| World Settings | Choose **Custom world** in single-player or prepare a World Settings map on the host. In Terra Incognita, ship chart range starts at 48 tiles and reaches 72 with Lookout, Nest and Explore. Survey lets captains discover deposits from sea. |
| Food overhaul | Start a new endless world with the five foods and three Tavern drinks. Keep previous worlds with their original installation. |
| Culture Buildings and Bug Fixes | Both remain optional. Setup preserves the existing building icons when adding captain controls. With Food and Bug Fixes, the city statistics correction also applies. |
| Local-host multiplayer | Use the same build and gameplay options on both PCs. Both modes use one game launch. With World Settings, the host and guest still follow the [custom map steps](MULTIPLAYER.md#start-a-two-player-lan-match). |
| In-game help | Press **F1** and open **Grand Overhaul**. Each player can choose Help independently. The [localized articles](#optional-in-game-help) explain the options selected for that copy. |

**Use a new manual save slot.** Keep older copies and their saves together.
For multiplayer, keep each PC’s own save from the same checkpoint and use
the same LAN names. See [saving](#saving) before loading a Navy career.

### Multiplayer orders

The local build queues recruitment, training, transfers, swaps and skill
resets for the next synchronized game update. Wait for the Captain panel to
update before repeating a command. In same-flag co-op, both players control
one fleet. A teammate’s change can invalidate a pending order. In Terra
Incognita, each flag sees its own discoveries. The extra range alone cannot
reveal undiscovered islands or mineral deposits.

### What has been tested

Automated checks cover the [combined game files and interface](../tests/test_navy_layers.py),
[Setup controls](../tests/test_selector_layout.py) and [localized Help](../tests/test_ingame_help.py).
The Help tests render 63 gameplay combinations in each of six languages.
Separate offline checks generated Help from Dutch retail files for all 32
selections that include Navy. Tests with simulated multiplayer views cover
the four chart radii. These checks do not establish live gameplay or save
compatibility.

The [earlier live trials](#dev12-checks) used Dutch single-player **Add-On**
development copies. Later tests on the integrated build covered captain
recruitment, training and reloading in single-player. A Dutch Classic
[two-player LAN test](MULTIPLAYER.md#navy-overhaul-in-the-local-build)
with prepared fleets covered separate orders, repairs, combat XP and two
reloads. On generated maps, two players reloaded games with separate
flags and with one shared flag. In a separate co-op test with early
shipyard access and extra bricks, the guest recruited a captain and the
host trained Rigging. Both players saw the same captain and skill after
reloading. See the
[co-op reload instructions](MULTIPLAYER.md#resume-co-op-in-the-development-build).
The project owner also reported extended multiplayer play. Simultaneous
captain orders and mixed-language multiplayer remain unverified.

## Playing the development build

1. For the current integration, use [Setup](#navy-in-setup). For the older single-player trials, close Anno and [build the separate copy](#separate-single-player-builds) first. Use [NAVY_OVERHAUL.cmd](../NAVY_OVERHAUL.cmd) for Navy alone or [NAVY_WORLD_SETTINGS.cmd](../NAVY_WORLD_SETTINGS.cmd) for both mods. With World Settings, wait for activation at the main menu.
2. Start an Add-On game. Choose Terra Incognita in a new custom world to try the extra chart range. **Use a new manual save slot.** An independent installation can still share Anno’s save folders and autosave slots.
3. Select one ship you own. Open the **Captain** scroll immediately below the automatic trade route arrow on the left edge of the ship panel.
4. Let the ship stop beside one of your shipyards. If it has an active route, order or repair, let it finish or stop it first. In the **Shipyard** section of the Captain panel, choose **Recruit 5,000 gold** and confirm on the same row. Each new Ensign costs 5,000 gold and starts at level 1 with one skill point.
5. Pick one of the eight illustrated tabs below the officer’s name. Hover over a tab to identify the discipline or a skill to read its full effect. Clicking a gold plus spends a point. Training is available at sea.
6. To move an officer, bring a second ship you own to the same yard. Both ships must be idle. Select the ship carrying the captain and click the destination row to cycle through eligible vessels. Choose **Transfer** to fill an empty post or **Swap** to exchange officers. Click **Confirm 2,500 gold** on the same row. A swap costs 2,500 gold in total. The game rechecks both ships, the captains, your gold and the common yard before charging you. A change of target or an expired confirmation cancels the move.

The officer takes their name, XP, partial sailing distance, skills, cooldowns and position in the volley cycle. Cannons, health, cargo, troop passengers, orders and recent combat stay with the hull. The game recalculates both ships’ speeds and clears their old scouting reports. The current build has no officer reserve. Transfer veterans before selling or scuttling ships. Losing a hull can cost you its captain.

### Cargo and troops

- **Commerce → Cargo → Loading → Holds** adds 10 tons to each existing 50-ton slot. An eight-slot merchant gains 80 tons. The gauge uses the selected ship's capacity. At 50 of 60 tons, five sixths of the bar is filled. The manual trade buttons still use the standard increments.
- **Naval Warfare → Shore → Troops** adds one berth per three standard berths, rounded down, up to 12. A large merchant goes from 3 to 4, a small warship from 6 to 8, and a medium warship from 8 to 10. Large warships already have 12. Small and medium merchants have two. The skill stays locked on those three classes. A trained officer keeps it while serving on them.
- To give up an allowance, unload every slot above 50 tons or disembark troops from the extra berths first. A soldier in berth 10 still occupies an extra berth even if berth 1 is empty. A swap checks both ships and allows equivalent allowances. The yard rechecks at confirmation before charging gold.

### Resetting a captain

1. Stop the captain’s ship at a shipyard you own. A single ship is enough.
2. Open **Captain → Shipyard** and click **Reset skills 10,000 gold** below the transfer controls.
3. Click **Confirm 10,000 gold** on the same row. To cancel, switch tabs or select another ship.

The captain keeps their name, ship, rank, XP and partial progress toward the next sailing XP. A reset clears all training, skill cooldowns and the volley cycle. It returns the full point allowance for the current level. An Admiral has **10 regular points and one legendary choice** available afterward. The hull retains its damage, cargo and recent combat status.

All shipyard purchases require enough gold at confirmation. Reset is disabled if the officer has no skills to refund. Once confirmed, you can train immediately. To try the new skills, spend three points on **Rigging → Helm → Pursuit** in Seamanship and two on **Aim → Marksman** in Accuracy.

### Reading the tree

The selected tab lights up. Its title counts the skills learned in that discipline. An arrow turns gold when its starting skill is learned. On the Gunnery page, Gun Drill opens Gunners and Damage. Gunners leads to Chain and Volley, while Damage leads to Double.

| Marker | Meaning |
| --- | --- |
| Green check | Learned. Effects such as emergency repairs still need their stated conditions. |
| Blue check | Learned but inactive on this hull. Check its guns or whether it has room for extra troops. |
| Gold plus | The captain can learn this skill now. |
| Padlock | Follow the arrow back to a prerequisite. On the crown tab, check the officer’s level and legendary choice. |
| Grey without a lock | No point is available. A vacant ship needs a captain first. |

**Learned bonuses** lists the effects across all disciplines. When there are more than three entries, use `<` and `>` beside **Bonuses** to cycle through up to four pages. Upgraded reload, accuracy, peace speed and sight appear once at their current total. Both tiles stay checked. Watch and Signals display live reports here when available.

**Watch** counts every hostile ship in range, including ships standing still or sailing away. Its six-second banner names your ship and gives a count. **Signals** gives the bearing and distance of the nearest hostile getting closer. Sailing toward a stationary enemy also counts. The two warnings work while you manage another ship or building. Watch normally covers 20 tiles, Signals covers 16, and learning both extends Signals to 20. With Nest and Grand Explorer both can reach 22.

Each warning rearms after contact clears, with a 30-second simulation cooldown per ship and warning type. Up to three banners can appear together. If the game is in the background or all three spaces are busy, a pending warning retries while contact persists. The banner uses a Windows overlay and needs a foreground game window. Exclusive fullscreen visibility still needs testing. Click a checked skill for the current report. Reports update about once per simulation second and show “unavailable” if a fleet list is incomplete.

### Ranks and XP

Captains start with one regular point and gain one per promotion. The XP counter shows how far you are into the current level. For example, 600 career XP shows as **100/400 XP** at level 3. Admirals also get one legendary choice. You can save points or spend them across disciplines.

| Rank | Level | Career XP at this level | XP to next level |
| --- | --- | --- | --- |
| Ensign | 1 | 0 | 200 |
| Ensign | 2 | 200 | 300 |
| Lieutenant | 3 | 500 | 400 |
| Lieutenant | 4 | 900 | 500 |
| Commander | 5 | 1,400 | 600 |
| Commander | 6 | 2,000 | 700 |
| Captain | 7 | 2,700 | 800 |
| Captain | 8 | 3,500 | 900 |
| Commodore | 9 | 4,400 | 1,000 |
| Admiral | 10 | 5,400 | Maximum |

Sailing alone can take a new captain to **level 5** after 22,400 tiles. At 1,400 career XP, sailing stops contributing, even if the ship continues on an automatic route. To earn the next 600 XP for level 6, the captain must fight enemy ships. Hover over the Captain scroll for a reminder.

| Action | XP | Conditions |
| --- | --- | --- |
| Sail 16 map tiles | 1 | Levels 1–4 only. Manual sailing, combat movement and automatic trade routes all count, including empty runs. Partial progress carries over between trips, ships and saves. |
| Damage an enemy ship | 5 | Each cannonball that removes HP from a surviving enemy ship counts separately, including the second ball from Double Shot. |
| Sink an enemy ship | 25 total | Replaces the 5 XP for the sinking hit. No extra XP for pirates or assists. |

At impact, the firing ship must still be alive, have a captain and be hostile to the target. Hits on friendly or neutral ships, misses, hits that cause no damage and attacks on buildings give no XP. Waiting, turning in place, taking damage, repairs, scouting, trades and deliveries give no XP of their own. All XP stops at Admiral.

## Skill guide

The tables follow the eight tabs from left to right. **Requires** names the preceding tile as it appears in the panel. A dash marks a starting skill. Timers use simulation time. A ship counts as out of combat once 15 seconds have passed since its last firing or damage event.

### Gunnery

| Tile | Skill | Requires | Effect |
| --- | --- | --- | --- |
| Gun Drill | Gun Drill | — | Shortens reload time by 5%. |
| Gunners | Experienced Gunners | Gun Drill | Raises the total reload reduction to 10%. |
| Damage | Master Cannoneers | Gun Drill | Adds 15% to cannon damage at launch. |
| Chain | Chain Shot | Gunners | A damaging hit slows a surviving hostile ship’s sailing by 20% for 8 seconds. Another hit refreshes the duration. |
| Double | Double Shot | Damage | Fires an extra cannonball on an eligible ship or shore attack, at most once every 20 seconds. Both balls share one reload. |
| Volley | Coordinated Volley | Gunners | Repeats a cycle of two reloads shortened by 25% and one lengthened by 20%. Applies after the Gunners reduction. |

### Accuracy

The second tab, marked with a gunsight, shows the current chance to hit a ship. These skills require cannons to take effect.

| Tile | Skill | Requires | Effect |
| --- | --- | --- | --- |
| Aim | Aim | — | Raises the chance to hit a ship from 70% to 80% per cannonball. |
| Marksman | Marksman | Aim | Raises the chance from 80% to 90% per cannonball. |

### Naval Warfare

| Tile | Skill | Requires | Effect |
| --- | --- | --- | --- |
| Pirates | Pirate Hunter | — | Adds 10% damage against ships belonging to the hostile pirate faction. |
| Bounty | Bounty Hunter | Pirates | Awards 150 gold for sinking a hostile pirate ship. |
| Shore | Shore Bombardment | — | Adds 15% damage to buildings hit by a naval projectile. |
| Siege | Siege Cannons | Shore | Extends coastal attack range by one tile. Ship-to-ship range stays the same. |
| Troops | Troop Quarters | Shore | Adds 1 berth per 3 on eligible ships, up to 12. See [Cargo and troops](#cargo-and-troops). |
| Towers | Harbour Breaker | Shore | Adds 25 percentage points against watchtowers and cannon towers, giving a 40% shore bonus on those targets. |

### Survival

| Tile | Skill | Requires | Effect |
| --- | --- | --- | --- |
| Repairs | Carpenter | — | Shortens the interval between shipyard repair steps by 10%. Cost and repair amount per step stay the same. |
| Patch | Emergency Repairs | Repairs | Outside combat, restores 1% of maximum health every 10 seconds up to 25% health, including while sailing. |
| Timber | Master Carpenter | Patch | While idle outside combat, spends 1 ton of wood to repair 5% every 10 seconds up to 50% health. |
| Rudder | Reinforced Rudder | — | Halves the speed penalty from hull damage. |
| Hull | Watertight Compartments | Rudder | Reduces damage by 20% when the hull is already below 30% health before the hit. |
| Stand | Last Stand | Hull | Survives a fatal projectile hit with 1 HP. Recharges in 120 seconds. |

Automatic repairs pause during shipyard repairs. A ship assigned to a trade route keeps its wood for freight, even when the route is stopped. On each repair check the captain attempts Patch first, then Timber and then Refit, stopping after the first successful repair.

### Seamanship

| Tile | Skill | Requires | Effect |
| --- | --- | --- | --- |
| Rigging | Improved Rigging | — | Increases sailing speed by 5% outside combat. |
| Helm | Experienced Helmsman | Rigging | Turns 20% faster on the spot. |
| Pilot | Master Navigator | Helm | Raises the total sailing speed bonus outside combat to 10%. |
| Watch | Vigilant Crew | — | Raises an on-screen alert and counts hostile ships within 20 tiles, or within the ship’s observation radius if larger. |
| Pursuit | Pursuit | Helm | Adds 15% sailing speed during an active attack on a hostile ship. Replaces the peace speed bonus while chasing. |

### Commerce

| Tile | Skill | Requires | Effect |
| --- | --- | --- | --- |
| Cargo | Cargo Organization | — | Halves the speed penalty from carrying goods. |
| Loading | Efficient Loading | Cargo | Cuts the loading and unloading wait on automatic routes by 25%. |
| Holds | Deep Holds | Loading | Increases each cargo slot from 50 to 60 tons on this ship. |
| Bargain | Negotiator | — | Returns 5% of the actual price paid on a foreign purchase. |
| Sales | Experienced Merchant | Bargain | Awards 5% extra on foreign sales. |
| Magnate | Trade Magnate | Sales | Awards 5 gold for an automatic delivery of at least 1 ton, at most once every 30 seconds. Domestic deliveries qualify. |

Trade rewards require at least 1 ton actually transferred. The percentage bonuses apply to settled foreign cash trades on manual and automatic orders. The other party’s invoice stays unchanged. The captain’s credit goes to your treasury in whole coins, rounded down.

### Exploration

In the combined build, Terra Incognita starts with a **48-tile terrain chart radius**. Lookout, Nest and the Grand Explorer legend take that ship to **56, 64 and 72 tiles**. Terrain already charted stays on the map if the captain leaves. The same radius controls when that ship spots other players, ships and foreign cultures. Moving contacts disappear when they leave all observers' sight. Previously seen buildings keep their last observed appearance until seen again. Untrained ships, towns and land units keep their normal sight. The smaller discovery distances below are the game’s separate ship observation and island-discovery rules and work in both builds.

**Survey from sea** works in both builds. Spend three points on **Lookout → Charts → Survey**. Once per simulation second the captain checks each deposit within sight, including on islands you have yet to visit. A new find uses the scout’s mineral announcement and is saved as a discovery for your player. The ship leaves treasure in place. A captain who already knew Survey gains the new effect automatically.

| Tile | Skill | Requires | Effect |
| --- | --- | --- | --- |
| Lookout | Lookout | — | Extends the standard ship observation radius from 14 to 15 tiles. |
| Nest | Crow’s Nest | Lookout | Raises the radius to 16 tiles, including Lookout. |
| Charts | Cartographer | Lookout | Charts islands another 4 tiles beyond the current observation radius. The extra ring reveals only island discovery. |
| Survey | Island Survey | Charts | Discovers iron, gold, salt, gems and marble from sea within 56 tiles. Nest extends that to 64 and Grand Explorer adds another 8. No scout or settlement is required. |
| Pioneer | Pioneer Crew | Survey | Reduces materials required and consumed when founding from a ship by 25%. The gold price is unchanged. The placement preview rounds up to whole tons. For example, bring 9 tons of wood and 4 of tools to cover 9 and 3.75 tons respectively. |
| Signals | Signal Flags | Nest | Raises an alert for the nearest hostile ship closing the distance, with compass direction and distance in tiles. Uses the observation radius, extended by Watch when applicable. |

### Legendary

At level 10, choose **one** of these six specializations on the crown tab. You may spend the legendary point before finishing regular training. The other five choices lock until the captain’s skills are reset.

| Tile | Skill | Effect |
| --- | --- | --- |
| Admiral | Admiral’s Flagship | Other ships you own within 8 tiles reload in 5% less time. |
| Afloat | The Unsinkable | Survives a fatal projectile hit with 10% health. Recharges in 90 seconds. Takes priority over Last Stand when both are ready. |
| Royal | Royal Merchant | Adds 10% to foreign sales. With Experienced Merchant the total credit is 15%. |
| Explore | Grand Explorer | Adds 10 percentage points of peace speed, 8 tiles of Terra Incognita charting and sight and 6 tiles of observation. With Nest and Charts the ship observes to 22 tiles and charts islands to 26. |
| Refit | Master Shipwright | An idle ship spends 1 ton of wood to repair another idle ship you own within 6 tiles by 5%, up to full health. Both must be outside combat. Each shipwright and recipient can participate in one such repair every 15 seconds. |
| Pack | Wolfpack Commander | Other small warships you own within 8 tiles deal 15% more cannon damage. With Damage the total launch bonus is 30%. |

A ship can benefit from a nearby Admiral, Wolfpack Commander or Master Shipwright even when its own captain’s post is vacant. Multiple copies of the same fleet combat bonus provide a single benefit.

## Sailing, combat and saves

### Sailing speeds

These are nominal tiles per simulation second for an empty, undamaged ship sailing straight without captain bonuses. Player and AI warships use the same class speeds.

| Size | Original warship | Academy warship | Merchant, unchanged |
| --- | ---: | ---: | ---: |
| Small | 3.60 | **4.60** | 3.60 |
| Medium | 3.00 | **4.30** | 4.20 |
| Large | 3.20 | **3.90** | 4.80 |

**Grand Explorer** stacks with Rigging or Master Navigator for up to 20% extra speed after 15 seconds out of combat. Pursuit replaces the combined peace bonus during a chase.

For **Pursuit**, train Rigging → Helm → Pursuit under Seamanship and issue an attack order against a hostile ship. The bonus starts when the attack becomes active. Sailing toward a waypoint or attacking a building gives no bonus. A large warship can reach **4.485** tiles per simulation second during pursuit. Cargo and hull damage can slow it down. The ship can briefly pause to fire and then close the gap during reload.

### Ship-to-ship cannon fire

When an armed ship targets a moving enemy, it first tries the usual lead. If the projected shot fails, it checks the enemy’s current position with the same gun and terrain rules. With a valid shot, the ship can fire without stopping to turn broadside again. This applies to attack orders and automatic fire for both sides, even without a captain. Reload times still apply. Ships continue closing if both range checks fail.

When you order an attack, the warship can resume pursuit during reload even if its target was stopped or turning at the shot. Once the target is moving away at least five tiles out, the next movement update limits the remaining gun wait to 0.2 seconds. This lets the ship give chase while the guns keep their normal reload deadline. When the shot is out of range, a lone pursuer aims for a position within 4.5 tiles of the target. Within three tiles of the merchant’s track, the navigator favors a parallel course to avoid losing ground on diagonal turns. If the closer path is blocked, the original pathfinder can choose another approach. Automatic fire keeps its usual movement rules. These changes apply without the Pursuit skill.

When several armed ships of the same player chase one fleeing target, nearby pursuers spread across its course. In a column of three, the leader keeps the center and the other ships aim three tiles to either side. Larger groups use up to five lanes with extra ships following behind. They can still shoot from any position with a valid shot. A blocked lane allows the ordinary pathfinder to try again. A gun crew pausing to fire no longer forces a parallel pursuer to turn away when their paths have at least 2.75 tiles of lateral clearance. Crossing paths and closer passes keep the ordinary avoidance checks.

Player and AI ships roll once at launch for each cannonball aimed at another owner’s ship. The base chance is 70%, including against moving traders. Aim and Marksman each add 10 percentage points. Double Shot rolls separately for each ball.

The [combat code](../src/anno1503_overhaul/native/navy/combat.c) keeps the visual lead and projectile flight. Turning after launch cannot change the roll. At impact, a successful roll deals damage to the intended ship through the game’s defenses. If the target has sunk, disappeared or changed owners, the ball does no damage. A miss deals no damage even if a ship crosses the impact point. Neither result causes collateral splash. Shore bombardment keeps its own rules.

### Saving

**Keep your previous save and write the Academy game to a new slot.** Dev.11 reads ordinary ships and Navy careers from versions 1, 2 and 3. Loading a version 1 or 2 career converts its XP once, preserving level, percentage toward the next promotion, training and unspent points. For example, a level 6 officer at 85/100 XP now has 595/700 XP. A version 1 captain at 300 XP stays at level 4. An Admiral stays at level 10.

The sailing change keeps the saved fraction of the next XP. A level 2 captain who had sailed two of the old four tiles still has half a point of progress and needs eight more tiles. Existing officers at level 5 or above retain all XP and can continue earning combat XP up to Admiral.

**Use dev.12 for existing dev.9 through dev.11 careers and new saves.** Versions before dev.9 do not recognize the two new skill bits. Vanilla can discard the captain, cut each slot back to 50 tons or fail to handle extra passengers. Keep combined worlds and their chart data in the combined profile.

New single-player Terra Incognita worlds start with the player’s inherited deposit flags cleared. In multiplayer, the display reads each player’s discoveries without changing the shared map. A mineral icon needs both charted ground and a discovery by that player. Older saves keep the discovery flags already recorded, including any inherited marks that the game cannot distinguish from genuine discoveries. A symbol that appeared only because of the old drawing rule disappears until someone discovers the deposit for your player.

The [save wrapper](../src/anno1503_overhaul/native/navy/save.c) inserts a 76-byte `NAVY` child at the beginning of each commanded ship’s `PRIVAT` record. The original game writes the ship’s own fields and enclosing length. Ships with empty posts follow the ordinary path. The eight-byte child header precedes a 68-byte [career record](../src/anno1503_overhaul/native/navy/captains.c).

| Payload offset | Version 3 contents |
| --- | --- |
| 0–23 | Six little-endian 32-bit values for version, captain ID, XP, low skill bits, partial sailing XP in 4096ths and high skill bits. Bits 32–37 hold legends. Pursuit, Aim and Marksman use bits 38–40. Deep Holds and Troop Quarters use bits 41 and 42. Earlier skill positions are unchanged. |
| 24–43 | Captain name, including a terminating zero. |
| 44–61 | Nine elapsed timers in tenths of a second. Each is a 16-bit value. An unused or fully expired long timer can use 65535. |
| 62–63 | The captain’s next volley phase and the hull’s remaining combat interval in tenths of a second. |
| 64–67 | Record checksum. |

The reader also accepts the 48-byte version 1 payload. It rejects invalid lengths, checksums, duplicate officer IDs in a world, impossible skill combinations and invalid timer or volley state. The career is independent of the ship’s name and numeric ID. Temporary Chain Shot slowdowns clear on load. The game regenerates reports during simulation. Recovery of a lost officer, imports from unrelated modded installations and in-game autosave behavior remain unverified.

### Optional in-game help

In local Setup, check **In-game help** alongside Navy. Help follows each
installed game language, including installations with several packs. Dutch,
English, French, German, Italian and Spanish have localized articles and
index entries. Captain controls, tooltips and skill names remain in English.
Setup backs up the original pages in the same journal as the other features.

When building either separate single-player copy from source, add `--ingame-help`
to the **build** command. Use a fresh destination. If you specify `--copy`,
use that same folder for **verify** and **start**. For example, from the
repository root in PowerShell, with the build prerequisites below installed, run

```powershell
$env:PYTHONPATH = 'src'
python -B -m anno1503_overhaul.navy build --ingame-help --copy ".local/game-copies/Navy with Help"
python -B -m anno1503_overhaul.navy verify --copy ".local/game-copies/Navy with Help"
python -B -m anno1503_overhaul.navy start --copy ".local/game-copies/Navy with Help"
```

For **Navy + World Settings**, use `anno1503_overhaul.navy_world_launch`
in all three commands and choose a different folder.

Open Help in Anno and look up **Grand Overhaul**. Follow the Navy link to
find recruitment, XP, transfers, fleet pursuit, cannon accuracy and surveying
from sea. The combined build also describes the effect of captain skills on
Terra Incognita. The separate launchers keep original pages inside the new
copy under `.navy-original/help`.

## Build and verification

The [Setup integration](../src/anno1503_overhaul/navy_install.py) verifies
the selected game files, captain library and World runtime before launch.
The [Navy file checks](../src/anno1503_overhaul/navy_layers.py) verify the
input and output of each supported combination. The installer records
the final changes in its normal restoration journal.

### Separate single-player builds

Use a source checkout with Python 3.10 or later, the project’s pinned Windows Zig 0.16.0 toolchain and a reviewed stock HE copy. The build refuses an existing output folder and writes only to a new clone. Original DLLs are retained inside that clone in `.navy-original`. No original or modified game binary belongs in the repository.

```powershell
$env:PYTHONPATH = 'src'
python -B -m anno1503_overhaul.navy build
python -B -m anno1503_overhaul.navy verify
python -B -m anno1503_overhaul.navy start
```

For the independent combined copy use the following commands. Build and verify can run offline. Start requires a fresh game session.

```powershell
$env:PYTHONPATH = 'src'
python -B -m anno1503_overhaul.navy_world_launch build
python -B -m anno1503_overhaul.navy_world_launch verify
python -B -m anno1503_overhaul.navy_world_launch start
```

The [combined builder](../src/anno1503_overhaul/navy_world.py) verifies the Navy host against the World engine, visibility, rotation and disaster hooks. It builds a separately pinned runtime with the World-only engine plan, islands and private AI modules. The [launcher](../src/anno1503_overhaul/navy_world_launch.py) checks the selected copy and its runtime before the standard handoff and again before activating on that exact fresh menu. The standalone command refuses combined copies.

The default stock reference is `.local/game-copies/Grand Overhaul`. It supplies the verified inputs for the modified modules. The builder follows its managed link to the registered Ubisoft installation, clones that installation directly and checks the recovered stock files in the new copy. The output is `.local/game-copies/Navy Overhaul 0.2.0-dev.12 Academy`. Override the reference with `--stock` and the output with `--copy`. An explicit `--source` at startup must match the registered installation recorded for the clone. Return to the ordinary launcher for the original game. This development clone has a separate startup command and is outside the public install and restore workflow.

The [skill definitions](../src/anno1503_overhaul/native/navy/tree.c) bind each tile to a persistent bit, prerequisites, tooltip and summary. The [UI builder](../src/anno1503_overhaul/navy_atlas.py) appends 27 frames to the copy’s regular, low-resolution and installed localized UI sheets. These comprise four status badges, six arrows, 16 tab images and a frame for clearing unused cells. The [panel](../src/anno1503_overhaul/native/navy/panel.c) resolves the existing illustrations by resource name. Verification regenerates the expected sheets from the checked originals in `.navy-original` and compares them with the copy. Existing art retains its original frame numbers.

[Native code](../src/anno1503_overhaul/native/navy/) uses the existing ship view and game simulation. [The builder](../src/anno1503_overhaul/navy.py) checks source and output fingerprints. [The linker](../src/anno1503_overhaul/navy_native.py) adds imports to the three derived modules (View, AnnoScene and AnnoWelt) and retains their existing relocation and unwind tables. The launcher leaves the executable alone. These separate builds remain single-player only. The local Setup build selects the multiplayer captain library when you enable Local-host multiplayer.

```powershell
python -B -m unittest discover -s tests -p "test_navy*.py" -v
python -B tools/check_repository.py
```

The native tests use the project’s optional local HE inputs, Zig, pefile and Unicorn. They skip if dependencies are unavailable. The staged panel test also requires the verified development build.

For an optional local trial, place an empty `NavyTrial.csv` beside the development copy’s `Anno1503.exe` before launch. The game appends sailing samples, launches and impact results. Both `fire` and `shot` use the simulation clock in two-millisecond ticks. Launches identify the firing ship, target, chance and roll. Impacts report target validity and hull health before and after damage. Logging stops at about 1 MiB. Ordinary play creates no log.

### Academy automated coverage

These checks run in isolation. Distinguish their results from the live observations below.

- [Captain rules](../tests/navy_captains_fixture.c) train all 43 skills through their prerequisites and serialize each selection. The fixture checks ranks, point totals, the one-legend limit, transfers, ownership, combat timing, volley phase and cooldowns. It checks Pursuit against active, pending and cancelled orders, friendly ships, shore targets and sinking hulls.
- [Panel](../tests/test_navy_panel.py) and [atlas](../tests/test_navy_atlas.py) tests exercise all eight tabs, all 43 training commands, arrows, unused cells, cancellation, four pages of bonuses, icons and label widths. The compiled and staged DLL checks cover recruitment, transfers, promotions, the legendary limit, the Accuracy display at 70%, 80% and 90%, and the branch from Helm to Pursuit. Graphics and shipyard services are simulated.
- [Save tests](../tests/test_navy_save.py) exercise the native ship and route methods through file and memory streams, upgrade version 1 and 2 records to version 3, check movement after loading a cargo bonus and reject broken records and short writes.
- [Combat tests](../tests/test_navy_combat.py) check class speeds for both owners, unchanged merchant speeds and all 100 possible roll values at each accuracy tier. They cover a turn during flight, an AI miss on a ship at the impact point, disappearing and reused targets, travel XP, volleys, reloads, a second projectile, fleet and pirate bonuses, slowdowns, rescues and coastal attacks.
- [Merchant tests](../tests/test_navy_merchant.py) cover route and yard waits, emergency and wood repairs, recipient limits, purchase and sale credits, domestic deliveries and failed payments.
- [Exploration tests](../tests/navy_watch_fixture.c) use simulated ship, island and resource services to check observation and charting distances, surveys, warning delivery and cooldowns. They exercise a hostile crossing the 20-tile boundary, a fleet with over 256 ships, malformed lists and recovery on the next update.

- [Deep Holds](../tests/test_navy_holds.py), [Troop Quarters](../tests/test_navy_quarters.py) and [Pioneer](../tests/test_navy_pioneer.py) exercise the native capacity checks, loading, saving, crew slots and warehouse pricing in isolation.
- [Combined chart tests](../tests/test_navy_world.py) check each terrain and sight radius, settlement bounds, minimap updates, chart persistence and the three modified host modules.

### Dev.12 checks

**Automated checks.** All 121 Navy tests passed. Two new [combat tests](../tests/test_navy_combat.py) run the patched HE code in a simulated world. They check that a target sailing away during reload lets the attacker resume pursuit while the guns still have to finish reloading. They also cover queued routes, unrelated waits, close or approaching ships, invalid targets and multiplayer. Both the standalone and combined builds passed verification.

**In-game comparison.** Four prepared campaign saves ran in the combined Navy + World Settings build on Dutch History Edition, single-player Add-On. Ines (Silkassona), Lucia (Vladimir) and Mara (Resolute) each had three guns and a manual attack order against Jolly, an unarmed AI merchant with 6,000 HP. All three ships dealt damage and kept their orders until Jolly sank in every trial.

In the same single-file save as dev.11, Jolly started moving about 0.57 seconds after load. In dev.11, Silkassona first moved at 4.82 seconds, already 22.7 tiles behind. In dev.12 it moved at 1.63 seconds, 11.6 tiles behind. The first two **impacts** from Silkassona were **17.68 seconds apart in dev.11 and 4.53 seconds apart in dev.12**. Only dev.12 logged launches separately. Its first two shots left the ship 4.30 seconds apart.

The straight control used a move order. The other trials used automatic trade routes. Traffic included two oncoming merchants, two crossing and one sailing parallel to Jolly. The zigzag combined that traffic with 18-tile legs. Times are simulation seconds. Each firing gap measures consecutive launches from the same ship. The fleet maximum is the longest such gap across the three attackers.

| Trial | Launches | Ines first gap | Ines median / max | Fleet max | Closest warship pair | Time to sink |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Straight control | 39 | 4.30 s | 4.45 / 4.90 s | 5.50 s | 3.00 tiles | 66.32 s |
| Two 90° turns | 31 | 4.82 s | 4.70 / 5.30 s | 5.90 s | 0.80 tiles | 53.77 s |
| Six traders | 37 | 4.82 s | 4.70 / 5.10 s | 5.40 s | 2.24 tiles | 61.50 s |
| Six traders and seven 90° turns | 35 | 4.70 s | 4.61 / 5.70 s | 7.90 s | 0.73 tiles | 59.69 s |

**Remaining crowding.** Vladimir went from 30.02 to 37.92 seconds between shots on the zigzag. At 35.27 seconds its center came within 0.73 tiles of Silkassona. Position samples at about 13 per second show close approaches on tight bends. The sampler does not record collision events. These were open-water chases. Congested harbors and long sessions remain untested.

### Dev.11 checks

- The [attack order tests](../tests/test_navy_combat.py) use the HE attack routine with simulated route choices. They check groups of 2, 3, 4, 5, 6 and 8, including changes in heading, blocked routes, reassignment and firing from outside the assigned lane. The [traffic tests](../tests/test_navy_traffic.py) compare the original and modified HE movement checks for a parallel pass, crossing courses, nearby obstacles and changes of target.
- The [mineral replay](../tests/test_navy_minerals.py) places a ship with Survey 57 and then 56 tiles from a gold deposit. The game’s World dispatcher sends one gold event to a simulated receiver. The native save readers restore the quantity and the discoveries of both players. See the [Terra Incognita checks](WORLD_VISIBILITY_VALIDATION.md#mineral-discovery-in-terra-incognita) for fresh worlds and drawing.

### In-game results for dev.11

These trials used prepared single-player saves in the combined Navy + World Settings build on Dutch History Edition.

**Survey with Terra Incognita.** On charted ground the gold symbol stayed hidden until Ines learned Survey from sea, 31 tiles from the deposit. The symbol appeared and the pickaxe alert centered the view on the discovery. A second trial produced separate salt and marble alerts at 52.9 and 47.6 tiles. The Dutch text appeared for all three discoveries. The player confirmed that the spoken announcement works and that audio was muted during the gold check. This trial used a prepared save.

**Save comparison.** Salt and marble changed from undiscovered to discovered for the player. Both remained discovered after reloading and saving again, with no repeat alerts observed. All 17 active quantities and the other 15 discovery masks stayed unchanged. The separate gold save also preserved quantities and changed only the intended discovery.

**Rendering issue.** In the salt and marble trial the main view showed water and fog without land or ships even before learning Survey. Reloading reproduced it. Chart observation stopped at stage 2 with error 13. The gold trial and two comparison saves separating the settlement and village conditions rendered normally. Loading the unmodified pre-upgrade save from the main menu also showed terrain, the warehouse and ships. The cause remains open.

**Three-ship pursuit.** In a separate campaign, Silkassona, Vladimir and Resolute each had three guns and the same attack order. The unarmed merchant Jolly sailed straight across open water on a move order. Each trial ended at zero HP. The counts exclude balls arriving after the sinking.

| Start | Position samples | Closest pair, center to center | Damaging hits / valid impacts | Time to sink |
| --- | ---: | ---: | ---: | ---: |
| Single file | 634 | 3.00 tiles | 27 / 34 | 64.12 s |
| Staggered | 583 | 2.13 tiles | 27 / 33 | 58.98 s |

The staggered start had one close approach during the first two seconds. In both runs the ships then held separate parallel lanes with brief stops and all three dealt damage. The sampler measured spacing without recording collision events. Neither run reproduced repeated sideways detours. The [dev.12 trials](#dev12-checks) added turning merchants and automatic trade routes.

In both runs Silkassona stayed still for roughly 4.5 seconds at the start. Jolly opened the gap from 8 to almost 23 tiles. Silkassona's first two impacts were about 17.6 seconds apart, then its impacts settled to roughly 4–5 seconds apart. Each captain had a distinct hit chance in these trials, which allowed matching impacts to ships.

### Offline results for dev.9

Both copies passed file and startup-input verification. The Navy suite passed 104 tests, including the staged panel. A further isolated save test passed for the chart callback with both new capacity skills. In the simulated Watch encounter, the selected ship pointer was cleared before each movement tick and the notification worker received one named warning.

### In-game results for dev.9

The combined Navy and World Settings build ran in windowed Dutch History Edition, single-player Add-On. Tests used a new Baron world and disposable saves with prepared captains, soldiers and enemy positions.

| Check | Observed result |
| --- | --- |
| Deep Holds | Ines learned Holds on Resolute. Hypatia’s warehouse loaded wood to 60 tons in the first slot and another 60 in the second. Requesting 50 more tons with 50 already in the selected slot stopped at 60. The gauge looked full at 50. Check the tooltip for the exact amount. |
| Automatic trade | Mara’s large merchant La Metier began empty on the approach to Hypatia. With Holds and a prepared 60-ton pickup order, the saved ship carried 60 tons of wood in slot one and the other seven slots remained empty after departure. Existing 50-ton orders kept their own quantities. |
| Troop Quarters | Training Troops on the medium warship opened berths 9 and 10 without moving the eight soldiers. Both archers disembarked and boarded again through the normal controls. |
| Shipyard safeguards | With ten troops and 50 tons, both swap and reset displayed **Land extra troops**. At 60 tons they displayed **Unload excess cargo**. Clicking either blocked action left Ines and her training in place without opening a confirmation. |
| Swap and reset | With both captains trained for the load, the yard allowed the 2,500 gold swap. Leonor took command of Resolute with all ten soldiers and 60 tons of wood. Ines moved to Vladimir with eight empty berths. A 10,000 gold reset there left her at level 10 with ten points and one legendary choice. Vladimir returned to six berths. Swapping back was then blocked for excess cargo on Resolute. |
| Manual save and reload | After switching worlds and loading the new checkpoint, Resolute still had ten soldiers, 60 tons of wood and the cargo warning. The save contained the same ten soldier IDs and slots, both skills and 5,400 XP for Ines. |
| Watch and Signals | In each of two replays with Silkassona off-screen, the two banners appeared over the city with the load panel open. They named the ship and reported one hostile closing from the west at seven tiles. The banners cleared and the game stayed responsive. |
| Terra Incognita | On seed 743268242 the stationary Elagabalus at (450.5, 422.5) charted 137 cells initially and 294 after training all six Exploration skills and Grand Explorer. The two saved charts matched the expected 48- and 72-tile circles exactly. All 137 original cells remained charted. After reloading, Ines showed six learned skills in Exploration, Grand Explorer and four spare points. Sailing to the first island and founding a warehouse brought the saved chart to 548 cells, with all 294 earlier cells retained. |
| Survey and Pioneer | Survey changed from no coast to an 80 × 80 prairie, listed five crops and reported no nearby deposits. The first warehouse cost 350 gold. The preview listed 12 tons of wood and 5 of tools. The save recorded 41 tons of wood and 46 of tools in the two affected slots, each previously at 50. The other 30 tons of tools were untouched. |

### In-game results for dev.10

Both builds ran in Dutch History Edition, single-player Add-On. The comparisons used disposable checkpoints. All 109 Navy tests passed, including the staged panel, [cargo gauges](../tests/test_navy_gauge.py), [warehouse price preview](../tests/test_navy_preview.py) and [Terra Incognita sight](../tests/test_navy_world.py).

| Check | Observed result |
| --- | --- |
| Deep Holds and trade orders, standalone | Resolute’s full 50-ton wood bar dropped to five sixths after Ines learned Holds. The ship and domestic trade panels agreed. Loading 10 more tons filled it again and the tooltip showed 60. A fresh grain pickup order for La Metier at Hypatia showed 60 tons. |
| Pioneer, combined | On the same beach, Elagabalus showed 12 wood and 5 tools without Pioneer, then 9 wood and 4 tools with it. Both previews showed 350 gold. |
| Foreign ships, combined | At the same camera position over charted water, only the ship about 41 tiles away appeared at base sight. The ship 69 tiles away also appeared at 72 sight. Two ships beyond 74 tiles stayed hidden. |
| Foreign cultures, combined | From (428.5, 600.5) on an initially uncharted coast, ordinary sight showed the edge of a Mongol village. At 72 tiles the village center, tents and residents were visible. The saves recorded 4 and 34 distinct Mongol buildings respectively. Native island discovery and diplomatic contact stayed unchanged. |
| Intermediate radii, combined | Stationary Elagabalus at (450.5, 422.5) charted 183 cells at 56 tiles and 236 at 64 tiles. Both saved charts matched the expected circles exactly and kept all 137 original cells. |
| Transfer and reload, combined | At Hypatia, Ines swapped from Resolute to Vladimir and sailed about 53 tiles. Her 5,400 XP, six Exploration skills, Grand Explorer and 72-tile sight followed her. Leonor had ordinary sight on Resolute. All 1,675 earlier cells remained in the 2,713-cell chart after sailing, and all 2,713 remained after reloading and saving again. Other ships were also moving. |
| Watch and Signals, standalone | With Caetra’s market selected and Silkassona off-screen, the alert window appeared around 14 and 53 seconds. No popup appeared in samples during the middle crossing. The game stayed responsive. The fullscreen capture detected a popup but did not show readable text. The timing samples alone cannot prove that the middle ship stayed on course. |

### Isolated XP checks in dev.8

The movement test split 16 tiles across 40 simulation updates. The captain panel showed zero XP after 15 tiles and one after 16. Another eight tiles before transfer and eight on the new ship produced the next point. A captain at 1,399 XP reached 1,400 and earned no more from sailing, even on a long journey. A level 9 captain one XP short of Admiral stayed there after sailing and earned the promotion on a damaging enemy hit. Both impact paths awarded 5 XP for damage and 25 for a sinking hit against hostile ships. Friendly and neutral targets yielded zero.

The staged DLL also replayed nine saved careers from two earlier builds in isolation. After 32 tiles the five junior officers each gained two XP. The four senior officers kept their totals. All nine retained their skills and fractional sailing progress through another save and load.

### In-game XP checks in dev.8

On Dutch History Edition, four captains sailed automatic trade routes in a separate test save. The game saved their progress, loaded that checkpoint and saved again after another leg. The table shows total career XP. Distances are straight-line displacements between the two checkpoints, rounded down.

| Starting level | Start | First save | After reload and more sailing | Minimum tiles after reload |
| --- | ---: | ---: | ---: | ---: |
| 1 | 0 | 15 | 29 | 230 |
| 4 | 1,399 | 1,400 | 1,400 | 80 |
| 5 | 1,400 | 1,400 | 1,400 | 176 |
| 7 | 2,806 | 2,806 | 2,806 | 224 |

The newly promoted Commander had five unspent points. All three officers at level 5 or above had zero fractional sailing XP in both saves.

In a separate battle, a small, medium and large warship each pursued and sank a moving enemy merchant. All three officers started at level 5 with 1,400 XP. Each landed 26 nonfatal hits and one sinking hit. Each finished with 1,555 XP and zero fractional sailing XP. The large warship's captain panel showed 155/600 XP. The shot log recorded 19 misses across the three pursuits and two more balls arrived after their targets sank. Neither misses nor pursuit distance added any XP. A fourth, idle officer stayed at 1,400 XP.

### In-game checks in dev.5 and dev.7

On Dutch History Edition, three warships each had a single attack order against a separate unarmed merchant sailing straight across open water. The same save ran twice on each build. Only the large warship had Pursuit. Counts below include hits and misses resolved by the 30-second simulation mark, before the merchants reached their waypoints. The two numbers in each cell are the two passes.

| Warship | dev.5 shots | dev.7 shots | dev.7 damaging hits |
| --- | ---: | ---: | ---: |
| Small, Vladimir | 1 / 1 | 9 / 8 | 7 / 7 |
| Medium, Resolute | 1 / 1 | 12 / 12 | 9 / 8 |
| Large, Silkassona | 6 / 6 | 15 / 14 | 11 / 14 |

Across both openings, 30 of 139 movement samples in dev.5 showed lateral drift. In dev.7 none of 149 samples did. Short stops still occurred. In the first dev.7 pass, the large and medium warships sank their targets. The small warship was still firing at the end of the observation. The trial measures straight pursuit and does not cover every turn, obstacle or fleet formation.

In a separate scenario, La Metier, Tarpeia and Silkassona ran automatic trade routes without guns or captains. Enemy fire damaged all three on both passes. Sixteen of eighteen balls did damage. The sample is too small to estimate long-term accuracy.

The dev.5 yard trial recruited two Ensigns, transferred a trained officer to a vacant post, swapped the pair, reset Gun Drill and trained Aim with the returned point. The game blocked another swap with less than 2,500 gold. After restarting on dev.7, Resolute showed the same officer with an 80% chance to hit and the other officer on Vladimir. A further reset and swap also worked there.

Under the old dev.7 sailing rules, four careers near promotion gained sailing XP on automatic routes. They advanced from levels 1, 6, 9 and 9 to 2, 7, 10 and 10. After saving, loading and saving again, all four retained their assignments and training. The lower ranks continued from 292 to 340 XP and 2,767 to 2,806 XP. Both Admirals stayed at 5,400 XP. Dev.8 limits sailing promotions to level 5.

In a separate dev.7 shipyard trial, a docked ship carried a copy of an Admiral's career with eleven learned skills. The 10,000 gold reset kept level 10 and returned ten points and one legendary choice. Choosing Admiral's Flagship locked the five other legendary options and left all ten points available. Aim and Marksman raised the displayed hit chance from 70% to 80% and then 90%, leaving eight points.

### Isolated checks in dev.5

The panel test started with 20,000 gold. Recruiting left 15,000, transferring into a vacancy left 12,500 and swapping two officers left 10,000. The tests also exercised 2,499 and 2,500 gold, loss of funds during confirmation and duplicate releases. Both types of move charged once on success.

The save tests checked every promotion boundary and preserved fractional progress across upgrades. Replaying a backed-up Admiral through the staged controller kept all eleven learned skills and the remaining sailing distance at 5,400 career XP. A second save and reload applied no further conversion.

In an isolated replay with the staged game modules, a warship aimed at a retreating merchant at four different speeds. Both ordered and automatic fire launched at separations of 3, 5 and 7 tiles, and neither fired at 16 tiles. In six successive checks with one warship, it fired three times, waited twice for reload and only ordered a move at 16 tiles. Stationary targets retained the normal broadside turn. The replay supplied positions and clock times.

### Shipyard checks in dev.4

In dev.4 the [controller tests](../tests/navy_captains_fixture.c) checked the exact price, insufficient gold, expired confirmations, changed ships or yards, solo resets and then-free transfers. A level 10 officer with ten skills and a legendary specialization regained all eleven choices. The saved and reloaded officer retained identity, XP, partial sailing distance and the hull’s combat interval. The test also checked that no old cooldown, volley phase or pursuit bonus carried over.

The [panel tests](../tests/test_navy_panel.py) exercised the native click handlers with simulated shipyard services. From 15,000 gold, recruiting left 10,000, a transfer left that balance untouched and a confirmed reset left zero. Changing tabs or losing the required funds cancelled the confirmation.

### In-game checks in dev.3

The verified dev.3 copy ran on Dutch History Edition in single-player Add-On. Tests used separate saves with prepared crews, orders and opponents.

- **Speed.** In a straight run, the measured velocities of empty, intact small, medium and large warships were 4.60, 4.30 and 3.90 tiles per simulation second. A large merchant reached 4.80. Learning Rigging while sailing increased the large warship’s speed to 4.095.
- **Pursuit.** A large warship with Pilot sailed at 4.290 while closing on a distant hostile. Learning Pursuit during that attack raised its speed to 4.485. An ordinary sailing order brought it back to 4.290. A separate captain with both skills also reached 4.485 while pursuing a trader under fire.
- **Training and saves.** The panel enforced the prerequisites for Pursuit and Marksman. The crosshair tab changed from 70% to 80% to 90%. After a manual save and reload, Ines retained Rigging, Helm, Pursuit, Aim and Marksman, five free regular points and the legendary choice. The saved career and the checked tiles agreed.
- **Ship combat.** Two passes against three automatic routes produced 9 damaging hits in 12 AI shots. Other trials included three simultaneous pursuits and three close-range battles with return fire. In the battles, all three enemy warships sank. Double Shot and the damage upgrade were active on two of the player’s ships.

Across the trials, 170 cannonballs reached a valid target. All 137 successful rolls reduced the intended hull’s health and all 33 failed rolls left it unchanged. Two additional cannonballs arrived after their target sank and dealt no damage. The counts below are short-run observations. The automated test checks all 100 possible rolls at each threshold.

| Hit chance at launch | Valid targets at impact | Damaging hits |
| --- | ---: | ---: |
| 70% | 93 | 73 |
| 80% | 38 | 31 |
| 90% | 39 | 33 |

These trials did not measure long-campaign balance, loaded trade fleets or save and reload during a cannonball’s flight.

### Watch and Signals in dev.2

The [contact scan](../src/anno1503_overhaul/native/navy/watch.c) reads the ship lists of hostile players on the simulation thread. It no longer calls the general resident search during ship updates. It checks ownership, world, hull status and distance and discards all foreign ship pointers after each scan. The panel follows the skill’s position in the tree when a live report replaces its original label. The save format is unchanged.

The [panel regression](../tests/test_navy_panel.py) loads a level 6 officer with Gun Drill, Cargo, Rigging, Helm and Pilot. It spends the last point on Watch while sailing, checks the live count on the second bonus page and compares the serialized career with the expected record. It uses HE’s player ID and diplomacy methods and simulated hulls. The hostile count changes from zero at 21 tiles to one at 20. A change to neutral relations or a sinking hull clears the count. Selecting the checked tile returns to the live count without charging a point.

A separate isolated replay compared both DLLs with the same simulated fleet. With a complete ship, both detected the first contact. With the nearby ship’s figure pointer deliberately absent, dev.1 read through a null pointer in the HE resident search at `AnnoWelt+0xC1898` when the ship entered range. Dev.2 completed both replays without calling that search. This demonstrates a failure mode. The reported game crash had no available dump to establish its cause.

Two in-game checks passed in dev.2 on Dutch History Edition. In a saved battle, level 10 Admiral Ines aboard Silkassona retained Watch after loading. The panel showed one hostile during the pursuit. In a separate staged crossing, level 6 Ines spent her last point on Watch while sailing. With the panel kept open, the observed counts were 0, 1, 2, 0, 1 and 0 as enemy ships passed. Sailing XP continued to increase. Neither check crashed. These short runs cover learning, first contact, multiple contacts and clearing the count. Long-session stability remains untested.

### Academy in-game checks in dev.1

The following checks ran on Academy 0.2.0-dev.1 in Dutch History Edition, single-player Add-On. The new panel text is English. The trials used separate saves prepared with specific starting ships, cargo, opponents, XP or training. The table distinguishes what happened in the running game from what the manual save records confirmed.

| Check | Result |
| --- | --- |
| Training | Across three runs with two untrained level 10 officers each, all **32 regular skills and six legendary choices** were learned through the seven tabs. The panel rejected a missing prerequisite, an eleventh regular skill, a legendary choice below level 10 and a second legend. The arrows, check marks, discipline counts, combined reload reduction and four pages of bonuses updated. |
| Saving | Each of the three runs was saved, loaded and saved again. Names, assignments, XP, partial sailing distance and learned skills matched in each pair. The second saves together covered **38/38 skills**. Six additional officers with prepared builds retained their training across three other load and save checks. |
| Legacy careers | A version 1 save with three captains loaded and saved to a new slot as version 2. All kept their officers, assignments, skills and spare points. The two idle officers kept their exact XP and partial distance. On an automatic route, Ines progressed from the old 300 XP cap to 315 XP. |
| Shipyard | Two trained Admirals swapped ships. In a separate run, a newly recruited Ensign learned Gun Drill, transferred to an unarmed ship and saw a blue check with “no guns”. Sailing away cancelled the pending return. Back at the yard, transferring to the armed ship restored the green check. The officer retained Gun Drill and 2 XP. |
| Promotions and deliveries | Four captains sailing automatic routes advanced from 99 to 134 XP, 599 to 622 XP and twice from 899 to 900 XP. Both new Admirals triggered Trade Magnate on deliveries. |
| Repairs | Two idle ships four tiles apart went from 26/128 and 96/128 hull health to 64/128 and 121/128 while the repair ship used 10 tons of wood. The save recorded Patch, Timber and Refit. The fractions are the save format’s health scale. |
| Exploration and founding | Survey reported the dimensions and settlement count of a known island. Signals reported clear waters. Building the first warehouse on an empty coast spent the normal 12 tons of wood and triggered Pioneer Crew, with 47 seconds left on its timer at the next save. |
| Ship combat | A moving trader took damage on its route. Its escort and an enemy ship both lost health. The escort recorded a Double Shot cooldown and a change of volley phase. Last Stand triggered in a separate fight. With both rescues available, The Unsinkable went on cooldown first and Last Stand stayed ready. |
| Coastal range | Two copies placed the same six-gun ship at (409.5, 243.5) with an attack order against a tower at (416, 235). The crew with the three shore skills engaged from (411.5, 243.5). The control moved one more row toward the tower to (411.5, 242.5). Both carried the same attack order and had full health and an active combat timer. Starts closer to the tower and farther offshore also produced matching positions in some trials. Pathfinding influences where the ship stops. |

These runs establish selection and persistence for all 38 skills available in dev.1. They do not measure each percentage, stacking rule or timing in isolation. Pirate hulls in the combat trial belonged to a regular opponent. Pirate faction bonuses, exact damage and speed multipliers and foreign cash credits still rely on the isolated tests above. The attempted foreign port trade ended in combat. Long campaigns, quicksaves and autosaves remain unverified.

## Previous development builds

The following evidence comes from the earlier six-skill builds and combat diagnostics. Their level caps, layouts and save formats describe those builds.

### Earlier automated checks

- Native panel and input routines selected tab 9, accepted all eight actions and returned to the original tabs. The staged DLL test commissioned a captain, trained Gun Drill, earned 1 XP, transferred the officer and checked the destination display. Graphics and shipyard services were simulated.
- The controller test exercised an overlapping second yard, a foreign yard, moving and busy ships, a stale confirmation, an empty destination, a swap, outstanding reload checks, network exclusion, ownership loss and malformed records.
- The native ship reader and writer preserved the officer, a renamed vessel, cargo and an active trade route through a fresh simulated process. A changed native ship ID retained the officer. Address reuse cleared previous state.
- Replaying the two manual saves from the live trials through the native ship reader and writer reproduced the complete Vladimir and Resolute records byte for byte. The other ships kept all route entries, orders and cargo. On active routes the current waypoint index decreased by one when written immediately before the simulation resumed. Unmodified History Edition produced the same difference on those four records.
- The [combat replay](../tests/test_navy_combat.py) compares the stock and linked native paths from launch through splash damage. It deliberately selects the problematic straight approach, with target speeds of 0.042 and 0.048, initial distances of 7, 8 and 9, and six update intervals from 10 to 60 engine units. The original shot dealt damage in **4 of 36** cases and the corrected shot in **36 of 36**. This assumes a shot has been ordered, continuous straight movement and a fixed update interval. These are regression cases for the fallback. They do not measure acquisition, live hit rates or route losses. Separate controls preserve the stationary and converged aim points.

### In-game checks with the captain tree

The first tree build ran on Dutch History Edition at 3840 × 2089 with the separate Navy Skills Trial save. Clicking the locked Reload icon before Gun Drill spent no points. Learning Gun Drill changed both gunnery arrows to gold and unlocked Reload and Damage. Hendrik's four selections on Resolute showed four green checks and three effects. Reload changed from 5% to 10% total. Gun damage and cargo drag appeared separately. An attempted fifth purchase left his four selections intact.

The first run also showed that an old plus could remain on a grey tile at zero points. The panel now paints the plain grey icon over the previous badge. The staged test checks the actual draw commands for the affected tiles.

On the repeat run, the plus disappeared from Rudder when Hendrik spent his fourth point. After a confirmed shipyard swap, Vladimir showed Hendrik's original checks and combined reload bonus. On Resolute, Lucia learned Rudder, Hull, Cargo and Gun Drill. Both arrows from Gun Drill and the arrow from Rudder to Hull turned gold. All four effects fit, including the low-health condition.

Loading a save from the previous build restored Pieter on Tarpeia at level 2 with 35/100 XP and one point to spend. Gun Drill showed a green check and the summary showed 5% less reload time. Four skills showed a plus and Hull remained locked.

### In-game checks with the original list panel

On the Dutch History Edition at 3840 × 2089, the ninth tab appeared immediately below the route arrow. In a separate shipyard scenario, Vladimir recruited Mara. Choosing Experienced Gunners before Gun Drill left the free point intact. Learning Gun Drill spent that point. Transferring Mara to Resolute left Vladimir vacant and preserved her training. Resolute earned 9 XP sailing out and back. Transfers became unavailable at sea and returned at the yard. The first run exposed a clipped legend, which prompted a shorter label.

After a full restart, the manual battle save restored Mara on Resolute with Gun Drill, 74/100 XP and no spare points. The shorter legend fit in the panel. During the next voyage Mara reached level 2 with 4/100 XP and one point to spend.

A separate test save supplied two level-4 captains with 300 XP and no prior training. Lucia learned all three gunnery skills and Cargo Organization on Vladimir. A fifth purchase was blocked. Hendrik learned Reinforced Rudder and Watertight Compartments on Resolute, leaving two unspent points. Confirming the swap put Lucia on Resolute with all four choices. Both new assignments, XP totals and sets of learned skills were present in a second manual save. These checks cover purchasing and displaying skills. The individual bonus percentages were tested separately in isolation.

### Naval combat observations

A diagnostic copy of the initial prototype recorded launch coordinates and positive damage. The first automatic-route encounter produced one shot with the original aim. Three repeats of a direct approach produced three corrected shots. None of the four registered damage to the moving target. These live results prompted a change to the timing estimate.

The revised calculation uses the shot’s firing delay and allows for the engine checking firing, arrival and splash on separate updates. It uses the midpoint of the tested timing window. The 60-unit interval is a test assumption. The game can schedule individual ships and cannonballs independently.

In an **isolated replay**, the three recorded approaches were each repeated with 60 fixed intervals from 1 to 60 engine units. The replay used the observed muzzle, aim, velocity and target positions. It advanced the target straight through the original movement and splash routines with no collision avoidance.

| Aiming method | Approaches dealing damage | Average HP lost per shot |
| --- | ---: | ---: |
| Original game | 85 / 180 | 46.9 |
| Initial prototype | 168 / 180 | 171.6 |
| Revised timing | 180 / 180 | 197.0 |

Varying the relative timing of the projectile and the ship in another 264 cases gave 21 damaging shots in the original game and 263 with the revised timing. The one remaining miss occurred in both versions. All original hits survived the correction in these samples, although some dealt less damage. If timing uncertainty alone could carry the target beyond the splash radius, the correction leaves the original aim in place.

The automatic-route shot already had a converged aim. It remained unchanged in all three versions and dealt damage in 44 of 60 isolated runs. These results cannot predict campaign hit rates.

### Historical live trade route comparison before dev.3

These trials measured the earlier moving-target correction. Dev.3 uses the [per-ball hit rule](#ship-to-ship-cannon-fire).

**Opening shots damaged the two moving traders 10 times in 12 attempts with Navy Overhaul, up from 5 in 12 with the original aim.** Each pass contributed the first shot fired at each trader. This gives both modes the same number of opportunities even when the ships fired a different number of follow-up shots.

The same diagnostic build of History Edition ran six single-player passes with the revised calculation, then repeated the same saves with only the aiming correction disabled. The saves placed hostile ships along the routes. La Metier had two trade orders and Silkassona had four. Both were unarmed, had empty holds and sailed on automatic orders without captain bonuses. Every target was moving at launch. A hit required a measured loss of HP on the intended ship when the ball landed.

The table includes follow-up shots at both traders. HP uses the game's internal scale of 12,000 per intact test hull.

| Pass | Original hits / shots | Original HP lost | Navy hits / shots | Navy HP lost |
| --- | ---: | ---: | ---: | ---: |
| Long Route 1 | 1 / 3 | 175 | 3 / 3 | 487 |
| Long Route 2 | 1 / 4 | 225 | 3 / 4 | 446 |
| Fleet Route | 1 / 2 | 225 | 2 / 2 | 450 |
| Wide Route | 2 / 2 | 165 | 2 / 2 | 138 |
| Mid Route | 2 / 2 | 165 | 2 / 2 | 165 |
| Route Fire, tight turn | 0 / 4 | 0 | 0 / 3 | 0 |
| **Total** | **7 / 17** | **955** | **12 / 16** | **1,686** |

The original calculation fell back to a short lead on six corresponding opening shots in each mode. On the five straight approaches, the original balls landed 3.36 to 3.89 map units behind the trader. The revised shots landed within 0.12 to 0.48 units of the ship, inside the unchanged 0.875 splash radius. All five dealt damage, totaling 852 HP. On the sixth shot La Metier turned about 45 degrees after launch. The revised shot missed by landing 0.895 units from the ship. The ball keeps its original destination once fired.

The correction left the other 20 shots in the revised runs unchanged. These include all ten shots at Tarpeia, a separate control following automatic waypoints with no trade orders. Tarpeia took five hits and lost 719 HP in each mode. Across all three vessels the logs matched every launch to a splash, with 12 hits in 27 shots using original aim and 17 in 26 with Navy Overhaul.

These were staged encounters. Muzzle positions, simulation timing and follow-up fire varied between loads. The comparison demonstrates the fix on steady approaches. It does not estimate how often a laden merchant will survive a campaign.

### Checks left open by the earlier builds

Check additional UI scales and change orders during a pending transfer. Measure individual bonuses in the running simulation and compare goods, guns, orders and routes across a transfer. Repeat with quicksave and autosave in a disposable profile.

Repeat with loaded merchants, escorts and matched manual orders. Cover stationary, crossing and retreating targets, friendly splash damage, naturally occurring pirate attacks and shore targets. Long campaigns, sale, boarding, capture and simultaneous save or transfer activity require further testing.
