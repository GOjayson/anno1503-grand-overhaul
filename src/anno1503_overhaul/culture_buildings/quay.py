"""Opt-in single-player quay and foundation plans for test copies."""

from dataclasses import replace
from struct import pack

from .fountain import _chunk, entry_fields, make_entry, read_entries
from .full_cultures import _labels, _ornament, categories, save_targets
from .canal_houses import DISTRICT_HOUSES, HOUSES
from .waterfront_set import IDS as STREET_IDS, OLD_IDS as OLD_STREET_IDS

QUAY = 1477
PAID_SURVEY = 1478  # Already paid in earlier saves. Never offer it for new work.
SURVEY = 1479
SMALL = 1480
LARGE = 1481
NARROW = 1487
MEDIUM = 1488
SQUARE = 1489
TRIM = 1491
DRAW = 1492
CANAL = 1493
CANAL_IDS = (DRAW, CANAL)
CORNER_TOOLS = (TRIM, *CANAL_IDS)
L_CLOCKWISE, L_ALTERNATE = 1494, 1495
AUTO_RAISED, AUTO_LOW, REMOVE_BRIDGE = 1496, 1497, 1498
RESTYLE, BERTH = 1499, 1500
DISTRICT_TOOLS = (L_CLOCKWISE, L_ALTERNATE, AUTO_RAISED, AUTO_LOW, REMOVE_BRIDGE, RESTYLE, BERTH)
FERRY, TERRACE = 1353, 1354
DISTRICT_IDS = (*DISTRICT_TOOLS, *DISTRICT_HOUSES, FERRY, TERRACE)
TRIM_ART = 3965  # A single flush paving stone for the corner cursor.
ART = 3996
SITE = 3989
IDS = (QUAY, PAID_SURVEY, SURVEY)
OLD_SET_IDS = (SMALL, LARGE, *OLD_STREET_IDS, *HOUSES)
NEW_PLANS = (NARROW, MEDIUM, SQUARE)
SET_IDS = (SMALL, LARGE, *NEW_PLANS, *STREET_IDS, *HOUSES)
WATER_MENU = _labels("Quays and canals|Kais und Kanäle|Kades en kanalen|Quais et canaux|Rive e canali|Muelles y canales")
PRICE = (200, 3, 2, 1)  # coins, bricks, wood, tools per tile

QUAY_NAMES = _labels("Venetian foot quay|Venezianischer Fußgängerkai|Venetiaanse wandelkade|Quai piéton vénitien|Riva pedonale veneziana|Muelle peatonal veneciano")
SITE_NAMES = _labels("Quay plan|Kaiplan|Kadeplan|Plan de quai|Piano banchina|Plano de muelle")
BRIDGE = _labels("Stone bridge research|Steinbrücke erforschen|Onderzoek stenen brug|Rechercher le pont en pierre|Ricerca ponte in pietra|Investigar puente de piedra")
TRIM_NAMES = _labels("Remove quay|Kai abreißen|Kade verwijderen|Démolir le quai|Demolisci banchina|Demoler muelle")
_TRIM_HELP = _labels(
    "Mark two corners · No refund|Zwei Ecken markieren · Keine Erstattung|"
    "Markeer twee hoeken · Geen teruggave|Marquer deux coins · Sans remboursement|"
    "Segna due angoli · Nessun rimborso|Marca dos esquinas · Sin reembolso")
DRAW_NAMES = _labels("Custom quay|Kai nach Maß|Kade op maat|Quai sur mesure|Banchina su misura|Muelle a medida")
_DRAW_HELP = _labels(
    "Mark two corners · Pay only for new tiles|Zwei Ecken markieren · Nur neue Felder bezahlen|"
    "Markeer twee hoeken · Betaal alleen voor nieuwe vakken|Marquer deux coins · Payer les nouvelles cases|"
    "Segna due angoli · Paga solo le nuove caselle|Marca dos esquinas · Paga solo las casillas nuevas")
CANAL_NAMES = _labels("Dig canal|Kanal ausheben|Kanaal graven|Creuser un canal|Scava canale|Excavar canal")
_CANAL_HELP = _labels(
    "Mark two corners · Dredging fee per tile|Zwei Ecken markieren · Baggerkosten pro Feld|"
    "Markeer twee hoeken · Baggerkosten per vak|Marquer deux coins · Frais de dragage par case|"
    "Segna due angoli · Costo di scavo per casella|Marca dos esquinas · Coste de dragado por casilla")
PLAN_SIZES = {SMALL: (2, 2), SURVEY: (4, 4), LARGE: (4, 8),
              NARROW: (1, 2), MEDIUM: (2, 4), SQUARE: (8, 8)}
_INSTANT = _labels("Instant|Sofort|Direct|Immédiat|Subito|Directo")
_ISLAND_COSTS = _labels(
    "Shore {} coins · Offshore {} (x1.5)|Ufer {} Münzen · Auf See {} (x1,5)|"
    "Kust {} munten · Op zee {} (x1,5)|Côte {} pièces · En mer {} (x1,5)|"
    "Costa {} monete · Al largo {} (x1,5)|Costa {} monedas · En el mar {} (x1,5)")
_MATERIALS = _labels(
    "{} bricks {} wood {} tools|{} Ziegel {} Holz {} Werkzeug|"
    "{} steen {} hout {} gereedschap|{} briques {} bois {} outils|"
    "{} mattoni {} legno {} attrezzi|{} ladrillos {} madera {} útiles")


