"""Explicit placement choices alongside the normal randomized house buttons."""

from .fountain import _entry_id, entry_fields, make_entry


# The regular button draws A or B, while base + 1 already chooses B reliably.
# Clone A with a zero selector byte. Every new Pioneer ID stays inside the
# original tier's 20-ID range so its upgrade still resolves to base + 20.
# Released ornaments occupy most of the Native American and Polynesian slots.
# Their Aristocrats have no promotions or demotions and use isolated groups.
FIXED_IDS = {
    1620: 1622, 1700: 1702,
    1760: 1762, 1840: 1842,
    840: 842, 920: 922,
    1040: 1042, 1120: 1122,
    1880: 1882, 1960: 1962,
    1980: 1982, 2060: 2062,
    2080: 2082, 2160: 2162,
    2300: 2307, 2380: 960,
    2400: 2405, 2480: 1160,
    2580: 2582, 2660: 2662,
}
BASE_IDS = {ident: base for base, ident in FIXED_IDS.items()}


def fixed_house(primary_entry: bytes) -> bytes:
    """Keep the original materials, unlock, appearance, plot and entrances."""
    base = _entry_id(primary_entry)
    fields = entry_fields(primary_entry)
    head = bytearray(fields[b"HEAD"])
    if (base not in FIXED_IDS or fields[b"PRODTYPE"] not in (b"PIONIER\0", b"ARISTOKRATEN\0")
            or len(head) != 56 or head[11] != 0x42):
        raise ValueError(f"Expected a randomized cultural house at {base}")
    head[11] = 0
    return make_entry(primary_entry, FIXED_IDS[base], {b"HEAD": bytes(head)})
