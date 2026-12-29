"""Use the ship's native sea legs for a new set of paired freight orders."""

from collections import defaultdict
from hashlib import sha256
from struct import pack, unpack_from

from .foundation import _fields, _one
from .fountain import _chunk
from .freight_routes import _buildings, _field, _merchants, _ports, _single_player
from .freight_schedule import GOODS, schedule, stock_issues


def _selected(raw, ship):
    rows, player = _single_player(raw)
    ports = _ports(rows, player)
    selected = [(info, body, itinerary) for info, body, itinerary in _merchants(player, ports)
                if info["ship"] == ship]
    if len(selected) != 1:
        raise ValueError("Select exactly one owned merchant by its ship number")
    return rows, player, ports, *selected[0]


def _legs(itinerary):
    """Keep the original sea points in their exact order for each stop."""
    legs = {}
    for index, entry in enumerate(itinerary.entries):
        if entry[0] == 9:
            point = unpack_from("<HH", entry, 2)
            legs[point] = [(index, entry[2:])]
        elif entry[0] == 8:
            legs[point].append((index, entry[2:]))
    return legs


def _third_port(legs, player, number, ports):
    """Join two two-port loops at an exact common buoy on their shared approach."""
    ships = [b for k, b in player if k == b"SCHIFF" and unpack_from("<H", b)[0] == number]
    if len(ships) != 1 or len(legs) != 2:
        raise ValueError("Choose a second ship with a two-port route")
    fields = list(_fields(ships[0], 16))
    private = list(_fields(_one(fields, b"PRIVAT"), 0))
    route = schedule(_one(private, b"ROUTE"))
    if not route.supported or len(route.stops) != 2:
        raise ValueError("Unsupported second ship itinerary")
    origin, first = legs
    more = _legs(route)
    if origin not in more or first in more:
        raise ValueError("The two routes must share only the original home port")
    third, = more.keys() - {origin}
    if third not in ports or ports[third]["centre"] in {ports[p]["centre"] for p in legs}:
        raise ValueError("Choose a third owned terminal with separate stock")
    # Travel the first return leg to a buoy already on the other route,
    # then follow that route onward. Never draw a new open-water shortcut.
    for index, (_, buoy) in enumerate(legs[first][1:], start=1):
        matches = [i for i, (_, step) in enumerate(more[origin][1:], start=1) if step == buoy]
        if len(matches) == 1:
            legs[first] = legs[first][:index+1] + more[origin][matches[0]+1:]
            legs[third] = more[third]
            return
    raise ValueError("No matching sea waypoint between the two recorded routes")


def _shipments(pairs, legs, ports, holds):
    assigned = defaultdict(list)
    items = set()
    for source, target, good, tons in pairs:
        if source == target or source not in legs or target not in legs:
            raise ValueError("Each pair must use two different terminals on this route")
        if good not in GOODS or good in items:
            raise ValueError("Use a different valid good for each load and unload pair")
        if type(tons) is not int or not 1 <= tons <= 50:
            raise ValueError("Select between 1 and 50 t per order")
        items.add(good)
        for action, point in (("load", source), ("unload", target)):
            assigned[point, action].append({"point": point, "action": action,
                                            "good": good, "tons": tons})
    if not items or len(items) > holds or {p for p, _ in assigned} != legs.keys():
        raise ValueError("Use a pair at every stop and at most one good per hold")
    if any(len(group) > 2 for group in assigned.values()):
        raise ValueError("A stop has only two load and two unload slots")
    issues = stock_issues((job for group in assigned.values() for job in group), ports)
    if issues:
        first = issues[0]
        raise ValueError(f"{first['town']} has {first['reason']} for goods ID {first['good']}")
    return assigned


def _encode(legs, assigned, cursor):
    steps = []
    positions = {}

    def add(kind, payload):
        if len(steps) >= 127:
            raise ValueError("The route exceeds the reviewed 127 native commands")
        steps.append(_field(b"ENTRY", bytes((kind, len(steps))) + payload))

    for point, path in legs.items():
        index, stop = path[0]
        positions[index] = len(steps)
        add(9, stop)
        for action in ("load", "unload"):
            group = assigned[point, action]
            # The stock two-slot route writes the second action first.
            for slot in reversed(range(len(group))):
                job = group[slot]
                unload = int(action == "unload")
                trade = pack("<HHHBBHHH", 0, job["tons"], job["good"],
                             8*unload + 2*slot, unload, *point, 0)
                add(10, _field(b"TRADE", trade))
        for index, buoy in path[1:]:
            positions[index] = len(steps)
            add(8, buoy)
    if cursor is not None:
        if cursor not in positions:
            raise ValueError("Wait until the current trade action has finished")
        steps.append(_field(b"POS", pack("<H", positions[cursor])))
    return b"".join(steps)


