"""Read the game's two load slots and two unload slots at each trading post."""

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from struct import pack, unpack_from

from .foundation import _fields


_ACTIONS = {(0, 0): ("load", 1), (2, 0): ("load", 2),
            (8, 1): ("unload", 1), (10, 1): ("unload", 2)}
# UNUSED records from the pinned Food-off WARETYPE.
GOODS = frozenset(range(1, 55)) - {7, 8, 24, 25, 45}


@dataclass(frozen=True)
class Schedule:
    entries: tuple
    stops: tuple
    jobs: tuple
    cursor: int | None
    route: str
    path: str
    supported: bool


def schedule(raw):
    """Keep immutable stop and job records separate from moving buoys and POS."""
    records = list(_fields(raw, 0))
    positions = [pos for key, pos in records if key == b"POS"]
    entries = tuple(v for key, v in records if key == b"ENTRY")
    supported = len(positions) + len(entries) == len(records) and len(positions) <= 1
    cursor = None
    if positions:
        if len(positions[0]) != 2 or positions[0] != records[-1][1]:
            supported = False
        else:
            cursor = unpack_from("<H", positions[0])[0]
            supported &= cursor < len(entries)
    stops, jobs = [], []
    route, path = sha256(), sha256()
    slots = set()
    for entry in entries:
        if len(entry) < 2:
            supported = False
            continue
        # Stock routes may wrap their command byte through 255 and reuse
        # values. POS refers to the list index, not that identifier.
        kind = entry[0]
        # The editor sets the last word of a new trade action to 1.
        # The ship clears it on a visit, even for an empty unload.
        # Only the stop and order fields identify the player's route.
        stable = entry[:2] if kind == 8 else entry[:-2]+bytes(2) if kind == 10 else entry
        route.update(pack("<H", len(entry)) + stable)
        if kind == 8 and len(entry) == 10:
            path.update(entry[2:])
            if not all(isfinite(n) and n >= 0 for n in unpack_from("<ff", entry, 2)):
                supported = False
        elif kind == 9 and len(entry) == 6:
            stops.append(unpack_from("<HH", entry, 2))
        elif kind == 10 and len(entry) == 24 and entry[2:10] == b"TRADE\0\x0e\0":
            first, n, item, code, flag, x, y, last = unpack_from("<HHHBBHHH", entry, 10)
            operation, slot = _ACTIONS.get((code, flag), ("other", 0))
            key = ((x, y), operation, slot)
            if (first or last not in (0, 1) or not 1 <= n <= 50 or item not in GOODS or not slot
                    or not stops or stops[-1] != (x, y) or key in slots):
                supported = False
            slots.add(key)
            jobs.append(({"action": operation, "slot": slot, "good": item, "tons": n,
                          "point": (x, y)}, entry))
        else:
            supported = False
    supported &= (len(stops) >= 2 and len(set(stops)) == len(stops)
                  and entries[0][:1] == b"\x09")
    return Schedule(entries, tuple(stops), tuple(jobs), cursor, route.hexdigest(),
                    path.hexdigest(), supported)


def paired(jobs):
    """One exporter and one importer per good, with independent quantities."""
    goods = {job["good"] for job, _ in jobs}
    actions = {(job["good"], job["action"]) for job, _ in jobs}
    return bool(goods) and len(goods)*2 == len(jobs) and all(
        (item, "load") in actions and (item, "unload") in actions for item in goods)


def stock_issues(orders, ports):
    """Read the current snapshot only. Other traders may change it before arrival."""
    issues = []
    for job in orders:
        point, item, n = job["point"], job["good"], job["tons"]
        port = ports.get(point)
        if port is None:
            continue
        stock = port["stock_t"].get(item)
        capacity = port["capacity_t"]
        reason = None
        if stock is None or stock < 0:
            reason = "unknown stock"
        elif job["action"] == "load" and stock < n:
            reason = "stockout" if stock == 0 else "insufficient stock"
        elif job["action"] == "unload":
            if not capacity:
                reason = "unknown storage capacity"
            elif stock + n > capacity:
                reason = "warehouse full" if stock >= capacity else "insufficient storage"
        if reason:
            issues.append({"reason": reason, "point": point, "town": port["town"],
                           "good": item, "requested_t": n, "stock_t": stock,
                           "capacity_t": capacity})
    return issues
