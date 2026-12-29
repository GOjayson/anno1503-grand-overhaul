"""Venetian waterfront tools, building shortcuts and player services."""

from .canal_houses import DISTRICT_HOUSES, house_choices
from .fountain import entry_fields, make_entry, read_entries
from .full_cultures import OBJECT_IDS, WORK_IDS, _labels
from .functional import _player_facade
from .quay import (AUTO_LOW, AUTO_RAISED, BERTH, DISTRICT_TOOLS, FERRY,
                   L_ALTERNATE, L_CLOCKWISE, REMOVE_BRIDGE, RESTYLE, TERRACE)


ARCHITECTURE = _labels("Canal district|Kanalviertel|Grachtenbuurt|Quartier du canal|Quartiere dei canali|Barrio del canal")
HARBOUR = _labels("Harbour and trade|Hafen und Handel|Haven en handel|Port et commerce|Porto e commercio|Puerto y comercio")

SECTION_HINT = _labels(
    "Mark wall ends or click paving twice|Mauerenden oder zweimal Pflaster wählen|"
    "Markeer muur of klik tweemaal op tegel|Deux bouts du mur ou deux fois la dalle|"
    "Estremi del muro o due volte la pietra|Extremos del muro o dos veces la losa")


# The selection model stays a neutral paving stone. The icon can use a
# different native model for each action without affecting the cursor.
_WIDTH = _labels(
    "Rotate for width 1-4|Drehen für Breite 1-4|Draai voor breedte 1-4|"
    "Tourner pour la largeur 1-4|Ruota per larghezza 1-4|Gira para ancho 1-4")
_BANKS = _labels(
    "Mark opposite banks|Beide Ufer markieren|Markeer beide oevers|"
    "Marquer les deux rives|Segna le due rive|Marca ambas orillas")
_TOOLS = {
    L_CLOCKWISE: (3965, "elbow_x", _labels(
        "L-quay · Horizontal first|L-Kai · Erst waagerecht|L-kade · Eerst horizontaal|"
        "Quai en L · Horizontal d'abord|Riva a L · Prima orizzontale|Muelle en L · Horizontal"), _WIDTH),
    L_ALTERNATE: (3965, "elbow_y", _labels(
        "L-quay · Vertical first|L-Kai · Erst senkrecht|L-kade · Eerst verticaal|"
        "Quai en L · Vertical d'abord|Riva a L · Prima verticale|Muelle en L · Vertical"), _WIDTH),
    AUTO_RAISED: (3991, "raised", _labels(
        "Auto raised bridge|Hohe Brücke automatisch|Hoge brug automatisch|"
        "Pont surélevé automatique|Ponte alto automatico|Puente alto automático"), _BANKS),
    AUTO_LOW: (3998, "low", _labels(
        "Auto low bridge|Flache Brücke automatisch|Lage brug automatisch|"
        "Pont bas automatique|Ponte basso automatico|Puente bajo automático"), _BANKS),
    REMOVE_BRIDGE: (3991, "remove", _labels(
        "Remove bridge|Brücke abreißen|Brug verwijderen|Démolir le pont|Demolisci ponte|Demoler puente"), _BANKS),
    RESTYLE: (3975, "brick", _labels(
        "Restyle quay wall|Kaimauer gestalten|Kademuur aanpassen|Changer le mur du quai|"
        "Cambia muro di riva|Cambiar muro del muelle"), _labels(
        "Click the same paving tile twice|Zweimal auf denselben Pflasterstein klicken|"
        "Klik tweemaal op dezelfde tegel|Cliquer deux fois sur la même dalle|"
        "Clicca due volte sulla stessa pietra|Pulsa dos veces en la misma baldosa")),
    BERTH: (3988, "anchor", _labels(
        "Open or close berth|Liegeplatz öffnen/schließen|Aanlegplaats openen/sluiten|"
        "Ouvrir ou fermer le quai|Apri o chiudi ormeggio|Abrir o cerrar atraque"), _labels(
        "Mark both ends of a straight wall|Beide Enden einer geraden Mauer wählen|"
        "Markeer twee einden van een rechte muur|Marquer les deux bouts du mur droit|"
        "Segna i due capi del muro diritto|Marca los extremos de un muro recto")),
}

