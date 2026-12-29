# Fishing huts disappearing after warehouse demolition

**Confirmed in single-player with Food Overhaul off.** Removing a warehouse
can also remove a working Venetian fishing hut while another warehouse
still covers it. The hut disappears immediately during play. Until a fix
ships, save before removing a warehouse or market and check nearby
fisheries and livestock buildings afterwards.

## In-game reproduction

The isolated Phase 11–12 development build reproduced the reported
four-hut loss in a prepared Plantau town. A level III warehouse (1306)
at (119, 236) covered all four sites. The player demolished only the
level I warehouse (1302) at (100, 233). The larger warehouse stayed in
place. The huts stood at (110, 235), (113, 234), (116, 235) and (124, 235)
in island-local coordinates. The two starting saves differed only in
the four two-byte fishing hut IDs.

| Fishing hut | Buildings missing after demolition | City production records |
|---|---|---|
| Four functional Venetian (2769) | Level I warehouse and all four huts | 21 to 16 |
| Four standard (810) | Level I warehouse only | 21 to 20 |
| Four functional Venetian (2769) with the fix | Level I warehouse only | 21 to 20 |

The Venetian huts vanished during play before any reload. The subsequent
save confirmed the loss of all four island entries and production records.
Every other building kept its position. The comparison town retained
all four standard huts and their production records.

The corrected Food Overhaul off build loaded the same four-hut starting
save. After demolition the level III warehouse remained, all four fishing
boats were visible and the save retained all four huts at their original
coordinates. After F9 and another F10, the town still had 20 production
records, including all four fisheries. Their work timers had advanced.
The same test passed again with the Phase 13 and 14 quay tools enabled.

An earlier pair of tests with one hut at (124, 235) reproduced the
same difference after removing a level II Moorish trading post (1460)
at (100, 233). In that pair the level I warehouse at (119, 236) remained.
Repeating that demolition with the fix retained the Venetian fishing
hut through a save and reload. The city lost only the trading post's
production record, going from 18 to 17.
Market demolition and other producer types still need in-game checks.

## Public beta and development branch

An offline comparison of the three building archives in each Food profile
found the same Venetian fishery definition in `v0.13.0-beta.1` (`e4f42f0`)
and the development branch. The following **functional** buildings have
the same ownership risk.

| Version and settings | Buildings |
|---|---|
| Beta and branch, Food off only | Venetian fishing hut (2769), Inuit fishing hut (2913), Inuit ice fishers’ twin huts (2898), Pirate pigsty (2972) |
| Beta and branch, Food on or off | Moorish camel stable (2843), Bedouin animal watering place (2853), Native American horse shelter (2931) |
| Development branch only, Food on or off | Native American paddock (2928) |

## Cause and repair

The [producer definitions](../src/anno1503_overhaul/culture_buildings/functional.py)
and [ice fishers](../src/anno1503_overhaul/culture_buildings/ice_fishing.py)
clear the player flag (`HEAD[12] & 0x02`) to keep duplicate recipes out of
the [five-slot producer index](../tests/test_culture_producers.py). The
game also checks that flag when it recalculates territory after losing a
warehouse or market. A building in the area can fail that check even on
land its owner retains.

Offline replay of the Food Off ownership check selected removal for all
seven affected beta IDs on owned land. Restoring the flag kept them on
owned land and still allowed removal on unowned land. Restoring the flag
alone would register nine food producers and eight meat producers in the
beta, exceeding the five slots per product.

New development builds apply the
[ownership fix](../src/anno1503_overhaul/culture_buildings/producer_ownership.py)
in the `AnnoGame.dll` producer scan. When a definition matches an affected
ID, production type and output, the scan restores the ordinary player
flag in memory and skips adding that duplicate recipe to the index. It
skips the recipe again if the game scans the same catalogue twice. The
archives and the five producer slots per product stay unchanged. Food
Overhaul already registers the four food designs normally, so its scan
only needs the livestock correction.

The [automated replay](../tests/test_culture_producer_ownership.py)
ran the scan twice on definitions from all three archives in both Food
profiles. It verified that the same recipes qualified for registration
before and after the fix. The stock territory check kept the affected
buildings on owned land and still removed them on unowned land. These
checks cover the ownership decision. A hut already missing from a save
must be rebuilt.
