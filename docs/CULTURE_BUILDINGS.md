# Culture Buildings

> This branch adds two construction modes. The published v0.11.0-beta.3
> installer still has the earlier single menu. Use the source build below
> for the new version. Keep experimental saves separate.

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

## Choose what to build

Open **Ornaments → Cultural Buildings** and pick one of the two buttons.
Each opens ten culture pages with individual landmark emblems. You can use
both modes in the same town. The last button always takes you back one
level. On multi-page lists the page arrows appear just before it. These
buttons use the same palace image, so look for the small arrow or hover
to read the action.

- **Decorative** (flower) offers 196 designs for 5 coins each, with no
  materials, upkeep, residents, workers, goods, or service. Every housing
  façade can be placed directly. Waterfront designs are scenery. They
  do not found towns, provide storage, carry road traffic or produce fish.
- **Functional** (hammer and gear) offers 20 residence choices and 49 other
  buildings. The player building behind each model determines the footprint,
  workers, materials, terrain, operating costs and unlocks. Ordinary population,
  tier and research requirements still apply. A design without a supported
  player role is available only in Decorative.

In **Functional → Venetian**, choose the **Venetian fishing hut** and use a
fish-bearing coast. The player fishery costs 180 coins, six wood and two
tools. The Inuit hut uses the same recipe with its dock rotated to face
the water. In Decorative, the Venetian hut is on the first page and a
second page contains the remaining harbour pieces.

Pioneer residences cost 25 coins plus the standard building materials and
can advance through Settlers, Citizens and Merchants. These upgrades use
ordinary costs. The gold diamond marks the separate Aristocrat option,
which costs 250 coins plus materials and requires the normal unlock.

### Decorative waterfront

The 32 waterfront designs keep their existing menu buttons and saved
building IDs. Older inland decorations can stay where they are.

- Place the six trading posts (African, Inuit, Moorish, Pirate, Polynesian
  and Venetian) and the two fishing huts (Inuit and Venetian) across a
  shoreline. Rotate the building so its back sits on level land and its
  front extends over water. The decorative Inuit hut keeps its original
  footprint, with its wooden landing running along the beach.
- The eleven Venetian pier pieces include steps, mooring poles and squares.
  Each takes one tile, so you can assemble a quay over water.
- The nine Venetian bridges and bridge pieces are individual ornaments.
  Choose each span, tower or ramp yourself. The game won't join them to
  a road or automatically choose a different segment. For the Bridge of
  Sighs, place a bridge tower at each end to support the suspended span
  visually. Individual ramps and decks can differ in height.
- The Venetian lighthouse and bollard, Polynesian boatbuilder's hut and
  Polynesian suspension bridge also allow mixed land and water footprints.
  The Inuit ice hole keeps its original land placement.

The piers, Venetian bridge pieces and four extra designs can also stand
on land. In the modded copy, a height adjustment keeps these 24 ornaments
visible over deeper water. It leaves rejected placements, other ornaments
and functional buildings unchanged.

### Population requirements

The standard population thresholds in both reviewed profiles are listed
below. Scenarios, available materials and suitable terrain can further
restrict placement. Decorative designs have no population requirement.

| Requirement | Functional choices |
| --- | --- |
| No population quota | Pioneer residence, market, food stall, sheep farm, small farm, fishing hut |
| 80 Pioneers | Tavern |
| 125 Pioneers | Chapel |
| 50 Settlers | Cattle farm, stonemason, watchtower |
| 80 Settlers | Spices, tobacco |
| 240 Settlers | Church |
| 120 Citizens | Cotton |
| 200 Citizens | Sugar |
| 400 Citizens | Silk |
| 1,100 Citizens | Trapper, tailor |
| 750 Merchants | Goldsmith |
| 1,900 Merchants | Aristocrat residence |
| 600 Aristocrats | Cathedral |
| Research | Herbs, swordsmith |

## Coverage by culture

The functional count includes both residence buttons in every row. The
additional roles below describe the player recipes used by that culture.

| Culture | Decorative | Functional | Additional player roles |
| --- | ---: | ---: | --- |
| Venetian | 49 | 8 | Market, chapel, cathedral, fishing hut, tailor, food stall |
| African | 15 | 7 | Market, chapel, food stall, cattle farm, herbs |
| Moorish | 19 | 8 | Market, church, chapel, goldsmith, cattle farm, spices |
| Bedouin | 11 | 5 | Market, spices, chapel |
| Mongolian | 15 | 8 | Market, church, chapel, stonemason, sheep farm, swordsmith |
| Aztec | 17 | 9 | Market, three temple designs with church service, tobacco, goldsmith, cattle farm |
| Inuit | 18 | 5 | Market, fishing hut, chapel |
| Native American | 15 | 7 | Market, chapel, trapper, sugar, cotton |
| Polynesian | 14 | 6 | Market, cattle farm, chapel, silk |
| Pirate | 23 | 6 | Market, tavern, watchtower, small farm |
| **Total** | **196** | **69** | **265 choices across the two menus** |

The ten original art sets have 197 records. The scenario resource at ID 3215
duplicates the Mongolian monastery at 3202 and is absent from Classic. The
separate cave-dweller set at 3800–3805 contains rocks or placeholders outside
these ten cultures. Each distinct cultural model has one decorative choice.
All previously published building IDs retain their roles. New functional
variants have independent IDs, so switching pages leaves existing buildings
alone.

