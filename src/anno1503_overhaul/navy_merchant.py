"""HE AMD64 trade and repair timing sites for the checked Navy game copy."""
from __future__ import annotations

import struct

from .world_runtime_build import RuntimeBuildError


# navy_native separately verifies and redirects the relocation at world
# vtable +0x208. The original handler remains callable at 0xddd80.
EXPORTS = ("navy_trade", "navy_load_wait", "navy_yard_wait")
_FUNCTIONS = (
    (0xDDD80, 0xDEC64, 0x120668),
    (0x8A86A, 0x8AA06, 0x119088),
    (0x1BB45, 0x1BD68, 0x10F818),
    (0x1BFDC, 0x1C0E8, 0x10F84C),
    (0x191F0, 0x1925D, 0x10D000),
    (0x8B145, 0x8B467, 0x119194),
)

_SITES = (
    # Only the trade-route job's call to ship->wait. Keep all five arguments.
    (0x8A9F9, "ff93c8010000", "navy_load_wait", "", "90"),
    # Case 24 uses RSI for the hull, followed by timer scale and clearing
    # MOVING. The helper also supplies the native 0xfffe flag mask in EAX.
    (0x1BCC4, "b8feff0000c746400000003f", "navy_yard_wait", "4889f1", "0f1f4000"),
)

_GUARDS = (
    (0xDDD80, "48895c2408488974241848897c24204889542410"),
    (0xDE2DC, "4129be98000000"),       # player's cash expense
    (0xDE8F8, "41019e98000000"),       # player's sales receipt
    (0x8B427, "ff9008020000"),         # route unload via world +0x208
    (0x1B8B2, "0fb68179020000"),       # active task code at ship +0x279
    (0x1BFDC, "488b4b10488b01ff9028010000"),
    (0x1BCD0, "48c746440ad7233c"),
    (0x13E50, "0fb7410a3bd07d05662bc2"),  # native hold withdrawal
)


def apply(welt, edit, thunk):
    """Reject a changed native layout or mismatched caller before editing."""
    if not welt.function_table().issuperset(_FUNCTIONS):
        raise RuntimeBuildError("Navy merchant function boundaries changed.")
    changes = []
    for rva, image in (*_GUARDS, *((a, b) for a, b, *_ in _SITES)):
        expected = bytes.fromhex(image)
        if not welt.executable(rva, len(expected)) or welt.read(rva, len(expected)) != expected:
            raise RuntimeBuildError(f"Navy merchant code changed at {rva:#x}.")
    for rva, image, symbol, prefix, suffix in _SITES:
        setup = bytes.fromhex(prefix)
        offset = thunk(symbol) - (rva + len(setup) + 5)
        if not -(1 << 31) <= offset < 1 << 31:
            raise RuntimeBuildError("Navy merchant call out of range.")
        body = setup + b"\xe8" + struct.pack("<i", offset) + bytes.fromhex(suffix)
        before = bytes.fromhex(image)
        if len(before) != len(body):
            raise RuntimeBuildError("Navy merchant instruction length mismatch.")
        changes.append((rva, before, body))
    for change in changes:
        edit(*change)
