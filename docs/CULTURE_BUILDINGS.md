# Culture Buildings

Select **Culture Buildings** in [Windows Setup](INSTALLER.md) and choose
**Start Anno**. For LAN play, enable the same features on both computers.
Keep your matching game copy for saves that contain these buildings.

**v0.11.0-beta.2 and newer** support any combination of the six History Edition
[language packs](INSTALLER.md#language-packs) below. Setup prepares menus,
building names and icons for each installed pack, with or without Food
overhaul. If you add or remove a pack, choose a new **Modded copy folder**.

| Game language | Entry in the Ornaments menu |
| --- | --- |
| Dutch | Culturele gebouwen |
| English | Cultural Buildings |
| French | Bâtiments culturels |
| German | Kulturgebäude |
| Italian | Edifici culturali |
| Spanish | Edificios culturales |

**Ornaments → Cultural Buildings** opens ten submenus for Venetian, African,
Moorish, Bedouin, Mongolian, Aztec, Inuit, Native American, Polynesian and Pirate
architecture. The menu offers 157 build choices, including 20 residence
options and 137 decorations. Both classic and Add-On worlds use the same
culture pages. Classic worlds, including classic LAN matches, have an empty
slot before Cathedral and Flower bed. The selector fills that slot and keeps
all existing choices. The Add-On selector remains at the end of Ornaments.

Each culture has a working Pioneer residence that can advance through Settlers,
Citizens and Merchants under the normal housing rules. A separate Aristocrat
option uses the normal Aristocrat unlock. Some tiers share a façade. Other
culture buildings, including markets and workshops, are decorative. Bridges,
piers and culture pieces that require fishing or ice placement are outside the
current selection.

Every button has a thumbnail generated from the installed game’s corresponding
sprite. A small gold diamond marks Aristocrat residences. The build generates
the artwork locally from your own game files.

In a [two-player LAN test for v0.11.0-beta.1](BETA_011_VALIDATION.md#live-game-checks),
Venetian and African homes, two decorative markets and a standard house
survived reload. The three households had 24 residents in total.

## Build a separate test copy from source

Use a checkout of the repository on 64-bit Windows with Python 3.10 or newer and
the supported Ubisoft Connect installation. From the repository checkout,
install the optional icon-building dependency.

```powershell
python -m pip install -e ".[culture-buildings]"
```

Set `$originalGame` to the original registered Anno installation and
`$cultureCopy` to a new folder outside the game. For Food Overhaul Off, set
`$donorGame` to the original installation with the exact supported stock files
or a verified game copy with those files. Use the same language packs on
the donor and original games.

```powershell
python -m anno1503_overhaul.culture_buildings build --original-game "$originalGame" --donor "$donorGame" --food-overhaul off --copy "$cultureCopy"
python -m anno1503_overhaul.culture_buildings verify --copy "$cultureCopy"
```

For Food Overhaul On, use `--food-overhaul on` and set `$donorGame` to a managed
Food 0.6-only copy built from the same original installation. The builder
accepts the reviewed Food 0.6 builds with the original and combined housing
rules, including their city supply statistics fix variants. It applies the fix
to the new Food On copy when needed.

Close running Anno sessions, then start the copy through the regular Ubisoft
Connect handoff. Open Ornaments in a classic or Add-On game.

```powershell
python -m anno1503_overhaul.culture_buildings launch --copy "$cultureCopy"
```

Keep saves that contain culture buildings with a compatible Culture Buildings
copy. Use separate saves for each Food profile.

## Validation

- For v0.11.0-beta.2, only the complete Dutch retail pack was available.
  The Dutch stock and Food 0.6 builds reproduce their reviewed hashes. The
  palette, frame-size, localized tooltip and catalogue tests run without
  game files. Fixtures cover the file inventories for all 63 nonempty
  language pack combinations with Food enabled and disabled. The other
  five languages still need checks against their actual text files.
  In-game menus and building placement remain untested on this build.
- To check native menu paths, set `ANNO_CULTURE_STOCK` and `ANNO_CULTURE_FOOD`
  to the corresponding copy roots before Culture Buildings is applied. Run
  `python -B -m unittest discover -s tests -p "test_culture*.py"` with Unicorn
  available. The instruction tests exercise the classic and Add-On grids,
  ten culture pages, native construction dispatch and return navigation in
  one image per profile. They stub the three UI callbacks and do not simulate
  LAN synchronization or building placement.

### Earlier single-player tests

- With Food Overhaul off, the Moorish Pioneer house filled to eight residents
  and survived save and reload with the minarets. The Moorish icons were also
  checked in-game after a restart.
- With Food Overhaul on, a Pirate residence gained residents and survived save
  and reload with its watchtower. A prepared save with houses from all ten
  cultures reloaded with occupied households.
- In a bounded Food On replay, the city statistics fix let a previously failing
  save run past the reproduced exit and complete another save and reload. The
  precise exit site and long-session behavior remain unverified.
