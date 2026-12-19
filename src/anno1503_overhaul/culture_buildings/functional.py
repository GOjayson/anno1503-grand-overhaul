"""Construct cultural façades for reviewed ordinary player building recipes."""

from hashlib import sha256
from struct import iter_unpack, pack, pack_into, unpack_from

from .fountain import _chunk, _chunks, _entry_id, entry_fields, make_entry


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
}

# The source (width, height) is the transpose of the player template. Shift
# each native isometric frame by one quarter-turn. Inuit fishing rotation 3
# matches the original player fishery's dock orientation at rotation 0.
ROTATION_SHIFT = {3404: 3, 3405: 3, 3510: 3, 3973: 3}

# These are the only animated base façades in the reviewed set. They contain
# sixteen frames per angle; select the first image in each rotation group.
ANIMATED_BASES = {3516, 3603}

# Whole-entry fingerprints cover every source and stock recipe, sorted by ID.
# Food 0.6 alters a subset of the stock recipes. Both profiles keep their own
# fingerprints, including separate Classic/Add-On archive texture references.
INPUT_DIGESTS = {
    "a643396b49fbb554ea115c508c59af51dc4e333106606b9e906f622b0ca03646",
    "8efaca78b1815993dec385771956a543e05c863ca9d4e5e6f406f0cc9538ced6",
    "96ba27006670baed08fb1ae1a8384fab2c4a0d6039eb8fd29573ca15e9745155",
    "adbf109b64ac5e4fbd5ce35484226eae9d8d4119e60fa88716973b7035bbeac8",
    "26e73bb7191bc7b0c6a1d8e6bfea55ef633ea21adb92df97a1fe3a187acdfadc",
    "a9b8296c55aa87e67daa9e15ccd034ce905f1cd5e60b4c95638db59654dbf060",
}


def verify_functional_inputs(entries: dict[int, bytes]) -> None:
    """Require one of the reviewed native source/recipe inventories."""
    digest = sha256()
    for ident in sorted(set(FUNCTIONAL) | set(FUNCTIONAL.values())):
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
    expected_count = 64 if source in ANIMATED_BASES else 4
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


def functional_entry(entries: dict[int, bytes], source: int, ident: int) -> bytes:
    """Build an independent player definition with the stock recipe and masks.

    A few native façades overhang the stock footprint by one tile. Their
    original decorative variants retain their own physical footprints. The
    functional recipes deliberately keep the ordinary player's geometry,
    carrier entry/exit positions, production actors, flags and restrictions.
    """
    if source not in FUNCTIONAL or ident in entries:
        raise ValueError("Unknown functional source or already occupied building ID")
    verify_functional_inputs(entries)
    template = entries[FUNCTIONAL[source]]
    stock = entry_fields(template)
    art = entry_fields(entries[source])
    head = bytearray(stock[b"HEAD"])
    if len(head) != 56 or len(art[b"HEAD"]) != 56:
        raise ValueError(f"Unexpected functional building header {source}")
    if source in ROTATION_SHIFT and tuple(art[b"HEAD"][:2]) != tuple(reversed(head[:2])):
        raise ValueError(f"Unexpected transposed façade footprint {source}")
    head[11] = 0  # Independent definition, without adjacent random variants.
    # The stock economy already registers five NAHRUNG producers. Its
    # recipe index has five slots per output, shared by both output columns.
    # These are alternate designs for two existing recipes. Keep those
    # recipes and their normal build gates, but skip duplicate registration.
    # Food Overhaul splits the five outputs, so no change is needed there.
    if FUNCTIONAL[source] in (809, 810) and b"NAHRUNG" in entry_fields(entries[809])[b"WARE"].split(b"\0"):
        head[12] &= ~0x02
    graphics, palettes = _player_facade(stock, art, source)
    return make_entry(template, ident, {b"HEAD": bytes(head), b"HAEUSER": graphics, b"COLORS": palettes})
