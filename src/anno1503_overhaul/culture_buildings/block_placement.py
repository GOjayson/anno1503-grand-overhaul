"""Additional plan footprints in the reviewed History Edition placement check."""

from struct import pack

from .culture_menu import _Branches
from .quay import (BERTH, CANAL, DISTRICT_TOOLS, DRAW, L_ALTERNATE, L_CLOCKWISE,
                   PAID_SURVEY, PLAN_SIZES, REMOVE_BRIDGE, RESTYLE, SURVEY, TRIM)
from .quay_crossing import ARCH_IDS
from .quay_placement import ORIGINAL, REJECT, SITE


PATH_REVIEW_RETURN = 0xA9ACA
PATH_SITE = 0x3B442
PATH_BEFORE = bytes.fromhex("85c0 0f8499020000 440fb6442434")


def path_check(rva):
    """Let the live validator see roads already occupying level land."""
    code = _Branches(rva)
    code.emit("85c0")
    code.branch("85", "resume")
    # Keep explicit obstruction checks (bit 28). Frame+7710F sets bit 24
    # for the city's final recheck, which skips the preview height method.
    # Only allow that flag at the reviewed city call. Its return address
    # follows the 0x158-byte local frame and six saved registers. The city
    # command still takes a fresh snapshot and revalidates the whole site.
    code.emit("41f7c500000010")
    code.branch("85", REJECT)
    code.emit("41f7c500000001")
    code.branch("84", "review")
    code.reference("4c8d15", PATH_REVIEW_RETURN)
    code.emit("4c39942488010000")
    code.branch("85", REJECT)
    code.label("review")
    code.reference("4c8d15", 0xf37a0)
    code.emit("4c3916")
    code.branch("85", REJECT)
    code.emit("410fb7442408")  # definition ID
    # A custom rectangle may begin or end on a wall it will replace.
    # The simulation still verifies the complete intact bank and ownership.
    for ident in (DRAW, L_CLOCKWISE, L_ALTERNATE, BERTH, RESTYLE):
        code.emit("663d")
        code.data.extend(pack("<H", ident))
        code.branch("84", "draw")
    code.emit("663d")
    code.data.extend(pack("<H", REMOVE_BRIDGE))
    code.branch("84", "bridge")
    for ident in PLAN_SIZES:
        code.emit("663d")
        code.data.extend(pack("<H", ident))
        code.branch("84", "path")
    code.jump(REJECT)
    code.label("bridge")
    code.emit("0fb703")
    for ident in (1477, 1484, 1485, 1486, 1490, *ARCH_IDS):
        code.emit("663d")
        code.data.extend(pack("<H", ident))
        code.branch("84", "resume")
    code.jump(REJECT)
    code.label("draw")
    code.emit("0fb703")
    for ident in (3974, 3975, 3977, 3981, 3982, 3983, 3988):
        code.emit("663d")
        code.data.extend(pack("<H", ident))
        code.branch("84", "resume")
    code.label("path")
    code.emit("0fb703")  # stock cell under this footprint
    for ident in (1482, *range(2500, 2504), *range(2505, 2509), *range(2520, 2529)):
        code.emit("663d")
        code.data.extend(pack("<H", ident))
        code.branch("84", "resume")
    code.jump(REJECT)
    code.label("resume")
    code.data.extend(PATH_BEFORE[8:])
    code.jump(PATH_SITE+len(PATH_BEFORE))
    return code.close()


