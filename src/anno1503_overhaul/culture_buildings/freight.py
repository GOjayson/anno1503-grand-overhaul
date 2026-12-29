"""Inspect native trade routes and reproduce the Food-off Venetian freight trial."""

import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from struct import error as StructError
from struct import iter_unpack, pack, unpack_from

from ..filesystem import checked_path, relative_name
from ..world_island_catalogue import _chunks
from .foundation import _fields, _one
from .fountain import _chunk
from .freight_plan import plan, verify
from .freight_routes import _buildings, _field, _single_player, adapt, inspect


_DONOR = "e6bacf7be50c27400673c7d65fa530d8235d4b5fc4911e76c40691f2a6f7e6b8"
_TRIAL = Path(__file__).resolve().parents[3] / ".local" / "phase2123"
_CANAL = _TRIAL.parent / "phase22b23"
_START = (62, 347)  # Hypatia
_END = (228, 669)  # Feria
_TOOLS = 41
_SHIP = 180


def _voyager(body):
    """Keep the original ship number, location, task, route IDs and 40 waypoints."""
    if unpack_from("<HHI", body) != (_SHIP, 1501, 0):
        raise ValueError("Unexpected trial ship")
    fields = list(_fields(body, 16))
    head = _one(fields, b"HEAD")
    private = list(_fields(_one(fields, b"PRIVAT"), 0))
    if _one(fields, b"WAREN") != bytes(32) or _one(fields, b"TASK") != pack("<Q", 3):
        raise ValueError("Expected an empty four-hold ship with an active trade route")
    orders = bytearray()
    for tag, order in _fields(_one(private, b"ROUTE"), 0):
        if tag == b"ENTRY" and order[0] == 10:
            trade = _one(list(_fields(order, 2)), b"TRADE")
            port = unpack_from("<HH", trade, 8)
            # Reverse the existing tobacco run. Take tools at the home port
            # and deliver them at the outpost. Swap the two native operations.
            operation = {_START: (0, 0), _END: (8, 1)}[port]
            trade = trade[:2] + pack("<HHBB", 5, _TOOLS, *operation) + trade[8:]
            order = order[:2] + _field(b"TRADE", trade)
        orders.extend(_field(tag, order))
    ship = bytearray(pack("<HH", _SHIP, 1502) + body[4:16])
    for tag, value in fields:
        if tag == b"HEAD":
            value = head[:8] + b"\0" + head[9:]  # unarmed small merchant
        elif tag == b"PRIVAT":
            changes = {b"NAME": b"Voyager\0", b"ROUTE": bytes(orders)}
            value = b"".join(_field(k, changes.get(k, v)) for k, v in private)
        ship.extend(_field(tag, value))
    return bytes(ship)


def _docks(island):
    return (row for row in _buildings(island) if row[0] in (_START, _END))


def _warehouse(island):
    """Feria's dock occurs twice. Keep both records and their orientation."""
    replacements = {}
    for point, word, sector, offset in _docks(island):
        if point == _END:
            if word & 0x3fff != 1306:
                raise ValueError("Expected standard Warehouse III")
            body = replacements.setdefault(sector, bytearray(sector))
            body[offset:offset+2] = pack("<H", (word & 0xc000) | 1471)
    if not replacements:
        return island
    return island[:12] + b"".join(
        _chunk(tag, replacements.get(value, value) if tag == b"PROD2" else value)
        for tag, value in _chunks(island, 12, len(island))
    )


def build(donor, *, control=False):
    """Generate an independent trial from one reviewed local Add-On fixture."""
    if sha256(donor).hexdigest() != _DONOR:
        raise ValueError("Expected the unmodified VP Hypatia OFF fixture")
    result = bytearray()
    for key, value in _chunks(donor, 16, len(donor)):
        if key == b"ALIASNAME":
            title = b"Freight 23 Control" if control else b"Venice Freight 23"
            value = title.ljust(128, b"\0")
        elif key == b"INSEL5" and not control:
            value = _warehouse(value)
        elif key == b"SPIELER" and value[:8] == bytes(8):
            for kind, body in _fields(value, 8):
                if kind == b"SCHIFF" and unpack_from("<H", body)[0] == _SHIP:
                    old = _field(kind, body)
                    if value.count(old) != 1:
                        raise ValueError("Ambiguous trial ship")
                    value = value.replace(old, _field(kind, _voyager(body)), 1)
        result.extend(_chunk(key, value))
    trial = _chunk(b"ANNOADDON1", result)
    state = report(trial)
    if (state["feria_warehouse"] != (1306 if control else 1471)
            or state["aboard_t"] or state["order_t"] != 5 or state["hypatia_t"] < 5):
        raise ValueError("Invalid trial starting state")
    return trial


