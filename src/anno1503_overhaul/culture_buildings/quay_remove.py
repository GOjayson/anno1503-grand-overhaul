"""Remove one empty, independent quay in a new single-player Add-On save.

Require the same world before construction. Replay its seabed grading to
prove the proposed inverse, then copy only the original water and terrain
records back. Money, inventories and all other player progress stay current.
"""

from collections import Counter
from hashlib import sha256
from math import isfinite
from pathlib import Path
from struct import iter_unpack, unpack_from

from ..filesystem import checked_path
from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid, definition_dimensions
from .foundation import GOODS, _city_access, _fields, _one, _sites
from .fountain import _chunk
from .quay_edges import _PAVING, find_shapes
from .quay_extension import _without_wall
from .quay_shape import bounds, landing, shape_rim, wall_style
from .reclamation import (_LAND, _check_features, _corners, _grade, _records,
                          _write_shore)


def _read(path):
    if path.suffix.lower() != ".sav" or path.stat().st_size > 64 * 1024**2:
        raise ValueError("Choose a supported .sav file.")
    return _parse(path.read_bytes())


def _parse(data):
    root = _one(list(_chunks(data, 0, len(data))), b"ANNOADDON1")
    if len(root) + 16 != len(data):
        raise ValueError("Only a standalone Add-On save is supported.")
    rows = list(_chunks(root, 0, len(root)))
    if (len(_one(rows, b"ALIASNAME")) != 128 or len(_one(rows, b"GUID")) != 16
            or len(_one(rows, b"WELT")) != 32
            or sha256(_one(rows, b"WARETYPE")).hexdigest() != GOODS[False]):
        raise ValueError("Use a single-player Add-On save with Food Overhaul off.")
    if _sites(rows):
        raise ValueError("Use saves without pending foundation plans.")
    return data, rows


def _target(current, previous, point=None):
    if any(_one(current, k) != _one(previous, k) for k in (b"GUID", b"WELT")):
        raise ValueError("Both saves must come from the same game.")

    def islands(rows):
        return [(index, isle) for index, (tag, isle) in enumerate(rows) if tag == b"INSEL5"]

    now, old = islands(current), islands(previous)
    if [i[:12] for _, i in now] != [i[:12] for _, i in old]:
        raise ValueError("The island layout differs between saves.")
    matches = []
    for (index, isle), (_, prior) in zip(now, old, strict=True):
        decks, earlier = find_shapes(isle), find_shapes(prior)
        if point is not None:
            west, north = unpack_from("<HH", isle)
            local = point[0]-west, point[1]-north
            matches.extend((index, prior, deck) for deck in decks if local in deck[0]
                           and all(old[0].isdisjoint(deck[0]) for old in earlier))
            continue
        if any(deck not in decks for deck in earlier):
            raise ValueError("An earlier quay changed. Only independent new quays can be removed.")
        matches.extend((index, prior, deck) for deck in decks if deck not in earlier)
    if point is not None and len(matches) != 1:
        raise ValueError("Choose one intact new quay with a recorded seabed.")
    if len(matches) != 1:
        raise ValueError("The saves must differ by exactly one intact new quay.")
    return matches[0]


def _check_units(rows, isle, work):
    west, north = unpack_from("<HH", isle)
    for tag, player in rows:
        if tag != b"SPIELER":
            continue
        for kind, body in _fields(player, 8):
            if kind == b"SOLDAT":
                if len(body) < 16:
                    raise ValueError("Incomplete soldier position.")
                x, y = unpack_from("<ff", body, 8)
                if not isfinite(x) or not isfinite(y) or (int(x)-west, int(y)-north) in work:
                    raise ValueError("Move soldiers off the quay before removing it.")


def _sectors(parts):
    sectors = {}
    for key, data in parts:
        if key in (b"HEIGHT", b"GFXID", b"GELAENDE", b"PROD2"):
            ident = key, data[:6]
            if ident in sectors:
                raise ValueError("Repeated terrain or building sector.")
            sectors[ident] = data
    return sectors


