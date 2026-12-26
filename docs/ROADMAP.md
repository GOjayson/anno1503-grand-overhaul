# Roadmap

Priorities follow the project owner's direction: World Settings, Food overhaul
and local-host multiplayer are priority workstreams. A larger AI capacity and
Knowledge overhaul are additional goals. The milestones below describe work
and acceptance gates, not release dates or promised engine capabilities.

## Foundation: preserve and separate development

- Keep development in this repository outside the installed game.
- Preserve the tested World Settings, Food and launcher packages and released
  archives locally, with their fingerprints and evidence scopes.
- Import reviewable mod source without game binaries, native saves or machine
  configuration in the public repository.
- Establish portable tests, repository-content checks and documented local
  input/build directories.
- Prepare feature profiles with visible dependencies and unavailable modules.

**Delivered foundation:** source and local baseline preservation, feature
profiles, portable checks and repository boundaries are in place. The modular
installer adds Food-only, combined and a separate experimental World-only
stock-host path. Independent checkboxes now select native profiles; they do not
just record an intended feature set. This does not claim a portable rebuild of
every historical native package or unperformed gameplay evidence.

## Priority: modular platform and existing features

The published v0.12.0-beta.1 Windows installer offers five features and a shared
restoration journal. It supports six [language packs](INSTALLER.md#language-packs)
individually or together. Setup keeps its actions visible while the form
scrolls. These changes have automated coverage. The earlier
[v0.11.0-beta.1 tests](BETA_011_VALIDATION.md#live-game-checks) document live gameplay.

The local **v0.13.0-beta.1 candidate** adds [Navy Overhaul](NAVY_OVERHAUL.md#navy-in-setup)
and optional in-game help. Dutch tests with all six features and Help
covered captain recruitment, training and reloading in single-player
and on two PCs. The co-op captain trial used a separate save with early
shipyard access and extra bricks.

- Check temporary disk space during Navy installation. The VM passed the
  initial copy check but ran out of space while preparing Navy.
- Verify captain cargo and troop limits across transfers and reloads in multiplayer.
- Broaden build coverage using verified game files.
- Test installation, translated menus and gameplay with the English, French,
  German, Italian and Spanish retail packs individually and in combination.
- Verify Setup on small displays at high Windows scaling and check the
  separate World Settings editor.
- Exercise installation, launch, gameplay and restoration on more combinations.
- Expand single-player coverage for active AI, Huge worlds and extended play.
- Record save compatibility and new-world requirements for each module.

**Acceptance:** supported selections can be built, checked, installed, launched
and restored without changing prior backups or unselected features. Unknown
or conflicting inputs are refused before publication. A successful profile
validation alone does not satisfy this milestone.

## Priority: World Settings continuation

- Keep the corrected 2048 engine baseline and the smaller-world behavior.
- Broaden actual layout, resource, start-position and save/reload coverage.
- Exercise longer sessions, settlement, ship navigation and map-edge behavior.
- Add selected menu improvements in small steps, such as seed reuse, presets,
  starting-area/cargo choices and climate/layout controls.
- Preserve all culture and special-faction choices and essential-resource
  validation as new choices are added.

**Acceptance:** each new setting has meaningful automated checks and the
necessary actual menu/world/save evidence. Existing native patches and Food
changes remain intact. Keep unsupported combinations and dimensions refused.

## Priority: finish the Food overhaul

- Verify the five-food economy from production through consumption and sales.
- Check resident needs, starvation, market switches, stock/accounting and trade.
- Extend ordinary AI planning to the actual Food economy rather than treating
  index safety or an active controller as proof of economic competence.
- Cover existing save compatibility, new-world requirements and repeated
  save/reload behavior.
- Test Food alone and the combined feature set separately where both are
  supported.

**Acceptance:** sustained human and AI settlements can produce, distribute,
consume and trade the intended foods in the documented configurations. Report
all remaining unsupported profiles explicitly.

## Local-host multiplayer

The Windows beta includes experimental LAN and direct IPv4 play. In the
local candidate, Anno uses each PC's selected profile for multiplayer saves.
[Two-player LAN tests](MULTIPLAYER.md#navy-overhaul-in-the-local-build)
covered reloads on generated maps with separate flags and in co-op. The
project owner also reported extended multiplayer testing.

- Test two-player matches and reloads across different game languages.
- Check save recovery after a cold start or disconnect and repeated mode changes.
- Improve discovery of saves in earlier local profile folders.
- Investigate why exit screens sometimes differ by one or two gold when
  both PCs agree on the balance in manual saves.
- Test simultaneous captain orders in co-op and verify larger rooms separately.
- Verify more cultural buildings, upgrades and food progression on both peers.

## Smarter AI and increased capacity

Build on the Food and world-generation work to improve settlement, production,
resource planning, ship use, trade and diplomacy. Treat the separate eight-AI
target as an engine extension investigation.

Audit native controller/owner allocations, special-faction reservations,
arrays, scene construction, diplomacy, UI and save serialization before
raising the current zero-to-three supported ordinary-AI range. Verify AI
behavior and player count independently, including interaction with local
multiplayer.

**Acceptance:** the documented number of ordinary AI opponents remains active,
economically functional and save-compatible in sustained game runs. No higher
count is exposed solely because a colour or flag exists.

## Knowledge overhaul

Agree on the intended roles of schools and universities, then inspect the
relevant native building effects, progression and saved state. Prototype one
bounded mechanic before expanding its research/unlock rules or connections to
other modules.

**Acceptance:** progression persists across saves, communicates its effects,
has defined AI behavior and uses deterministic state suitable for multiplayer.
Its interaction with optional Food/economy features is documented and tested.

## Release discipline

For every milestone, distinguish portable tests, native/instruction fixtures,
actual menu observations, native saves and extended gameplay evidence. Publish
the exact supported build and feature set. Preserve previous releases and
restoration support. Keep unfinished research features unavailable until they
have an implementation and an appropriate verification record.
