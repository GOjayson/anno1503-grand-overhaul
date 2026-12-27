"""Specialist stalls with cultural artwork and the player's retail recipes."""

from struct import iter_unpack, pack


# Persistent bases, one per existing cultural food stall. Never derive them
# from catalogue order: reordering the menu must not change saved inventories.
STALL_BASES = {
    3980: 1221, 3311: 1226, 3006: 1231, 3009: 1236, 3105: 1241, 3210: 1246,
    3406: 1251, 3511: 1256, 3600: 1261, 3709: 1266, 3856: 1271,
}
STALL_RECIPES = (1314, 1313, 1315, 1317, 1318)
SPECIALIST_JOBS = {
    base + offset: (source, recipe)
    for source, base in STALL_BASES.items()
    for offset, recipe in enumerate(STALL_RECIPES)
}

# Each specialist retains the supply, stock, price, population requirement
# and customer slots of its actual player stall. Only the appearance varies.
STALL_TITLES = {
    1314: "Textile merchant|Textilhändler|Textielhandelaar|Marchand de tissus|Mercante di tessuti|Mercader de telas",
    1313: "Luxury merchant|Luxuswarenhändler|Luxehandelaar|Marchand de luxe|Mercante di lusso|Mercader de lujo",
    1315: "Spice merchant|Gewürzhändler|Specerijenhandelaar|Marchand d'épices|Mercante di spezie|Mercader de especias",
    1317: "Lamp oil merchant|Lampenölhändler|Lampoliehandelaar|Marchand d'huile de lampe|Mercante d'olio per lampade|Mercader de aceite",
    1318: "Clothing merchant|Kleiderhändler|Kledinghandelaar|Marchand de vêtements|Mercante di abiti|Mercader de ropa",
}
# Stalls accept finished consumer goods (WARE_BEDARF). In Dutch, for
# example, Zijde is the woven cloth and Natuurzijde is the farm output.
STALL_GOODS = {
    1314: "cloth and leather|Stoffe und Leder|stof en leer|tissus et cuir|tessuti e cuoio|telas y cuero",
    1313: "jewellery|Schmuck|sieraden|bijoux|gioielli|joyas",
    1315: "spices and tobacco products|Gewürze und Tabakwaren|specerijen en tabaksproducten|épices et produits du tabac|spezie e prodotti del tabacco|especias y productos del tabaco",
    1317: "lamp oil|Lampenöl|lampolie|huile de lampe|olio per lampade|aceite de lámpara",
    1318: "clothing and silk cloth|Kleidung und Seidenstoffe|kleding en zijde|vêtements et tissu de soie|abiti e tessuto di seta|ropa y tela de seda",
}


def stall_labels(source, recipe):
    """Keep both Moorish designs identifiable while listing the wares in the menu."""
    from .full_cultures import ASSETS, _labels

    titles = _labels(STALL_TITLES[recipe])
    model = _labels(ASSETS[source])
    goods = _labels(STALL_GOODS[recipe])
    if source in (3006, 3009):
        suffix = " I" if source == 3006 else " II"
        titles = {lang: title + suffix for lang, title in titles.items()}
    return titles, {lang: f"{label} ({goods[lang]})" for lang, label in model.items()}


def stall_footprint(head: bytearray, stock: dict, art: dict) -> dict:
    """Move each of the stock stall's two to four entrances to its new edge."""
    width, height = art[b"HEAD"][:2]
    if (head[:2] != b"\x01\x01" or width != height or width not in (2, 3)
            or stock[b"PRODTYPE"] != b"MARKTSTAND\0"):
        raise ValueError("Unexpected specialist stall footprint")
    # Stock entrance positions are fractional tiles in customer order.
    # The road positions instead use thirds of a tile, sorted by location.
    # Preserve both orders, and the original direction of every opening.
    marker = b"CONPO2"
    prefix, found, data = stock[b"OBJECTPOS"].rpartition(marker)
    count = len(stock[b"ENTRANCE"]) // 8
    if (not found or count not in (2, 3, 4) or len(stock[b"ENTRANCE"]) != count * 8
            or len(data) != 2 + count * 3 or data[:2] != pack("<H", count * 3)):
        raise ValueError("Unexpected specialist stall connections")
    middle = (width - 1) // 2
    edge = width * 3 - 1
    coordinates = (0, 3 * middle + 1, edge)
    directions = {(0, 1): 0, (1, 2): 1, (2, 1): 2, (1, 0): 3}
    entrances = [(round(3 * x - .5), round(3 * y - .5))
                 for x, y in iter_unpack("<ff", stock[b"ENTRANCE"])]
    connections = tuple(iter_unpack("<BBB", data[2:]))
    if (len(set(entrances)) != count or set(entrances) != {(x, y) for x, y, _ in connections}
            or any(directions.get((x, y)) != d or head[35 - d] != 1 for x, y, d in connections)):
        raise ValueError("Specialist stall entrances do not match its road connections")
    head[:2] = bytes((width, height))
    head[20:24] = art[b"HEAD"][20:24]
    head[32:36] = bytes(mask << middle for mask in head[32:36])
    rows = [(1 << (3 * width)) - 1] * (3 * height)
    for x, y in entrances:
        rows[coordinates[y]] &= ~(1 << coordinates[x])
    mask = b"".join(pack("<I", row) for row in rows)
    points = b"".join(pack("<ff", (coordinates[x] + .5) / 3, (coordinates[y] + .5) / 3)
                      for x, y in entrances)
    roads = b"".join(bytes((coordinates[x], coordinates[y], d)) for x, y, d in connections)
    return {b"WALKMASK": mask, b"SHOTMASK": mask, b"OWNMASK": bytes(len(mask)),
            b"ENTRANCE": points, b"OBJECTPOS": prefix + marker + data[:2] + roads}
