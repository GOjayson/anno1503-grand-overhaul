# Modular installer

## Windows beta

Find the newest Windows beta on [GitHub Releases](https://github.com/GOjayson/anno1503-grand-overhaul/releases).
Download **Anno1503GrandOverhaul-Beta.zip** under **Assets**. The ZIP
includes the multiplayer helper, Python runtime and compiler. Setup builds
your selection from a licensed 64-bit (AMD64) copy of Anno 1503 History
Edition. Sign in through Ubisoft Connect as usual.

1. Close Anno. Extract the complete ZIP outside the game folder and open
   **Anno1503OverhaulSetup.exe**.
2. Verify the **Original game folder**. Choose a separate, new **Modded
   copy folder**. Always use a new folder if you added or removed a language
   pack. If the language packs are unchanged, you can reuse a managed copy
   after choosing **Restore original game** in its existing Setup. Keep a
   compatible copy for older saves.
3. Choose one or more features. Only **World Settings** starts checked.
   The v0.12.0-beta.1 ZIP offers five gameplay features. The
   [v0.13.0-beta.1 candidate](#navy-overhaul-in-development) adds **Navy Overhaul**
   and **In-game help**. For multiplayer, use the same build and gameplay
   features on each PC.
4. Click **Check installation** and review the detected languages, destination,
   selected features and copy size. Click **Install selected features**.
5. After installation, click **Start Anno**. If you enabled World Settings,
   you can also use its desktop shortcut. Wait for activation to finish
   before choosing a game mode.

On smaller screens or at high Windows scaling, scroll through the options.
The action buttons stay visible. Use **Tab** or **Shift+Tab** to bring a
control into view. Long error messages scroll separately.

<a name="language-packs-in-the-development-build"></a>

### Language packs

Since **v0.11.0-beta.2**, the original five features support **Dutch, English, French,
German, Italian and Spanish**. You can install one or several packs in
Ubisoft Connect. Leave the game folders and filenames as installed.

If **Check installation** stops at `Languages/Eng/ToolGfx/fenster.inc`
or reports **Unexpected King of Ore objective markup**, check that you
opened v0.11.0-beta.2 or newer. The earlier installer can reject original English
files. If the error persists, confirm the original game folder and verify
the game files through Ubisoft Connect. Setup checks the files needed
for the selected features in each detected pack. A missing or modified
file in a second pack can also prevent installation.

World Settings checks the installed endless-game scenes. Food 0.6 and
Culture Buildings update each pack's own text and interface files.
**Bug Fixes** checks quest and sound assets in each pack. It identifies the
two King of Ore objectives by their quest IDs, including when the English
quest file places its links in different table cells. Multiplayer peers
can use different game languages with matching builds, features and
gameplay files. Setup and the World Settings editor still use English.

Only Dutch has been checked with a complete retail installation. See the
[beta.2 validation record](BETA_011_VALIDATION.md#beta2-automated-checks)
for coverage of the other languages. The preserved Food 0.5 development
profile keeps its original requirements.

### If compilation fails

If Setup reports **No space left on device**, check free space on the
drive containing the modded copy and the drives holding `%TEMP%` and
`%LOCALAPPDATA%`. Preparing Navy can use more temporary space than the
initial copy check allows for. Keep older game copies and saves intact.
Once space is available, run **Check installation** again. If Setup
cannot verify the partially prepared copy, choose a new empty folder.

Food can compile during **Check installation**. With Local-host multiplayer
selected, Setup builds the multiplayer components during **Install selected
features**. A successful check alone does not cover that step.

If you see **Food display compilation failed**, **World options compilation
failed** or **Multiplayer adapter compilation failed**, keep the exact error
text and note which features you selected. The beta.2 multiplayer error can
point to a temporary folder that Setup has already removed.

In v0.11.0-beta.3, Setup uses a private compiler cache and retries a
temporary object error once. If compilation still fails, Setup shows the
error and tries to save a short `compiler-*.log` summary in
`%LOCALAPPDATA%\Anno1503GrandOverhaul\Logs`. Share just the newest summary and your
feature choices after checking for personal details. Keep game files private.

<a name="next-release-candidate"></a>

## Choose your features

Each feature is optional. Choose **World Settings** and
**Local-host multiplayer** together to use one editor and one game launch
for both single-player and multiplayer. Return to Anno's main menu to
switch modes. The two modes keep separate saves.

| What you want | What to select |
| --- | --- |
| A custom single-player world | **World Settings**. Start an endless game and choose **Custom world**. |
| LAN or direct Internet play on base maps | **Local-host multiplayer**. World Settings is optional for base maps. |
| A new custom multiplayer map | **Local-host multiplayer** and **World Settings** on both PCs. The host chooses **Use this world** in the editor. The guest checks **Join a World Settings map**. |
| Tiered diets and the household Food bar | **Food overhaul**. Start a **new endless world**. Leave Food unchecked for the original economy. |
| Themed homes and decorations | **Culture Buildings**. Open **Ornaments → Cultural Buildings** in the game. Keep a compatible installation for these saves. |
| Quest, sound and seagull corrections | **Bug Fixes**. With Food 0.6 this also includes the city statistics fix. |
| Ship captains and training (v0.13) | **Navy Overhaul**. Open **Captain → Shipyard** beside your shipyard. |
| Help that matches your installation (v0.13) | **In-game help** with any of the gameplay features above. |

Food 0.6, Culture Buildings and Bug Fixes can each be installed alone or
combined with the other choices. Both Windows Setup and the source installer
automatically use the latest supported Food version, currently 0.6, whenever
**Food overhaul** is selected. This also applies when you load a saved
feature profile. Keep older saves with their matching installation.

### Navy Overhaul in development

The local Setup build offers **Navy Overhaul** as a sixth gameplay option.
It starts unchecked, including when you load a profile that predates Navy.
Clear **World Settings** to install Navy alone, or select any combination of
World Settings, Food overhaul, Bug Fixes, Culture Buildings and Local-host
multiplayer. **In-game help** is optional with all of them.

1. Pick a fresh **Modded copy folder**. Leave **Advanced** empty. Use the
   regular check and install buttons. Keep existing copies for their saves.
2. Start a new Add-On game for the first trial. With Food, start a new
   endless world. Select an idle ship at one of your shipyards, open
   **Captain → Shipyard** and confirm recruitment for 5,000 gold.
3. **Save to a new manual slot.** Anno can share save locations across copies.
   Keep the same Navy build and gameplay features when reloading. The
   original game can lose captains or mishandle extra cargo and troops.

For multiplayer, install the same local Windows Setup build and gameplay
options on both PCs. A copy with Navy, World Settings and Local-host
multiplayer uses one launch for both modes. The [Navy guide](NAVY_OVERHAUL.md#navy-in-setup)
explains order timing, saves and test coverage. [Two-player LAN tests](MULTIPLAYER.md#navy-overhaul-in-the-local-build)
covered Classic reloads with separate flags and custom world reloads
with both separate and shared flags.

### In-game help

In builds with the **In-game help** checkbox, select it alongside the
features you want to play. **Check installation** shows how many help files
will change. In Anno, press **F1** and double-click **Grand Overhaul** in
the index. The same links appear at the top of the Active Help article.
Select a red link to read a topic and use the back arrow to return.

- **Food** adds entries for the five foods and three drinks. Look up **Tavern
  prices** for capacity and earnings by drink, or **Tavern service** for what
  each household needs. The shortage tips link to the new production chains.
- **Culture Buildings** adds **House variations** and **Cultural house upgrades**.
  Check which homes need a 4×4 plot, how cultural chapels work, or look up
  **Ice fishing hole** and **Ice fishers' twin huts** by their menu names.
  With Food enabled, the Tavern page also explains the functional Pirate Tavern.
- **World Settings** adds **Terra Incognita** and visibility guidance. With
  multiplayer, the host and guest get instructions for joining a custom map.
- [Navy Overhaul](NAVY_OVERHAUL.md#optional-in-game-help) adds captain
  training, transfers, combat and mineral surveys. With World Settings it
  explains chart range. With multiplayer it covers order timing and co-op.
  The Captain panel, tooltips and skill names stay in English in every pack.

Setup generates help in **Dutch, English, French, German, Italian and Spanish**.
It updates every language pack it detects in the original game folder in one
installation. You can use the same profile for any combination of languages.
It checks the original files and backs them up with the other selected edits.
Restore the copy before changing your selection, or choose a new copy folder.
Leaving the box clear keeps the original help. Older profiles leave it clear.
Language and help choices are local to each player.

Source users can add `--ingame-help` to `check-install` and `install`, or set
`ingame_help` in the profile. The automated checks use synthetic articles for
all six languages. Local checks also used Dutch retail files and the German
files whose fingerprints matched the game's fallback articles.

### Food and drinks

Since v0.12.0-beta.1, selecting **Food overhaul** automatically
includes [Vodka, Beer and Rum](FOOD_OVERHAUL.md#tavern-drinks). There is no
extra option to select. Even if you already played Food 0.6 with a single
Alcohol good, choose a fresh **Modded copy folder** and start a new endless
world. Keep the previous installation for older saves.

Source Setup can prepare files, but launching multiplayer requires the
worker retained by Windows Setup.

### Two-player LAN saves

For a match with separate flags, have the host make a manual save while
both players are connected. Keep each PC's own file. Reconnect with the
same two distinct LAN names, host and feature selections.

**Use a regular LAN connection to reload a custom world.** Leave World
Settings installed, skip the preview and leave **Join a World Settings
map** unchecked. The host highlights the save under **Load Game**. The
guest joins the listed session before the host confirms with **OK**.
Wait for both saved flags before starting.

In the local development build, [co-op reloads](MULTIPLAYER.md#resume-co-op-in-the-development-build)
use the same steps with **Share the host’s flag (co-op)** on both PCs.
Wait for the host's flag to appear beside both names.

The local build uses the profile selected on each PC's main menu. Keep
that profile selected when reloading. An earlier custom-world join showed
a profile error on both PCs. Pairing again worked with the same files.
Earlier saves may also be in a different local profile folder.
See the [LAN guide](MULTIPLAYER.md#save-and-resume-a-two-player-lan-match)
for the tested steps, recovery advice and limits.

### Release checklist for the packaged installer

The first three checks used **v0.11.0-beta.1 development builds** with all
five features on two computers. See [validation by build](BETA_011_VALIDATION.md)
for those sessions and the separate beta.2 and beta.3 installer checks.

- [x] Install all five features and launch from Windows Setup on both PCs.
- [x] Save and resume classic New Earth with two different LAN names and
      separate flags. Check food, residents and decorations after reloading.
- [x] Start a Huge 2048 × 2048 custom world with 50 islands and resume two
      manual saves without restarting either game. One join required a retry.
- [x] On the Dutch v0.12.0-beta.1 candidate, verify both Venetian chapel
      build orders, a fresh custom world, Pioneer diets, Tavern restocking
      and a same-session reload. See the [test results](CHANGELOG.md#0120-beta1).
- [ ] Test Beer, Rum and the later residence tiers in a fresh game.
- [x] On the Dutch development build with all six features and Help, save
      and resume a generated LAN world with separate flags and different
      local profiles. Start a second custom world in co-op, give ship
      orders from both PCs and check both manual save locations.
- [x] In the Dutch v0.13.0-beta.1 development builds, install all six
      gameplay features and Help on two computers. In single-player,
      recruit, train, save and reload a captain. Use prepared fleets for
      transfers, swaps, resets, repairs, combat XP and moving targets.
- [x] On two PCs with separate flags, train captains, check repairs and
      combat XP, then compare the prepared fleets across Classic reloads.
- [x] In [two-player co-op](MULTIPLAYER.md#navy-overhaul-in-the-local-build),
      save and reload a new custom world. Move the shared ship from both
      PCs. In a separate save with early shipyard access and extra bricks,
      recruit on the guest, train on the host and verify both checkpoints
      and captain panels after reloading.
- [x] Extended multiplayer session completed by the project owner.
- [ ] Check simultaneous captain orders, transfers, extra cargo, troops
      and chart range across multiplayer reloads.
- [ ] Check temporary disk use during Navy preparation on a nearly full
      drive. Setup can pass its initial space check and still run out.
- [ ] Switch from single-player to two-player LAN and back in one launch
      with the new Food and Culture Buildings options.
- [ ] Repeat both join orders with unchanged saves. Check cold starts,
      exit autosaves, missing files and recovery from older profile folders.
- [ ] Verify custom visibility and disasters after reload in developed
      settlements on generated maps.
- [ ] Check the remaining culture themes, construction costs, ownership and
      upgrades on both PCs. Repeat assisted placements with automated input.
- [ ] Check the packaged Setup on a physical 1024 × 768 display and verify
      that **Restore original game** preserves saves and backups.
- [ ] Check translated menus and gameplay on the remaining retail packs and
      run a multiplayer match between PCs using different languages.

## Source and preserved development installations

`INSTALLER.cmd` opens the Windows installer. `FEATURE_SELECTOR.cmd` and
`python -m anno1503_overhaul gui` open the same interface. Python 3.10 or newer
and Tk support are required when running from source. Food, Navy and World Settings
preparation also need the reviewed Zig 0.16.0 compiler. The beta bundle supplies these
tools. World Settings activation requires 64-bit Python and the inspected AMD64
History Edition game build.

## Choose features and folders

Select any combination of World Settings, Food overhaul, Bug Fixes,
Culture Buildings, Navy Overhaul and Local-host multiplayer. Leaving Food unchecked keeps
the stock food economy. Better AI and Knowledge overhaul remain research
modules.

Use `--navy` with `check-install` and `install` to add Navy to the selected
features. With the default profile, this selects Navy and World Settings.
For Navy alone, save a profile with only `navy_overhaul` enabled and pass it
with `--profile`. The current recipes build the captain library during
installation. The historical baseline option cannot prepare this selection.

**Bug Fixes** starts disabled. It corrects both King of Ore quest entries in
each installed supported language (Dutch, English, French, German, Italian
and Spanish). Each of the six starting cities must have at least 170 tons of
iron ore in stock within the time limit. The installer checks the original
quest and scenario files and updates the text in the managed copy. The quest
correction can be used with existing saves.

Bug Fixes also lowers the volume of 122 effects per installed language.
It reduces all four seagull calls by 20 dB so overlapping calls are quieter
near the coast. The other 118 effects use the gains from Taludas's v1.0 sound
fix and include livestock, market chatter and combat sounds. The installer
uses the game's own WAVs to preserve localized voices and timing. [Taludas's sound fix](https://github.com/Taludas/Anno-1503-HE-Sound-Fix/releases/tag/v1.0)

Bug Fixes 1.3 keeps coastal gulls flying and prevents the large flocks that
pile up on ships and roofs. Use **Start Anno** or the mod's launcher shortcut.
The launcher applies the movement changes in memory at the modded copy's
main menu. Existing flocks may take time to disperse. To upgrade an older
copy, restore it in Setup and reinstall with Bug Fixes selected.

With Food 0.6, Bug Fixes also prevents game meat and other added foods from
overwriting city state and causing recurring population announcements. The
engine fix applies to all languages and also works when World Settings is
selected. It is applied when preparing and installing a new package.

For standalone Bug Fixes installations, the installer verifies the shared stock files and copies the language text and UI files
from the source. In the standalone selection, use **Start Anno**
to launch the checked copy through Ubisoft Connect. For command-line installations,
`--bug-fixes-only` selects it alone and `--bug-fixes` adds it to the selected
profile. See [the issue list and audio experiment](BUGFIX_RESEARCH.md).

Food 0.6 requires a new endless world. Follow the
[Food installation and save rules](FOOD_OVERHAUL.md#installation-and-saves).
For command-line checks and installations, use `--food-only` for Food
or `--food-world` for Food with World Settings. Older scripts using
`--food06` or `--food06-world` select the same features.
The installer checks selected Bug Fixes assets at installation and launch
and includes them in the same restoration journal.

Choose the installed game as **Original game folder**. Choose a new, separate
**Modded copy folder** outside that installation. Inside this repository, game
copies belong under ignored `.local/`; an unrelated existing directory is
never adopted or overwritten. The installer creates a managed copy marker and
copies game files without sharing writable files with the source. Existing mod
workspaces, historical backups and logs are excluded from the game copy.

**Advanced: existing development files** is only for historical builds. It
points to a local baseline store with complete `food_overhaul`,
`world_settings` and `launcher` packages. The initial migration preserved that
store under `.local/baselines/`. Food-only preparation uses reviewed public
source and authored artwork and does not require the private World payloads.
When using this store for World Settings, preparation requires a reviewed
runtime under `.local/runtime-profiles/`. The folder name is
`options-world-only-<fingerprint>/` for World Settings alone and
`options-food06-world-<fingerprint>/` with Food. The older
`options-food-world-<fingerprint>/` runtime belongs to the preserved Food
0.5 profile.

Click **Check installation** first. This validates feature dependencies, local
mod inputs, game fingerprints and original-file recovery inputs and prepares a
plan. It can create ignored package data but does not change the game. Review
the selected features, destination and required copy size before clicking
**Install selected features**. Installation rechecks its inputs before
publishing changes.

## Original files and recovery

The installer changes only its managed copy. It never installs Food in the
original game, runs historical restore scripts there or rewrites an existing
source backup.

For a clean supported source, the copied files already provide the vanilla
baseline. For a source containing Food changes, recovery reads known historical
backup layouts and accepts original bytes only when they match the reviewed
vanilla fingerprints. It checks whole native files, archives and supported UI
pairs. Backup journal claims alone do not establish that bytes are original.
If original bytes or supported fingerprints are unavailable, installation
stops instead of treating a preceding mod version as vanilla.

Installation uses one common restoration journal, `GrandOverhaul_Backup_v1`,
for all selected features. It refuses conflicting edits to the same file.
Old restoration generations are retained when a restored copy is installed
again.

## Restore original game

Close Anno and select the managed modded-copy folder, then click **Restore
original game**. Restoration verifies the journal, backup originals and current
target fingerprints before publishing original bytes. Unknown changes are
refused rather than overwritten. Introduced runtime, AI and island payloads
are removed according to that same journal.

Restoration returns the files managed by this installer to the inspected
vanilla baseline. Saves and restoration backups are retained. It does not
delete the game copy, alter the installed Ubisoft game or remove arbitrary
files belonging to another mod. Restore before selecting another feature set.
Restoration uses retained backup bytes and reviewed source specifications; it
does not need the prepared package to remain available.

World Settings saves retain their feature requirements. In particular, a Huge
save is not made stock-game compatible by restoring the game files.

## World Settings startup

The startup path depends on the selected features.

- With **World Settings alone**, the independent copy's executable is the actual game host and
  world data root. Its checked diet, market definitions, archives, UI images
  and native host DLLs stay stock. Food is not required in that host. When the
  input installation has Food changes, the installer reads verified stock
  originals from its retained backups rather than carrying Food into the host.
- With **Food 0.6 and World Settings**, a combined runtime checks the Food 0.6
  household interfaces, AI need bounds and engine exception-table locations.
  It uses the independent managed executable and normal-client handoff. Bug
  Fixes may be added as a separately verified asset recipe.
- With **Local-host multiplayer and World Settings**, Setup checks the chosen
  food economy, Culture Buildings and Navy selections before activating World
  Settings for both modes in the same game copy.
- With **Navy Overhaul and World Settings**, the local build verifies the
  combined game files before activating the corresponding World runtime.
  Each ship’s trained captain can extend its Terra Incognita chart range.
- Existing **Food 0.5 and World Settings** copies still require the exact
  original Food 0.5 source files, combined copy and historical runtime.

**Start Anno** uses normal Ubisoft authentication and the
explicitly selected profile. For World-only, a verified fresh normal client
launch supplies the existing startup context. The handoff rechecks that exact
owned main menu and starts the identical managed-copy executable once while
the normal source menu remains alive but hidden for client SDK initialization. After both
exact menus are verified, it requests the source menu's normal close and checks
that the copied host survives alone before native activation. Existing running games and worlds
are not adopted or closed. Startup arguments/environment remain in memory and
are neither logged nor saved. The launcher creates no authentication data. Ubisoft
registration, installation paths and security settings are not edited.

The selected host must then pass the fresh-process, main-menu, exact-module,
complete-engine-profile and one-attempt activation guards. World size,
fertility, islands, starting fleet and other world choices remain in the
in-game menu. Consult [World options validation](WORLD_OPTIONS_VALIDATION.md)
for the expanded profile's actual startup, preset and native-save reload
acceptance. The earlier stock-host observations remain in
[decoupling validation](DECOUPLING_VALIDATION.md).

The Windows beta can create a desktop shortcut for World Settings. The
**Create a desktop shortcut for World Settings** checkbox is selected by
default. The shortcut uses the installed copy and its selected feature profile.
If you leave it unchecked, or shortcut creation fails, use **Start Anno**
in the setup window.

## Configure a world inside Anno

In single-player, starting a supported endless game first offers **Original game**, **Custom
world** or **Back**. Original game uses Anno's normal setup and generation and
ignores World Settings choices. Custom world opens the mod's setup screen.
Tutorials, campaigns and other scenarios keep their native start route.

The setup tabs are **Map**, **Players**, **Start**, **Presets**, **Details**,
**Explore**, **Islands** and **Disasters**. The map preview, seed, regeneration
and Start controls remain beside them. A preview with revealed geography lets
you inspect islands and choose an eligible preferred starting island. Terra
incognita conceals the preview and island details instead.

A seed and the same world options reproduce the preview when used with the
matching generator version. Regenerate chooses another seed. Start uses that
validated preview plan; impossible geometry or missing required resources
block creation with an explanation. A played world's later AI decisions and
events can differ even when its starting map is the same.

On **Explore**, choose **Unexplored (terra incognita)**, **Geography revealed**
or **Fully explored**. Unexplored covers uncharted land and sea; your ships,
settlements and eligible deployed scouts/military units chart nearby terrain.
Strict line of sight hides live enemy ships and units outside current sight,
while buildings retain their last-seen appearance until you return. **Reveal
all activity** shows live activity in charted areas; unexplored areas stay
covered. Exploration and remembered buildings are stored with each native save.
Use the compatible World Settings launcher when reopening those saves.

On **Presets**, save a named combination or load an existing one. Version 6
stores your settings and seed in the managed copy's `WorldSettingsPresets/`
folder. Supported older presets load without rewriting their files. Their
paired climate limits remain in effect until you select **Clear old paired
limits**. The preset loader rejects unknown generator identities.
Presets remain when restoring original game files. Installer profiles store
feature selections. Choose settings for each world inside Anno.

The [environment options guide](WORLD_ENVIRONMENT_OPTIONS.md) describes island
variety, rotation, climate counts and disasters, with their validation scope.
Earlier shortcut reports, visibility instructions and acceptance statements
are preserved separately in [historical installer guidance](INSTALLER_HISTORY.md).
Those older results do not establish current beta gameplay or long-session
stability.

## Historical package implementation

The technical package descriptions and fingerprints below belong to preserved
development installers. They are not the public beta preparation instructions
or a validation record for this beta. Use the Windows beta steps above for a
new installation. Setup builds your selected features locally from your
verified game files.

Prepared packages stay in ignored local storage. A combined package contains
`food/`, `world/`, `launcher/` and `manifest.json`. A Food-only package contains
`food/` and its manifest. Helper code comes from the reviewed public source,
not from arbitrary Python scripts supplied by a payload provider.

The World input provider must supply the exact frozen World specification with
SHA-256 `f43d4a136a0625836889a1379a70ecb60c589aa34d7acdc9a75db5206e2b5fec`
and all 25 named payloads with their reviewed hashes. The preserved combined runtime is
`2f9d1156f3ac53d92a900e41c38a169138c2b4ac7145f2dc92b93c48736cf089`.
The preserved raw specification remains in `world/frozen_world_patch.json`.
The relocated specification clears current-package gameplay claims and records
the explicit source/copy bindings and adapter version. Launcher specification
pins are regenerated for that exact local configuration.

The World-only recipe reuses that corpus as verified input, not as executable
provider code or as a Food installation. It additionally retains stock native
inputs for independent recipe verification and uses:

| Preserved World-only artifact | SHA-256 |
| --- | --- |
| Canonical runtime | `4ede7aefddeb78319328f9de7e4597e49d6d1652739539c29afe5439024a86e9` |
| Stock-bound engine plan | `71940166c7131f78d1b5efd68c1e6dff0299ea8d3334ed811420da4a53fa1f4e` |

The installer prepares the separate expanded-menu package kind for both
profiles. It retains and verifies the frozen corpus and binds the exact
runtime, generator identity and snapshot schema. Experimental 0.6 uses
120-byte settings, a 5256-byte preview and 29-choice version-3 presets.
Its current r8 build fingerprints, automated checks and bounded World-only
acceptance evidence belong in the
[visibility validation record](WORLD_VISIBILITY_VALIDATION.md), not in the
historical tables below.

The preserved 0.5 schema used 112-byte settings and a 5248-byte preview; its
build and acceptance state remains recorded in
[fairness validation](WORLD_FAIRNESS_VALIDATION.md).

| Historical 0.5 expanded-menu native profile | SHA-256 |
| --- | --- |
| World only | `3ae9e17383ff7aa4405fe0a39274f81e443d545f10582c395cc97c138554f371` |
| Food and World | `f2eab1d1a9dcb7aaa35f2e28b277101e94d0b538a9b77583f59d031cad1d381b` |

The historical 0.5 generator fingerprint is
`ws5-9763e325b88da3c2e60d75368626888fe5effa444071076c45bb3683dada1808`.
Both profiles compiled three times to their identical reviewed output, with
exact native preimage checks. Those earlier builds do not validate the 0.6
visibility runtime. Compilation remains separate from actual game acceptance.

The preserved 0.4 schema was 96-byte settings and a 5232-byte preview. Its
historical reviewed canonical runtimes are:

| Historical 0.4 expanded-menu native profile | SHA-256 |
| --- | --- |
| World only | `f7a070e6825a9269e61d2f504e0e855f38002be13ad5befedcf87bd5081f8b14` |
| Food and World | `23b2b69956d70e900cb0fa0aa079fdc5b7f00215b74c853c276ac90633fb837f` |

The historical 0.4 generator fingerprint is
`ws4-443c04febaf41fe2328c0084ad379232a6e7d6a6b049c70707f587d768cccf1a`.
Changing authored native generator source requires another reviewed build and
matching package/preset identity. Historical validators and pins remain intact.

World-only installs the runtime, private World-policy AI modules and island
assets. It leaves the inspected stock host DLLs, Food definitions, archives and
UI files unchanged. Two exception-table edit locations differ from the frozen
combined plan because the Food version had relocated that table. The derived
plan uses unique matched stock function records, while preserving all 173
before/after edits and validating every preimage.

Every use validates immutable helpers, specifications, native architecture and
payload fingerprints against the trusted recipe. Editing a package manifest
cannot authorize changed code or a different native DLL. Unexpected files and
reparse paths are rejected; only bounded diagnostic session/log locations are
mutable. The public source-only World specification and preserved baseline
packages remain unchanged.

For local preparation with development files, use the commands for your
chosen features. The combined command requires the reviewed
[Food 0.6 + World Settings runtime](FOOD_WORLD_VALIDATION.md).

```console
python tools/prepare_installer_package.py --food-only --source-game "PATH_TO_GAME" --copy-game "PATH_TO_COPY" --output .local/installer-packages/food
python tools/build_world_options_runtime.py --profile world-only --game "PATH_TO_VERIFIED_STOCK_COPY" --publish
python tools/prepare_installer_package.py --world-only --baselines .local/baselines --source-game "PATH_TO_GAME" --copy-game "PATH_TO_COPY" --output .local/installer-packages/world-only
python tools/prepare_installer_package.py --food-world --baselines .local/baselines --source-game "PATH_TO_GAME" --copy-game "PATH_TO_COPY" --output .local/installer-packages/combined
```

These commands prepare mod inputs; they do not install or launch the game.
They refuse an existing output folder. The expanded native builder uses Zig
0.16.0 and the exact native inputs for the selected profile, checks the original
43 compiled-source fingerprints and native hook/engine/unwind preimages, then
publishes only its reviewed canonical output when requested. It preserves the
488 imported legacy source files, all 43 original compiled-source inputs,
previous builds and historical runtimes, while existing restoration backup
generations remain retained. A public clone contains the Food
reconstruction source, but no licensed World payloads, complete game islands,
private test corpus or compiler installation.

## Historical validation scope

Portable package tests use small synthetic native fixtures with explicit test
trust pins. They test rejection and storage behavior, not game compatibility.
Checking or preparing the real pinned inputs establishes package integrity.
Installation/restoration comparisons establish the files changed and restored
under those inputs. None of these checks is an actual game session, UI
acceptance test, Food economy test or new World save/reload observation.

Historical World Settings and launcher game evidence remains bounded to its
original build and observations. See [installer validation](INSTALLER_VALIDATION.md)
for the separately observed new installation, restoration, startup and in-game
menu checks on the preserved combined profile. The independent profile's
[decoupling validation](DECOUPLING_VALIDATION.md) separately records packaged
automatic startup, a new 1024 world, stock resident diets and native save reload
after a fresh process. Extended gameplay, active ordinary AI and a new Huge
World-only world were not exercised by that acceptance run.
The seven expanded settings have separate source, fixture, compilation and
actual-game evidence in [World options validation](WORLD_OPTIONS_VALIDATION.md).
The 0.6 [visibility record](WORLD_VISIBILITY_VALIDATION.md) separately records
r8's World-only automatic startup, certified-save reload and the user's
smooth camera/visibility sample. Food + World builds, scene APIs and
production installation/restoration were checked; its actual visibility
gameplay run was omitted at the user's request. Those automated checks do not
stand in for a Food live run or establish long-session gameplay performance.
