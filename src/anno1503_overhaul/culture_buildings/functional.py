"""Construct cultural façades for reviewed ordinary player building recipes."""

from hashlib import sha256
from struct import iter_unpack, pack, pack_into, unpack_from

from .cultural_jobs import CULTURAL_JOBS, PIRATE_BARRIERS, job_entry
from .fountain import _chunk, _chunks, _entry_id, entry_fields, make_entry
from .specialists import SPECIALIST_JOBS, stall_footprint
from .plots import LARGER_PLOTS, larger_plot


# The target is the player's real production or service definition, including
# its costs, unlocks, terrain checks, capacity, workers and resource chain.
FUNCTIONAL = {
    # Moorish
    3000: 1301, 3002: 1325, 3004: 1320, 3010: 1039, 3011: 820, 3012: 812,
    # Bedouin
    3100: 1301, 3109: 812, 3110: 1320,
    # Mongolian
    3200: 1301, 3201: 1325, 3202: 1320, 3206: 804, 3213: 807, 3214: 1037,
    # African
    3302: 1301, 3308: 1320, 3311: 1310, 3313: 820, 3315: 823,
    # Aztec. The native cacao artwork is configured for tobacco in the game.
    3400: 1301, 3403: 1325, 3404: 1325, 3405: 1325, 3409: 813, 3410: 1039, 3416: 820,
    # Inuit
    3500: 1301, 3510: 810, 3516: 1320,
    # Native American
    3602: 1301, 3603: 1320, 3606: 824, 3613: 814, 3614: 819,
    # Polynesian
    3700: 1301, 3702: 820, 3705: 1320, 3711: 817,
    # Pirate
    3850: 1301, 3857: 1335, 3862: 2246, 3872: 809,
    # Venetian
    3950: 1301, 3958: 1320, 3973: 1330, 3978: 810, 3979: 1027, 3980: 1310,
    # Player warehouses. Never replace the NPC settlement or its ornament.
    3018: 1302, 3314: 1302, 3513: 1302, 3712: 1302, 3855: 1302, 3989: 1302,
    # Additional livestock, ice fishing ground and its two processors.
    3013: 820, 3104: 820, 3610: 820, 3506: 3506, 3505: 810, 3515: 821,
    # Full-size market stalls, wells and gallows.
    3006: 1310, 3009: 1310, 3105: 1310, 3210: 1310, 3406: 1310,
    3511: 1310, 3600: 1310, 3709: 1310, 3856: 1310,
    3007: 1341, 3962: 1341, 3971: 1341, 3865: 1326,
    # Keep the entire footprint inside a player fort, including the exit.
    3005: 2223, 3106: 2220, 3209: 2220, 3301: 2220, 3402: 2221,
    3509: 2220, 3710: 2220, 3863: 2220, 3957: 2221,
    **CULTURAL_JOBS,
}

# Additional jobs have separate IDs and stock from the original workshops
# and food stalls that use the same artwork.
EXTRA_JOBS = {1472: (3214, 1006), 1473: (3206, 1017), 1474: (3979, 1027), **SPECIALIST_JOBS}

ICE_FISHING = frozenset({3505, 3506, 3515})
EXTRA_LIVESTOCK = frozenset({3013, 3104, 3607, 3610})

# Permanent save IDs for the level II and III buttons in Trade and upgrades.
# Each level clones its own player template, including carriers and storage.
TRADE_UPGRADES = {
    3000: (1440, 1441), 3100: (1442, 1443), 3200: (1444, 1445),
    3302: (1446, 1447), 3400: (1448, 1449), 3500: (1450, 1451),
    3602: (1452, 1453), 3700: (1454, 1455), 3850: (1456, 1457),
    3950: (1458, 1459),
    3018: (1460, 1461), 3314: (1462, 1463), 3513: (1464, 1465),
    3712: (1466, 1467), 3855: (1468, 1469), 3989: (1470, 1471),
}

# AnnoWelt looks up ID + 1 both when the chapel tool is selected in a
# town with a church and when the town gains a church. Removing the last
# church reverses this with ID - 1. Reserve both slots for each façade.
# The prototype's Moorish and Bedouin IDs preceded a fort and a market.
CHAPEL_IDS = {
    3958: 2749, 3308: 2822, 3004: 2973, 3110: 2975,
    3202: 2862, 3516: 2919, 3603: 2924, 3705: 2941,
}
HIDDEN_LEVELS = {**TRADE_UPGRADES, **{s: (i + 1,) for s, i in CHAPEL_IDS.items()}}