def plan(raw, *, ship, pairs, via=None, expected=None):
    """Replace all trade orders on an empty active merchant in a new save."""
    rows, player, ports, info, body, route = _selected(raw, ship)
    if expected is not None and info["route"] != expected:
        raise ValueError("The selected route has changed since inspection")
    if not info["can_plan"]:
        raise ValueError("Use an active, empty ship with owned stops in separate towns")
    legs = _legs(route)
    if via is not None:
        if route.cursor is not None:
            raise ValueError("Combine routes only before the merchant leaves its first stop")
        _third_port(legs, player, via, ports)
    assigned = _shipments(pairs, legs, ports, 8 if info["hull"] == 1503 else 4)
    new = _encode(legs, assigned, route.cursor)
    private = _one(list(_fields(body, 16)), b"PRIVAT")
    old = _one(list(_fields(private, 0)), b"ROUTE")
    if old == new:
        raise ValueError("The route already has the requested plan")
    if private.count(_field(b"ROUTE", old)) != 1 or body.count(_field(b"PRIVAT", private)) != 1:
        raise ValueError("Ambiguous merchant order record")
    revised = private.replace(_field(b"ROUTE", old), _field(b"ROUTE", new), 1)
    replacement = body.replace(_field(b"PRIVAT", private), _field(b"PRIVAT", revised), 1)
    before = _field(b"SCHIFF", body)
    after = _field(b"SCHIFF", replacement)
    if raw.count(before) != 1 or len(_one(rows, b"ALIASNAME")) != 128:
        raise ValueError("Ambiguous merchant or title record")
    result = bytearray()
    for key, value in rows:
        if key == b"ALIASNAME":
            value = f"Freight {ship} - {len(legs)} ports".encode("ascii").ljust(128, b"\0")
        elif key == b"SPIELER" and value[:8] == bytes(8):
            value = value.replace(before, after, 1)
        result.extend(_chunk(key, value))
    copy = _chunk(b"ANNOADDON1", result)
    _, _, _, check, _, _ = _selected(copy, ship)
    if not check["can_adapt"] or check["problems"] or check["route"] != schedule(new).route:
        raise ValueError("The finished route failed its read-back check")
    return copy


def _checkpoint(raw, ship):
    rows, _, ports, info, body, route = _selected(raw, ship)
    if not route.supported or not info["active"]:
        raise ValueError("The native trade route is missing, inactive or unsupported")
    if any(p not in ports for p in route.stops):
        raise ValueError("A warehouse is missing or no longer owned")
    goods = sorted({j["good"] for j in info["orders"]})
    terminals = [(p, ports[p]["centre"], ports[p]["building"]) for p in route.stops]
    identity = _one(rows, b"GUID"), info["hull"], info["route"], terminals
    stocks = [{"town": ports[p]["town"], "point": p,
               "stock_t": {item: ports[p]["stock_t"].get(item) for item in goods}}
              for p in route.stops]
    # Keep sub-tile precision until after choosing the map cell. A display
    # position rounded from 354.9999 to 355.000 can still be north of a span.
    cell = tuple(map(int, unpack_from("<ff", body, 8)))
    below = [word & 0x3fff for k, island in rows if k == b"INSEL5"
             for point, word, _, _ in _buildings(island) if point == cell]
    sample = {k: info[k] for k in ("cursor", "position", "path", "cargo", "problems")}
    sample.update(save=sha256(raw).hexdigest(), towns=stocks, tile=cell, building_ids_at_ship=below)
    return identity, info["orders"], sample


def verify(checkpoints, *, ship):
    """Compare native orders, independently tracking buoy movement and inventories."""
    identity, samples = None, []
    for raw in checkpoints:
        key, orders, sample = _checkpoint(raw, ship)
        if identity is not None and identity != key:
            raise ValueError("The world, hull, route or terminals changed between saves")
        identity = key
        samples.append(sample)
    if not samples:
        raise ValueError("Select at least one route checkpoint")
    return {"ship": ship, "hull": identity[1], "route": identity[2],
            "orders": orders, "distinct_saves": len({s["save"] for s in samples}), "samples": samples}
