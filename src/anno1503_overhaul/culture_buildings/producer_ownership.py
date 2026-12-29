"""Separate duplicate producer registration from ordinary city ownership."""

from hashlib import sha256
from struct import pack

from ..world_native import _align
from ..world_options_factions import _parent
from .culture_menu import _Branches
from .full_cultures import WORK_IDS


# Both reviewed AnnoGame images use the same definition loader and producer
# scan. Property 0x1c returns HEAD[12:16] at +8 in the property record.
SITE = 0xD722
BEFORE = bytes.fromhex("f644245802 0f84f3000000")
NEXT = 0xD820
PARENT = (0xD6A0, 0xE13B, 0x264C0)
BODY = "adb740223032f3e2c09cefc4d76a8bb5d337d813f722e9f921ccbec37af9d263"

# Native type, output offset, ware, cultural art IDs. The Pirate small
# farm's second output is food. Food Overhaul has room in its own producer
# rows for all four food designs, so only the extra livestock need handling.
MEAT = ((2, 0x20E, 12, (3013, 3104, 3607, 3610)),)
FOOD = ((6, 0x20E, 26, (3978, 3510)), (8, 0x20E, 26, (3505,)),
        (9, 0x20F, 26, (3872,)))


def _continuation(start, food_overhaul):
    """Keep the original scan decision even when it runs twice on one catalogue."""
    code = _Branches(start)
    groups = MEAT if food_overhaul else MEAT + FOOD
    for kind, _, _, sources in groups:
        for source in sources:
            code.emit("66817b08")  # CMP WORD [RBX+8], definition ID
            code.data.extend(pack("<H", WORK_IDS[source]))
            code.branch("84", str(kind))
    code.label("ordinary")
    code.data.extend(BEFORE[:5])  # original TEST BYTE [RSP+58h],2
    code.branch("84", NEXT)
    code.jump(SITE+len(BEFORE))
    for kind, offset, output, _ in groups:
        code.label(str(kind))
        code.emit(f"66837b18{kind:02x}")  # native producer type
        code.branch("85", "ordinary")
        code.emit("80bb")
        code.data.extend(pack("<IB", offset, output))
        code.branch("85", "ordinary")
        code.jump("duplicate")
    code.label("duplicate")
    # A zero mask is the explicit catalogue opt-out. Repeated scans see
    # the restored mask and must keep skipping this recipe. Leave other
    # faction masks alone. No archive bytes, slots or counts are changed.
    code.emit("83bbe001000002")  # CMP DWORD [RBX+1e0h],2
    code.branch("84", NEXT)
    code.emit("83bbe001000000")
    code.branch("85", "ordinary")
    code.emit("808be001000002")  # OR BYTE [RBX+1e0h],2
    code.jump(NEXT)
    return code.close()


def append_scan(image, pe, info, entries, rva, payload, food_overhaul):
    """Append a no-call continuation with the producer scan's unwind parent."""
    begin, end, _ = PARENT
    if (_parent(image, info, entries, SITE) != PARENT
            or sha256(pe.read(begin, end-begin)).hexdigest() != BODY
            or pe.read(SITE, len(BEFORE)) != BEFORE
            or pe.read(0x2AFE, 10) != bytes.fromhex("8b44244c 8986e0010000")
            or pe.read(0x43D0, 5) != bytes.fromhex("0fb74108 c3")
            or pe.read(0x469F, 11) != bytes.fromhex("418b81e0010000 41894008")):
        raise ValueError("Unexpected producer registration or ownership layout")
    payload.extend(bytes(_align(len(payload), 4)-len(payload)))
    start = rva+len(payload)
    code = _continuation(start, food_overhaul)
    payload.extend(code)
    payload.extend(bytes(_align(len(payload), 4)-len(payload)))
    entries.append((start, start+len(code), rva+len(payload)))
    payload.extend(bytes.fromhex("21000000") + pack("<III", *PARENT))
    return (b"\xe9" + pack("<i", start-SITE-5)).ljust(len(BEFORE), b"\x90")
