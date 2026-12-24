"""In-memory data layer for Food 0.6 Tavern drinks.

The small farm retains internal ALKOHOL (Vodka) and KART2 (Potatoes).
The brewery and distillery get independent stock IDs. Taverns still supply
WIRTSHAUS to houses. Their handling of these inputs belongs to the runtime.
"""
from __future__ import annotations

from hashlib import sha256
import struct

from .food_artwork import _chunks
from .food_supply import relocation_entries
from .food_world_policy import FOOD_FILES
from .world_native import _offset, _pe, checksum
from .world_runtime_build import PE


OUTPUT_SHA256 = {
    "AnnoGame.dll": "8e86bbd054d0798b63ce84830e37cb0ba2f541b213a6ad600d449be6139b5c61",
    "Data/BGruppen.dat": "c6025e0669da83592744207be132457caecf57a0408da7904653bb5e1586b8f2",
    "Anlagen.dat": "bf58d68ea42c0390d289889801c5ffd51c22adf911ba1dbaa70c6edaa77a2b0a",
    "Anlagen.classic": "505a5083a1573c6e5c638063c99dccfa766d0d26dfd9a9dde752573611be912b",
    "Anlagen.addon": "e208d8b85dee6f4bae6ef2b9ca3a3970f55e5985c4632e70ffed738b4583cf50",
}

# Region sizes and after_sha256 from the preserved food_patch.json archives.
_FOOD_REGIONS = {
    "Anlagen.dat": (1917044, "a7c2f9d722b055b71ee610d477d54d71c2950dc77903b57a0c23fcc7dea199ce"),
    "Anlagen.classic": (1879493, "112df00fac6a5ad9a6dc8433308121aa0f4dc306650307edcf1328d0680ae17a"),
    "Anlagen.addon": (1962918, "c8cfb47ad392e803b50eee56c6e97d16240c03a6a0a474815ad283df7a3a36ec"),
}
OUTPUT_REGION_SHA256 = {
    "Anlagen.dat": "717e4488d345c58e754cc4c75572b35f9c8758b8b6965ce9d6af4cc2bb7824fa",
    "Anlagen.classic": "66dd9a05c3292df40c620ab51e1bf47100a0653abe185cfef54a3672eb8cb0ee",
    "Anlagen.addon": "43cf38576135bbab839ece670d11d92e5715c14fa509de2e1046f6f3cd58765c",
}

# Production building, stock ID, new output, unchanged input and existing unlock.
_CHAINS = {
    1014: (54, b"BEER", b"HOPFEN", b"INFRA_STUFE_2G"),
    1013: (55, b"RUM", b"ZUCKER", b"INFRA_STUFE_3B"),
}


def _game(data: bytes) -> bytes:
    """Name the last two vacant slots without replacing any native instructions.

    AnnoGame 0x199e0 indexes IDs 46..55 at 0x222e0 + 8*id. Both the
    ANLAGEN decoder and the BGruppen reader look up names through this
    routine. The original 46..53 weapon entries remain in place.
    """
    info = _pe(data)
    pe = PE(data)
    slots = [0x222E0 + 8 * ident for ident, *_ in _CHAINS.values()]
    existing = relocation_entries(pe)
    if existing.intersection(slots) or any(pe.read(slot, 8) != bytes(8) for slot in slots):
        raise ValueError("The two additional drink IDs are occupied.")

    # Culture Buildings appends .cwater after .fmarket. Use only the latter's
    # original alignment padding for one DIR64 block and both name strings.
    section_index, = (i for i, s in enumerate(info["sections"]) if s["name"] == ".fmarket")
    section = info["sections"][section_index]
    directory, size = pe.directory(5)
    start = directory + size
    if directory < section["rva"] or start != section["rva"] + section["virtual_size"]:
        raise ValueError("The Food game relocation layout changed.")
    block = struct.pack("<IIHH", 0x22000, 12, *(0xA000 | (slot & 0xFFF) for slot in slots))
    payload = bytearray(block)
    result = bytearray(data)
    for slot, (_, name, _, _) in zip(slots, _CHAINS.values()):
        pointer = info["image_base"] + start + len(payload)
        struct.pack_into("<Q", result, _offset(info, slot, 8), pointer)
        payload.extend(name + b"\0")
    offset = _offset(info, start, len(payload))
    if (offset + len(payload) > section["raw"] + section["size"]
            or any(data[offset:offset + len(payload)])):
        raise ValueError("The Food game section has no free space for drink names.")
    result[offset:offset + len(payload)] = payload
    header = info["table"] + 40 * section_index
    struct.pack_into("<I", result, header + 8, section["virtual_size"] + len(payload))
    struct.pack_into("<I", result, info["opt"] + 112 + 5 * 8 + 4, size + len(block))
    struct.pack_into("<I", result, info["opt"] + 64, checksum(bytes(result)))
    output = bytes(result)
    if relocation_entries(PE(output)) != existing.union(slots):
        raise ValueError("The drink ID relocations changed other targets.")
    return output


