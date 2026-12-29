# Anno 1503 Grand Overhaul

**Build a custom world and settle it solo or with friends.** Grand Overhaul adds optional world generation, new architectural styles, a five-food economy, bug fixes and experimental multiplayer to Anno 1503 History Edition.

> **[Join the Grand Overhaul Discord](https://discord.gg/hbvms52jkR)** for installation help, release announcements, playtesting, and world seed sharing.

**[Download the Windows beta](https://github.com/GOjayson/anno1503-grand-overhaul/releases)** · [Quick install](#install-the-windows-beta) · [Screenshots](#screenshots) · [Changelog](docs/CHANGELOG.md)

**[v0.13.0-beta.1 candidate](docs/CHANGELOG.md#0130-beta1).** Recruit and
train captains with [Navy Overhaul](docs/NAVY_OVERHAUL.md), resume a
two-player co-op game, build more varied cultural homes and check drink
prices at the Tavern. [Setup](docs/INSTALLER.md#navy-overhaul-in-development)
offers six gameplay features and optional localized in-game help.
The **v0.12.0-beta.1** ZIP predates the Navy and Help checkboxes.

## Install the Windows beta

> [!IMPORTANT]
> Setup supports **Dutch, English, French, German, Italian and Spanish** game files. You can have several [language packs](docs/INSTALLER.md#language-packs) installed at once. Each player needs a licensed 64-bit copy of Anno 1503 History Edition and a Ubisoft Connect session.
>
> **Upgrading?** Use a fresh modded copy and keep older towns with their original installation. The v0.13.0-beta.1 candidate changes cultural house sizes and IDs. Save Navy games in new slots. Start a new endless world when first enabling Food or upgrading from a single Alcohol good to three drinks.

1. Find the newest Windows beta on [GitHub Releases](https://github.com/GOjayson/anno1503-grand-overhaul/releases). Under **Assets**, download **Anno1503GrandOverhaul-Beta.zip** and the matching **.zip.sha256** if you want to verify it. Extract the entire ZIP outside the game folder.
2. Close Anno and open **Anno1503OverhaulSetup.exe**. Confirm the **Original game folder** and choose a separate **Modded copy folder**.
3. Choose your features. **World Settings** starts checked. In builds with **In-game help**, check it to update Anno’s help pages for your selection. For multiplayer, use the same release and gameplay features on each PC. Game languages can differ.
4. Click **Check installation**, review the detected languages and destination, then click **Install selected features**.
5. Click **Start Anno**. With World Settings and Local-host multiplayer installed, you can switch modes at the main menu without restarting.

| Feature | Where to start |
| --- | --- |
| [World Settings](docs/WORLD_ENVIRONMENT_OPTIONS.md) | Choose **Custom world** in a single-player endless game or open **World Settings** on the LAN host. |
| [Culture Buildings](docs/CULTURE_BUILDINGS.md) | Open **Ornaments → Cultural Buildings** in a classic or Add-On world. |
| [Local-host multiplayer](docs/MULTIPLAYER.md) | Open **Multiplayer → Custom**. Choose **LAN Server** on one computer and **LAN Client** on the other. |
| [Food overhaul](docs/FOOD_OVERHAUL.md) | Setup installs the latest supported Food version (currently 0.6). Start a new world. A house's Food bar shows how much of its diet has been delivered. |
| [Bug Fixes](docs/BUGFIX_RESEARCH.md) | Correct the King of Ore quest, quiet loud effects and keep seagulls from piling up on ships and buildings. With Food 0.6 this also corrects repeating population announcements. |
| [Navy Overhaul](docs/NAVY_OVERHAUL.md#navy-in-setup) (v0.13) | Stop a ship at your shipyard and open **Captain → Shipyard**. Save in a new slot. |
| [In-game help](docs/INSTALLER.md#in-game-help) (v0.13) | Press **F1** and open **Grand Overhaul** to browse the features installed on this copy. |

**Choose a fresh modded copy folder if you add or remove a language pack.** Keeping the previous copy also lets you play older saves with their original features. Food 0.6 cannot migrate vanilla or Food 0.5 saves. Keep worlds containing cultural buildings with a compatible installation.

For setup errors and manual recovery, see the [full installation and troubleshooting guide](docs/INSTALLER.md).

<details>
<summary>How the installer and launcher work</summary>

The Windows bundle includes the mod and its preparation tools. The installer
builds the modded copy from the executable, DLLs, and island data in your
supported Anno installation. The preparation tools handle Python and compiler
requirements. Your saves stay with your own installation and backups.

The launcher uses a normal Ubisoft Connect session to open the modded copy and
closes the temporary launch menu after handoff. The
[third-party notices](docs/THIRD_PARTY_NOTICES.md) list bundled tool licenses.

</details>

## What you can customize

**On this branch** the [World Settings editor](docs/WORLD_SETTINGS_EDITOR.md) lets you shape climates and waterways, adjust uninhabited island counts, and lock, move, rotate or replace islands. Save a world code or explore one tile at a time with a hidden chart. With Navy enabled, you can choose a starting captain. The current combined Local-host multiplayer build includes the editor too. Multiplayer gameplay is untested for these updates. The existing beta download keeps the earlier menu shown below.

In a single-player endless game, **Custom world** opens the World Settings
menu. Preview or regenerate the map, reuse a seed, or load a preset.
**Original game** uses Anno's built-in setup and generation. Tutorials,
campaigns, and scenarios follow their usual start flow.

| Settings | Examples |
| --- | --- |
| World and islands | Map and island sizes, island count, spacing, layout, and random rotation |
| Climate and terrain | Separate counts for six climates, size limits per climate and island shape preferences |
| Resources | Plant fertility, minerals, resource distribution, and balanced starting positions |
| Starts and opponents | Starting money, fleet and cargo, plus up to three ordinary AI opponents and their aggression |
| Factions and trade | Individual native cultures, Pirates, Venetians, pirate activity, and neutral merchant traffic |
| Visibility and disasters | Terra incognita, map and enemy activity visibility, remembered towns, and disaster frequency and severity |

**Huge worlds (2048 × 2048) are experimental.** The
[world options and validation guide](docs/WORLD_ENVIRONMENT_OPTIONS.md) covers
observed game runs, automated checks, and what still needs testing. See the
[island catalogue audit](docs/WORLD_ISLAND_CATALOGUE.md) for island coverage.

### Screenshots

**World Settings and map preview.** The **Grouped archipelagos** layout in an
experimental **Huge (2048 × 2048)** world configured for 60 islands.

![World Settings Map tab with four groups of islands in the generated preview](docs/screenshots/map-grouped-archipelagos.png)

**Terra incognita in-game.** A starting ship reveals the water around it as
the rest of the world waits to be explored.

![Starting ship in a patch of charted water surrounded by unexplored darkness](docs/screenshots/terra-incognita-in-game.png)

[Browse all 15 screenshots](docs/SCREENSHOTS.md) to see more World Settings
options and the Food overhaul.

## Playing together

The Windows package supports experimental LAN and direct IPv4 play. For a new
custom map, the host previews the world and chooses **Use this world**. The
guest checks **Join a World Settings map**. For a saved game, reconnect
with the same names, leave that box clear and use **Load Game** on the host.
To [resume co-op](docs/MULTIPLAYER.md#resume-co-op-in-the-development-build)
in v0.13, keep **Share the host’s flag** enabled on both PCs.

Two-player LAN games with separate flags have the most testing. If a profile
error appears, reconnect and let the guest request entry before the host
confirms the save. Each player needs their own local save file. See the
[multiplayer guide](docs/MULTIPLAYER.md) for the tested routes and limits.

## Building and feeding a town

[Culture Buildings](docs/CULTURE_BUILDINGS.md) offers ten styles. Mix
**Decorative** scenery and **Functional** buildings in the same town.
In the development build, there are 196 decorative models for five coins
each and 246 functional choices. Place working homes for a random mix or
use **Choose house design** to [pick a starting appearance](docs/CULTURE_BUILDINGS.md#house-variations).
Open **Trade and upgrades** for specialist stalls and higher market and
warehouse tiers.

Start a new game in a fresh copy for this development build. Some markets
and workshops need more space, and the new choices use additional building
IDs. Keep older towns with their original installation.

With Food 0.6, each unlocked food contributes its share of a household's diet
toward population growth, loss and promotion. For example, a Pioneer house
supplied with Fish and Potatoes can meet about 90% of its food requirement.
Since v0.12.0-beta.1, **Food overhaul** also includes
[Vodka, Beer and Rum](docs/FOOD_OVERHAUL.md#tavern-drinks). Plant potatoes
at a small farm for both food and Vodka. Later, supply Beer or Rum to
meet Citizen demand. In v0.13, Large Taverns hold 30 tonnes per drink
and earn five more coins per tonne. Leave Food unchecked to keep the original economy.

## Restore or change features

Close Anno, select your **Modded copy folder** in setup, and click
**Restore original game**. Restore before changing the installed feature
combination. This preserves the original Ubisoft installation, saves, and
existing backups.

> [!NOTE]
> Keep a compatible modded installation for any custom-world saves that still depend on it, especially Huge worlds.

Better AI, eight ordinary AI players and the Knowledge overhaul remain
research topics.

<a name="beta-status-and-help"></a>

## Community and support

- **[Join Discord](https://discord.gg/hbvms52jkR)** to ask for installation or gameplay help, share a seed, or follow release announcements. The invite opens **#welcome**.
- **[Report a bug or suggest a feature](https://github.com/GOjayson/anno1503-grand-overhaul/issues/new/choose)** on GitHub. Include the mod version, installed language packs, selected features, game mode, steps to reproduce, what you expected, and what happened.
- **[Accessibility and reporting barriers](ACCESSIBILITY.md)** explains how to ask for help when the usual reporting process gets in the way.
- **[Report a security vulnerability privately](SECURITY.md)** using the project's security policy.

Keep a copy of any affected save. Remove Ubisoft startup arguments and account
information before sharing logs or screenshots, and keep original game files
private.

## Contributing

Read the [contribution guide](CONTRIBUTING.md), [Code of Conduct](CODE_OF_CONDUCT.md),
and [repository instructions](AGENTS.md). The
[development history](docs/DEVELOPMENT_HISTORY.md) covers source setup and the
earlier implementation work.

The [Navy guide](docs/NAVY_OVERHAUL.md) covers the new Setup option, captain
skills, shipyard transfers, Watch alerts and Terra Incognita charting. The
older [Navy](NAVY_OVERHAUL.cmd) and [Navy + World Settings](NAVY_WORLD_SETTINGS.cmd)
scripts launch separate single-player development copies. Use the current
Setup build to test Navy with other submods or multiplayer.

Develop in this repository outside the installed game. The public repository
contains mod source, tests, authored assets, and documentation. Keep native game
files and local build and test data private.

## License

Original code, documentation, and authored artwork are available under the
[MIT License](LICENSE) where a separate license is absent. Third-party
components and the adapted Code of Conduct retain their own terms. See the
[third-party notices](docs/THIRD_PARTY_NOTICES.md).

Anno 1503 Grand Overhaul is an independent community project and requires a
supported Anno installation. Ubisoft's game files, assets, and trademarks
remain subject to their own terms.
