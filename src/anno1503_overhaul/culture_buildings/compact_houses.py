"""A separate Venetian 2×2 residence series, through Merchant.

The simulation rounds the current ID down to a twenty-entry group before
changing tiers. Reusing the 1620 series would enlarge an occupied house.
Keep that entire series unchanged, including old fixed façade choices.
"""

from struct import pack

from .fountain import entry_fields, make_entry, read_entries
from .full_cultures import _labels
from .plots import fire_positions
from .residence import APPEARANCE_FIELDS, TIER_SOURCES


CHOICES = {601: 3951, 602: 3952, 603: 3954, 604: 3972}
_SPRITES = {3951: b"VeWohnen01", 3952: b"VeWohnen02",
            3954: b"VeWohnen04", 3972: b"VeWohnturm01"}
# 600 and 601 form the Pioneer pair chosen on a demotion. Both following
# promotion and demotion use adjacent appearances within the target tier.
_MODELS = {600: 3952, **CHOICES, 620: 3951, 621: 3954,
           640: 3972, 641: 3952, 660: 3954, 661: 3951}
IDS = tuple(_MODELS)
_NAMES = {
    601: "Small town house|Kleines Stadthaus|Klein stadshuis|Petite maison de ville|Casetta di città|Casita urbana",
    602: "Canal cottage|Kanalhäuschen|Grachtenhuisje|Maisonnette du canal|Casetta sul canale|Casita del canal",
    603: "Quayside cottage|Kaihäuschen|Kadehuisje|Maisonnette du quai|Casetta sulla riva|Casita del muelle",
    604: "Small tower house|Kleines Turmhaus|Klein torenhuis|Petite maison-tour|Casa torre piccola|Casa torre pequeña",
}
_TIERS = (
    "Venice · Pioneer|Venedig · Pionier|Venetië · Pionier|Venise · Pionnier|Venezia · Pioniere|Venecia · Pionero",
    "Venice · Settler|Venedig · Siedler|Venetië · Kolonist|Venise · Colon|Venezia · Colono|Venecia · Colono",
    "Venice · Citizen|Venedig · Bürger|Venetië · Burger|Venise · Citoyen|Venezia · Cittadino|Venecia · Ciudadano",
    "Venice · Merchant|Venedig · Kaufmann|Venetië · Koopman|Venise · Marchand|Venezia · Mercante|Venecia · Mercader",
)
_GROWTH = _labels("Pioneer to Merchant|Pionier bis Kaufmann|Pionier tot koopman|"
                  "De pionnier à marchand|Da pioniere a mercante|De pionero a mercader")


def labels():
    """Selection-panel labels for the seven definitions without buttons."""
    return {i: _labels(_TIERS[(i-600)//20]) for i in IDS if i not in CHOICES}


def choices():
    from .culture_menu import CultureBuilding

    hidden = tuple(labels())
    buildings = []
    for ident, art in CHOICES.items():
        names = _labels(_NAMES[ident])
        hints = {lang: f"{name} · 2x2 · {_GROWTH[lang]}" for lang, name in names.items()}
        buildings.append(CultureBuilding(ident, names, "compact", hidden, art_source=art, tooltips=hints))
        hidden = ()  # Register shared tier IDs only once.
    return tuple(buildings)


def _geometry(catalogue):
    """Connect all eight street-facing tiles to the four native doors."""
    ring = entry_fields(catalogue[3601])
    entrances = entry_fields(catalogue[2555])[b"ENTRANCE"]
    # The 3601 residence has an open walking ring around a 4×4 subcell
    # core. The 2555 doors each sit on a different outer edge. Its older
    # Classic archive lacks road connections, so supply our own on all sides.
    mask = pack("<6I", 0, 30, 30, 30, 30, 0)
    doors = ((0, 4), (1, 0), (5, 1), (4, 5))
    expected = b"".join(pack("<ff", (x+.5)/3, (y+.5)/3) for x, y in doors)
    if (ring[b"PRODTYPE"] != b"PIONIER\0" or ring[b"HEAD"][:2] != b"\2\2"
            or ring[b"HEAD"][32:36] != b"\3"*4 or ring[b"WALKMASK"] != mask
            or ring[b"SHOTMASK"] != mask or ring[b"OWNMASK"] != bytes(24)
            or entrances != expected):
        raise ValueError("Unexpected compact residence mask or entrances.")
    exits = bytes((1, 0, 3, 4, 0, 3, 0, 1, 0, 0, 4, 0,
                   1, 5, 1, 4, 5, 1, 5, 1, 2, 5, 4, 2))
    geometry = {key: ring[key] for key in (b"WALKMASK", b"SHOTMASK", b"OWNMASK")}
    geometry[b"ENTRANCE"] = entrances
    return geometry, b"CONPO2" + pack("<H", len(exits)) + exits


def entries(path):
    """Build only new IDs. Keep player needs, materials and tier rules."""
    catalogue = read_entries(path)
    if any(i in catalogue for i in range(600, 680)):
        raise ValueError("The compact residence tier groups are already occupied.")
    geometry, exits = _geometry(catalogue)
    for ident, source in _MODELS.items():
        tier, template, _ = TIER_SOURCES[(ident-600)//20]
        stock = entry_fields(catalogue[template])
        art = entry_fields(catalogue[source])
        if (stock[b"PRODTYPE"] != tier+b"\0" or stock[b"HEAD"][:2] != b"\4\4"
                or stock[b"HEAD"][8:10] != bytes(2) or art[b"PRODTYPE"] != b"PIONIER\0"
                or art[b"HEAD"][:2] != b"\2\2"
                or _SPRITES[source]+b"_01.tga" not in art[b"HAEUSER"]):
            raise ValueError(f"Unexpected compact house source for {ident}.")
        head = bytearray(stock[b"HEAD"])
        head[:2] = b"\2\2"
        head[8:10] = pack("<H", 25 if tier == b"PIONIER" else 0)
        head[11] = 0x42 if ident % 20 == 0 else 0
        head[32:36] = b"\3"*4
        fields = {key: art[key] for key in APPEARANCE_FIELDS}
        fields[b"HEAD"] = bytes(head)
        fields[b"OBJECTPOS"] = fire_positions(art, b"") + exits
        yield make_entry(catalogue[template], ident, fields | geometry)
