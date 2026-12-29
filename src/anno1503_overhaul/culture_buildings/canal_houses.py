"""Fixed waterfront facades on the normal Venetian Pioneer plot."""

from .fountain import _entry_id, entry_fields, make_entry, read_entries
from .full_cultures import _labels
from .plots import fire_positions
from .residence import APPEARANCE_FIELDS


# The engine promotes the entire 1620..1639 group to the 1640 tier.
# Leave the existing randomized pair (1620, 1621) and fixed 1622 intact.
HOUSES = {1623: 3953, 1624: 3979}
DISTRICT_HOUSES = {1625: 3969, 1626: 3960, 1627: 3954, 1628: 3972}
_NAMES = (
    "Canal house|Kanalhaus|Grachtenpand|Maison du canal|Casa sul canale|Casa del canal",
    "Quayside house|Kaihaus|Kadehuis|Maison du quai|Casa sulla riva|Casa del muelle",
)
_HINT = _labels("Rotate to face water|Zum Wasser drehen|Draai naar het water|Orienter vers l'eau|Ruota verso l'acqua|Girar hacia el agua")
_DISTRICT_NAMES = (
    "Terrace house|Terrassenhaus|Terraswoning|Maison à terrasse|Casa con terrazza|Casa con terraza",
    "Canal palazzo|Kanalpalast|Grachtenpaleis|Palais du canal|Palazzo sul canale|Palacio del canal",
    "Merchant's townhouse|Kaufmannshaus|Koopmanshuis|Maison de négociant|Casa del mercante|Casa del mercader",
    "Tower house|Turmhaus|Torenhuis|Maison-tour|Casa torre|Casa torre",
)


def house_choices(*, district_only=False):
    from .culture_menu import CultureBuilding

    models, names = (DISTRICT_HOUSES, _DISTRICT_NAMES) if district_only else (HOUSES, _NAMES)
    for (ident, art), name in zip(models.items(), names, strict=True):
        labels = _labels(name)
        tips = {lang: f"{title} · {_HINT[lang]}" for lang, title in labels.items()}
        yield CultureBuilding(ident, labels, "canal_house", art_source=art, tooltips=tips)


def house_entries(path, additions, *, districts=False):
    entries = read_entries(path)
    base, = (data for data in additions if _entry_id(data) == 1622)
    house = entry_fields(base)
    models = HOUSES | DISTRICT_HOUSES if districts else HOUSES
    if (models.keys() & entries.keys() or house[b"PRODTYPE"] != b"PIONIER\0"
            or house[b"HEAD"][:2] != b"\3\3" or house[b"HEAD"][11]):
        raise ValueError("Unexpected waterfront house template.")
    effects, marker, access = house[b"OBJECTPOS"].partition(b"CONPO2")
    for ident, art in models.items():
        donor = entry_fields(entries[art])
        # Retain the 3x3 player plot for all five tiers, including façades
        # with a smaller original sprite. The next tier must always fit.
        size = 2 if art in (3954, 3972) else 3
        if (donor[b"PRODTYPE"] != b"PIONIER\0" or donor[b"HEAD"][:2] != bytes((size, size))
                or not marker or not access):
            raise ValueError("Unexpected Venetian canal house art or road connection.")
        fields = {key: donor[key] for key in APPEARANCE_FIELDS}
        fields[b"OBJECTPOS"] = fire_positions(donor, effects) + marker + access
        yield make_entry(base, ident, fields)
