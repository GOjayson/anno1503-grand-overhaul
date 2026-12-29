"""Keep a trade building's culture when the player overlays a stock higher tier."""

from struct import pack

from .culture_menu import _Branches
from .full_cultures import WORK_IDS
from .functional import FUNCTIONAL, TRADE_UPGRADES


# The shared definition type getter is a complete leaf function. Both reviewed
# AnnoWelt versions call it on the occupied definition at tStadt+0x148, after
# looking up the new one. The candidate (R12) is mutable even for stock builds.
TYPE_GETTER = 0x1090
TYPE_BODY = bytes.fromhex("0fb74118c3")
CITY_RETURN = 0xA9AA2
CITY_VTABLE = 0xFC678
CITY_CODE = "3bc7b9000040000f44d9488b4e20410b"
MARKET_CURSOR = (0xB591, "83f80175c983bc24a00000000074134c")
POST_CURSOR = (0xB542, "85c0756dfe4506807d06030fb6450641")
BUILD_COMMAND = (0x77126, "85c07418488b07488d542440448b4620")


def trade_code(rva):
    """Leaf continuation. Never replace the selected tool or the definition itself."""
    code = _Branches(rva)
    emit = code.emit

    def require_signature(signature):
        # R10 points at a return address in a known executable page.
        for offset in range(0, 16, 4):
            emit("41 81 7a" + f"{offset:02x}" + signature[offset * 2:offset * 2 + 8])
            code.branch("85", "return")

    # Keep unrelated calls short. Windows maps these modules on 64 KiB
    # boundaries. Match the return site before reading any caller-owned data.
    code.data.extend(TYPE_BODY[:-1])
    emit("66 81 3c 24")
    code.data.extend(pack("<H", CITY_RETURN & 0xffff))
    emit("74 01 c3")
    emit("4c 8b 14 24")                        # R10 = immediate caller
    require_signature(CITY_CODE)
    emit("4d 8d 9a")
    code.data.extend(pack("<i", CITY_VTABLE - CITY_RETURN))
    emit("4c 39 1e")                           # tStadt vtable at [RSI]
    code.branch("85", "return")
    emit("39 f8")                              # same requested and occupied type
    code.branch("85", "return")
    emit("83 f8 22")                           # MARKT
    code.branch("84", "caller")
    emit("83 f8 23")                           # KONTOR
    code.branch("85", "return")
    code.label("caller")
    emit("4c 8b 54 24 60")                     # tStadt saves 7 registers + shadow space
    emit("66 41 81 fa")
    code.data.extend(pack("<H", BUILD_COMMAND[0] & 0xffff))
    code.branch("85", "cursor")
    require_signature(BUILD_COMMAND[1])
    emit("4c 8d 9c 24 a8000000 4d 39 dc")      # Frame's local ten-byte order
    code.branch("85", "return")
    code.jump("match")

    code.label("cursor")
    emit("41 81 fe 00000002")                  # preview
    code.branch("84", "tool")
    emit("41 81 fe 00000008")                  # mouse release
    code.branch("85", "return")
    code.label("tool")
    emit("83 f8 22")
    code.branch("85", "post")
    for label, (site, signature) in (("market", MARKET_CURSOR), ("post", POST_CURSOR)):
        code.label(label)
        emit("66 41 81 fa")
        code.data.extend(pack("<H", site))
        code.branch("85", "return")
        require_signature(signature)
        code.jump("match")

    code.label("match")
    emit("45 0f b7 04 24 66 45 39 47 08")       # command ID == selected definition ID
    code.branch("85", "return")
    emit("44 0f b7 49 08")                      # R9D = occupied, R8D = selected
    emit("83 f8 22")
    code.branch("85", "warehouses")
    for label, template in (("markets", 1301), ("warehouses", 1302)):
        code.label(label)
        for source, upper in TRADE_UPGRADES.items():
            if FUNCTIONAL[source] != template:
                continue
            tiers = (WORK_IDS[source], *upper)
            for level, occupied in enumerate(tiers):
                skip = f"skip-{occupied}"
                emit("41 81 f9")
                code.data.extend(pack("<I", occupied))
                code.branch("85", skip)
                for higher in range(level + 1, len(tiers)):
                    # The cursor sends a remapped order. The build command
                    # must accept that exact higher tier on its second pass.
                    emit("41 81 f8")
                    code.data.extend(pack("<I", tiers[higher]))
                    emit("75 01 c3")
                    emit("41 81 f8")
                    code.data.extend(pack("<I", template + 2 * higher))
                    emit("75 08 66 41 c7 04 24")
                    code.data.extend(pack("<H", tiers[higher]))
                    emit("c3")
                # The stock same-type flag permits a paid replacement even
                # at the same or a lower tier. Withhold it for this occupied
                # cultural building so normal terrain validation refuses it.
                emit("31 c0 c3")
                code.label(skip)
        # A cultural tool is also selectable directly. Never replace a
        # conventional market or post with a different footprint or style.
        # Leave ordinary overlays and other callers with their native result.
        for ordinary in range(template, template + 5, 2):
            emit("41 81 f9")
            code.data.extend(pack("<I", ordinary))
            code.branch("84", f"{label}-ordinary")
        emit("c3")
        code.label(f"{label}-ordinary")
        for source, upper in TRADE_UPGRADES.items():
            if FUNCTIONAL[source] != template:
                continue
            for candidate in (WORK_IDS[source], *upper):
                emit("41 81 f8")
                code.data.extend(pack("<I", candidate))
                emit("75 03 31 c0 c3")
        emit("c3")
    code.label("return")
    emit("c3")
    return code.close()