def _instructions(ident, live, *, islands=False):
    width, height = PLAN_SIZES[ident]
    if islands:
        from .quay_prices import price
        shore = price(width * height)[0]
        sea = price(width * height, offshore=True)[0]
        return {lang: label.format(shore, sea) for lang, label in _ISLAND_COSTS.items()}
    coins, *goods = (n * width * height for n in PRICE)
    labels = {}
    for lang, template in _MATERIALS.items():
        action = _INSTANT[lang] if live else ("F10+F9" if lang == "es" else "F10 + F9")
        price = f"{coins} · {template.format(*goods)}"
        # Preserve room for the footprint in the 72-byte tooltip, including
        # the 8x8 plan's five-digit price and three-digit materials.
        text = f"{action} · {price}"
        labels[lang] = price if len(f"{SITE_NAMES[lang]} · {text} {width}x{height}") > 72 else text
    return labels


COMMISSION = _instructions(SURVEY, False)


def water_categories(*, live=False, blocks=False, legacy_spans=False, legacy_blocks=False,
                     islands=False, trim=None, canals=False, districts=False, city=False, frontages=False):
    from .culture_menu import CultureBuilding

    venice, *rest = categories()
    if venice.key != "VENETIAN" or set(IDS) & save_targets().keys():
        raise ValueError("Venetian prototype menu conflict")
    if islands and (not live or not blocks or legacy_blocks or legacy_spans):
        raise ValueError("Offshore quays require the current live construction set.")
    if trim is None:
        trim = islands
    if trim and (not islands or TRIM in save_targets()):
        raise ValueError("Quay removal requires a dedicated tool in the live island set.")
    if canals and (not trim or set(CANAL_IDS).intersection(save_targets())):
        raise ValueError("Custom quays and canals require free tool IDs and live quay removal.")
    if frontages and not city:
        raise ValueError("Venetian frontages require the live city menu.")
    if city and not districts:
        raise ValueError("The Venetian city requires the district build.")
    if districts and (not canals or set(DISTRICT_IDS).intersection(save_targets())):
        raise ValueError("Waterfront districts require free IDs and the live canal tools.")

    def choice(ident, names, source, instruction):
        labels = {lang: f"{title} · {instruction[lang]}" for lang, title in names.items()}
        legacy = (PAID_SURVEY,) if ident == SURVEY else ()
        return CultureBuilding(ident, names, "industry", legacy, art_source=source, tooltips=labels)

    quay = choice(QUAY, QUAY_NAMES, ART, BRIDGE)
    instructions = _instructions(SURVEY, True, islands=islands) if live else COMMISSION
    standard = choice(SURVEY, SITE_NAMES, SITE, instructions)
    extras = (quay, standard)
    if blocks:
        from .canal_houses import house_choices
        from .waterfront_set import waterfront_choices
        if not live or set(OLD_SET_IDS if legacy_blocks else SET_IDS).intersection(save_targets()):
            raise ValueError("The Venetian set requires an immediate construction copy with unused IDs.")

        def block(ident):
            size = "x".join(map(str, PLAN_SIZES[ident]))
            names = {lang: f"{title} {size}" for lang, title in SITE_NAMES.items()}
            instruction = _instructions(ident, live, islands=islands)
            return replace(choice(ident, SITE_NAMES, SITE, instruction), labels=names)

        streets = waterfront_choices(legacy_spans=legacy_spans, legacy_blocks=legacy_blocks)
        extras = (block(SMALL), standard, block(LARGE), quay, *streets, *house_choices())
        if not legacy_blocks:
            extras += tuple(block(ident) for ident in NEW_PLANS)
        if trim:
            extras += (choice(TRIM, TRIM_NAMES, TRIM_ART, _TRIM_HELP),)
        if canals:
            extras += (choice(DRAW, DRAW_NAMES, TRIM_ART, _DRAW_HELP),
                       choice(CANAL, CANAL_NAMES, TRIM_ART, _CANAL_HELP))
        if districts:
            from .district_catalog import district_choices
            extras += district_choices(frontages=frontages)
        if city:
            from .compact_houses import choices
            extras += choices()
    if frontages:
        from .waterfront_facades import choices as facade_choices
        venice = replace(venice, buildings=venice.buildings + facade_choices())
    return (replace(venice, functional=venice.functional + extras, city=city), *rest)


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
    from .survey_model import survey_model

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

    # Borrow the footprint, then replace the visible model. The survey is
    # one 4×4 ornament with no warehouse inventory, workers or extra charge.
    office = _ornament(entries[2564], entries[SITE], SURVEY)
    head = bytearray(entry_fields(office)[b"HEAD"])
    if head[:2] != bytes((4, 4)):
        raise ValueError("Unexpected survey footprint")
    _cost(head, 0)  # Plans are free to position. Charge only a valid finished deck.
    solid = pack("<I", 0xfff) * 12
    quay = _research(quay, bridge)
    survey = make_entry(office, SURVEY, {
        b"HEAD": bytes(head), b"WALKMASK": solid, b"SHOTMASK": solid, b"OWNMASK": bytes(48),
        **survey_model(path),
    })
    survey = _research(survey, bridge)
    _cost(head, 16)
    paid = make_entry(survey, PAID_SURVEY, {b"HEAD": bytes(head)})
    return quay, paid, survey
