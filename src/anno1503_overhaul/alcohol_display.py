"""Consumer menus, native goods artwork and Tavern stock for the alcohol build.

The two new IDs use the last two name slots in WARE_WAFFEN, but their artwork
is appended to WARENICONS_BEDARF and its grey counterpart. These are native
resource groups, independent of the tabs where goods are shown to players.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import struct

from . import alcohol_house
from .food_household import FOOD06_VIEW_SHA256
from .world_runtime_build import PE


VIEW_SHA256 = "0c00580b7f13380651e5c7adad5b789fb492f7cc0102067da0d3601e83c43fe2"
CONSUMER_GOODS = (26, 24, 40, 25, 45, 27, 28, 29, 54, 55, *range(30, 40))

# Reuse the two 80-byte Food category routines. Both remain stackless and
# preserve the original CALL sites, including the signed JLE following each.
_GRID, _CITY = 0xDEA60, 0xDEAB0
_DRINK_ICONS, _NEXT, _STORE_ICONS = _GRID + 16, _CITY + 16, _CITY + 48
_CATEGORY_SHA256 = "cf0c62363a8b7d4885e2a6781595a67df6110c6a81d9d0b8cb8ef899d3062a7b"
_SHIP = 0xDEB40
_WEAPON_STORE = 0x98E18


def _category_code() -> bytes:
    # The next ID is also the loop's key, so no extra state is required.
    # 56 is above the last valid good and terminates the native signed loop.
    following = dict(zip(CONSUMER_GOODS, CONSUMER_GOODS[1:]))
    lookup = bytes(following.get(key, 56) for key in range(24, 56))

    def advance(rva, instructions):
        # lea rax,[rip+lookup-24]; movzx edi/esi,[rax+rdi/rsi]; cmp reg,55; ret
        code = b"\x48\x8d\x05" + struct.pack("<i", _NEXT - 24 - (rva + 7))
        return (code + bytes.fromhex(instructions)).ljust(16, b"\x90")

    # The name lookup (WARE_WAFFEN slots 8 and 9) runs as usual. Preserve the
    # packed icon indices of all later groups by using records 141 and 142 in
    # the 143-entry map for drinks. The original loops register at most 106
    # entries (IDs 1..55, 76..90 and 96..131). Every per-good lookup scans
    # the whole map. Each record is three DWORDs: good ID, grey, colour.
    # RAX = map, ECX = 3 * initialized count, ESI = current good.
    drinks = bytes.fromhex(
        "31 d2"            # xor edx,edx
        "39 ca 73 0b"      # search: cmp edx,ecx; jae missing
        "83 3c 90 1a"      # cmp dword [rax+rdx*4],26 (first consumer frame)
        "74 06"            # je found
        "83 c2 03 eb f1"   # add edx,3; jmp search
        "c3"               # missing: ret
        "48 8d 0c 76"      # found: lea rcx,[rsi+rsi*2]
        "81 c1 05 01 00 00"  # add ecx,(141-54)*3
        "89 34 88"         # mov [rax+rcx*4],esi
        "44 8d 46 d9"      # lea r8d,[rsi-39] (ordinal 15 or 16)
        "45 89 c1"         # mov r9d,r8d
        "44 03 44 90 04"   # add r8d,[rax+rdx*4+4]
        "44 03 4c 90 08"   # add r9d,[rax+rdx*4+8]
        "44 89 44 88 04"   # mov [rax+rcx*4+4],r8d
        "44 89 4c 88 08"   # mov [rax+rcx*4+8],r9d
        "c3"
    )
    store = (bytes.fromhex("83 fe 36 73")   # cmp esi,54; jae drinks
             + struct.pack("<b", _DRINK_ICONS - (_STORE_ICONS + 5))
             + bytes.fromhex("44 89 64 88 04 44 89 7c 88 08 89 34 88 c3"))
    return (advance(_GRID, "0f b6 3c 38 83 ff 37 c3")
            + drinks.ljust(64, b"\x90")
            + advance(_CITY, "0f b6 34 30 83 fe 37 c3")
            + lookup + store.ljust(32, b"\x90"))


def transform_view(data: bytes, *, compiler_path: Path | None = None) -> bytes:
    """Derive the alcohol display from an exact, unmodified Food 0.6 View."""
    if not isinstance(data, bytes) or hashlib.sha256(data).hexdigest() != FOOD06_VIEW_SHA256:
        raise ValueError("Alcohol display requires the reviewed Food 0.6 View.dll.")
    output = _apply_view(data, compiler_path=compiler_path)
    if hashlib.sha256(output).hexdigest() != VIEW_SHA256:
        raise ValueError("The alcohol display differs from its reviewed fingerprint.")
    return output


def _apply_view(data: bytes, *, compiler_path: Path | None = None) -> bytes:
    """Patch the common Food menu sites after the caller verifies the exact profile."""
    pe, result = PE(data), bytearray(data)

    def replace(rva, before, after):
        size = len(before)
        if len(after) != size or not pe.executable(rva, size) or pe.read(rva, size) != before:
            raise ValueError(f"Alcohol display preimage differs at {rva:#x}.")
        at = pe.offset(rva, size)
        result[at:at + size] = after

    old = pe.read(_GRID, 160)
    if hashlib.sha256(old).hexdigest() != _CATEGORY_SHA256:
        raise ValueError("Unexpected Food consumer menu code.")
    replace(_GRID, old, _category_code())
    # The ship already has 20 immutable cells, an eight-item viewport and
    # a maximum scroll offset of 12. Consume the two existing padding cells.
    replace(_SHIP, struct.pack("<20I", 26, 24, 40, 25, 45, *range(27, 40), 0, 0),
            struct.pack("<20I", *CONSUMER_GOODS))
    for rva, opcode in ((0x3A669, "83 ff"), (0x67AD5, "41 83 fe"), (0x7B39E, "83 fe")):
        # Weapons in the general chooser, ship chooser and city inventory.
        replace(rva, bytes.fromhex(opcode + " 37"), bytes.fromhex(opcode + " 35"))
    # The ship's automatic tab selection is independent of its page readers.
    # EAX is still good - 41 from the materials check. Reject values above
    # 55, route 54/55 to the consumer tab and leave 46..53 as weapons.
    replace(0x62D42, bytes.fromhex("41 8d 46 d2 83 f8 09 77 2d"),
            bytes.fromhex("83 f8 0e 77 31 3c 0d 73 9b"))

    # Retain the native index and two sprite increments for real weapons.
    # The new leaf touches only volatile registers and needs no unwind entry.
    store = b"\xe8" + struct.pack("<i", _STORE_ICONS - (_WEAPON_STORE + 5))
    store += bytes.fromhex("83 fe 36 73 08 ff c3 41 ff c4 41 ff c7")
    replace(_WEAPON_STORE, bytes.fromhex("4489648804 ffc3 41ffc4 44897c8808 41ffc7 893488"),
            store.ljust(21, b"\x90"))

    return alcohol_house.install(pe, result, compiler_path)
