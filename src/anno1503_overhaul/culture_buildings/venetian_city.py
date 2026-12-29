"""Single-source functional menu for the live Venetian city."""

from dataclasses import replace

from . import quay
from .full_cultures import _labels

# These still exist in the game and still need titles. 1621/22 and 1627/28
# were the four 2x2 models padded out to 3x3. The landing was Warehouse III
# with the fishing hut's exterior. None needs a second construction button.
LEGACY_ONLY = frozenset((1621, 1622, 1627, 1628, quay.FERRY))

HOMES = _labels("Homes|Wohnhäuser|Woningen|Habitations|Abitazioni|Viviendas")
PUBLIC = _labels("Public buildings|Öffentliche Gebäude|Openbare gebouwen|Bâtiments publics|Edifici pubblici|Edificios públicos")
TRADE = _labels("Production and trade|Produktion und Handel|Productie en handel|"
                "Production et commerce|Produzione e commercio|Producción y comercio")
HARBOUR = _labels("Harbour buildings|Hafengebäude|Havengebouwen|Bâtiments portuaires|Edifici portuali|Edificios portuarios")
ROADS = _labels("Roads and bridges|Straßen und Brücken|Wegen en bruggen|Routes et ponts|Strade e ponti|Caminos y puentes")


def pages(category, cells):
    """Partition all selectable actions, including the native tier shortcuts."""
    from .compact_houses import CHOICES
    from .construction_labels import choice_cells, trade_cells
    from .culture_menu import CULTURE_IDS, GRID_SLOTS, ICONS, _Cell

    if category.key != "VENETIAN":
        raise ValueError("The city layout requires Venice.")
    actions = (*cells, *choice_cells(category), *trade_cells(category))
    remaining = {cell.ident: cell for cell in actions}
    if len(remaining) != len(actions) or not LEGACY_ONLY <= remaining.keys():
        raise ValueError("Duplicate or incomplete Venetian city catalog.")
    groups = (
        ("H", HOMES, "HOME", (1620, *CHOICES, 1623, 1624, 1625, 1626, 1700, 1702, 1701)),
        ("C", PUBLIC, "CIVIC", (2749, 2764, 2753, 2762, quay.TERRACE, 2748)),
        ("T", TRADE, "SHOP", (2741, 1458, 1459, 2770, 1474, 2771, 1221, 1222, 1223, 1224, 1225)),
        ("P", HARBOUR, "PORT", (2805, 1470, 1471, 2769, 1475)),
        ("W", quay.WATER_MENU, "QUAY", (
            quay.NARROW, quay.SMALL, quay.MEDIUM, quay.SURVEY, quay.LARGE, quay.SQUARE,
            quay.DRAW, quay.L_CLOCKWISE, quay.L_ALTERNATE, quay.CANAL, quay.RESTYLE,
            quay.BERTH, quay.TRIM)),
        ("R", ROADS, "ROADS", (quay.QUAY, *quay.STREET_IDS,
                               quay.AUTO_RAISED, quay.AUTO_LOW, quay.REMOVE_BRIDGE)),
    )
    badges = {1620: "random", 1700: "random", **{i: "2X2" for i in CHOICES},
              **{i: "3X3" for i in (1623, 1624, 1625, 1626)}}
    links, children = [], {}
    for nav, (key, labels, marker, ids) in zip(CULTURE_IDS, groups):
        if len(ids) >= GRID_SLOTS or len(set(ids)) != len(ids) or not set(ids) <= remaining.keys():
            raise ValueError(f"Invalid, repeated or missing action on Venetian page {key}")
        links.append(_Cell(nav, labels, ICONS["industry"], marker))
        choices = []
        for ident in ids:
            cell = remaining.pop(ident)
            choices.append(replace(cell, badge=badges.get(ident, cell.badge)))
        children[nav] = key, choices
    if remaining.keys() != LEGACY_ONLY:
        raise ValueError(f"Unassigned Venetian buildings: {remaining.keys() ^ LEGACY_ONLY}")
    return links, children
