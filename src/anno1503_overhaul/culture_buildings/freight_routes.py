"""Inspect native merchant routes and resize a verified pair of trade orders."""

from hashlib import sha256
from math import isfinite
from struct import iter_unpack, pack, unpack_from

from ..world_island_catalogue import _chunks
from .foundation import GOODS, _fields, _one
from .fountain import _chunk
from .freight_schedule import paired, schedule, stock_issues


def _field(key, value):
    return pack("<6sH", key, len(value)) + value


def _buildings(island):
    west, north = unpack_from("<HH", island)
    for key, sector in _chunks(island, 12, len(island)):
        if key == b"PROD2":
            x, y = unpack_from("<HH", sector)
            for i, (word, _, _, dx, dy) in enumerate(iter_unpack("<HBBbb", sector[6:])):
                yield (west + x + dx, north + y + dy), word, sector, 6 + i * 6


def _single_player(raw):
    root = _one(list(_chunks(raw, 0, len(raw))), b"ANNOADDON1")
    rows = list(_chunks(root, 0, len(root)))
    if len(root) + 16 != len(raw) or sha256(_one(rows, b"WARETYPE")).hexdigest() != GOODS[False]:
        raise ValueError("Expected a standalone Food Overhaul off Add-On save")
    if len(_one(rows, b"GUID")) != 16:
        raise ValueError("Invalid world identifier")
    humans, player = [], []
    for key, body in rows:
        if key != b"SPIELER":
            continue
        if body[:4] != bytes(4):
            raise ValueError("Unsupported player header")
        for kind, field in _fields(body, 8):
            if kind == b"ALIAS" and field.startswith(b"HUMAN"):
                humans.append(body[4:8])
            if body[4:8] == bytes(4):
                player.append((kind, field))
    if humans != [bytes(4)] or _one(player, b"ALIAS") != b"HUMAN\0":
        raise ValueError("Use a single-player game with one human in the first seat")
    return rows, player


def _text(data):
    return data.split(b"\0", 1)[0].decode("cp1252", "replace")


def _ports(rows, player):
    """Require a warehouse *and* a matching production entry in the owner's town."""
    from .full_cultures import WORK_IDS
    from .functional import FUNCTIONAL, TRADE_UPGRADES

    warehouse_ids = {1302, 1304, 1306, 1353}
    for source, template in FUNCTIONAL.items():
        if template == 1302:
            warehouse_ids.update((WORK_IDS[source], *TRADE_UPGRADES[source]))
    islands = [(unpack_from("<4H", body), body) for tag, body in rows if tag == b"INSEL5"]
    ports = {}
    for tag, city in player:
        if tag != b"STADT2":
            continue
        centre = unpack_from("<HH", city, 2)
        x, y = centre
        matches = [(u, v, b) for (u, v, w, h), b in islands if u <= x < u+w and v <= y < v+h]
        if len(matches) != 1:
            raise ValueError("Cannot locate the selected player's town on one island")
        west, north, island = matches[0]
        fields = list(_fields(city, 6))
        stock = {}
        for item, n, _ in iter_unpack("<HhI", _one(fields, b"WARE")):
            if item in stock:
                raise ValueError("Duplicate commodity in the town's stock table")
            stock[item] = n
        head = _one(fields, b"HEAD2")
        # The 32-byte name follows HEAD2's prefix. The next short is the
        # town's storage limit per commodity, shared by all trading posts.
        limit = unpack_from("<h", head, 36)[0] if len(head) == 64 else 0
        owned = set()
        for kind, record in _fields(_one(fields, b"PROD"), 0):
            if kind == b"ENTRY" and record[4:12] == b"KONTID\x02\0" and len(record) >= 14:
                a, b = unpack_from("<HH", record)
                owned.add((west + a, north + b))
        for point, word, _, _ in _buildings(island):
            if point not in owned or word & 0x3fff not in warehouse_ids:
                continue
            port = {"town": _text(head[4:36]), "centre": centre, "point": point,
                    "building": word & 0x3fff, "tools_t": stock.get(41, 0),
                    "stock_t": stock, "capacity_t": limit if limit > 0 else None}
            if ports.setdefault(point, port) != port:
                raise ValueError("Ambiguous ownership of a terminal")
    return ports


