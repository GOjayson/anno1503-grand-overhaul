# Changelog

<a name="unreleased"></a>

## Unreleased Bug Fixes 1.3

- Prevent large seagull flocks from gathering on a single ship or building. Ordinary coastal gulls keep flying.
- Reduce all four seagull calls by 20 dB in all six languages.

## Unreleased World Settings

### Update 4

- [Living World](WORLD_SETTINGS_EDITOR.md#living-world) adds pirate patrols, appearance and fleet rules, Venetian fleet and trade adjustments, port placement preferences and additional native towns.
- Tune disaster timing and active incidents. Optionally receive warnings and vary outbreak risk by climate.
- Choose initial charts, sight ranges and fog colours. Open the in-game chart log with **Ctrl + Shift + L** to see progress and name discovered islands.
- Remembered buildings now use the grey fog alone. Removed the gold diamonds and their setting. Earlier Update 4 saves, presets and world codes remain readable.
- Configure scenario seats, group exploration and map approval in the multiplayer host editor. Multiplayer builds have compile coverage only.
- Update 4 reads previous world codes and presets. New single-player saves can carry Living World rules, disaster timers, pirate equipment and local island names.

### Update 3

- New worlds spread crops and minerals across uninhabited islands, including when custom limits are off. Existing saves keep their resources.
- Opt in to [resource limits](WORLD_SETTINGS_EDITOR.md#resources-and-farming) for ten crop bonuses and five minerals. Specify island counts, availability and caps per island.
- The bottom bar shows grain, potatoes and hemp beside the island crops with steady green gauges. Hold **Ctrl + Shift** for the local soil reading and island bonuses.
- Geography revealed now shades terrain outside strict sight. Newly generated Geography worlds keep mineral symbols hidden until discovery.
- With Food enabled, request starting farmland, a potential fishing coast and nearby crops. Apply the choices to the first player or all players.
- Choose [up to three ships](WORLD_SETTINGS_EDITOR.md#fleet-and-cargo) across six classes, set cannons and starting gold, and give each ship its own cargo. With Navy enabled, assign captains separately.
- Save the new options in presets and world codes. Import earlier codes with the new choices turned off.

### Update 2

- Choose where climates appear, from north–south bands to a preferred region for each of the six climates.
- Try ten additional layouts, including New World, Inland sea, Trade crossroads and Ring of fire.
- Adjust group count, islands per group, distance between groups, open sea, borders and shipping lanes.
- Set independent ranges for uninhabited islands by size and climate. Favour particular mountains, rivers and coasts, and set a volcanic island range.
- Lock, replace, rotate or drag islands on a revealed chart. The editor checks each change before accepting it. Use Previous to undo an edit.
- With Navy enabled, start the lead ship with an optional level 1–10 captain.
- Save edits in presets and world codes, and import existing Update 1 settings.
- Build the updated editor and tile discovery in the current combined Local-host multiplayer installation too. Multiplayer gameplay remains untested for these changes.

### Update 1

- Choose Terra Incognita before the chart opens. Explored areas outside strict sight turn grey and regain colour on approach.
- Discover land and sea one tile at a time. Older saves keep their charted areas. Save under a new name to preserve a copy for older builds.
- Keep about 60% of the original colour on remembered terrain at normal brightness and hide moving wildlife outside strict sight.
- Switch between Simple and Advanced views, edit all climate and size ranges in one table, and see which limits conflict.
- Zoom, pan and filter the chart, revisit the last ten rolls and copy a full world code from Presets.
- The [editor guide](WORLD_SETTINGS_EDITOR.md) covers the controls, compatible installations, older presets and exploration saves.

## 0.13.0-beta.1

Changes in the release candidate since [v0.12.0-beta.1](https://github.com/GOjayson/anno1503-grand-overhaul/releases/tag/v0.12.0-beta.1).

**Install into a fresh modded copy.** Keep previous towns with their original
installation, especially those with cultural homes. Their plots and building
IDs have changed. Use new manual save slots for Navy. Loading a Navy game in
the original game can lose captains or mishandle extra cargo and troops.

### Navy Overhaul

- [Setup](INSTALLER.md#navy-overhaul-in-development) now offers Navy as a
  sixth optional gameplay feature. Install it alone or with World Settings,
  Food overhaul, Bug Fixes, Culture Buildings and Local-host multiplayer.
  Existing profiles leave Navy off. Setup checks and restores combined files
  through the same managed copy.
- Recruit [captains](NAVY_OVERHAUL.md) at a shipyard for 5,000 gold.
  Transfer or swap officers for 2,500 gold. Reset training for 10,000 gold
  while keeping rank and XP. Careers and partial sailing XP persist in saves.
- Earn 1 XP per 16 tiles sailed up to level 5. Damaging hits on enemy ships
  award 5 XP and a sinking hit awards 25 XP total. Reach Admiral at level 10
  to unlock a legendary choice. Choose from 43 skills across eight tabs.
- Train crews to repair hulls, carry more cargo or troops, spot threats and
  fight more effectively. Watch and Signals warn of nearby or closing enemies.
  Survey can discover mineral deposits from sea.
- All three warship classes sail faster. Ships check moving targets again
  when the lead shot fails, pursue during reload and spread out in a group
  chase. Each player or AI cannonball fired at a ship has a 70% base chance
  to hit. Aim raises it to 80% and Marksman to 90%.
- With World Settings, Lookout, Nest and Explore can extend Terra Incognita
  chart range from 48 to 72 tiles.
- Multiplayer queues captain orders for synchronized updates and checks the
  Navy build and gameplay options on each PC. Co-op partners share a fleet.
  Keep the matching installation and **use new manual save slots**.

### Culture Buildings

- Each of the ten cultures has two [working house appearances](CULTURE_BUILDINGS.md#house-variations)
  per population tier. Use the existing Functional buttons and place several
  houses in a row. The 100 variants use 39 designs, including the Venetian
  Town house for Pioneers and Tower house for Settlers.
- Most working homes now use 3×3 plots. All Polynesian homes and Mongolian
  Aristocrat homes use 4×4. Upgrades stay within the plot. Decorative sizes,
  housing costs, capacity and requirements are unchanged.
- Reloading clears stale icons from the culture menus and restores the
  buttons on the bottom row.

### World Settings

- In [Terra Incognita](WORLD_VISIBILITY_VALIDATION.md#mineral-discovery-in-terra-incognita),
  a mineral deposit appears only when the player has charted the ground
  and discovered the deposit. Fresh single-player worlds clear inherited
  discoveries. Loading preserves saved discoveries.
- This applies to single-player World Settings without Food, with or without
  Culture Buildings, and to all Navy combinations with World Settings.
  Food and multiplayer builds without Navy retain their previous rules.

### Multiplayer saves

- [Resume a two-player co-op save](MULTIPLAYER.md#resume-co-op-in-the-development-build)
  with the host's shared flag. Both players enable co-op and pair without
  selecting a new map, including for a saved World Settings game.
- The LAN lobby and in-game save screen use the local profile selected in
  Anno's main menu. Reconnecting with a different overlay name no longer
  redirects file searches to another profile. Older saves stay in place.
  See [resuming a LAN match](MULTIPLAYER.md#save-and-resume-a-two-player-lan-match).

### In-game help

- Select **In-game help** with any gameplay feature. Press **F1** and open
  **Grand Overhaul** to find relevant articles, links, production chains
  and tips. Setup updates every installed supported language pack. The
  Captain panel, tooltips and skill names remain in English. Help and
  languages can differ between players.

### Food overhaul

- Taverns show the stock, capacity and current selling price of each drink.
  Vodka, Beer and Rum start at 50, 55 and 60 coins per tonne. Displayed
  prices include climate and world bonuses.
- Large Taverns charge five more coins per tonne and hold 30 t of each
  drink. Their porter can bring up to 30 t per trip. Small and functional
  Pirate Taverns still hold 20 t per drink.
- Compatible three-drink saves keep their Tavern stock. Large Taverns gain
  the extra space without rebuilding. Unpaid sales carry over to the next
  income payment after reloading. Start a new endless world when first
  enabling Food or upgrading from a single Alcohol good.

### Testing and limitations

Automated checks cover combined game files, Setup controls and Help using
fixtures for all six languages. All 32 Navy Help combinations were also
checked with Dutch retail files. The [earlier Add-On trials](NAVY_OVERHAUL.md#dev12-checks)
used separate single-player builds. A later integrated build passed
single-player captain recruitment, training and reload checks. In a Dutch
Classic LAN game, both players saved and reloaded prepared fleets after
repairs and combat. On [custom LAN maps](MULTIPLAYER.md#navy-overhaul-in-the-local-build),
two players resumed games with separate and shared flags. A co-op test
with early shipyard access and extra bricks confirmed that a captain
recruited by the guest and trained by the host kept her skill after
reloading. The exit screens sometimes differed by one or two gold even
though manual saves agreed. The project owner also reported extended
multiplayer play. Simultaneous co-op captain orders remain unverified.

Setup can pass the copy space check and still run out of temporary space
while preparing Navy. See the [installation guide](INSTALLER.md#if-compilation-fails).

## 0.12.0-beta.1

Changes since [0.11.0-beta.3](https://github.com/GOjayson/anno1503-grand-overhaul/releases/tag/v0.11.0-beta.3).

**Start a new endless world with the new Food overhaul.** Use a fresh modded
copy. Keep older saves with their matching installation, including Food 0.6
worlds that used the single Alcohol good.

### Culture Buildings

- Open **Ornaments → Cultural Buildings** and switch between Decorative and
  Functional in the same town. Ten styles now have 302 choices across both
  menus, up from 157. Each style has a landmark icon and page navigation.
- Place all 196 decorative designs for five coins each. The 32 waterfront
  designs support shoreline or over-water placement. Decorations provide
  no goods or services.
- Choose from 20 working residences and 86 other functional options, including
  markets, food stalls, forts, places of worship, farms and workshops. Some
  models offer more than one job. All ten styles have a market and six have
  a trading post. Markets and warehouses keep their appearance through upgrades.
- Build Venetian and Inuit coastal fisheries, Inuit ice fishing buildings
  and a blubber hut. See the [catalogue](CULTURE_BUILDINGS.md) for terrain,
  production rules and unlock requirements.
- Fixed a crash found during development when selecting a cultural chapel
  on an island with a church. All eight chapel designs switch service when
  a church is built or the last church is removed.

### Food overhaul and Setup

- Selecting **Food overhaul** installs Food 0.6 with Vodka, Beer and Rum,
  including when loading a saved feature profile. The version picker is
  gone. Leave Food unchecked to keep the original economy.
- Small farms use planted potato fields for Potatoes and Vodka. Each output
  has independent storage and production controls. The Pirate farm and
  Tavern work with the same rules.
- The small Tavern unlocks at 80 Pioneers. Produce Beer from hops at 360
  Settlers and Rum from sugarcane at 200 Citizens. Both Tavern sizes store
  up to 20 tonnes per drink. A porter collects one drink per trip.
- Houses show delivered drinks and total Tavern service. Demand changes as
  homes advance. After the Distillery unlocks, Citizens need Beer or Rum
  alongside Vodka. See the [drink table](FOOD_OVERHAUL.md#tavern-drinks).
- Updated installation, packaging, language, multiplayer and World Settings
  compatibility checks for the new combinations. Use matching builds and
  features on every PC. The installer command line uses Food 0.6 for
  `--food-only` and `--food-world`. The `--food06` and `--food06-world`
  aliases remain available.

### Testing and limitations

A Dutch single-player candidate with all five options installed passed both
Venetian chapel build orders and reversion after the last church was removed.
A new World Settings map matched all 24 preview islands. Twelve homes grew to
96 Pioneers on locally supplied fish, game meat and potatoes. The Tavern
served Vodka and restocked after a save and reload in the same game session.

Live testing of higher tiers, Beer and Rum production, other retail languages
and two-player play with this build remains open. AI food planning and long
games still need testing. See the [LAN save guide](MULTIPLAYER.md#save-and-resume-a-two-player-lan-match)
for the existing profile error and recovery steps.

## 0.11.0-beta.3

Changes since [0.11.0-beta.2](https://github.com/GOjayson/anno1503-grand-overhaul/releases/tag/v0.11.0-beta.2).

- Setup gives the Food 0.6 household display, World Settings and multiplayer
  adapter their own compiler caches. This prevents a locked object in a
  shared cache from blocking installation.
- If the compiler reports `Unexpected`, `SharingViolation` or `FileBusy`,
  Setup discards the partial output and retries compilation once in a
  fresh folder. The same binary checks still apply.
- Setup shows the compiler error and saves a [short diagnostic](INSTALLER.md#if-compilation-fails)
  outside the temporary build folder so it survives cleanup.

[Automated installer checks](BETA_011_VALIDATION.md#beta3-automated-checks)
covered all four Food and multiplayer combinations with Dutch game files.
The cause on the reporting player's PC remains unconfirmed.

## 0.11.0-beta.2

[Windows downloads](https://github.com/GOjayson/anno1503-grand-overhaul/releases) · [Installation](INSTALLER.md) · [Test coverage](BETA_011_VALIDATION.md#beta2-automated-checks)

Changes since [0.11.0-beta.1](https://github.com/GOjayson/anno1503-grand-overhaul/releases/tag/v0.11.0-beta.1).

- Fixed **Check installation** rejecting the original English `fenster.inc`
  and requiring Dutch game files. Setup lists the detected languages and
  checks each installed pack, including mixed installations.
- World Settings recognizes the twelve endless-game scenarios in Dutch,
  English, French, German, Italian and Spanish. It checks localized scenes
  before using them to build world assets.
- Food 0.6 and Culture Buildings update labels and artwork in each installed
  pack. Bug Fixes checks for both King of Ore files in every detected pack.
- Fixed **Unexpected King of Ore objective markup** during installation.
  Setup locates the two objectives by their quest IDs even when the English
  table layout differs. It still checks the original files and scenario rules.
- Setup keeps its action buttons visible on shorter screens and at higher
  Windows display scaling. Options and error messages scroll separately.
  Keyboard navigation brings the focused control into view.
- Multiplayer can compare installations with different languages while
  still checking the selected features, game data and native modules.
- After adding or removing language packs, choose a new modded copy folder.
  See [language packs](INSTALLER.md#language-packs) for details.
- Updated the guides and GitHub issue forms. Added tests for multilingual
  files, installation and recovery, Setup layout and multiplayer checks.
- Fixed Discord release announcements and added delivery confirmation and
  manual retries for published tags.

**Testing limits.** Only Dutch was available as a complete retail pack.
The other five languages have automated checks using Ubisoft manifests
and fixtures. Live beta.2 gameplay and multiplayer between different game
languages still need testing. See the [LAN recovery guide](MULTIPLAYER.md#save-and-resume-a-two-player-lan-match)
for the existing profile error and save requirements.

<a name="0110-beta1--release-candidate"></a>

## 0.11.0-beta.1

[Windows prerelease and downloads](https://github.com/GOjayson/anno1503-grand-overhaul/releases/tag/v0.11.0-beta.1) · 16 December 2026

Changes since [0.10.0-beta.1](https://github.com/GOjayson/anno1503-grand-overhaul/releases/tag/v0.10.0-beta.1).

### One Windows installer and launcher

- Add **Culture Buildings** and **Local-host multiplayer** to World Settings, Food overhaul and Bug Fixes. All five can be enabled together. World Settings remains the only default selection.
- Use **Start Anno** or the World Settings shortcut to reach the normal game menu. With **World Settings** and **Local-host multiplayer** installed, World Settings works in single-player and multiplayer during one launch. Return to the main menu to switch modes.
- Apply overlapping changes to the same managed copy and keep one restoration record. Check the selected game files, build and launch components before starting. Bundle the multiplayer worker, Pillow for icon generation and its license notices.

### Multiplayer

- Host or join LAN and direct IPv4 sessions through **Multiplayer → Custom**. Choose a player name, use separate flags or share the host's flag in two-player co-op. The lobby checks matching versions, feature selections, player counts and modes.
- Play a stock map or use the host's World Settings preview to create a custom New Earth game. Both computers build the map locally and check that it matches. The host can keep the preview open while editing, cancel or return to an earlier selection.
- Add experimental larger lobbies. Five to eight players require a generated map and have additional restrictions. Live two-player tests give the strongest evidence. See [multiplayer scope](MULTIPLAYER.md).
- Restore two-player LAN games with separate flags from each computer's own save. The game checks the local profile and edition, matches the saved player names and restores flags and ownership. No new preview is needed on reload.

### Culture Buildings

- Open **Ornaments → Cultural Buildings** in classic and Add-On worlds, including classic LAN games. Choose Venetian, African, Moorish, Bedouin, Mongolian, Aztec, Inuit, Native American, Polynesian or Pirate architecture.
- Add 20 residence choices and 137 decorations. Pioneer homes can advance through Merchants. Aristocrat homes unlock separately. Markets and workshops are decorative.
- Build menu icons from the player's own game sprites. A gold diamond identifies Aristocrat homes. See [Culture Buildings](CULTURE_BUILDINGS.md).

### World Settings

- Set independent minimum and maximum counts for Polar, Tundra, Northern, Prairie, Jungle and Steppe islands. Set limits for small, medium and large islands within each climate. Native and faction islands count toward the totals.
- Check conflicting ranges, climate and size availability, space and essential resources during generation. Supported older presets retain their paired limits until you choose **Clear old paired limits**. New presets use version 6. A seed may produce a different layout across generator versions.

### Food overhaul and Bug Fixes

- Base Food 0.6 housing growth, food-related population loss and promotion on the unlocked foods delivered to that household. Each contributes up to its share of the tier's diet. Other goods, services and materials retain their own requirements.
- With **Bug Fixes** and Food 0.6, correct the city statistics calculation that caused repeated 500-inhabitant announcements. An affected save may announce the milestone once more.

### For contributors

- Add Culture Buildings asset generation, the optional Pillow dependency and checks for the Culture Buildings command-line tools in CI.
- Add LAN preflight and pairing tools, multiplayer map planning, per-player visibility and save checks. Add regression tests for menus, map handoff, player assignments and switching modes.
- Record all five available features in the Windows build inventory. Keep separate version checks for the existing World Settings, Food and Bug Fixes recipes.

### Compatibility and known issues

- Install on a separate supported copy. Keep earlier saves with their matching installation. Start a new world for Food 0.6. Preserved Food 0.5 builds cannot be combined with Culture Buildings or multiplayer.
- A generated LAN save produced a profile error once. Reconnecting and letting the guest request entry before the host confirmed the save worked. Older saves can also be in a different local profile folder. Saves are not transferred automatically.
- Setup can clip its bottom controls at 1024 × 768. Use Tab to reach them. Huge worlds, larger lobbies, direct Internet connections and long sessions still need broader testing.

See [installation and recovery](INSTALLER.md) and [validation by build](BETA_011_VALIDATION.md#live-game-checks).

## 0.10.0-beta.1

- Include optional Food 0.6 and Bug Fixes in the standalone Windows installer, alongside World Settings. All three can be selected together.
- Reconstruct the exact combined Food/World runtime, AI modules and island assets from the player's supported game and public mod source, without private development files.
- Add sealed packaged launch support for Food-only and Food + World installations; retain version-matched launch support after setup closes.
- Bundle the necessary preparation tools and license notices. Preserve the original installation, previous releases, saves and restoration backups.

Food 0.6 requires new endless worlds; vanilla and Food 0.5 saves are not
migrated. World Settings remains 0.9.0-beta.1 and Bug Fixes remains 1.2; this
release packages their supported combinations. See [release validation](BETA_010_VALIDATION.md).

## Source development update — 2026-11-18

- Add Food 0.6 tier-specific diets, a read-only household Food summary using the original Food icon, and consistent food-icon backgrounds.
- Add a separate, pinned Food 0.6 + World Settings profile, including compatible AI need lookups and active engine exception-table checks.
- Add optional Bug Fixes: corrected King of Ore quest instructions and 118 quieter sound effects per installed supported language, derived from the player's originals.
- Allow Food 0.6, World Settings and Bug Fixes together with an exact package selection, guarded launch checks and one restoration journal.
- Allow World Settings and Bug Fixes with Food unchecked, retaining the stock diet and separate native profile. Refuse the unsupported preserved Food 0.5 + World + Bug Fixes combination explicitly.
- Default new source-installer Food choices to 0.6 while retaining explicit Food 0.5 selections and their preserved recipes.

Food 0.6 requires new endless worlds. This source update does not replace the
published World Settings-only beta ZIP. See [Food validation](FOOD_06_VALIDATION.md),
[combined validation](FOOD_WORLD_VALIDATION.md) and [Bug Fixes scope](BUGFIX_RESEARCH.md)
for separate automated, file, game and remaining gameplay checks.

## 0.9.0-beta.1

- Add an in-game Original game / Custom world choice. Original generation ignores World Settings options.
- Keep tutorials, campaigns and other scenarios on their native start route.
- Reduce repeated drawing checks for worlds without a World Settings policy.
- Keep the verified temporary Ubisoft bootstrap menu hidden during the handoff.
- Simplify World Settings wording and installer setup; keep Food optional and off by default.
- Preserve preceding presets and restore native setup fields after failed custom starts.
- Prepare public World-only installation from the player's own verified game files.
- Move the long development record out of the README.

See the release notes for the exact automated and game checks for this beta.
Long-session stability and other localizations remain outside the verified scope.

## 0.8.0-dev.4

Added individual disaster settings, island variety, climate minimum/maximum counts and seeded island rotation. Corrected disaster activation and scene-to-player handoff. A 24-island world with ten rotations passed creation, in-game reload and full-restart reload. Terrain and disaster choices persisted exactly. See [environment validation](WORLD_ENVIRONMENT_OPTIONS.md).

## 0.7.0-dev.1

Added pirate reinforcement frequency, strength for newly created pirate ships, and neutral merchant traffic frequency. Saved policies and merchant creation passed bounded checks. Pirate raid timing and long-session visit rates remain unverified. See [faction activity](WORLD_FACTION_ACTIVITY.md).

## 0.6 development series

Added terra incognita over land and sea, strict line of sight, last-seen towns, ownership controls and deployed-unit exploration. Corrected camera performance, mineral symbols and in-game loading. See [visibility validation](WORLD_VISIBILITY_VALIDATION.md).

## Earlier development

World sizes, preview generation, native cultures, special factions, fertility, starting options, map seeds, presets, fair starts and resource distribution were developed in earlier experimental builds. Food 0.5 and the modular installer remain distinct features.

The [preserved development history](DEVELOPMENT_HISTORY.md) contains the previous detailed README. Its historical builds and test claims remain bound to their original versions.