def recipe_ids():
    recipes = set(FUNCTIONAL.values())
    recipes.update(template for source, template in EXTRA_JOBS.values() if source in FUNCTIONAL)
    if recipes.intersection((1301, 1302)):
        recipes.update((1303, 1304, 1305, 1306))
    if 1320 in recipes:
        recipes.add(1321)
    if 2558 in recipes:
        recipes.add(2240)
    return recipes

# The source (width, height) is the transpose of the player template. Shift
# each native isometric frame by one quarter-turn. Inuit fishing rotation 3
# matches the original player fishery's dock orientation at rotation 0.
ROTATION_SHIFT = {3404: 3, 3405: 3, 3510: 3, 3973: 3}

# Animated base façades contain twelve or sixteen frames per angle.
# Select the first image in each rotation group.
ANIMATED_BASES = {3516: 64, 3603: 64, 3507: 48, 3708: 48}

# Whole-entry fingerprints cover every source and stock recipe, sorted by ID.
# Food 0.6 alters a subset of the stock recipes. Both profiles keep their own
# fingerprints, including separate Classic/Add-On archive texture references.
INPUT_DIGESTS = {
    "2110f6e9e1f51a6b74ef5555efdb82a575a9ea65de378d6da12bf4528aed924b",
    "25a9985078f7abb9f136bb0ba4b0c98219d70e45a97d3dd109f8a0905668d83b",
    "3adfd4415eaaee465aa3e277ddce72a798d42a12383704eb18bb77d7169a4ea0",
    "395b09c0a0dbcf9e6627ee0b4347173280e8ee22e5d33ffb1cfa4f3263a4ccd9",
    "6853cf3a261aeae40712e1025407eb567c90808d02a7eba52a4f733895237b51",
    "b15215b9a620f051dfc10dcf10623a551fdd20cdc27240448877f42c1419b49c",
}


def verify_functional_inputs(entries: dict[int, bytes]) -> None:
    """Require one of the reviewed native source/recipe inventories."""
    digest = sha256()
    for ident in sorted(set(FUNCTIONAL) | recipe_ids()):
        if ident not in entries or _entry_id(entries[ident]) != ident:
            raise ValueError(f"Missing native functional building definition {ident}")
        digest.update(pack("<I", ident))
        digest.update(entries[ident])
    if digest.hexdigest() not in INPUT_DIGESTS:
        raise ValueError("Unrecognized cultural art or player production recipe preimages")


def _base_model(graphics: bytes) -> tuple[bytes, int]:
    tag, start, end = next(_chunks(graphics, 0, len(graphics)))
    if tag != b"ENTRY" or end - start < 32 or graphics[start + 16:start + 18] != b"\0\0":
        raise ValueError("Expected the first numbered building model")
    return graphics[start:end], end