Both classic and Add-On worlds use the same menus. The classic selector
fills the empty slot before Cathedral and Flower bed. The Add-On selector
stays at the end of Ornaments. Artwork is generated locally from the game.

## Limits of this branch

Some art has no direct economic equivalent. The Aztec cocoa farm uses
the player tobacco recipe, the Venetian shoemaker uses the tailor recipe,
and several animal enclosures use the cattle farm recipe. Functional
tooltips identify the player role. Buildings may extend outside the
standard footprint, especially the Venetian and Moorish markets and the
Mongolian armorer.

Some native buildings have goods in their definitions but no matching
player behavior or footprint. These remain decorative.

- The six trading posts need separate testing for founding settlements,
  ship access and warehouse upgrades.
- Nine market stalls occupy two or three tiles on each side. The ordinary
  player food stall occupies one tile. The African and Venetian stalls
  match it and have working variants.
- The Inuit ice hole has no player recipe. The blubber hut sits on land,
  while the player whaler needs a coastline.
- Three more animal facilities would exceed the five slots the game
  provides for meat producers.

Computer-controlled towns can also use the new designs. In the Hypatia
test, two market sites in one computer-controlled town changed from
standard level-three markets to Venetian markets. Another town added an
African food stall. The effect on the computer players' economies over
longer games is unknown. Keep a matching modded copy for these saves even
if you only build ornaments yourself.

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

### Waterfront placement

- In a Dutch single-player game with Food Overhaul on, all 32 designs
  were built from the Decorative menu. The test included a second bridge
  tower and a Venetian fishing hut already standing inland in an older save.
- After loading `Quay` and saving as `Quay2`, all 34 decorative objects
  matched by ID, position, rotation and height. None had a city production
  record. The working Venetian fishery and warehouse retained theirs.
- Automated tests check the three building archives with Food on and off.
  Native instruction tests cover shoreline orientation in four directions,
  land, shallow and deep water, and verify that the height adjustment
  preserves rejected placements and unrelated buildings. The live waterfront
  test covered Food On single-player only.

### Fishing hut tests before the waterfront changes

- In a Dutch Food Off test, a pre-existing Hypatia save loaded after a
  palette correction. The two mode buttons, ten culture emblems and the
  Venetian Functional page appeared in-game. The cathedral showed a question
  mark while the fishing hut was available.
- The Venetian fishing hut on the coast showed 20 coins in upkeep.
  Productivity rose from 0% to 72% and the stock reached five units of
  food. The inland decorative hut cost five coins with no materials or
  upkeep. The separate save contained both IDs on the same island, with
  a settlement production record only for the coastal hut. After reloading,
  both huts were present and the coastal hut still held five units of food.
  It had no road connection, so collection remains unverified with Food Off.
- In a Dutch Food On single-player test, both Venetian fishing huts were
  built from their respective menus. The island had no other fisheries.
  After the starting 50 tons of fish were moved to a ship, the warehouse
  showed zero tons while the coastal hut held one. Once a dirt road
  connected the two buildings, a cart collected the catch. The hut showed
  zero tons and the warehouse showed two tons of fish (`Vis`).
  The save contained both huts, five tons of fish in the warehouse and
  a production record only for the coastal hut. After reload, both huts
  were in place and the warehouse still held five tons. The coastal hut
  reached 94% productivity and the warehouse stock rose to six tons.
  The inland ornament had no production panel.

### Compatibility and automated checks

- Six working models previously referenced a fourth palette. Loading the
  African goat shed stalled the game before the town appeared. The builder
  now reuses empty slots within the three supported by the game. Tests
  check all 12,984 texture references added to each archive.
- With Food Off, five stock buildings already fill the food producer index.
  The two additional fisheries and Pirate farm retain the existing recipes
  but omit the player registration bit to keep the index within five slots.
  Territory transfers for these three variants still need a live check.
  Food 0.6 uses separate outputs and keeps the original player flags.
- The branch checks both menus, forward and back navigation, separate IDs,
  all construction records and their economic fields against stock and
  Food 0.6 inputs. The menu instruction tests use the stock and Food View
  images in both Classic and Add-On mode. These checks do not establish
  sustained production, collection, research unlocks or LAN synchronization.
- For v0.11.0-beta.2, only the complete Dutch retail pack was available.
  The Dutch stock and Food 0.6 builds reproduce their reviewed hashes. The
  palette, frame-size, localized tooltip and catalogue tests run without
  game files. Fixtures cover the file inventories for all 63 nonempty
  language pack combinations with Food enabled and disabled. The other
  five languages still need checks against their actual text files.
- To check native menu paths, set `ANNO_CULTURE_STOCK` and `ANNO_CULTURE_FOOD`
  to the corresponding copy roots before Culture Buildings is applied. Run
  `python -B -m unittest discover -s tests -p "test_culture*.py"` with Unicorn
  available. The instruction tests exercise the classic and Add-On grids,
  ten culture pages, native construction dispatch and return navigation in
  one image per profile. The menu tests stub the three UI callbacks. Separate
  terrain tests exercise the engine's height rules. Neither simulates a LAN
  session.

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
