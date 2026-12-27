# Food overhaul

When switching to **Food overhaul** for the first time, **start a new endless world**. Setup automatically
installs the latest supported version, currently Food 0.6. Since v0.12.0-beta.1
this includes five foods and [three Tavern drinks](#tavern-drinks).
Leaving Food unchecked keeps the standard food and alcohol economy.
Each household's food supply affects growth, population loss and promotion.
You can combine Food with World Settings, Bug Fixes, Culture Buildings
and Local-host multiplayer. The v0.13.0-beta.1 candidate also supports
[Navy Overhaul](NAVY_OVERHAUL.md#navy-in-setup) and optional in-game help.

**v0.11.0-beta.2 and newer** support any combination of the Dutch, English, French,
German, Italian and Spanish [language packs](INSTALLER.md#language-packs)
for 64-bit History Edition. Setup prepares the five food labels, market
and stand names, and interface artwork for each installed pack. If you
add or remove a language pack, choose a new **Modded copy folder**.

## Five foods, with diets for each population tier

The original game's producers contribute to one shared Food good. The Food
overhaul separates their output into Fish, Potatoes, Game meat, Bread and
Butcher's meat. The hunting lodge keeps its hides output. Plant potato
fields at the small farm to produce both Potatoes and Vodka.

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

## Tavern drinks

Select **Food overhaul** in Setup to include Vodka, Beer and Rum automatically.
You can enable [Culture Buildings](CULTURE_BUILDINGS.md) separately for the
Pirate farm and Tavern. Food 0.6 in v0.11.0-beta.3 used one Alcohol
good. Keep those saves with their original installation. Use a fresh
modded copy and start a **new endless world** when switching from one drink to three.

If your save already uses **Vodka, Beer and Rum**, you can continue it
with the updated Food build and the same feature selection. Keep the old
installation and a backup of the save. Existing Taverns retain their stock
and use the new selling prices immediately. Large Taverns gain extra empty
space. You do not need to rebuild them.

If the town also uses [Culture Buildings](CULTURE_BUILDINGS.md), keep it
with its original copy. The development build changes plot sizes and adds
building IDs. Start a new game in a fresh copy to use those changes.

| Drink | Production chain | Availability |
| --- | --- | --- |
| Vodka | Potatoes grown at the small farm | The farm is available from the start. The small Tavern unlocks at 80 Pioneers. |
| Beer | Hop farm → Brewery | 360 Settlers |
| Rum | Sugarcane plantation → Distillery | 200 Citizens |

Plant potato fields around the small farm. Each harvest now supplies both
**Potatoes** for food and **Vodka** for the Tavern. The farm uses its own
harvest and leaves warehouse potatoes alone. Grass and empty land no
longer produce food. The farm can finish processing crops already on hand.
Each product keeps its own processing speed, storage and on/off switch.
If the Vodka store fills up, the farm can keep making food and vice versa.
The functional Pirate farm works the same way.

The Tavern panel shows the service mug at the top. Below the building,
each drink has a column with its **local stock and capacity** in whole
tonnes and its **selling price per tonne**. These are the base prices in
coins. The panel includes any climate and world price bonuses.

| Tavern | Vodka | Beer | Rum | Capacity per drink |
| --- | ---: | ---: | ---: | ---: |
| Small or functional Pirate | 50 | 55 | 60 | 20 t |
| Large | 55 | 60 | 65 | 30 t |

Only drinks sold at a Large Tavern earn the extra five coins per tonne.
If you save before the next income payment, those sales carry over to
that payment when you reload.

A full warehouse alone cannot serve a house. The porter collects one
drink per trip, rotating among unlocked drinks that need replenishing.
He brings up to the free space for that drink, at most **20 t** for a
Small or Pirate Tavern and **30 t** for a Large Tavern. The warehouse or market loses
stock at pickup. The Tavern gains it when the porter gets home. The game
does not restore this worker on reload, so a save credits a collected
load to its destination. Saving does not change the live stock.

Houses still receive one Tavern service. The following purchases cover
100 units of service. Only drinks actually supplied earn income.

| Household | Vodka | Other drinks | What happens when a drink is missing |
| --- | ---: | --- | --- |
| Pioneers | 100 | — | Vodka is required. |
| Settlers | 80 | 20 Beer | Without Beer they buy 80 Vodka and can still upgrade. |
| Citizens | 20 | 80 Beer or Rum | Beer is optional until 200 Citizens. Once the Distillery unlocks, Vodka alone covers only 20% of demand. |
| Merchants | 20 | 40 Beer and 40 Rum | Either mid-tier drink with Vodka keeps them happy. The other drink adds up to 40 units of sales. |

Once the Distillery unlocks, Citizens buy whatever share a Tavern can
supply. They can collect Vodka at one Tavern and Beer or Rum at another.
They use the more plentiful of Beer and Rum first and can finish an order
with the other. Together those two drinks cover up to 80% of demand. If
both run out, Citizens still buy Vodka. As earlier deliveries wear off,
the household becomes unhappy and cannot upgrade on Vodka alone.

The Tavern skips unavailable optional shares and never replaces them with
more Vodka. Each Tavern tracks rounding for small orders separately by
household tier. Aristocrats still require Wine.

### Reading the house panel

An occupied house shows **Tavern** in the same right-hand column
as **Food** once the Tavern unlocks. Its percentage stays visible under
the icon. Hover over the number for advice on which drinks to supply.

The last row of goods sits above the gold divider. Pioneers see Vodka,
Settlers see Vodka and Beer, and Citizens and Merchants see all three
drinks. Hover over a drink to see how much of its share the household
has received. The remaining building icons sit below the divider.

The Tavern total uses the percentages on the drink icons. Missing an
optional drink does not reduce the total.

| Household | How the Tavern percentage is calculated |
| --- | --- |
| Pioneers, Settlers and Citizens before the Distillery unlocks | Use the Vodka bar. |
| Citizens after the Distillery unlocks | Count 20% of the Vodka bar and 80% of the combined Beer and Rum bars. Cap the combined Beer and Rum bars at 100%. |
| Merchants | Count 20% of the Vodka bar and 80% of whichever bar is higher, Beer or Rum. |

For example, a Citizen house after the unlock with **72% Vodka**,
**73% Beer** and **0% Rum** shows **73% Tavern** after rounding.
With full Vodka alone it shows **20% Tavern**. With full Vodka and 50%
each of Beer and Rum it shows **100% Tavern**.

Only a shopper returning home fills the drink bars. A drink can stay in
colour while earlier deliveries last or a nearby Tavern has stock. Grey
means the drink is locked or there is neither a remaining delivery nor
nearby stock. The stock check does not test road access.

Existing Tavern saves can carry service from before dev.5 without a
recorded drink mix. That portion contributes nothing to the displayed
total. If no deliveries are recorded yet, the Tavern bar reads **0%**
and individual tooltips show **No delivery history**. New deliveries
start counting as soon as the shopper returns. The change leaves the
save format and the household's existing service intact. That older
service can still affect happiness and delay shopping while it wears off.

### Test with Culture Buildings

Open **Ornaments → Cultural Buildings → Functional → Pirate**. Place the
small farm on empty ground and confirm neither product accumulates. Plant
potatoes and check for both goods after the first harvest. At 80 Pioneers, place
the Pirate Tavern within reach of houses. It uses the same prices and
capacity as the Small Tavern. The **Decorative** versions provide scenery only.

On the same island, select a Small Tavern, a Large Tavern and then the
Pirate Tavern. Check that the three prices rise by five coins each at
the Large Tavern and drop back when you switch to the Pirate Tavern.
Check the capacity under each drink. Save with more than 20 t in the
Large Tavern and confirm the same quantities appear after reloading.

Watch each Tavern count rise when a porter returns. Compare the changes
to the city inventory. After 200 Citizens, try these checks and allow
earlier deliveries to wear off between trials.

1. Supply only Vodka. Check that shoppers still visit, Vodka stock falls
   and combined fulfilment settles near 20%. Citizens should become unhappy.
2. Supply Beer or Rum alone. Check that shoppers buy it and the matching
   bar fills. Try the other drink and check that the correct stock falls.
3. Offer Vodka at one reachable Tavern and Beer or Rum at another.
   Check that the house can recover full service. Save and reload, then
   compare the individual bars with the percentage under the Tavern icon.
   Check that hovering over the icon gives the same total.
4. For Merchants, compare 60 units sold with one of Beer or Rum to 100
   with both, for the same 100 units of service.

### Development checks

The source build uses the same compiler and supported History Edition
files as Food 0.6. Run `python -B -m unittest discover -s tests -p "test_alcohol*.py"`
to check the three drinks. The price and capacity fixture needs only a
64-bit C11 compiler. Tests of the game modules and installer require local
copies of the game files. Set `ANNO_TEST_TAVERN_INSTALL=1` to include
temporary installation and restoration checks for Food alone, Food with
Culture Buildings and Food with Bug Fixes. The Culture build requires Pillow.
To check the artwork independently, set `ANNO_ALCOHOL_CULTURE_ART` to a
Food 0.6 copy with both Culture menus and the original single alcohol good.

Set `ANNO_TEST_TAVERN_SAVES` to a folder containing existing three-drink
saves with Taverns to replay their stock records. The tests read the
files and run the native loading and saving routines in private memory.
They compare Tavern records byte for byte and check every city's stored
goods. A separate test saves pending sales, reloads twice, then verifies
the original treasury calculation credits the correct amount once.
In a live dev.8 check with Culture Buildings, an earlier three-drink save
loaded with its Small Tavern stock intact. A Large Tavern took in 30 t
each of Vodka and Beer. Both panels showed the expected prices. The drink
labels were right-aligned and the building extended below the stone
frame. In a live dev.8.1 check with the Dutch interface and Culture
Buildings, both portraits fit the original frame and all three names,
stock counts and prices stayed visible when switching between Taverns.
The Large Tavern still showed 29/30 t each of Vodka and Beer after
reloading. Rum was out of stock, so its sale price was visible but no
live Rum sale was observed.

The farm tests run the game's field search, harvest, return, production
and save routines in memory. They simulate available fields, worker hiring
and city notifications. They check that grass supplies neither product,
that one harvest feeds both products, and that each stops when its stored
crop runs out. The tests also cover the NPC farm that uses sugarcane.

The artwork checks compare the 50×50 and 39×39 inventory icons, their
muted variants and the original frame edges. Only the drink foregrounds
are supplied by the mod. Setup uses the game copy's palettes and backgrounds.

The porter tests exercise dispatch, selection of a reachable warehouse or
market, pickup, return and saves before and after unloading. A simulated
map supplies the route. The house checks exercise shopper selection,
partial purchases, stock and income, delivery, the Citizen growth and
promotion checks, saved drink shares and the native tooltip handler.
The loader tests replay Citizen records with missing, partial and full
delivery histories through the panel with and without Culture Buildings.
The first-selection tests start with an unpopulated service grid, then
check the original Tavern icon and its tooltip as the grid fills.
Other tests cover the three local stock counters, panel layout, Culture
menu navigation and restoration.

The original dev.7 and dev.7.1 builds could crash when opening a house.
Dev.7.2 reused the game's own Tavern icon and tooltip. Two Citizen houses
opened in a live check with Culture Buildings, but switching houses could
leave the mug blank. Dev.7.3 extends the area Anno redraws to include
the relocated icon. The grid tests check both the drawing area and the
mouse target across repeated selections. In a repeat of the live check
on dev.7.3, both houses opened and kept the mug and percentage visible.

After a crash report on a newly built Pioneer house, dev.7.4 switched
unused drink bars off through the game's visibility controls. A Pioneer
house draws Vodka alone. Selecting a Citizen house restores Beer and Rum.
The native drawing tests replay these changes with the initial five
Pioneers, empty houses and locked services. They check which icons request
textures and whether hidden drinks can still trigger a tooltip.
In a live test with Culture Buildings, a newly placed Pioneer house opened
with three residents, only Vodka in the drinks row and 0% Tavern. Switching
to a Citizen house restored all three drinks. Reselecting the Pioneer
restored the single drink without a crash. The first live click occurred
several seconds after placement.
This check covered an existing Citizen settlement with Culture Buildings.
It did not cover a full playthrough, AI planning or long-term balance.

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
reviewed compiler.
Missing or changed inputs are refused.

When Food is enabled, the starting cargo option labelled **Fish (tons)** loads
Fish. It does not load a combined Food good or a mixture of the five foods.
The nearby-resource guarantee retains its existing scope; it does not guarantee
the complete five-food diet.

The 0.10.0-beta.1 ZIP introduced Food 0.6 with its own native fingerprints
and validation. Leave Food unchecked to keep the stock food economy with
World Settings.

**Start a new world.** Food 0.6 removes zero-share needs, which changes the
ordering of per-house need buffers. It does not migrate vanilla or Food 0.5
saves. Keep those saves with a matching original or Food 0.5 installation;
do not load them into Food 0.6 to test compatibility. This is a compatibility
requirement; the game does not automatically block older saves.
Start a new world for the combined profile even if you already have Food-only
0.6 saves. Loading saves across those profiles has not been accepted.

Close Anno and use **Restore original game** before changing the installed
feature set. Restoration uses the managed copy's checked
original files and retained backup journal. Existing saves, older backup
generations and the original Ubisoft installation are preserved.

The source retains the Food 0.5 recipes for historical verification.
New installations with World Settings and Food use the Food 0.6 combined profile.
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
