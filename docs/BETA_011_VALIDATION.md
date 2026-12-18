# Validation for the 0.11.0 Windows betas

## Beta.3 automated checks

The private installer build used for these tests contained the compiler
fixes and still carried the beta.2 version number.

- With a Windows file lock on a cached object, the compiler reported
  `error: Unexpected` for the Food display and for the multiplayer World
  Settings build. Retrying in a fresh cache produced the expected binaries.
  The original multiplayer report did not include the compiler diagnostic.
- The packaged installer worker installed and restored a separate Dutch
  game copy for each combination of Food 0.6 and Local-host multiplayer.
  World Settings, Bug Fixes and Culture Buildings stayed enabled. The
  inherited compiler cache paths were unusable. All 8,194 original files
  matched their source hashes after each restore.
- A forced compiler error left a readable diagnostic after Setup removed
  the temporary build folder.

These checks covered installation and recovery. They did not launch Anno
or verify a live multiplayer session.

## Beta.2 automated checks

The v0.11.0-beta.2 checks covered Setup and package preparation. The live
gameplay results below belong to [beta.1](#live-game-checks).

- On a complete Dutch retail installation, the packaged **Check installation**
  passed with Bug Fixes alone, with Bug Fixes plus World Settings, and with
  all five features together.
- Automated checks used Ubisoft file manifests, shared game files and test
  fixtures for English, French, German, Italian and Spanish. Tests covered
  file selection and scenario inputs for all 63 combinations of the six
  packs. Dutch was the only complete retail pack available.
- Tests exercised English King of Ore layouts with the quest links in
  different table cells. They covered installation, restoration and rollback
  after a later failure. The reporter's original English quest file was
  unavailable.
- Simulated Setup windows included 1024 × 768 at 100% and 800 × 520 at 200%
  scaling. Checks covered the action buttons, scrolling, keyboard focus,
  expanded options and long errors. The World Settings editor is separate.

Live beta.2 gameplay, translated menus and multiplayer across different
game languages still need verification.

<a name="what-was-tested-for-0110-beta1"></a>

## Beta.1 gameplay and preparation

The game checks below used two development builds of the Windows beta.
The release packaging update followed those tests. The results describe
the tested configurations and do not establish that every feature
combination or later ZIP has been played.

### Live game checks

Both builds used all five features, including Food 0.6. Two-player LAN
tests used a Windows host and a virtual Windows guest with separate flags.

| Build and date | What worked | Limits |
| --- | --- | --- |
| Earlier candidate, 15 December 2026 | The host played a custom single-player world, saved and reloaded, played two-player LAN and returned to a new single-player world in one launch. | LAN reload failed and the classic Culture Buildings menu was missing. The next build addressed both issues. |
| LAN resume candidate, 16 December 2026 | Both PCs installed all five features. On classic New Earth, three new manual saves loaded directly. An older save loaded after the guest copied its own file to its active profile. All 32 observed synchronization checks matched. | The older file remained on the guest. The game does not transfer saves between computers. |
| Same running games, 16 December 2026 | A Huge 2048 × 2048 New Earth world with 50 islands resumed from two manual saves in three attempts. All eight observed synchronization checks matched. | One attempt reported an unavailable player profile before play. Reconnecting with unchanged files succeeded. The cause remains open. |

On the classic map, both players opened the culture menu. After reload,
a Venetian house, an African house and a standard house each had eight
residents. Both decorative markets remained in place and the households
displayed their Food supply. Some placements were assisted.

On the generated map, the host preview was confirmed manually. Both games
stayed open through both reloads. The players regained their flags, ships
and balances of 29,982 and then 29,969 coins per player. The host ship had
moved before each exit. Each reload restored its earlier manual-save
position. Host save analysis matched all 50 island placements, 48 distinct
island template hashes and terrain layers against the generated map.
The guest files were checked by name and size. Settlement on this map
and guest ship movement were outside the confirmed results.

### Automated checks before release packaging

- Six combined World Settings and multiplayer configurations passed
  preparation and startup verification. The stock diet, Food 0.6 and Food
  0.6 with the city statistics correction were each checked with Culture
  Buildings off and on. Three single-player Culture builds also rebuilt.
- Planners switched between single-player and multiplayer for 1024 and
  2048 maps. With all five features, paired local outputs matched byte
  for byte, and both sides rejected a mismatched map digest.
- Native menu fixtures exercised all ten pages and 157 selectable items
  in both classic and Add-On grids. The asset checks found all 187 building
  definitions, including the multiple tiers of each residence. Offline
  save and lobby tests checked player assignment and rejected invalid rosters.
- Across the full run, focused reruns and additional licensed-input checks,
  1,175 of 1,184 distinct tests passed. A lobby fixture initially lacked
  player and profile fields and passed after correction. Six skipped tests
  required Windows symbolic-link privileges and three required an installed
  shared copy.

### Known issues and further coverage

For a LAN reload, keep each PC's own save and use the same two LAN names.
If a profile error appears, pair again and let the guest join before the
host confirms the selected save. See the [LAN instructions](MULTIPLAYER.md).
In beta.1, the bottom buttons could be clipped at 1024 × 768. Use **Tab**
or **Shift+Tab** to reach them. [Beta.2 Setup](INSTALLER.md#windows-beta)
keeps the buttons visible while the options scroll.

Future checks include repeating the entire single-player to LAN round trip
on the repackaged ZIP, cold starts, disconnect recovery, shared-flag saves,
larger groups, separate Internet connections, residential upgrades,
all ten cultures in multiplayer and long-session Food balance.
