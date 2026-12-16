# What was tested for 0.11.0-beta.1

The game checks below used two development builds of the Windows beta.
The release packaging update followed those tests. The results describe
the tested configurations and do not establish that every feature
combination or later ZIP has been played.

## Live game checks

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

## Automated checks before release packaging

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

## Known issues and further coverage

For a LAN reload, keep each PC's own save and use the same two LAN names.
If a profile error appears, pair again and let the guest join before the
host confirms the selected save. See the [LAN instructions](MULTIPLAYER.md).
On 1024 × 768 displays, use the [Setup keyboard workaround](INSTALLER.md)
if the action buttons are clipped.

Future checks include repeating the entire single-player to LAN round trip
on the repackaged ZIP, cold starts, disconnect recovery, shared-flag saves,
larger groups, separate Internet connections, residential upgrades,
all ten cultures in multiplayer and long-session Food balance.
