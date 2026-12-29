"""Sample the raised Venetian walking surface for resident and cart drawing."""

from hashlib import sha256
from math import sqrt
from struct import pack

from ..world_native import _align
from ..world_options_factions import _parent
from .culture_menu import _Branches
from .quay_crossing import ARCH_IDS
from .waterfront_roads import _redirect
from .waterfront_set import BRIDGE_END, RAISED_BRIDGE

PARENT = (0x459C0, 0x45C29, 0x112F1C)
_DIGEST = "8e8eaaa08a6e13860ba579c04eec07e47f35117379b6498b90f294c925da7ac1"
SITE = 0x45A35
BEFORE = bytes.fromhex("430fb754f500")
RESUME = 0x45BFE
_LEVELS = 0x130540
# Normal and clipped draws. The cart driver and trailer have separate samples.
_CALLS = (0x9D72, 0x9F56, 0x12091, 0x12358, 0x124E3, 0x1269B)
# Closest zoom axes (+/-42,21) and measured deck heights above pier level.
_PIXELS = sqrt(2 * (42**2 - 21**2))
LIFT = 17 / _PIXELS
CLASSIC_LIFT = 0.40


def _elevation(start):
    code = _Branches(start)
    fallback = SITE + len(BEFORE)
    code.data.extend(BEFORE)                      # EDX = unrotated tile ID
    code.emit("448d82")
    code.data.extend(pack("<i", -ARCH_IDS[0]))
    code.emit("4183f807")                          # contiguous 8 stone pieces
    code.branch("86", "bridge")
    # The low footbridge now sits at pier height across its whole length.
    # Leave it on the stock path along with the adjoining quay paving.
    for ident in (RAISED_BRIDGE, BRIDGE_END):
        code.emit("81fa")
        code.data.extend(pack("<I", ident))
        code.branch("84", "bridge")
    code.jump(fallback)

    # World height tail-calls the island. Only the six rendering callers
    # consume a different result. No terrain, resident or route writes.
    code.label("bridge")
    code.emit("43807cf50430")                      # pier level 48
    code.branch("85", fallback)
    code.reference("4c8d0d", 0)
    code.emit("4c8b5528 4d29ca")                   # R10 = return RVA
    for caller in _CALLS:
        code.emit("4981fa")
        code.data.extend(pack("<I", caller + 6))
        code.branch("84", "actor")
    code.jump(fallback)
    code.label("actor")
    code.emit("4c8b4f38 4d85c9")
    code.branch("84", fallback)
    code.emit("41f681f86e000002")                  # Add-On
    code.branch("84", fallback)
    code.emit("4183b9e401000000")
    code.branch("85", fallback)

    code.reference("f30f1005", _LEVELS + 48*4)
    code.emit("4183f807")
    code.branch("87", "classic")
    code.reference("f30f1015", "stone_lift")
    code.emit("4183f803")
    code.branch("82", "ramp")                      # 0..2 = stone ramp
    code.emit("4183f807")
    code.branch("85", "deck")                      # 3..6 = flat stone / roof
    code.jump("ramp")                              # 7 = covered portal
    code.label("classic")
    code.reference("f30f1015", "classic_lift")
    code.emit("81fa")
    code.data.extend(pack("<I", RAISED_BRIDGE))
    code.branch("84", "deck")

    # Use the same sub-tile coordinates as the stock height routine.
    # Rotation 2 rises along X, 1 along Y. The opposing exits descend.
    code.label("ramp")
    code.emit("430fb64cf502 c1e906 f6c101")
    code.branch("85", "y")
    code.emit("f3410f2adc 0f28cf f30f5ccb")       # XMM1 = X - int(X)
    code.emit("85c9")
    code.branch("84", "reverse")
    code.jump("scale")
    code.label("y")
    code.emit("f3410f2adf 0f28ce f30f5ccb")       # XMM1 = Y - int(Y)
    code.emit("83f903")
    code.branch("85", "scale")
    code.label("reverse")
    code.reference("f30f101d", "one")
    code.emit("f30f5cd9 0f28cb")
    code.label("scale")
    code.emit("4183f807")
    code.branch("87", "classic_steps")
    # Eight stone treads, centred half a step below each riser. Pull
    # samples towards the centre of their tread without snapping the
    # driver's or trailer's height. For f = frac(8*t), the correction
    # 2*f*(1-f)*(.5-f) is in steps and vanishes at each boundary.
    code.emit("0f28d9")
    code.reference("f30f591d", "eight")
    code.emit("f30f2cc3 f30f2ae0 f30f5cdc")
    code.reference("f30f1025", "one")
    code.reference("f30f102d", "half")
    code.emit("f30f5ce3 f30f5ceb f30f59dc f30f59dd")
    code.reference("f30f591d", "quarter")
    code.emit("f30f58cb")
    code.jump("multiply")
    code.label("classic_steps")
    # The stock 3990 stair has a raised toe. Blend in two pixels by
    # the first eighth, tapering to zero correction at the high join.
    code.emit("0f28d9")
    code.reference("f30f591d", "seven")
    code.reference("f30f1025", "one")
    code.emit("f30f5ce1 f30f5ddc")
    code.reference("f30f591d", "toe")
    code.emit("f30f58cb")
    code.label("multiply")
    code.emit("f30f59d1")
    code.label("deck")
    code.emit("f30f58c2")
    code.jump(RESUME)
    end = code.at
    for label, value in (("one", 1.0), ("stone_lift", LIFT), ("classic_lift", CLASSIC_LIFT),
                         ("half", .5), ("eight", 8.),
                         ("quarter", .25), ("seven", 7.), ("toe", 2/(_PIXELS*CLASSIC_LIFT))):
        code.label(label)
        code.data.extend(pack("<f", value))
    return code.close(), end


def add_elevation(pe, info, rva, payload, entries, original, patches):
    first, last, _ = PARENT
    base, = pe.unpack("<Q", pe.optional+24)
    if (_parent(pe.data, info, entries, SITE) != PARENT
            or sha256(pe.read(first, last-first)).hexdigest() != _DIGEST
            or pe.read(SITE, len(BEFORE)) != BEFORE
            or pe.read(0xC8E04, 7) != bytes.fromhex("48ffa050010000")
            or any(pe.read(v+0xD8, 8) != pack("<Q", base+0xC8DB0) for v in (0xFF650, 0xFF1D8))
            or any(pe.read(v+0x150, 8) != pack("<Q", base+first) for v in (0xF2DA8, 0xF33E8, 0xF37A0))
            or any(pe.read(site, 6) != bytes.fromhex(
                "ff92d8000000" if site in (0x12091, 0x124E3) else "ff90d8000000") for site in _CALLS)):
        raise ValueError("Unexpected bridge drawing or height lookup.")
    start = rva + len(payload)
    body, end = _elevation(start)
    payload.extend(body)
    payload.extend(bytes(_align(len(payload), 4) - len(payload)))
    entries.append((start, end, rva+len(payload)))
    payload.extend(bytes.fromhex("21000000") + pack("<III", *PARENT))
    original[SITE] = BEFORE
    patches[SITE] = _redirect(SITE, start, BEFORE)
