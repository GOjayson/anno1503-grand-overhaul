"""Ship passage under a raised Venetian span in the Food Off waterfront build."""

from hashlib import sha256
from struct import pack

from ..world_native import _align
from ..world_options_factions import _parent
from .culture_menu import _Branches
from .quay_crossing import ARCH_IDS
from .waterfront_roads import _redirect
from .waterfront_set import RAISED_BRIDGE


# World ship queries 11 (collision) and 10 (route). The second loop
# has its own chained unwind record inside the full 54D80 routine.
COLLISION = 0x54CF0
ROUTE = 0x54F26
_CHECKS = {
    COLLISION: (
        (0x54AC0, 0x54D75, 0x114020),
        "35e0aa6b01b5333d7b04b3d9868e49111c4079a2e9382bbea44152dc8e200785",
        bytes.fromhex("02073c137605"), "66817ffc",  # Cell ID at [rdi-4].
    ),
    ROUTE: (
        (0x54DAD, 0x54F7C, 0x114048),
        "e2cf6b5ed47c5a640e5ed7bb7e00f484da0a5060d0a68433b6413c618e0c3067",
        bytes.fromhex("02033c137605"), "66817bfc",  # Cell ID at [rbx-4].
    ),
}


def add_passage(pe, info, rva, payload, entries, original, patches, *, islands=False):
    """Keep the depth result from the first pass under a raised deck."""
    for site, (parent, digest, before, compare) in _CHECKS.items():
        first, last, _ = parent
        if (_parent(pe.data, info, entries, site) != parent
                or sha256(pe.read(first, last-first)).hexdigest() != digest
                or pe.read(site, len(before)) != before):
            raise ValueError("Unexpected ship navigation grid or unwind chain.")

        # Both grids already classified the mean of the four terrain
        # vertices (<=19 for water). The second pass can only add blocks.
        # Leave the grid alone for elevated spans, including on an
        # impassable shoal. Keep all ramp tiles as ordinary obstacles.
        start = rva + len(payload)
        code = _Branches(start)
        spans = (RAISED_BRIDGE, *ARCH_IDS[3:7]) if islands else (RAISED_BRIDGE,)
        for ident in spans:
            code.emit(compare)
            code.data.extend(pack("<H", ident))
            code.branch("84", site+11)
        code.data.extend(before[:4])  # Native object height + base, compare with 19.
        code.branch("86", site+11)    # JBE skips the five-byte blocked-cell store.
        code.jump(site+len(before))
        payload.extend(code.close())
        payload.extend(bytes(_align(len(payload), 4)-len(payload)))
        entries.append((start, code.at, rva+len(payload)))
        payload.extend(bytes.fromhex("21000000") + pack("<III", *parent))
        original[site] = before
        patches[site] = _redirect(site, start, before)
