# Food overhaul

Select **Food overhaul** in Windows Setup for Food 0.6 and **start a new
endless world**. Leaving Food unchecked keeps the standard food economy.
Each household's food supply affects growth, population loss and promotion.
You can combine Food with World Settings, Bug Fixes, Culture Buildings
and Local-host multiplayer.

**v0.11.0-beta.2 and newer** support any combination of the Dutch, English, French,
German, Italian and Spanish [language packs](INSTALLER.md#language-packs)
for 64-bit History Edition. Setup prepares the five food labels, market
and stand names, and interface artwork for each installed pack. If you
add or remove a language pack, choose a new **Modded copy folder**.

## Five foods, with diets for each population tier

The original game's producers contribute to one shared Food good. The Food
overhaul separates their output into Fish, Potatoes, Game meat, Bread and
Butcher's meat. Existing production chains, inputs, timings and building costs
remain unchanged. The hunting lodge keeps its hides output, and the small farm
keeps alcohol production.

Food 0.6 uses these shares of each tier's original total food requirement:

| Population tier | Fish | Potatoes | Game meat | Bread | Butcher's meat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pioneers / peasants | 45% | 45% | 10% | — | — |
| Settlers | 40% | 35% | 10% | — | 15% |
| Citizens | 30% | 25% | 10% | 20% | 15% |
| Merchants | 20% | 20% | 10% | 25% | 25% |
| Aristocrats | 15% | 10% | 15% | 25% | 35% |

The complete configured quantities retain each tier's original Food total.
Other resident needs remain unchanged. A house uses its own population tier;
unlocking Bread elsewhere does not add Bread to pioneer or settler houses.
Zero-share foods are omitted from those tiers' need records.

Bread and Butcher's meat retain their existing production-chain unlock gates.
Locked foods are excluded from the informative Food bar, whose remaining
weights are normalized to 100%. This is display calculation, not a runtime
redistribution of consumption quantities between foods.

## Informative Food bar in houses

The house information panel adds a combined **Food** icon, percentage and bar.
It reads that household's actual delivered supply through the native supply
getter, weighted by its active food requirements. Warehouse stock alone does
not establish that a particular house is supplied. A fully supplied house can
reach 100% before later foods unlock. Vacant houses show **No residents**.

For example, a pioneer house fully supplied with Fish and Potatoes but missing
Game meat shows 90%. Existing individual food icons and bars remain available
for the detailed supply information.

The combined Food category is read-only. It has no market price, cargo, stock
slot, purchase order or extra consumption. Residents still purchase and
consume the individual foods; the summary does not consume anything twice or
create sales income. It is derived when the house information is refreshed
and adds no saved need or traded-good ID.

In 0.10.0-beta.1, Fish alone served as the staple for growth,
food-related population loss and promotion.

<a name="combined-food-and-housing-progression-in-0110-beta1"></a>

## Combined food and housing progression

Food 0.6 packages prepared with the updated housing rules check the food
delivered to each house. Each unlocked food counts up to its share of the
current household diet. Fish and Potatoes can cover about 90% of a Pioneer
diet, while a surplus of Fish alone can cover only its roughly 45% share.
The same food coverage drives growth and food-related population loss.

Promotion uses the current household's diet and the original vanilla ratio
between current-tier and next-tier Food demand. The staple check requires
about 76% of the Pioneer diet and about 91% for the next two upgrades.
Bread and Butcher's Meat begin contributing when the current household
needs them and their chains unlock.

Food contributes through this combined score. The separate goods score
uses the original non-food needs, and the original checks for services and
building materials still apply. Separate food production, purchases and
consumption continue to use the individual goods.

## Icons and markets

- The informative Food category reuses the original game's Food icon. Its
  colour and grey frames are copied locally, with only their texture IDs
  changed and their original palettes retained.
- All five individual food icons use one consistent consumer background and
  native frame, derived locally from the player's original Food artwork. The
  authored food foregrounds retain their distinct appearances. Native colour,
  grey and low-resolution formats are handled separately.
- All five foods remain together in Consumer Goods and in ship-loading menus.
- The Food market still sells the five actual foods plus Salt, with separate
  sale switches, displayed prices, stock deductions and city sale income.
  Jewelry and Wine stands retain their normal goods.

Original game artwork is reconstructed from the player's supported files at
preparation time; it is not added to this public repository.

## Installation and saves

Use the Windows release installer on a separate managed game copy. Select
**Food overhaul** for Food 0.6 and choose the other features you want.

- **Food only:** leave **World Settings** unchecked. This uses the Food-only
  startup route and does not activate World Settings.
- **Food + World Settings:** check both features. This uses its own reviewed
  combined profile. All world-generation choices remain inside the game,
  including the preview and starting options.
- Select **Bug Fixes** with either Food profile to include the city statistics
  correction alongside the quest and sound fixes. It stops repeated 500-resident
  announcements. A previously affected save may announce the milestone once more.

Run **Check installation** before **Install selected features**, then use
**Start Anno** to launch the installed profile through the normal
Ubisoft client. The Windows ZIP includes Python and the reviewed offline
compiler. Food-only and Food + World preparation reconstruct the reviewed
outputs from supported original game files and the mod source. Neither needs
the private development baseline store. Source contributors must supply the
reviewed compiler; Advanced also retains the earlier development recipes.
Missing or changed inputs are refused.

When Food is enabled, the starting cargo option labelled **Fish (tons)** loads
Fish. It does not load a combined Food good or a mixture of the five foods.
The nearby-resource guarantee retains its existing scope; it does not guarantee
the complete five-food diet.

The earlier World Settings-only ZIP and preserved Food 0.5 recipes remain
available. The 0.10.0-beta.1 ZIP introduced Food 0.6 with its own native
fingerprints and validation. Leave Food unchecked to keep the stock food
economy with World Settings.

**Start a new world.** Food 0.6 removes zero-share needs, which changes the
ordering of per-house need buffers. It does not migrate vanilla or Food 0.5
saves. Keep those saves with a matching original or Food 0.5 installation;
do not load them into Food 0.6 to test compatibility. This is a compatibility
requirement; the game does not automatically block older saves.
Start a new world for the combined profile even if you already have Food-only
0.6 saves. Loading saves across those profiles has not been accepted.

Close Anno and use **Restore original game** before changing the installed
feature set or Food version. Restoration uses the managed copy's checked
original files and retained backup journal. Existing saves, older backup
generations and the original Ubisoft installation are preserved.

Food 0.5 remains available through its preserved recipe, including its separate
legacy combined World Settings development profile. Selecting Food 0.6 with
World Settings selects the new combined profile; neither version's fingerprints
are accepted as the other's.
Read [installer details](INSTALLER.md) for the common copy and restoration
rules.

## Current limits

For v0.11.0-beta.2, automated tests checked Food file selection across
all 63 language pack combinations. Dutch was the only complete retail pack
available. Checks for the other five used manifests and test fixtures.
The translated menus and gameplay remain untested in Anno on this build.
Automated checks also cover the tier data, household calculation, icon
composition and installer selection.

### Earlier gameplay tests

The [Food-only tests](FOOD_06_VALIDATION.md) covered new-world creation,
an occupied pioneer house's Food row, all five market icons, a Fish purchase
and the resulting Food-bar response. The new save loaded through both the
in-game menu and a fresh game process.
Complete tier advancement, sustained sales/consumption and long-session
economy balance still need gameplay checks.

The Food 0.6 + World Settings profile has passed automated package,
selection and restoration fixtures, reproducible native construction and
bounded native instruction checks. On a separate managed copy, installation,
restoration and reinstallation passed. Its live check generated a Huge world
with 24 preview-matching islands and three active AI opponents. Saved ships
preserved the selected custom cargo. The occupied pioneer house displayed
the original Food summary icon and reached 45% with Fish supplied; the market
showed all five foods plus Salt with matching backgrounds. The world and
house display survived both an in-game reload and a fresh process. Follow
the [combined validation record](FOOD_WORLD_VALIDATION.md) for the precise
scope, remaining purchase checks and untested feature combinations.

Complete AI food planning and long-session economy balance remain unfinished.
The stock endless test's human and AI resident definitions were inspected in
memory, but that does not establish complete AI production or trade behavior.
Earlier Food 0.5 checks and combined-world observations do not establish
compatibility with the current beta. Tutorial and campaign play remain unverified.

In the [two-player LAN tests for 0.11.0-beta.1](BETA_011_VALIDATION.md#live-game-checks),
three households displayed their Food supply after a classic New Earth
save was reloaded with all five features enabled. The generated-map tests
ended before settlement.