def _stock(fields, name):
    towns = [list(_fields(town, 6)) for kind, town in fields if kind == b"STADT2"]
    matches = [town for town in towns if _one(town, b"HEAD2")[4:36].split(b"\0")[0] == name]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous trial town")
    stocks = [n for good, n, _ in iter_unpack("<HHI", _one(matches[0], b"WARE"))
              if good == _TOOLS]
    if len(stocks) != 1:
        raise ValueError("Missing or ambiguous tools inventory")
    return stocks[0]


def _itinerary(private):
    """Validate the orders separately from the changing route cursor."""
    route = list(_fields(_one(private, b"ROUTE"), 0))
    stops, jobs, waypoints = [], [], 0
    entries, path = bytearray(), bytearray()
    cursors = [pos for key, pos in route if key == b"POS"]
    for key, order in route:
        if key == b"POS":
            continue
        if key != b"ENTRY" or len(order) < 2:
            raise ValueError("Unknown route field")
        if order[0] == 8 and len(order) == 10:
            waypoints += 1
            # The game adjusts intermediate waypoints while sailing. Preserve
            # their IDs in the route and report coordinates separately.
            point = unpack_from("<ff", order, 2)
            if any(not 0 <= v < 1024 for v in point):
                raise ValueError("Invalid waypoint position")
            path.extend(order[2:])
            order = order[:2]
        elif order[0] == 9 and len(order) == 6:
            stops.append(unpack_from("<HH", order, 2))
        elif order[0] == 10:
            trade = _one(list(_fields(order, 2)), b"TRADE")
            if len(order) != 24 or len(trade) != 14:
                raise ValueError("Invalid trade order")
            jobs.append(unpack_from("<HHBBHH", trade, 2))
        else:
            raise ValueError("Unknown route entry")
        entries.extend(_field(key, order))
    tons = jobs[0][0] if jobs else 0
    if (stops != [_START, _END] or waypoints != 40 or not 1 <= tons <= 50
            or jobs != [(tons, _TOOLS, 0, 0, *_START), (tons, _TOOLS, 8, 1, *_END)]):
        raise ValueError("Missing or changed two-port tools itinerary")
    if len(cursors) > 1 or (cursors and len(cursors[0]) != 2):
        raise ValueError("Invalid route cursor")
    cursor = unpack_from("<H", cursors[0])[0] if cursors else None
    if cursor is not None and cursor >= 44:
        raise ValueError("Invalid route cursor")
    return sha256(entries).hexdigest(), sha256(path).hexdigest(), cursor, tons


def report(raw):
    """Read one trial checkpoint. Do not infer a delivery from movement alone."""
    try:
        return _report(raw)
    except (StructError, ValueError) as error:
        raise ValueError(f"Invalid freight checkpoint. {error}") from error


def _report(raw):
    rows, fields = _single_player(raw)
    if _one(fields, b"PROFIL") != b"venlaboff\0":
        raise ValueError("Expected the venlaboff test profile")
    docks = {_START: set(), _END: set()}
    for key, body in rows:
        if key == b"INSEL5":
            for point, word, _, _ in _docks(body):
                docks[point].add(word & 0x3fff)
    if docks[_START] != {1306} or docks[_END] not in ({1471}, {1306}):
        raise ValueError("Missing or mismatched trial warehouse")
    ships = [s for kind, s in fields if kind == b"SCHIFF" and unpack_from("<H", s)[0] == _SHIP]
    if len(ships) != 1 or unpack_from("<H", ships[0], 2)[0] not in (1502, 1509):
        raise ValueError("Missing or mismatched trial merchant")
    x, y = unpack_from("<ff", ships[0], 8)
    ship = list(_fields(ships[0], 16))
    private = list(_fields(_one(ship, b"PRIVAT"), 0))
    if (_one(private, b"NAME") != b"Voyager\0" or not isfinite(x) or not isfinite(y)
            or _one(ship, b"TASK") != pack("<Q", 3)):
        raise ValueError("Voyager must be running its native route")
    manifest = list(iter_unpack("<HHI", _one(ship, b"WAREN")))
    if len(manifest) != 4 or any(n and item != _TOOLS for item, n, _ in manifest):
        raise ValueError("Unexpected cargo")
    signature, path, cursor, tons = _itinerary(private)
    return {
        "save": sha256(raw).hexdigest(),
        "hull": unpack_from("<H", ships[0], 2)[0],
        "world": _one(rows, b"GUID").hex(), "feria_warehouse": next(iter(docks[_END])),
        "route": signature, "path": path, "cursor": cursor, "voyager": (round(x, 3), round(y, 3)),
        "hypatia_t": _stock(fields, b"Hypatia"), "feria_t": _stock(fields, b"Feria"),
        "order_t": tons, "aboard_t": sum(n for _, n, _ in manifest),
    }