# Keep the cargo landing at the last warehouse level. The ordinary trade
# posts keep their own three-stage promotion graph.
_WAREHOUSE = _labels("Warehouse III|Kontor III|Pakhuis III|Comptoir III|Emporio III|Almacén III")
_JOBS = {
    FERRY: (1306, 3978, (4, 4), b"KONTOR", "anchor", _labels(
        "Cargo ferry landing|Frachtanleger|Vrachtveersteiger|Quai de fret|Scalo merci|Muelle de carga"), _WAREHOUSE),
    TERRACE: (1335, 3969, (4, 3), b"WIRT", "cup", _labels(
        "Terrace tavern|Terrassenschenke|Terrasherberg|Taverne avec terrasse|Taverna con terrazza|Taberna con terraza"), None),
}
BADGES = {ident: data[1] for ident, data in _TOOLS.items()} | {ident: data[4] for ident, data in _JOBS.items()}
PLOTS = {ident: data[2] for ident, data in _JOBS.items()}


def district_choices(*, frontages=False):
    from .construction_labels import _requirement
    from .culture_menu import CultureBuilding

    choices = []
    for ident in DISTRICT_TOOLS:
        source, _, names, hint = _TOOLS[ident]
        if frontages and ident == RESTYLE:
            hint = SECTION_HINT
        tips = {lang: f"{title} · {hint[lang]}" for lang, title in names.items()}
        choices.append(CultureBuilding(ident, names, "industry", art_source=source, tooltips=tips))
    choices.extend(house_choices(district_only=True))
    for ident, (recipe, source, (w, h), _, _, names, role) in _JOBS.items():
        tips = {lang: " · ".join(filter(None, (title, role[lang] if role else "", f"{w}x{h}",
                                              _requirement(recipe, lang))))
                for lang, title in names.items()}
        choices.append(CultureBuilding(ident, names, "industry", art_source=source, tooltips=tips))
    return tuple(choices)


def district_entries(path):
    """Keep the original business, cost, terrain checks, unlocks and dock geometry."""
    entries = read_entries(path)
    if entries.keys() & _JOBS.keys():
        raise ValueError("A Venetian harbour service ID is already in use.")
    for ident, (recipe, source, size, kind, *_) in _JOBS.items():
        template = entries[recipe]
        stock, art = entry_fields(template), entry_fields(entries[source])
        if (stock[b"PRODTYPE"] != kind + b"\0" or stock[b"HEAD"][:2] != bytes(size)
                or stock[b"HEAD"][11] or not stock[b"HEAD"][12] & 2
                or any(n > m for n, m in zip(art[b"HEAD"][:2], size))):
            raise ValueError(f"Unexpected Venetian service template for {ident}")
        if kind == b"KONTOR":
            # The stock flag sockets would float above the cargo landing.
            if stock[b"HEAD"][42:44] != bytes(2):
                raise ValueError("The harbour stop must be a terminal warehouse.")
            model, palette = art[b"HAEUSER"], art[b"COLORS"]
        else:
            model, palette = _player_facade(stock, art, source)
        yield make_entry(template, ident, {b"HAEUSER": model, b"COLORS": palette})


def pages(category):
    """Share existing definitions and build orders across the regular and waterfront pages."""
    from .construction_labels import choice_cells, describe, job_badge, trade_cells
    from .culture_menu import ICONS, _Cell

    cells = {item.ident: _Cell(item.ident, describe(item), ICONS[item.icon], badge=job_badge(item))
             for item in (*category.buildings, *category.functional)}
    cells.update((item.ident, item) for item in (*choice_cells(category), *trade_cells(category)))
    # Real houses keep their 3x3 upgrade plot. The 2x2 alternatives are
    # the existing clearly labelled decorations. All views share save IDs.
    architecture = (
        1623, 1624, *DISTRICT_HOUSES, 1622, 1621, TERRACE, 1482,
        *(OBJECT_IDS[i] for i in (3964, 3965, 3967, 3968, 3985, 3986, 3987, 3963, 3970)),
        WORK_IDS[3971], *(OBJECT_IDS[i] for i in (3951, 3952, 3954, 3972)),
    )
    harbour = (
        WORK_IDS[3989], WORK_IDS[3950], WORK_IDS[3978], FERRY,
        1470, 1471, 1458, 1459, WORK_IDS[3959], WORK_IDS[3980], 1483, 1484,
        *(OBJECT_IDS[i] for i in (3974, 3975, 3976, 3981, 3983, 3984, 3988, 3994, 3995, 3996)),
    )
    return (("A", ARCHITECTURE, "AREA", tuple(cells[i] for i in architecture)),
            ("P", HARBOUR, "PORT", tuple(cells[i] for i in harbour)))