def _rectangle(code, width, height, key, *, survey=False, islands=False):
    # RBX points at the construction command. RDX is its first vertex,
    # R8 the padded vertex stride and R9 the original orientation.
    for axis, length in ((0, width), (2, height)):
        code.emit(f"0fb743{2+axis:02x} 440fb756{8+axis:02x} 412bc2")
        code.branch("82", "reject")
        code.emit("83f804")
        code.branch("82", "reject")
        code.emit(f"83c0{length+5:02x} 440fb756{12+axis:02x} 413bc2")
        code.branch("87", "reject")

    code.emit(f"4c8bd2 41bb{height:02x}000000")
    if islands:
        # Admit any mix of water and level land. Reject an entirely dry
        # rectangle or a cliff before requesting a full island snapshot.
        # With every sample <= 48, the running AND remains 48 iff all
        # samples are exactly 48. Include the last row/column of vertices.
        code.emit("b030")
        code.label(key+"coast")
        for col in range(width+1):
            for cmp, load in (("41807a", "412242"), ("43807c02", "43224402")):
                code.emit(f"{cmp}{col:02x}30")
                code.branch("87", "reject")
                code.emit(f"{load}{col:02x}")
        code.emit("4d03d0 41ffcb")
        code.branch("85", key+"coast")
        code.emit("3c30")
        code.branch("85", "accept")
        code.jump("reject")
        return
    code.label(key+"row")
    for col in range(width+1):
        for addr in (f"41807a{col:02x}", f"43807c02{col:02x}"):
            code.emit(addr+"30")
            code.branch("87", "reject")
        if col < width:
            wet = f"{key}wet{col}"
            code.emit(f"6641817a{col:02x}3030")
            code.branch("85", wet)
            code.emit(f"6643817c02{col:02x}3030")
            code.branch("84", "reject")
            code.label(wet)
    code.emit("4d03d0 41ffcb")
    code.branch("85", key+"row")

    # Require two parallel rows of level vertices for a shore. W/E scan
    # adjacent pairs, N/S scan two complete horizontal lines.
    for side in "NSEW":
        failure = key+side
        code.emit("4c8bd2")
        if side in "NS":
            code.emit("4d2bd0" if side == "N" else "4d03d0"*height)
            for _ in range(2):
                for i in range(width+1):
                    code.emit(f"41807a{i:02x}30")
                    code.branch("85", failure)
                code.emit("4d03d0")
        else:
            code.emit("49ffca" if side == "W" else f"4983c2{width:02x}")
            for _ in range(height+1):
                code.emit("6641813a3030")
                code.branch("85", failure)
                code.emit("4d03d0")
        code.jump("accept")
        code.label(failure)

    # Walk each complete edge clockwise. Short plans can extend a
    # subsection of a long wall, including the first/last tile. Never
    # accept diagonal contact, or a queued survey for a live-only plan.
    # R10 walks the eight-byte object records, RCX holds row bytes and
    # R11D counts remaining tiles on the current side. Leave R8/R9 intact.
    code.emit("440fb75b04 0fb7460a 442bd8 418d48ff 440fafd9")
    code.emit("0fb74302 440fb75608 412bc2 4403d8 488b4610 4885c0")
    code.branch("84", "reject")
    code.emit("4e8d14d8 48c1e103 4c2bd1")
    matches = (3974, 3975, 3977, 3982, 3983, 3988)
    if survey:
        matches = (PAID_SURVEY, SURVEY, *matches)
    for side, length, step in (("N", width, "4983c208"), ("E", height, "4c03d1"),
                               ("S", width, "4983ea08"), ("W", height, "4c2bd1")):
        if side != "N":
            code.emit(step)  # skip the corner
        code.emit(f"41bb{length:02x}000000")
        code.label(key+"wall"+side)
        code.emit("410fb702 25ff3f0000")
        for ident in matches:
            code.emit("663d")
            code.data.extend(pack("<H", ident))
            code.branch("84", "accept")
        code.emit(step+" 41ffcb")
        code.branch("85", key+"wall"+side)
    code.jump("reject")


def block_placement(rva, entry=0, *, islands=False):
    code = _Branches(rva)
    for ident in PLAN_SIZES:
        code.emit("66813b")
        code.data.extend(pack("<H", ident))
        code.branch("84", str(ident))
    if islands:
        # Empty paving uses the normal one-tile ground height. The live
        # review verifies that it belongs to a complete commissioned deck.
        for ident in (TRIM, DRAW, CANAL, *DISTRICT_TOOLS):
            code.emit("66813b")
            code.data.extend(pack("<H", ident))
            code.branch("84", "accept")
    # Preserve stock handling for all other buildings, including piers.
    code.data.extend(ORIGINAL)
    code.jump(SITE+len(ORIGINAL))
    for ident, (width, height) in PLAN_SIZES.items():
        key = str(ident)
        code.label(key)
        if width != height:
            code.emit("41f6c101")  # test r9b,1
            code.branch("85", key+"wide")
        _rectangle(code, width, height, key, survey=ident == SURVEY, islands=islands)
        if width != height:
            code.label(key+"wide")
            _rectangle(code, height, width, key+"wide", islands=islands)
    code.label("accept")
    code.emit("498bcc")
    # Call the same height method as the original preview. Its return
    # value (level + 1) distinguishes a candidate from a rejected shape
    # (zero) and the guarded city command (an actual Frame return address).
    code.label("check")
    code.data.extend(ORIGINAL)
    code.emit("3dff000000")
    code.branch("87", "height")  # preserve native error codes
    code.emit("448d4801")  # R9D = height + 1
    code.jump("review")
    code.label("reject")
    code.emit("4533c9")
    code.label("review")
    code.reference("488d0d", 0)
    code.reference("4c8d15", 0xf37a0)
    code.emit("4c3916")  # only tInselServer can provide a live snapshot
    code.branch("85", "local")
    code.emit("488bd6 4989d8")  # island, command
    code.call(entry)
    code.jump("result")
    code.label("local")
    code.emit("4489c8")
    code.label("result")
    code.emit("85c0")
    code.branch("84", REJECT)
    code.emit("ffc8")
    code.label("height")
    code.jump(SITE+len(ORIGINAL))
    return code.close()
