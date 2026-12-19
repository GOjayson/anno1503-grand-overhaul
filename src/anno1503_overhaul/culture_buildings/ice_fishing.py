"""Player versions of the Inuit ice fishing ground and its two harvesters."""

from struct import pack, unpack_from

from .fountain import entry_fields, make_entry


ICE_FISH = b"EISFISCH\0UNUSED\0"
EMPTY = b"UNUSED\0UNUSED\0"
_HARVESTERS = {
    # Native land recipe, player price and infrastructure donor, output.
    3505: (b"STEINMETZ\0", 810, b"NAHRUNG"),
    3515: (b"PLANTAGE\0", 821, b"WALSPECK"),
}


def ice_entry(entries: dict[int, bytes], source: int, ident: int) -> bytes:
    """Keep local resource gathering, actor positions and both native models.

    The caller checks all original definition fingerprints, including the
    commercial fishing and whaling templates used for prices and unlocks.
    """
    if ident in entries or (source != 3506 and source not in _HARVESTERS):
        raise ValueError("Invalid Inuit ice fishing source or occupied definition")
    native = entry_fields(entries[source])
    head = bytearray(native[b"HEAD"])
    production = bytearray(native[b"PROD3"])
    if (len(head) != 56 or len(production) != 68 or head[12:16] != pack("<I", 0x80)
            or not native.get(b"ENTRANCE")):
        raise ValueError("Unexpected Inuit ice fishing layout")

    head[11] = 0  # No adjacent random variants.
    head[12:16] = pack("<I", 2)  # Ordinary player, no Inuit faction bit.
    head[19] = 0xff  # The entire chain must work on the same island.
    if source == 3506:
        if (head[:2] != b"\x02\x02" or native[b"PRODTYPE"] != b"EISLOCH\0"
                or native[b"WARE"] not in (EMPTY, ICE_FISH) or native[b"ROHSTOFF"] != EMPTY
                or production[40] != 0):
            raise ValueError("Unexpected Inuit ice fishing ground")
        # A local resource with no resident worker. The original Classic
        # definition omits the output both of its harvesters already request.
        head[2:11] = pack("<2xBB2xHB", 2, 1, 40, 0)
        head[18] = 6
        head[28:30] = pack("<H", 0x84)  # Level ground instead of ice terrain.
        return make_entry(entries[source], ident, {b"HEAD": bytes(head), b"WARE": ICE_FISH})

    kind, donor, output = _HARVESTERS[source]
    player = entry_fields(entries[donor])
    # Figure 393 gathers from an adjacent deposit on foot (STEINMETZ
    # route). The player boats need open water and cannot use an ice hole.
    if (head[:2] != b"\x03\x03" or native[b"PRODTYPE"] != kind
            or native[b"ROHSTOFF"] != ICE_FISH or native[b"WARE"].split(b"\0")[0] != output
            or production[40] != 1 or unpack_from("<H", production, 50)[0] != 393
            or player[b"WARE"].split(b"\0")[0] != output):
        raise ValueError("Unexpected Inuit harvester or player output")
    head[2:11] = player[b"HEAD"][2:11]
    head[18] = player[b"HEAD"][18]
    production[:8] = player[b"PROD3"][:8]  # Upkeep and storage, keep the on-foot work cycle.
    if source == 3505 and b"NAHRUNG" in entry_fields(entries[809])[b"WARE"].split(b"\0"):
        # Stock already indexes five food producers. Match the other fishery variants.
        head[12] &= ~2
    return make_entry(entries[source], ident, {
        b"HEAD": bytes(head), b"PROD3": bytes(production),
        b"INFRAMIN": player[b"INFRAMIN"], b"WARE": player[b"WARE"],
    })
