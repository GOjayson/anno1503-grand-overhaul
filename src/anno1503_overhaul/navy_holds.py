"""Deep Holds for the pinned HE Add-On: ship-local quantities and displays."""
from __future__ import annotations

import struct

from .world_runtime_build import RuntimeBuildError


WORLD_EXPORTS = ("navy_hold_limit", "navy_ship_limit", "navy_hold_pending", "navy_hold_loaded")
VIEW_EXPORTS = ("navy_ship_limit",)
SCENE_EXPORTS = ("navy_hold_limit",)

# The shared class getter is figure->+110(). Preserve RCX (figure), and
# pass its current resident in RDX. Never change the figure object itself.
# Rows contain start RVA, full preimage, replacement setup, and import name.
_LIMIT = "navy_hold_limit"
_SHIP = "navy_ship_limit"
_WORLD = (
    # Resident load: capture RDI before it becomes the quantity in units.
    # Keep RSI for HE's original overflow branch. The final refresh is
    # after PRIVAT even when the file contains WAREN before the officer.
    (0x7D76, "0fb77c244a488bc8488bf0c1e708488b10ff9210010000",
     "488bd70fb77c244a488bc8488bf0c1e708", "navy_hold_pending"),
    (0x7DEC, "ff9248010000", "", "navy_hold_loaded"),
    # Loading matching and empty holds from a nearby floating cargo pile.
    (0x14586, "488b11ff9210010000", "498bd5", _LIMIT),  # R13
    # Cargo drag: keep the original R15 stack save in place.
    (0x1C471, "488b014c897c2420ff9010010000", "498bd64c897c2420", _LIMIT),  # R14
    # Trading tasks and their per-hold upper bound.
    (0x8A5C1, "488bc8488b10ff9210010000", "488bc8488bd6", _LIMIT),  # RSI
    # Matching-hold selection. RBX now points to a hold, but the ship is
    # in the saved second argument at RSP + 118 (see reload at 8ae4f).
    (0x8AE1C, "488b4c2428488b01ff9010010000", "488b8c2418010000", _SHIP),
    # Automatic loading and unloading: R12 is the ship, R15 the figure.
    (0x8B1ED, "498b17498bcfff9210010000", "498bd4498bcf", _LIMIT),
    (0x8B36F, "498b17498bcfff9210010000", "498bd4498bcf", _LIMIT),
    (0x8BCEC, "498b0424ff9010010000", "498bd6", _LIMIT),
    (0x8BDC8, "498b0424ff9010010000", "498bd6", _LIMIT),
    # Route progression checks hold 0 after pickup. Preserve the quantity
    # in EDI and pass the ship before MOVZX overwrites the pointer.
    (0x92437, "0fb77e0a498b16498bceff9210010000", "488bd70fb77e0a498bce", _LIMIT),
    # World purchase: nominated slot, alternative slot and final transfer.
    *((rva, "498b1424498bccff9210010000", "488bd7498bcc", _LIMIT)
      for rva in (0xDDF88, 0xDE024, 0xDE089)),
    # Resident-to-resident transfers use the recipient R12.
    (0xDF07A, "498b16498bceff9210010000", "498bd4498bce", _LIMIT),
    (0xDF218, "498b16498bceff9210010000", "498bd4498bce", _LIMIT),
    (0xDF263, "488bc8488b10ff9210010000", "488bc8498bd4", _LIMIT),
)

# These twelve readouts and order controls ask a resident for its figure
# (+f8), then the figure for the limit. The wrapper repeats those same
# dispatches with the ship still in scope. Retain the 1/5/10/50 click steps.
_VIEW = tuple(
    (rva, method + "f8000000488bc8488b10ff9210010000", "", _SHIP)
    for method, sites in (
        ("ff90", (0x2C725, 0x2C8C9, 0x4CCDC, 0x4D053, 0x50710, 0x50B68, 0x50E23, 0x6DC68)),
        ("ff92", (0x4CB4F, 0x50D22, 0x6405B, 0x68395)),
    ) for rva in sites
)

# Match the ship's actual capacity in the two scenario checks and the
# total-free-space query. Explicit objective quantities stay untouched.
_SCENE = (
    (0x19EF6, "498b17498bcfff9210010000", "498bd6498bcf", _LIMIT),
    (0x1A4D8, "498b07498bcfff9010010000", "488bd3498bcf", _LIMIT),
    (0x30113, "488b00ff9010010000", "498bd6", _LIMIT),
)

_PLANS = {
    "AnnoWelt.dll": (_WORLD, (
        (0x7AF0, 0x8145, 0x10D320), (0x14537, 0x14819, 0x10EFA4),
        (0x1C467, 0x1C49C, 0x10F880), (0x8A569, 0x8A607, 0x118FEC),
        (0x8AD6F, 0x8AE83, 0x119108), (0x8B145, 0x8B467, 0x119194),
        (0x8BBA2, 0x8BE3C, 0x119258), (0x92403, 0x92450, 0x119CCC),
        (0xDDD80, 0xDEC64, 0x120668), (0xDEF23, 0xDF2D2, 0x1206C0),
    )),
    "View.dll": (_VIEW, (
        (0x2C570, 0x2C831, 0xC42F0), (0x2C8B1, 0x2C962, 0xC4318),
        (0x4CAA4, 0x4CD58, 0xC5A54), (0x4D045, 0x4D0E8, 0xC5A90),
        (0x506FA, 0x5079F, 0xC5D14), (0x50A64, 0x50C5E, 0xC5D5C),
        (0x50CDA, 0x50F11, 0xC5DA0), (0x63FF8, 0x64207, 0xC6670),
        (0x6834E, 0x6855B, 0xC6B18), (0x6DAA0, 0x6DF22, 0xC6EFC),
    )),
    "AnnoScene.dll": (_SCENE, (
        (0x19E42, 0x19FC7, 0x4AEEC), (0x1A2C0, 0x1A737, 0x4AF3C),
        (0x300E0, 0x30135, 0x4CF80),
    )),
}


def apply(name, pe, edit, thunk):
    """Verify every call and its enclosing native function before editing."""
    plan, functions = _PLANS[name]
    if not pe.function_table().issuperset(functions):
        raise RuntimeBuildError(f"Deep Holds function boundaries changed in {name}.")
    changes = []
    for rva, image, prefix, symbol in plan:
        before, setup = bytes.fromhex(image), bytes.fromhex(prefix)
        if (not any(start <= rva and rva + len(before) <= end for start, end, _ in functions)
                or not pe.executable(rva, len(before)) or pe.read(rva, len(before)) != before):
            raise RuntimeBuildError(f"Deep Holds call changed at {name} + {rva:#x}.")
        offset = thunk(symbol) - (rva + len(setup) + 5)
        if not -(1 << 31) <= offset < 1 << 31 or len(setup) + 5 > len(before):
            raise RuntimeBuildError("Deep Holds dispatch does not fit.")
        change = setup + b"\xe8" + struct.pack("<i", offset)
        changes.append((rva, before, change.ljust(len(before), b"\x90")))
    for change in changes:
        edit(*change)
