"""Carrier-specific passenger capacity in HE's simulation, commands and panel."""
from __future__ import annotations

import struct

from .world_runtime_build import RuntimeBuildError


VIEW_EXPORTS = SCENE_EXPORTS = ("navy_berths",)
WORLD_EXPORTS = VIEW_EXPORTS + ("navy_passenger",)

# All replacements for the figure's slot-count method run at existing
# Windows x64 call sites. Supply (definition, carrier) instead of (definition,
# 1). The wrapper still calls the original getter. Leave the movement
# denominator alone so that adding free berths does not grant a speed bonus.
# Tuples contain the unwind entry, instruction RVA, original bytes and setup.
_RCX = "ba01000000488b01ff9018010000"
_RAX = "ba01000000488bc84c8b0041ff9018010000"
_R9 = "ba01000000488bc84c8b0841ff9118010000"
_R15 = "ba01000000498bcfff9018010000"
_WORLD = (
    # CREW writer, ship queries, free/empty predicates and both board orders.
    ((0x1D3B0, 0x1DC1F, 0x10F940), 0x1D73E, _RCX, "488bd6"),
    ((0x1FD80, 0x1FDF9, 0x10DB50), 0x1FDA5, "8d5701488bc84c8b0041ff9018010000", "488bc8488bd6"),
    ((0x21CF4, 0x21E75, 0x10FF50), 0x21DE8, "8d5601488bc84c8b0041ff9018010000", "488bc8488bd3"),
    ((0xD51C0, 0xD5241, 0x10CE98), 0xD51DE, _RAX, "488bc8488bd7"),
    ((0xD5250, 0xD52D1, 0x10CE98), 0xD526E, _RAX, "488bc8488bd7"),
    ((0xD6C40, 0xD6CBC, 0x11FD5C), 0xD6C66, _R9, "488bc8488bd7"),
    ((0xD7230, 0xD72BD, 0x11FDB0), 0xD7255, _R9, "488bc8488bd5"),
    ((0xD78F7, 0xD798C, 0x11FEAC), 0xD7913, _RAX, "488bc8488bd7"),
    ((0xD9E70, 0xD9EBA, 0x120074), 0xD9E9A, "418d5601488bc84c8b0841ff9118010000", "488bc8488bd3"),
)
_VIEW = (
    # Select the wide layout above eight slots, create controls, paint crew.
    ((0x6D650, 0x6D76D, 0xC6E88), 0x6D697, _RAX, "488bc8488bd7"),
    ((0x6D840, 0x6D953, 0xC6EC4), 0x6D89F, "488b06ba01000000488bceff9018010000", "488bce488b97f8070000"),
    ((0x6DAA0, 0x6DF22, 0xC6EFC), 0x6DCB1, "498b0424ba01000000498bccff9018010000", "498bcc498b97f8070000"),
    *(((0x75630, 0x75970, 0xBF458), rva, _RAX, "488bc8488bd7")
      for rva in (0x7575C, 0x757D0, 0x75840, 0x758B0)),
)
_SCENE = (
    # Occupied/free checks for commands and both sides of transfers.
    ((0x19E42, 0x19FC7, 0x4AEEC), 0x19F25, "8bd6498bcfff9018010000", "498bcf498bd6"),
    ((0x1A2C0, 0x1A737, 0x4AF3C), 0x1A4F5, "8d5601ff9018010000", "488bd3"),
    ((0x1A2C0, 0x1A737, 0x4AF3C), 0x1A55C, _R15, "498bcf488bd3"),
    ((0x1A2C0, 0x1A737, 0x4AF3C), 0x1A6A4, "ba01000000498bccff9018010000", "498bcc488bd6"),
    ((0x1A7DE, 0x1A915, 0x4AF80), 0x1A882, _R15, "498bcf488bd6"),
    ((0x1AC6F, 0x1AD00, 0x4AFF0), 0x1ACE3, "ba01000000498bcdff9018010000", "498bcd498bd6"),
    ((0x1E79F, 0x1ED60, 0x4B3AC), 0x1EA3F, _R15, "498bcf498bd5"),
    ((0x2F810, 0x2F883, 0x49260), 0x2F835, "8d5701488bc84c8b0041ff9018010000", "488bc8488bd6"),
)
_SITES = {"AnnoWelt.dll": _WORLD, "View.dll": _VIEW, "AnnoScene.dll": _SCENE}

# Armed-state recomputation happens during load before NAVY is decoded.
# Destruction can happen after the post was dropped. These two readers
# walk actual occupants of all 12 slots, never grant permission to board.
_ALL_SLOTS = (
    ((0x13D50, 0x13DF5, 0x10DB50), 0x13D74, _RCX),
    ((0x1DC20, 0x1DC8F, 0x10F958), 0x1DC76, _RCX),
)
_CREW = (
    (0x1C9A0, 0x1D3B0, 0x10F924), 0x1D050,
    "488b4f20442b742430488b01ff50380fb754245c488bc84c8b0041ff90e00000004c8be04885c00f84ad010000",
)
_GUARDS = (
    (0x1E168, "448d4660488d8f08020000e872770c00c78768020000ffffffff"),  # constructor
    (0x1AE40, "4863c2488b84c108020000c3"),  # ship +0x178
    (0x1D0E6, "0fb674245e"),                # normalized slot index
    (0x1D131, "4889bcf108020000"),          # native passenger store
    (0x1D22A, "498b07"),                    # unknown figure
    (0x1D301, "33c0eb05b801000000"),        # failed read
)


def _call(rva, prefix, target):
    setup = bytes.fromhex(prefix)
    offset = target - (rva + len(setup) + 5)
    if not -(1 << 31) <= offset < 1 << 31:
        raise RuntimeBuildError("Navy troop call out of range.")
    return setup + b"\xe8" + struct.pack("<i", offset)


def apply(name, pe, edit, thunk):
    """Check all caller layouts before changing any capacity query."""
    sites = _SITES.get(name, ())
    if not sites:
        return
    boundaries = pe.function_table()
    changes = []

    def check(rva, raw):
        before = bytes.fromhex(raw)
        if not pe.executable(rva, len(before)) or pe.read(rva, len(before)) != before:
            raise RuntimeBuildError(f"Navy troop code changed in {name} at {rva:#x}.")
        return before

    def stage(site, body):
        function, rva, raw = site[:3]
        before = check(rva, raw)
        if function not in boundaries or not function[0] <= rva <= function[1] - len(before):
            raise RuntimeBuildError("Navy troop function boundaries changed.")
        if len(body) > len(before):
            raise RuntimeBuildError("Navy troop instruction length mismatch.")
        changes.append((rva, before, body.ljust(len(before), b"\x90")))

    for site in sites:
        stage(site, _call(site[1], site[3], thunk("navy_berths")))
    if name == "AnnoWelt.dll":
        for guard in _GUARDS:
            check(*guard)
        for site in _ALL_SLOTS:
            stage(site, bytes.fromhex("b80c000000"))  # mov eax, 12
        # Preserve remaining byte count, lookup the unit from the normalized
        # header, fail on bad index (-1), skip unknown figure (null).
        rva = _CREW[1]
        code = _call(rva, "442b742430488bcf488d542458", thunk("navy_passenger"))
        for test, dest in (("4883f8ff", 0x1D301), ("4c8be04885c0", 0x1D22A)):
            code += bytes.fromhex(test) + b"\x0f\x84"
            code += struct.pack("<i", dest - (rva + len(code) + 4))
        stage(_CREW, code)
    for change in changes:
        edit(*change)