def _merchants(player, ports):
    for key, body in player:
        if key != b"SCHIFF":
            continue
        serial, hull = unpack_from("<HH", body)
        if hull not in (1502, 1503, 1509):
            continue
        x, y = unpack_from("<ff", body, 8)
        if not (isfinite(x) and isfinite(y)):
            raise ValueError("Invalid merchant position")
        fields = list(_fields(body, 16))
        private = list(_fields(_one(fields, b"PRIVAT"), 0))
        holds = _one(fields, b"WAREN")
        active = [v for k, v in fields if k == b"TASK"] == [pack("<Q", 3)]
        routes = [v for k, v in private if k == b"ROUTE"]
        itinerary = schedule(routes[0] if routes else b"")
        jobs = itinerary.jobs
        problems = [{"reason": "missing or unowned terminal", "point": point}
                    for point in itinerary.stops if point not in ports]
        independent = not problems and len({ports[p]["centre"] for p in itinerary.stops}) == len(itinerary.stops)
        empty = holds == bytes(64 if hull == 1503 else 32)
        valid = itinerary.supported and len(routes) == 1 and independent
        editable = valid and active and empty and paired(jobs)
        problems.extend(stock_issues((job for job, _ in jobs), ports))
        if routes and not itinerary.supported:
            problems.append({"reason": "unsupported route layout"})
        elif routes and not independent and not problems:
            problems.append({"reason": "terminals share town inventory"})
        info = {
            "ship": serial, "name": _text(_one(private, b"NAME")), "hull": hull,
            "active": active, "can_adapt": editable, "can_plan": valid and active and empty,
            "position": (round(x, 3), round(y, 3)), "cursor": itinerary.cursor,
            "route": itinerary.route, "path": itinerary.path, "stops": itinerary.stops,
            "problems": problems,
            "cargo": [{"good": i, "tons": n} for i, n, _ in iter_unpack("<HHI", holds) if n],
            "orders": [j for j, _ in jobs],
        }
        yield info, body, itinerary


def inspect(raw):
    rows, player = _single_player(raw)
    ports = _ports(rows, player)
    sources = []
    for kind, body in player:
        if kind != b"SCHIFF":
            continue
        number, hull = unpack_from("<HH", body)
        private = [v for k, v in _fields(body, 16) if k == b"PRIVAT"]
        if len(private) != 1:
            continue
        routes = [schedule(v) for k, v in _fields(private[0], 0) if k == b"ROUTE"]
        if (len(routes) == 1 and routes[0].supported and len(routes[0].stops) == 2
                and all(stop in ports for stop in routes[0].stops)):
            sources.append({"ship": number, "hull": hull, "stops": routes[0].stops})
    return {"ports": [p | {"stock_t": {k: v for k, v in p["stock_t"].items() if v}}
                      for p in ports.values()],
            "merchants": [info for info, _, _ in _merchants(player, ports)],
            "two_port_routes": sources}


def adapt(raw, *, ship, load, unload, good, tons):
    """Change the amounts only. Never assign a ship, redirect it or edit stocks."""
    if type(tons) is not int or not 1 <= tons <= 50:
        raise ValueError("Select between 1 and 50 t per order")
    rows, player = _single_player(raw)
    ports = _ports(rows, player)
    found = [(info, body, route) for info, body, route in _merchants(player, ports)
             if info["ship"] == ship]
    if len(found) != 1 or not found[0][0]["can_adapt"]:
        raise ValueError("Select one empty merchant with an active, paired trade route")
    _, body, route = found[0]
    jobs = [(j, _field(b"ENTRY", v)) for j, v in route.jobs if j["good"] == good]
    if len(jobs) != 2:
        raise ValueError("Commodity does not match the selected merchant")
    issues = stock_issues((j | {"tons": tons} for j, _ in jobs), ports)
    if issues:
        raise ValueError(f"{issues[0]['town']} has {issues[0]['reason']} for goods ID {good}")
    before = after = _field(b"SCHIFF", body)
    for job, entry in jobs:
        if job["good"] != good or job["point"] != (load if job["action"] == "load" else unload):
            raise ValueError("Commodity or terminal does not match the selected merchant")
        # ENTRY header, two-byte command, TRADE header, two-byte prefix, quantity.
        if len(entry) != 32 or before.count(entry) != 1 or entry[20:22] != pack("<H", job["tons"]):
            raise ValueError("Unknown or ambiguous merchant order")
        after = after.replace(entry, entry[:20] + pack("<H", tons) + entry[22:], 1)
    if raw.count(before) != 1 or before == after:
        raise ValueError("Ambiguous ship record or both amounts already match")
    alias = _one(rows, b"ALIASNAME")
    title = _chunk(b"ALIASNAME", alias)
    if len(alias) != 128 or raw.count(title) != 1:
        raise ValueError("Invalid game title")
    label = f"Freight {ship} - {tons} t".encode("ascii")
    return raw.replace(before, after, 1).replace(title, _chunk(b"ALIASNAME", label.ljust(128, b"\0")), 1)
