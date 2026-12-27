"""Opt-in single-player quay and paid reclamation survey for test copies."""

from dataclasses import replace
from struct import pack

from .fountain import _chunk, entry_fields, make_entry, read_entries
from .full_cultures import _labels, _ornament, categories, save_targets

QUAY = 1477
SURVEY = 1478
ART = 3996
SITE = 3989
IDS = (QUAY, SURVEY)
PRICE = (200, 3, 2, 1)  # coins, bricks, wood, tools per tile

QUAY_NAMES = _labels("Venetian foot quay|Venezianischer Fußgängerkai|Venetiaanse wandelkade|Quai piéton vénitien|Riva pedonale veneziana|Muelle peatonal veneciano")
SITE_NAMES = _labels("Foundation survey|Fundament abstecken|Fundering uitzetten|Tracé des fondations|Area di fondazione|Solar para cimientos")
BRIDGE = _labels("Stone bridge research|Steinbrücke erforschen|Onderzoek stenen brug|Rechercher le pont en pierre|Ricerca ponte in pietra|Investigar puente de piedra")
COMMISSION = _labels("Save and convert|Speichern und umwandeln|Opslaan en omzetten|Sauver et convertir|Salva e converti|Guardar y convertir")


def water_categories():
    from .culture_menu import CultureBuilding

    venice, *rest = categories()
    if venice.key != "VENETIAN" or set(IDS) & save_targets().keys():
        raise ValueError("Venetian prototype menu conflict")

    def choice(ident, names, source, instruction):
        labels = {lang: f"{title} · {instruction[lang]}" for lang, title in names.items()}
        return CultureBuilding(ident, names, "industry", art_source=source, tooltips=labels)

    extras = (choice(QUAY, QUAY_NAMES, ART, BRIDGE), choice(SURVEY, SITE_NAMES, SITE, COMMISSION))
    return (replace(venice, functional=venice.functional + extras), *rest)


def _cost(head, tiles):
    coins, bricks, wood, tools = PRICE
    head[2:12] = pack("<6BHBB", 0, tiles * bricks, tiles * wood, tiles * tools,
                      0, 0, tiles * coins, 0, 0)
    head[19] = 0xff
    head[28:30] = pack("<H", 0x4087)


def _research(entry, bridge):
    """Use the same native research check as the player's stone bridge."""
    fields = entry_fields(entry)
    if (b"FORSCHTYPE" in fields or bridge[b"FORSCHTYPE"] != b"STEIN_BRUECKE\0"
            or bridge[b"INFRAMIN"] != b"INFRA_STUFE_FORSCH\0"):
        raise ValueError("Unexpected bridge technology")
    body = bytearray(entry[16:24])
    for key, value in fields.items():
        if key == b"INFRAMIN":
            body += _chunk(key, bridge[key]) + _chunk(b"FORSCHTYPE", bridge[b"FORSCHTYPE"])
        else:
            body += _chunk(key, value)
    return _chunk(b"ENTRY", bytes(body))


def water_entries(path):
    entries = read_entries(path)
    pier, art, bridge = (entry_fields(entries[i]) for i in (2509, ART, 2516))
    if (set(IDS) & entries.keys() or pier[b"PRODTYPE"] != b"PIER\0"
            or pier[b"HEAD"][:2] != bytes((1, 1)) or art[b"HEAD"][:2] != bytes((1, 1))
            or pier[b"HEAD"][28:30] != pack("<H", 0x4087)
            or any(pier[key] != art[key] for key in
                   (b"PRODTYPE", b"PROD3", b"OWNMASK", b"WALKMASK", b"SHOTMASK"))):
        raise ValueError("Unsupported Venetian stone quay")
    head = bytearray(pier[b"HEAD"])
    _cost(head, 1)
    quay = make_entry(entries[2509], QUAY, {
        b"HEAD": bytes(head), b"HAEUSER": art[b"HAEUSER"], b"COLORS": art[b"COLORS"],
    })

    # The temporary survey office is a single 4x4 object without an inventory
    # or workers. The engine charges the materials once at placement.
    office = _ornament(entries[2564], entries[SITE], SURVEY)
    head = bytearray(entry_fields(office)[b"HEAD"])
    if head[:2] != bytes((4, 4)):
        raise ValueError("Unexpected survey office footprint")
    _cost(head, 16)
    solid = pack("<I", 0xfff) * 12
    survey = make_entry(office, SURVEY, {
        b"HEAD": bytes(head), b"WALKMASK": solid, b"SHOTMASK": solid, b"OWNMASK": bytes(48),
    })
    return _research(quay, bridge), _research(survey, bridge)
