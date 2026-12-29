"""Prefer a reachable food seller when the Venetian household's top needs tie."""

from hashlib import sha256
from struct import pack

from ..world_native import _align
from ..world_options_factions import _parent
from .culture_menu import _Branches
from .waterfront_roads import _redirect


SITE = 0x907CB
BEFORE = bytes.fromhex("3bc5 7d2e 8b4c2450")
KEEP = 0x907FD
PARENT = (0x907AE, 0x90815, 0x119998)
_FUNCTIONS = {
    # Need calculation, available goods, destination visitor and its caller.
    (0x88120, 0x881A7, 0x10D000): "36f3796cf003b158f2e444ad38dae5359b7da9ed93211abe4a1a14922855f7f3",
    (0x88B10, 0x88DD0, 0x118DF8): "7091993156324ab59958008e122f262589970def8c27ab1936ff27b9b323ecd0",
    (0x90700, 0x907AE, 0x119988): "1c35baa668fa1faf1dc3fa7c39d4b672fddd9183ce93c6d067c14493eae9cae6",
    PARENT: "69dde2f417010f991078b097af8f5d7d5be47f184b1b6cf9829040bf5cf2ce53",
    (0x909EB, 0x90AC7, 0x1199E4): "ea94e624e76caa9ade2bbf65ef250cb9697951a7e54d62461cecc46afdc7d4ca",
}
# Actual Venice definitions only. The gaps between promotion pairs are not ours.
_HOMES = ((600, 604), (620, 621), (640, 641), (660, 661),
          (1620, 1628), (1640, 1641), (1660, 1661), (1680, 1681), (1700, 1702))


def _priority(start):
    # The route visitor already scored the seller through tProdWohnPionier
    # +1b0, including availability and outstanding orders. Keep its exact score.
    code = _Branches(start)
    code.emit("3bc5")                              # EAX = best, EBP = candidate
    code.branch("8c", "select")                    # native signed less-than
    code.branch("8f", KEEP)
    code.emit("3d80000000")                        # full deficit, 128/128
    code.branch("85", KEEP)
    code.emit("837c24501a")                        # selected good = NAHRUNG
    code.branch("85", KEEP)
    code.emit("833e1a")                            # keep the first food route
    code.branch("84", KEEP)

    # RSI points at the selection context assembled by WalkWareZivilist.
    # Verify a player house and the local Add-On owner before using its ID.
    code.emit("4c8b5618")                          # house
    code.reference("4c8d1d", 0xF9EE8)
    code.emit("4d391a")
    code.branch("85", KEEP)
    code.emit("4c8b5e10")                          # city
    code.emit("4d395a18")
    code.branch("85", KEEP)
    code.reference("488d15", 0xFC678)
    code.emit("493913")
    code.branch("85", KEEP)
    code.emit("4d8b5b28 4d85db")                   # owner
    code.branch("84", KEEP)
    code.reference("488d15", 0xFABE0)
    code.emit("493913")
    code.branch("85", KEEP)
    code.emit("41837b0800")                        # first player
    code.branch("85", KEEP)
    code.emit("4d8b5b10 4d85db")                   # world
    code.branch("84", KEEP)
    code.emit("41f683f86e000002")
    code.branch("84", KEEP)
    code.emit("4183bbe401000000")
    code.branch("85", KEEP)
    code.emit("4d8b5220 4d85d2")                   # house definition
    code.branch("84", KEEP)
    code.emit("410fb75208")
    for first, last in _HOMES:
        code.emit("448d9a")                        # LEA R11D,[RDX-first]
        code.data.extend(pack("<i", -first))
        code.emit(f"4183fb{last-first:02x}")
        code.branch("86", "select")
    code.jump(KEEP)
    code.label("select")
    code.data.extend(BEFORE[4:])                   # ECX = native requested good
    code.jump(SITE+len(BEFORE))
    return code.close()


def add_food_priority(pe, info, rva, payload, entries, original, patches):
    base, = pe.unpack("<Q", pe.optional+24)
    if (_parent(pe.data, info, entries, SITE) != PARENT
            or pe.read(SITE, len(BEFORE)) != BEFORE
            or pe.read(0xF9EE8+0x1B0, 8) != pack("<Q", base+0x88B10)
            or any(func not in entries or sha256(pe.read(func[0], func[1]-func[0])).hexdigest() != digest
                   for func, digest in _FUNCTIONS.items())):
        raise ValueError("Unexpected household shopping visitor or goods selection.")
    start = rva+len(payload)
    payload.extend(_priority(start))
    end = rva+len(payload)
    payload.extend(bytes(_align(len(payload), 4)-len(payload)))
    entries.append((start, end, rva+len(payload)))
    payload.extend(bytes.fromhex("21000000") + pack("<III", *PARENT))
    original[SITE] = BEFORE
    patches[SITE] = _redirect(SITE, start, BEFORE)