def compare(checkpoints):
    """Retain the evidence for each sample, including town production or consumption."""
    samples = [report(raw) for raw in checkpoints]
    if not samples or len({(s["world"], s["route"], s["hull"], s["feria_warehouse"])
                           for s in samples}) != 1:
        raise ValueError("Compare only checkpoints from the same world, route and warehouse")
    return {
        "samples": samples,
        "distinct_saves": len({sample["save"] for sample in samples}),
        "change": {
            key: samples[-1][key] - samples[0][key]
            for key in ("hypatia_t", "feria_t", "aboard_t")
        },
    }


def _read(path):
    with checked_path(path).open("rb") as stream:
        raw = stream.read(64 * 1024**2 + 1)
    if len(raw) > 64 * 1024**2:
        raise ValueError("Oversized freight checkpoint")
    return raw


def _write(name, trial, *, canal=False):
    if "/" in relative_name(name) or Path(name).suffix.lower() != ".sav":
        raise ValueError("Use a new .sav filename without a directory")
    target = checked_path((_CANAL if canal else _TRIAL) / name, exists=False)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(trial)
    return target


def create(source, *, control=False):
    trial = build(_read(source), control=control)
    return _write("freight-control.sav" if control else "freight.sav", trial)


def _point(value):
    x, y = value.split(",")
    return int(x), int(y)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("build", help="create a private test save once")
    prepare.add_argument("donor", type=Path)
    prepare.add_argument("--control", action="store_true", help="keep Feria's stock warehouse")
    trial = commands.add_parser("report", help="compare trial saves in the supplied order")
    trial.add_argument("saves", type=Path, nargs="+")
    scan = commands.add_parser("inspect", help="list owned terminals and merchant orders")
    scan.add_argument("source", type=Path)
    check = commands.add_parser("verify", help="compare the same ship and route in several saves")
    check.add_argument("saves", type=Path, nargs="+")
    check.add_argument("--ship", type=int, required=True)
    assign = commands.add_parser("plan", help="replace all orders on a copy of an existing route")
    assign.add_argument("source", type=Path)
    assign.add_argument("--ship", type=int, required=True)
    assign.add_argument("--via-ship", type=int, help="join a second recorded two-port loop")
    assign.add_argument("--expect-route", help="refuse if the inspected route signature changed")
    assign.add_argument("--pair", nargs=4, action="append", required=True,
                        metavar=("LOAD_X,Y", "UNLOAD_X,Y", "GOOD", "TONS"))
    assign.add_argument("--output", required=True, help="new .sav name in .local/phase22b23/")
    copy = commands.add_parser("adapt", help="resize both orders on a copy of an existing route")
    copy.add_argument("source", type=Path)
    for name in ("ship", "good", "tons"):
        copy.add_argument("--" + name, type=int, required=True)
    for name in ("load", "unload"):
        copy.add_argument("--" + name, type=_point, metavar="X,Y", required=True)
    copy.add_argument("--output", required=True, help="new .sav name in .local/phase2123/")
    args = parser.parse_args(argv)
    try:
        if args.action == "build":
            print(create(args.donor, control=args.control))
        elif args.action == "inspect":
            print(json.dumps(inspect(_read(args.source)), indent=2))
        elif args.action == "verify":
            print(json.dumps(verify((_read(path) for path in args.saves), ship=args.ship), indent=2))
        elif args.action == "plan":
            pairs = [(_point(a), _point(b), int(item), int(n)) for a, b, item, n in args.pair]
            result = plan(_read(args.source), ship=args.ship, pairs=pairs,
                          via=args.via_ship, expected=args.expect_route)
            print(_write(args.output, result, canal=True))
        elif args.action == "adapt":
            trial = adapt(_read(args.source), ship=args.ship, good=args.good, tons=args.tons,
                          load=args.load, unload=args.unload)
            print(_write(args.output, trial))
        else:
            print(json.dumps(compare(_read(path) for path in args.saves), indent=2))
    except (ValueError, RuntimeError, OSError, StructError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
