"""Debit a validated foundation plan in the new save only."""

from hashlib import sha256
from struct import iter_unpack, pack_into, unpack_from

from .foundation import GOODS, _fields
from .quay import PRICE


def _located(data, offset):
    """Keep offsets, including extended headers, without re-encoding player data."""
    for tag, value in _fields(data, offset):
        offset += 10 if data[offset + 7] == 0xff else 8
        yield tag, (offset, value)
        offset += len(value)


def _required(fields, tag):
    values = [value for key, value in fields if key == tag]
    if len(values) != 1:
        raise ValueError("Missing or duplicate payment records. Use a fresh single-player quicksave.")
    return values[0]


def _accounts(rows, island):
    """Seat zero stores its treasury and its towns in separate SPIELER records."""
    if len(island) < 12 or rows.count((b"INSEL5", island)) != 1:
        raise ValueError("Cannot identify the island for the foundation payment.")
    west, north, width, height = unpack_from("<4H", island)
    if not (0 < width <= 256 and 0 < height <= 256):
        raise ValueError("Unsupported island size for foundation payment.")

    human, accounts, towns = [], {}, []
    for index, (tag, player) in enumerate(rows):
        if tag != b"SPIELER":
            continue
        if len(player) < 8 or player[:4] != bytes(4):
            raise ValueError("Cannot verify the player records in this save.")
        seat = unpack_from("<I", player, 4)[0]
        fields = list(_located(player, 8))
        if seat == 0:
            accounts[index] = fields
        for key, (offset, body) in fields:
            if key == b"ALIAS" and body.startswith(b"HUMAN"):
                human.append((seat, index, fields))
            if key != b"STADT2":
                continue
            if len(body) < 6:
                raise ValueError("Cannot identify the settlement in this save.")
            x, y = unpack_from("<HH", body, 2)
            if west <= x < west + width and north <= y < north + height:
                towns.append((seat, index, offset, body))

    if len(human) != 1 or human[0][0] != 0 or len(accounts) != 2:
        raise ValueError("Foundation payment requires a single-player save.")
    _, treasury, identity = human[0]
    if len(towns) != 1 or towns[0][0] != 0 or towns[0][1] == treasury:
        raise ValueError("Build on an island with exactly one settlement owned by you.")
    _, settlement, start, town = towns[0]

    head_offset, head = _required(identity, b"HEAD")
    _, profile = _required(identity, b"PROFIL")
    if (any(k in (b"ALIAS", b"HEAD", b"PROFIL") for k, _ in accounts[settlement])
            or _required(identity, b"ALIAS")[1] != b"HUMAN\0"
            or _required(identity, b"VOLK")[1] != b"SPIELER\0"
            or len(head) != 108 or unpack_from("<I", head)[0] != 11
            or not 2 <= len(profile) <= 32 or profile[-1] or b"\0" in profile[:-1]
            or head[8:8+len(profile)].lower() != profile.lower()):
        raise ValueError("Cannot verify the human player's treasury and profile.")

    city = list(_located(town, 6))
    stock_offset, stock = _required(city, b"WARE")
    if (len(_required(city, b"HEAD2")[1]) != 64 or len(stock) != 56 * 8
            or any(slot != ident for slot, (ident,) in enumerate(iter_unpack("<H6x", stock)))):
        raise ValueError("Cannot verify the settlement's stock records.")
    return (treasury, head_offset + 4), (settlement, start + stock_offset)


def charge(rows, island, count):
    """Return new rows for a validated set of unpaid 4×4 plans on one island."""
    if type(count) is not int or count < 1:
        raise ValueError("Choose at least one foundation plan.")
    goods = _required(rows, b"WARETYPE")
    # Confirm the material IDs even if a future profile changes the goods table.
    if (sha256(goods).hexdigest() not in GOODS.values()
            or b"\x29\0WERKZEUG\0\x2a\0HOLZ\0\x2b\0ZIEGEL\0" not in goods):
        raise ValueError("Cannot verify the building materials for this save.")
    (treasury, balance), (settlement, stock) = _accounts(rows, island)
    coins, bricks, wood, tools = (per_tile * 16 * count for per_tile in PRICE)
    # In the stock table each 8-byte record starts with a 16-bit goods ID
    # and a signed quantity. BAUMAT holds separate limits, never spend those.
    charges = (
        ("coins", coins, treasury, balance, "<i"),
        ("bricks", bricks, settlement, stock + 43 * 8 + 2, "<h"),
        ("wood", wood, settlement, stock + 42 * 8 + 2, "<h"),
        ("tools", tools, settlement, stock + 41 * 8 + 2, "<h"),
    )
    updated = {i: bytearray(rows[i][1]) for i in (treasury, settlement)}
    missing = []
    for name, cost, index, offset, fmt in charges:
        available = unpack_from(fmt, updated[index], offset)[0]
        if available < cost:
            missing.append(f"Need {cost:,} {name}, have {available:,}.")
        else:
            pack_into(fmt, updated[index], offset, available - cost)
    if missing:
        raise ValueError("Insufficient resources for the foundations. " + " ".join(missing)
                         + " No payment was taken.")
    result = list(rows)
    for index, data in updated.items():
        result[index] = (b"SPIELER", bytes(data))
    return result