def _restore(current, original, expected, width, height, work, dimensions, *, block, selected=False):
    """Keep the live record order and every byte outside the proven work area."""
    now, old, built = map(_sectors, (current, original, expected))
    if now.keys() != old.keys() or now.keys() != built.keys():
        raise ValueError("The shore sector layouts differ.")
    grid = _grid(current, b"HEIGHT", width, height, 1)
    if not selected and (grid != _grid(expected, b"HEIGHT", width, height, 1) or
                         _grid(current, b"GFXID", width, height, 2) != _grid(expected, b"GFXID", width, height, 2)):
        raise ValueError("The terrain does not match the earlier save plus this quay.")
    if not selected and _one(current, b"FRUCHTBAR") != _one(expected, b"FRUCHTBAR"):
        raise ValueError("The fertility grid differs from the expected quay.")
    # A targeted removal can share the island with later decks. Compare
    # all vertices bordering affected tiles and restore only the proven
    # edits. Never copy a neighbouring deck from the reference save.
    corners = {(x+dx, y+dy) for x, y in work for dx in (0, 1) for dy in (0, 1)}

    def patch(key, part):
        if key == b"FRUCHTBAR":
            x, y, w, h, start = 0, 0, width, height, 0
            before, after = _one(original, key), _one(expected, key)
        else:
            x, y, w, h = unpack_from("<HHBB", part)
            start = 6
            before, after = old[key, part[:6]], built[key, part[:6]]
        size = 2 if key == b"GFXID" else 1
        if any(len(s) != start + size*w*h for s in (part, before, after)):
            raise ValueError("Invalid terrain sector size.")
        block = bytearray(part)
        for u, v in corners if key == b"HEIGHT" else work:
            if x <= u < x+w and y <= v < y+h:
                i = start + size*((v-y)*w+u-x)
                if part[i:i+size] != after[i:i+size]:
                    raise ValueError("This shore no longer matches the original construction.")
                block[i:i+size] = before[i:i+size]
        return bytes(block)

    restored = bytearray()
    for key, part in current:
        _check_features(key, part, work)
        if key in (b"GELAENDE", b"PROD2", b"FLUESSE"):
            # Check rotated footprints even for anchors in a neighbouring sector.
            # No production, roads, fishery or foot quay may remain on the slope.
            _records(key, part, width, height, dimensions, work, set(), grid, {})
        if key in (b"HEIGHT", b"GFXID", b"FRUCHTBAR"):
            part = patch(key, part)
        elif key == b"GELAENDE":
            x, y = unpack_from("<HH", part)

            def split(data):
                inside, outside = [], []
                for i in range(6, len(data), 6):
                    dx, dy = unpack_from("<bb", data, i+4)
                    (inside if (x+dx, y+dy) in work else outside).append(data[i:i+6])
                return inside, outside

            live, keep = split(part)
            planned, _ = split(built[key, part[:6]])
            # A road or house consumes the blank grass record on paving.
            # Demolition can leave that record absent. Object footprints
            # and production orders were checked separately. Require all
            # other terrain, including fish on the slopes, to match exactly.
            observed, predicted = Counter(live), Counter(planned)
            for record in predicted - observed:
                word, flags, level, dx, dy = unpack_from("<HBBbb", record)
                if (x+dx, y+dy) not in block or (word, flags, level) != (2, 0, _LAND):
                    raise ValueError("The original ground no longer matches the deck.")
            if observed - predicted:
                raise ValueError("The quay or its underwater slope is no longer empty.")
            previous, _ = split(old[key, part[:6]])
            if previous or live:
                part = part[:6] + b"".join(keep + previous)
        restored.extend(_chunk(key, part))
    return restored


def _remove(current, previous, dimensions, title, *, point=None):
    alias = title.encode("cp1252")
    if not 1 <= len(alias) <= 31 or not title.isprintable():
        raise ValueError("Use a short, printable game title (1 to 31 characters).")
    index, prior, (block, side, rim) = _target(current, previous, point)
    isle = current[index][1]
    width, height = unpack_from("<HH", isle, 4)
    plot = bounds(block)
    owned, production = _city_access(current, isle, *plot)
    # The live reference is a snapshot of the seabed for the whole
    # world. Settlement borders may have grown since the first quay.
    # Require current ownership of the entire site, including slopes.
    # Keep the stricter two-save comparison for the standalone command.
    if point is None:
        earlier, orders = _city_access(previous, prior, *plot, historical=True)
        owned = owned & earlier
        production = production | orders
    parts = list(_chunks(isle, 12, len(isle)))
    original = list(_chunks(prior, 12, len(prior)))
    grid = _grid(original, b"HEIGHT", width, height, 1)
    approach = landing(block, side, grid, width)
    if not approach <= owned or any(_corners(grid, width, *p) != (_LAND,)*4 for p in approach):
        raise ValueError("The shoreline does not match the quay.")
    wall_style(shape_rim(block, side, grid, width, original, dimensions), rim, dimensions)
    raised, changed = _grade(block, grid, width)
    work = changed | rim.keys()
    _check_units(current, isle, work)
    # Use the saved paving phase. A deck may have grown north or west.
    a, b = min(block)
    gfx = _grid(parts, b"GFXID", width, height, 2)
    i, j = _PAVING[unpack_from("<H", gfx, 2*(b*width+a))[0]]
    prediction = _write_shore(prior, original, a-i, b-j, dimensions, owned,
                              production, True, block, raised, changed | rim.keys(), rim)
    expected = list(_chunks(prediction, 12, len(prediction)))
    stripped = _without_wall(parts, rim)
    result = isle[:12] + _restore(stripped, original, expected, width, height, work, dimensions,
                                   block=block, selected=point is not None)
    others = tuple(deck for deck in find_shapes(isle) if deck[0] != block)
    if find_shapes(result) != others or (point is None and others != find_shapes(prior)):
        raise ValueError("Removal would affect another quay.")
    current = list(current)
    current[index] = (b"INSEL5", result)
    payload = b"".join(_chunk(k, alias.ljust(128, b"\0") if k == b"ALIASNAME" else v) for k, v in current)
    return _chunk(b"ANNOADDON1", payload), (*plot, side)


def remove(source: Path, before: Path, output: Path, *, archive: Path, title: str):
    """Write a separate save, never changing either input or refunding materials."""
    source, before = checked_path(source), checked_path(before)
    output = checked_path(output, exists=False)
    if output.suffix.lower() != ".sav" or output.exists():
        raise ValueError("Choose a new .sav destination.")
    snapshot, current = _read(source)
    reference, previous = _read(before)
    result, site = _remove(current, previous, definition_dimensions(checked_path(archive)), title)
    if source.read_bytes() != snapshot or before.read_bytes() != reference:
        raise ValueError("A save changed during removal. Wait for saving to finish.")
    with output.open("xb") as stream:
        stream.write(result)
    return site
