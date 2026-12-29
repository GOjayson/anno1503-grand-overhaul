"""Waterfront entries in the existing History Edition road and height checks."""

from struct import pack

from .culture_menu import _Branches
from .quay import QUAY
from .waterfront_set import PIERS, PROMENADE, RAISED_BRIDGE

NEIGHBOUR = 0x3E410
BEFORE = bytes.fromhex("0fb7010fb7d0663b45bf")
DEPTH = 0x3E697
DEPTH_BEFORE = bytes.fromhex("448bfb488bcb")


def _redirect(site, target, original):
    # A direct jump leaves all registers (including the R11B road count) intact.
    return (b"\xe9" + pack("<i", target-site-5)).ljust(len(original), b"\x90")


def _choices(code, instruction, values, destination):
    for ident in values:
        code.emit(instruction)
        code.data.extend(pack("<H", ident))
        code.branch("84", destination)


def commands(rva):
    from .quay_world import GATE, RESULT, LEVEL, ORIGINAL

    # Extend the road validator only for the new player IDs. Neighbour
    # updates operate on its four private 10-byte stack copies, never the map.
    road = _Branches(rva)
    road.emit("410fb707")
    _choices(road, "663d", (QUAY, *PIERS, PROMENADE), 0x3e393)
    road.data.extend(ORIGINAL[GATE][4:])
    road.jump(GATE+len(ORIGINAL[GATE]))

    neighbour = road.at
    road.emit("0fb701")
    _choices(road, "663d", (QUAY, *PIERS), "water")
    _choices(road, "663d", (PROMENADE,), "land")
    road.jump("compare")
    road.label("water")
    road.emit("b8cd090000")  # 2509, the ordinary walkable pier
    road.jump("normal")
    road.label("land")
    road.emit("b8c4090000")  # 2500, the ordinary flat street
    road.label("normal")
    road.emit("668901")
    road.label("compare")
    road.data.extend(BEFORE[3:])
    road.jump(NEIGHBOUR+len(BEFORE))

    result = road.at
    road.data.extend(ORIGINAL[RESULT])
    _choices(road, "66813a", (QUAY, *PIERS), "pier")
    _choices(road, "66813a", (PROMENADE,), "street")
    road.jump(RESULT+len(ORIGINAL[RESULT]))
    # Keep the requested ID and rotation only for an ordinary pier on
    # shallows or a level road on land. Native height is still in R9B.
    road.label("pier")
    _choices(road, "6681f9", (2509,), 0x3eb39)
    road.jump(0x3e624)
    road.label("street")
    road.emit("4180f930")
    road.branch("85", 0x3e624)
    _choices(road, "6681f9", (2500, 2505, 2506, 2507, 2508), 0x3eb39)
    road.jump(0x3e624)

    # The pier validator normally looks for a corner in [16, 47].
    # Allow a raised span across a wholly deep tile too. Rejoin before
    # river checks and keep the original heights and command pointer.
    depth = road.at
    road.emit("6641813f")  # CMP WORD [R15], raised bridge
    road.data.extend(pack("<H", RAISED_BRIDGE))
    road.data.extend(DEPTH_BEFORE)  # MOV R15D,EBX / MOV RCX,RBX (zero)
    road.branch("85", DEPTH+len(DEPTH_BEFORE))
    road.emit("f745aff0f0f0f0")  # Four corners at [RBP-51h] all below 16?
    road.branch("84", 0x3E6B7)
    road.jump(DEPTH+len(DEPTH_BEFORE))

    height = _Branches(road.at)
    height.emit("450fb706")
    _choices(height, "664181f8", (2509, 2529, QUAY, *PIERS), 0x3d37c)
    # Stock roads change definition groups on slopes. This single
    # promenade has no matching slope family, so insist on four level corners.
    height.emit("664181f8")
    height.data.extend(pack("<H", PROMENADE))
    height.branch("85", LEVEL+len(ORIGINAL[LEVEL]))
    height.emit("817c243030303030")
    height.branch("85", 0x3d3ae)
    height.jump(LEVEL+len(ORIGINAL[LEVEL]))
    return road.close(), height.close(), {
        GATE: _redirect(GATE, rva, ORIGINAL[GATE]),
        NEIGHBOUR: _redirect(NEIGHBOUR, neighbour, BEFORE),
        RESULT: _redirect(RESULT, result, ORIGINAL[RESULT]),
        DEPTH: _redirect(DEPTH, depth, DEPTH_BEFORE),
        LEVEL: _redirect(LEVEL, road.at, ORIGINAL[LEVEL]),
    }