def _prices(data: bytes) -> bytes:
    """Keep the original Vodka price and modifiers on both new price tiers."""
    header, separator, residents = data.partition(b"[BGRUPPE]")
    key = b"  Id:       ALKOHOL\r\n"
    if not separator or header.count(key) != 1:
        raise ValueError("Expected the Food alcohol definition before the resident groups.")
    start = header.index(key)
    end = header.index(b"  Id:", start + len(key))
    original = header[start:end]
    if original.count(b"INFRA_STUFE_1C") != 1:
        raise ValueError("The original alcohol unlock is missing.")
    prices = {b"BEER": b"55", b"RUM": b"60"}
    if original.count(b"  Preis:    50\r\n") != 1:
        raise ValueError("Unexpected base price for Tavern drinks.")
    additions = b"".join(
        original.replace(b"ALKOHOL", product, 1).replace(b"INFRA_STUFE_1C", unlock, 1)
        .replace(b"  Preis:    50\r\n", b"  Preis:    " + prices[product] + b"\r\n")
        for _, product, _, unlock in _CHAINS.values()
    )
    return header[:end] + additions + header[end:] + separator + residents


def _buildings(catalogue: bytes) -> bytes:
    """Change two WARE fields in the original bounded ANLAGEN section."""
    if len(catalogue) < 16 or catalogue[:12] != b"ANLAGEN".ljust(12, b"\0"):
        raise ValueError("The building catalogue is missing.")
    size, = struct.unpack_from("<I", catalogue, 12)
    if size + 16 != len(catalogue):
        raise ValueError("Expected the complete building catalogue.")
    edited = bytearray(catalogue)
    changed = set()
    for tag, start, stop in _chunks(catalogue):
        if tag != "ENTRY" or stop - start < 24:
            raise ValueError("Invalid compiled building entry.")
        ident, = struct.unpack_from("<I", catalogue, start + 20)
        if ident not in _CHAINS:
            continue
        _, product, ingredient, unlock = _CHAINS[ident]
        original = b"ALKOHOL\0UNUSED\0"
        expected = {
            "PRODTYPE": b"HANDWERK\0", "INFRAMIN": unlock + b"\0",
            "WARE": original, "ROHSTOFF": ingredient + b"\0UNUSED\0",
        }
        entry = catalogue[start:stop]
        seen = set()
        for field, a, b in _chunks(entry, 24):
            if field not in expected:
                continue
            if field in seen or entry[a + 16:b] != expected[field]:
                raise ValueError(f"Unexpected {field} in drink producer {ident}.")
            seen.add(field)
            if field == "WARE":
                # The decoder reads exactly two NUL-terminated names.
                output = (product + b"\0UNUSED\0").ljust(len(original), b"\0")
                edited[start + a + 16:start + b] = output
        if seen != expected.keys() or ident in changed:
            raise ValueError(f"Incomplete or duplicated drink producer {ident}.")
        changed.add(ident)
    if changed != _CHAINS.keys() or len(edited) != len(catalogue):
        raise ValueError("Expected exactly two fixed-size drink producer edits.")
    return bytes(edited)


def transform_region(name: str, offset: int, data: bytes) -> bytes:
    """Transform the reversible installer's exact ANLAGEN region in memory."""
    if (not isinstance(name, str) or name not in _FOOD_REGIONS
            or type(offset) is not int or offset != FOOD_FILES[name]["offset"]
            or not isinstance(data, bytes)):
        raise ValueError("Expected a supported Food archive and its exact catalogue offset.")
    size, digest = _FOOD_REGIONS[name]
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise ValueError(f"Expected the exact Food 0.6 catalogue for {name}.")
    result = _buildings(data)
    if sha256(result).hexdigest() != OUTPUT_REGION_SHA256[name]:
        raise ValueError(f"Unexpected drink producer catalogue for {name}.")
    return result


def transform(name: str, data: bytes) -> bytes:
    """Accept only the complete reviewed Food 0.6 file and verify its derivative."""
    if not isinstance(name, str) or name not in OUTPUT_SHA256 or not isinstance(data, bytes):
        raise ValueError("Expected a supported Food data filename and immutable bytes.")
    policy = FOOD_FILES[name]
    if len(data) != policy["after_size"] or sha256(data).hexdigest() != policy["after_sha256"]:
        raise ValueError(f"Expected the exact Food 0.6 input for {name}.")
    if name == "AnnoGame.dll":
        result = _game(data)
    elif name == "Data/BGruppen.dat":
        result = _prices(data)
    else:
        start = policy["offset"]
        end = start + _FOOD_REGIONS[name][0]
        region = transform_region(name, start, data[start:end])
        source = memoryview(data)
        result = b"".join((source[:start], region, source[end:]))
    if sha256(result).hexdigest() != OUTPUT_SHA256[name]:
        raise ValueError(f"Unexpected alcohol derivative for {name}.")
    return result