def _player_facade(stock: dict[bytes, bytes], art: dict[bytes, bytes], source: int) -> tuple[bytes, bytes]:
    stock_model, stock_end = _base_model(stock[b"HAEUSER"])
    donor_model, _ = _base_model(art[b"HAEUSER"])
    static_header = bytes.fromhex("00000200000000000000000000000000")
    animated_header = bytes.fromhex("00000900000000000000000000000000")
    expected_header = animated_header if source in ANIMATED_BASES else static_header
    if stock_model[16:32] != static_header or donor_model[16:32] != expected_header:
        raise ValueError(f"Unexpected base model layout for cultural art {source}")

    # Retain every player's auxiliary production model and its palette slots.
    # Add only the palette colors referenced by the replacement façade.
    palette_ids = [ident for ident, in iter_unpack("<I", stock[b"COLORS"])]
    donor_palettes = [ident for ident, in iter_unpack("<I", art[b"COLORS"])]
    stock_gfx = next(stock_model[start + 16:end]
                     for tag, start, end in _chunks(stock_model, 32, len(stock_model))
                     if tag == b"GFXDATA")

    # History Edition stores only three model palette pointers. The next
    # field is a count, so even one frame referencing slot 3 breaks loading.
    # Preserve the numbering of every existing palette used by workers.
    if not 1 <= len(palette_ids) <= 3 or not 1 <= len(donor_palettes) <= 3:
        raise ValueError(f"Unexpected palette table size for cultural art {source}")

    def player_palette(donor_slot: int) -> int:
        if donor_slot >= len(donor_palettes) or not donor_palettes[donor_slot]:
            raise ValueError(f"Missing façade palette for cultural art {source}")
        palette = donor_palettes[donor_slot]
        if palette not in palette_ids:
            if 0 in palette_ids:
                palette_ids[palette_ids.index(0)] = palette
            elif len(palette_ids) < 3:
                palette_ids.append(palette)
            else:
                raise ValueError(f"No free model palette slot for cultural art {source}")
        return palette_ids.index(palette)

    parts = []
    zooms = set()
    expected_count = ANIMATED_BASES.get(source, 4)
    for tag, start, end in _chunks(donor_model, 32, len(donor_model)):
        body = donor_model[start + 16:end]
        if tag in (b"ANIM", b"SOUND2"):
            continue
        if tag == b"GFXDATA":
            # The model header and each frame both carry a palette selector.
            if len(body) != 84 or len(stock_gfx) != 84:
                raise ValueError(f"Unexpected façade graphic header {source}")
            gfx = bytearray(body)
            donor_slot, = unpack_from("<H", gfx, len(gfx) - 4)
            pack_into("<H", gfx, len(gfx) - 4, player_palette(donor_slot))
            if source in ANIMATED_BASES:
                gfx[-2:] = stock_gfx[-2:]
            body = bytes(gfx)
        if tag == b"TEXTURES":
            zoom, count = unpack_from("<II", body)
            if zoom in zooms or zoom not in (0, 1, 2) or count != expected_count or len(body) != 8 + count * 36:
                raise ValueError(f"Unexpected façade texture table for cultural art {source}")
            zooms.add(zoom)
            frames = []
            for angle in range(4):
                slot = ((angle + ROTATION_SHIFT.get(source, 0)) % 4) * (count // 4)
                frame = bytearray(body[8 + 36 * slot:8 + 36 * (slot + 1)])
                donor_slot, = unpack_from("<H", frame, 4)
                pack_into("<H", frame, 4, player_palette(donor_slot))
                frames.append(bytes(frame))
            body = pack("<II", zoom, 4) + b"".join(frames)
        parts.append(_chunk(tag, body))
    if zooms != {0, 1, 2}:
        raise ValueError(f"Incomplete façade texture table for cultural art {source}")
    model = _chunk(b"ENTRY", static_header + b"".join(parts))
    return (model + stock[b"HAEUSER"][stock_end:],
            b"".join(pack("<I", palette) for palette in palette_ids))


def _service_footprint(head: bytearray, stock: dict, art: dict, recipe: int) -> dict:
    """Translate the player service points from a single tile to the model's outer edge."""
    w, h = art[b"HEAD"][:2]
    classic_stall = recipe == 1310 and len(stock[b"ENTRANCE"]) == 8
    if (w != h or w not in (2, 3, 4) or head[:2] != b"\x01\x01"
            or len(stock[b"ENTRANCE"]) != (8 if classic_stall else 24)):
        raise ValueError("Unexpected service geometry")
    head[:2] = bytes((w, h))
    head[20:24] = art[b"HEAD"][20:24]
    # Walk and shot grids contain three subcells per tile, in each direction.
    rows = [(1 << (3 * w)) - 1] * (3 * h)
    if recipe == 1310:
        # Classic uses a single central customer position. Add-On uses three.
        x, y = (w - 1) // 2, h - 1
        rows[-1] ^= 7 << (3 * x)
        head[32:36] = bytes((0, 0, 1 << x, 0))
        points = [(a + x, b + y) for a, b in iter_unpack("<ff", stock[b"ENTRANCE"])]
        origin = 1 if classic_stall else 0
        old, new = bytes((origin, 2, 1)), bytes((3 * x + origin, 3 * h - 1, 1))
    else:
        # The well has two separate connections, on opposite corners.
        points = [(a + (w - 1 if a > 0.5 else 0), b + (h - 1 if b > 0.5 else 0))
                  for a, b in iter_unpack("<ff", stock[b"ENTRANCE"])]
        old, new = bytes((2, 0, 3, 0, 2, 1)), bytes((3 * w - 1, 0, 3, 0, 3 * h - 1, 1))
    prefix = b"CONPO2" + pack("<H", len(old))
    if not stock[b"OBJECTPOS"].endswith(prefix + old):
        raise ValueError("Unexpected service connection points")
    mask = b"".join(pack("<I", row) for row in rows)
    return {b"WALKMASK": mask, b"SHOTMASK": mask, b"OWNMASK": bytes(len(mask)),
            b"ENTRANCE": b"".join(pack("<ff", *point) for point in points),
            b"OBJECTPOS": stock[b"OBJECTPOS"][:-len(old)] + new}


def functional_entry(entries: dict[int, bytes], source: int, ident: int, *, level: int = 0) -> bytes:
    """Build an independent player definition with the stock recipe and masks.

    Use player geometry and actors by default. Larger stalls and wells need
    translated access points. Ice fishing needs the land-based Inuit actors.
    """
    if source not in FUNCTIONAL or ident in entries:
        raise ValueError("Unknown functional source or already occupied building ID")
    verify_functional_inputs(entries)
    levels = HIDDEN_LEVELS.get(source, ())
    if not 0 <= level <= len(levels) or (level and levels[level - 1] != ident):
        raise ValueError(f"Unknown cultural upgrade for {source}")
    if source == 3703 or source in PIRATE_BARRIERS:
        return job_entry(entries, source, ident)
    upgrades = TRADE_UPGRADES.get(source, ())
    if source in ICE_FISHING:
        from .ice_fishing import ice_entry
        return ice_entry(entries, source, ident)
    if ident in EXTRA_JOBS:
        expected_source, recipe = EXTRA_JOBS[ident]
        if level or source != expected_source:
            raise ValueError(f"Unexpected alternative job for {source}")
    elif FUNCTIONAL[source] == 1320:
        if source not in CHAPEL_IDS or ident != CHAPEL_IDS[source] + level:
            raise ValueError(f"Invalid cultural chapel pair for {source}")
        recipe = 1320 + level
    else:
        recipe = FUNCTIONAL[source] + level * 2
    template = entries[recipe]
    stock = entry_fields(template)
    art = entry_fields(entries[source])
    head = bytearray(stock[b"HEAD"])
    if len(head) != 56 or len(art[b"HEAD"]) != 56:
        raise ValueError(f"Unexpected functional building header {source}")
    if source in ROTATION_SHIFT and tuple(art[b"HEAD"][:2]) != tuple(reversed(head[:2])):
        raise ValueError(f"Unexpected transposed façade footprint {source}")
    if recipe != 1321:
        head[11] = 0  # Keep the stock second chapel's variant index only.
    if upgrades:
        expected = recipe + 2 if level < 2 else 0
        if recipe not in range(1301, 1307) or unpack_from("<H", head, 42)[0] != expected:
            raise ValueError(f"Unexpected trade upgrade chain at {recipe}")
        pack_into("<H", head, 42, upgrades[level] if expected else 0)
    # The stock economy already registers five NAHRUNG producers. Its
    # recipe index has five slots per output, shared by both output columns.
    # These are alternate designs for two existing recipes. Keep those
    # recipes and their normal build gates, but skip duplicate registration.
    # Food Overhaul splits the five outputs, so no change is needed there.
    # Both profiles already have five registered FLEISCH producers including
    # four earlier cultural façades. The new livestock use the same recipe.
    if source in EXTRA_LIVESTOCK or (
            recipe in (809, 810) and b"NAHRUNG" in entry_fields(entries[809])[b"WARE"].split(b"\0")):
        head[12] &= ~0x02
    if upgrades:
        # Flags are animated submodels with their own XYZ attachment points.
        # All six player templates carry only flags after the base. Keep the
        # complete cultural model, including its own flags or smoke, at every
        # tier. None of the cultural docks has a socket for a player flag.
        graphics, palettes = art[b"HAEUSER"], art[b"COLORS"]
    else:
        graphics, palettes = _player_facade(stock, art, source)
    geometry = larger_plot(head, stock, art, source) if source in LARGER_PLOTS else {}
    if recipe in (1310, 1341) and art[b"HEAD"][:2] != head[:2]:
        geometry = _service_footprint(head, stock, art, recipe)
    if ident in SPECIALIST_JOBS and art[b"HEAD"][:2] != head[:2]:
        geometry = stall_footprint(head, stock, art)
    if ident == 1474:
        # Two-input clothing workshop with the native Venetian materials.
        if art[b"ROHSTOFF"] != b"LEDER\0STOFFE\0" or art[b"WARE"] != stock[b"WARE"]:
            raise ValueError("Unexpected shoemaker recipe")
        geometry[b"ROHSTOFF"] = art[b"ROHSTOFF"]
    return make_entry(template, ident, {b"HEAD": bytes(head), b"HAEUSER": graphics,
                                        b"COLORS": palettes, **geometry})
