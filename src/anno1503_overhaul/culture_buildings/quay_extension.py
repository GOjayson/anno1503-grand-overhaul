"""Join live blocks or legacy survey strips to intact commissioned decks."""

from itertools import product
from struct import iter_unpack, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .quay_edges import (_PAVING, complete, find_decks, find_shapes, observed_style,
                         preserve_berths)
from .quay_shape import (_NORMAL, check_basin, coast_side, coastal_envelope, enclosed,
                         landing, shape_rim, styled_rim, wall_style)
from .reclamation import (_LAND, _SIZE, _approach, _corners, _mooring_rim,
                          _raise_shore, _require_owned, _write_shore, TileError)


def _without_wall(parts, wall):
    """Only take out pieces proven to be part of this deck, once each."""
    pending = dict(wall)
    result = []
    for key, body in parts:
        if key == b"PROD2":
            left, top = unpack_from("<HH", body)
            # Scan even after the last removal to catch duplicate piers.
            # Copy unchanged runs, leaving unrelated sectors byte-identical.
            kept, start = bytearray(), 0
            for index, (word, flags, level, dx, dy) in enumerate(iter_unpack("<HBBbb", body[6:]), 1):
                point = left+dx, top+dy
                if point in wall:
                    if pending.pop(point, None) != word or flags or level != _LAND:
                        raise ValueError("The edge of the existing quay has changed.")
                    kept.extend(body[start:6*index])
                    start = 6*index + 6
            if start:
                body = bytes(kept) + body[start:]
        result.append((key, body))
    if pending:
        raise ValueError("The old quay wall is incomplete.")
    return result


def _gap(a, b):
    """Open tiles between the closest walls, excluding both wall tiles."""
    x, y, w, h = a[:4]
    u, v, s, t = b[:4]
    return max(u-x-w, x-u-s, v-y-h, y-v-t)-2


def _contact(deck, anchor, footprint):
    x, y, w, h, side, wall = deck
    u, v = anchor
    pw, ph = footprint
    if y-ph < v < y+h:
        if u+pw == x-1:
            return "W"
        if u == x+w+1:
            return "E"
    if x-pw < u < x+w:
        if v+ph == y-1:
            return "N"
        if v == y+h+1:
            return "S"
    return None


def clear_banks(x, y, w, h, others):
    """Keep the two walls plus eight open tiles clear of any other bank."""
    for block, _, _ in others:
        for u, v in block:
            if max(u-x-w, x-u-1, v-y-h, y-v-1) < 10:
                raise TileError("Leave eight open water tiles between quay walls.", (u, v))


def extend_shape(isle, anchor, footprint, dimensions, owned, decks, *, islands=False, style=None):
    """Move one live block onto the adjoining wall and rebuild the outline.

    An adjacent pier only qualifies when the same deck has paving directly
    behind it. Corner-only joins and ambiguous shifts are never inferred.
    """
    x, y = anchor
    w, h = footprint
    contacts = [(index, dx, dy) for index, (block, _, wall) in enumerate(decks)
                for side, (dx, dy) in _NORMAL.items()
                if any((u, v) in wall and (u+dx, v+dy) in block
                       for u, v in _approach(x, y, side, w, h))]
    if not contacts:
        return None
    if len(contacts) != 1:
        raise ValueError("Extend one wall at a time. Leave the opposite bank clear.")
    index, dx, dy = contacts[0]
    old, side, wall = decks[index]
    if side in ("O", "C") and not islands:
        raise ValueError("This copy cannot extend an offshore island or a partial coast.")
    x, y = x+dx, y+dy
    width, height = unpack_from("<HH", isle, 4)
    if not (4 <= x <= width-w-5 and 4 <= y <= height-h-5):
        raise ValueError("The extended deck needs four clear tiles inside the island boundary.")
    clear_banks(x, y, w, h, (deck for i, deck in enumerate(decks) if i != index))
    _require_owned(old | complete(wall).keys(), owned,
                   "Your settlement must own the complete existing deck and its walls.")
    parts = _without_wall(list(_chunks(isle, 12, len(isle))), wall)
    grid = _grid(parts, b"HEIGHT", width, height, 1)
    inherited = observed_style(old, side, grid, width, parts, dimensions, wall)
    if style is None:
        style = inherited
    before = coastal_envelope(old, grid, width) if side == "C" else old
    block, raised, changed = _raise_shore(grid, width, x, y, owned, w, h, district=True)
    merged = old | block
    if islands and side != "O":
        side = coast_side(merged, grid, width)
    approach = landing(merged, side, grid, width)
    if (not approach and side != "O") or any(_corners(grid, width, *p) != (_LAND,)*4 for p in approach):
        raise ValueError("The extended quay must still meet level, owned land along its entire shore.")
    _require_owned(approach, owned, "The settlement must own the shore connection.")
    after = coastal_envelope(merged, grid, width) if side == "C" else merged
    if not check_basin(before, after, pools=True) <= enclosed(before):
        raise ValueError("The new wall would leave a closed pool.")
    rim = styled_rim(shape_rim(merged, side, grid, width, parts, dimensions), style, dimensions)
    rim = preserve_berths(rim, wall, rebuild=True, reshape=True)
    if not wall.keys() <= block | rim.keys() or not old.isdisjoint(changed):
        raise ValueError("The new wall would leave a hole or change the old deck.")
    # A tuple of water, paving and rim words must suffice to recognize the
    # complete new shape after a save. Continue the existing paving origin.
    gfx = _grid(parts, b"GFXID", width, height, 2)
    a, b = min(old)
    i, j = _PAVING[unpack_from("<H", gfx, 2*(b*width+a))[0]]
    out = _write_shore(isle, parts, a-i, b-j, dimensions, owned, set(),
                       True, block, raised, changed | set(rim), rim)
    if (merged, side, rim) not in find_shapes(out, dimensions):
        raise ValueError("The resulting deck would have an incomplete wall or shore connection.")
    return out, ((x, y, side),)


def extend(isle, anchors, dimensions, owned, production, *, footprint=(_SIZE, _SIZE)):
    """Slide the strip one tile toward the old deck. Its far row becomes the new wall."""
    pw, ph = footprint
    decks = find_decks(isle)
    contacts = {(i, edge) for i, deck in enumerate(decks) for p in anchors
                if (edge := _contact(deck, p, footprint)) is not None}
    if not contacts:
        return None
    if len(contacts) != 1:
        raise ValueError("Extend one wall at a time. Leave the opposite bank clear.")
    index, edge = contacts.pop()
    old = decks[index]
    x, y, w, h, side, wall = old
    if side == edge:
        raise ValueError("Extend a wall facing the water, leaving the shore connection open.")
    dx, dy = {"W": (1, 0), "E": (-1, 0), "N": (0, 1), "S": (0, -1)}[edge]
    sites = tuple(sorted((u+dx, v+dy, side) for u, v in anchors))
    a, b = min(u for u, _, _ in sites), min(v for _, v, _ in sites)
    s = max(u for u, _, _ in sites) + pw - a
    t = max(v for _, v, _ in sites) + ph - b
    expected = set(product(range(a, a+s, pw), range(b, b+t, ph)))
    if (len(sites)*pw*ph != s*t or {(u, v) for u, v, _ in sites} != expected
            or (dx and ((b, t) != (y, h) or (a+s != x if dx > 0 else a != x+w)))
            or (dy and ((a, s) != (x, w) or (b+t != y if dy > 0 else b != y+h)))):
        length = h if dx else w
        if length == 2:
            raise ValueError("Use one aligned 2×2 plan to extend this short wall.")
        if length % _SIZE:
            raise ValueError(f"No plan fits the entire {length}-tile wall. Extend the other edge.")
        if footprint != (_SIZE, _SIZE) and length > 8:
            raise ValueError(f"Cover the entire {length}-tile wall with aligned 4×4 plans.")
        if footprint != (_SIZE, _SIZE):
            raise ValueError(f"Match the entire {length}-tile wall with one plan. "
                             "Align its edge with the end of the wall.")
        # A partial row can only be completed on this wall's own grid.
        # Overhangs and offsets are permanent obstructions, not free plans.
        offsets = [(v-y if dx else u-x) for u, v, _ in sites]
        if (len(sites)*_SIZE < length and
                all(0 <= n <= length-_SIZE and n % _SIZE == 0 for n in offsets) and
                (all(u == (x-_SIZE if dx > 0 else x+w) for u, _, _ in sites) if dx else
                 all(v == (y-_SIZE if dy > 0 else y+h) for _, v, _ in sites))):
            raise ValueError(f"Incomplete row. Cover the entire {length}-tile wall with aligned 4×4 plans.")
        raise ValueError(f"Cover the entire {length}-tile wall with aligned 4×4 plans. "
                         "Start at one end and leave no gaps.")
    merged = min(x, a), min(y, b), w+s if dx else w, h+t if dy else h, side
    mx, my, mw, mh, _ = merged
    width, height = unpack_from("<HH", isle, 4)
    if not (4 <= mx <= width-mw-5 and 4 <= my <= height-mh-5):
        raise ValueError("The extended deck needs four clear tiles inside the island boundary.")
    for other in decks:
        if other != old and _gap(merged, other) < min(8, _gap(old, other)):
            raise ValueError("This extension would narrow the canal. Leave eight open tiles between walls.")
    parts = _without_wall(list(_chunks(isle, 12, len(isle))), wall)
    grid = _grid(parts, b"HEIGHT", width, height, 1)
    existing = set(product(range(x, x+w), range(y, y+h)))
    if not existing <= owned or not wall.keys() <= owned:
        raise ValueError("Your settlement must own the complete existing deck and its walls.")
    if not all(p in owned and _corners(grid, width, *p) == (_LAND,)*4
               for p in _approach(mx, my, side, mw, mh)):
        raise ValueError("The extended quay must still meet level, owned land along its entire shore.")
    block, raised, changed = _raise_shore(grid, width, a, b, owned, s, t, district=True)
    style = wall_style(_mooring_rim(x, y, side, grid, width, parts, dimensions, w, h), wall, dimensions)
    rim = styled_rim(_mooring_rim(mx, my, side, grid, width, parts, dimensions, mw, mh),
                     style, dimensions)
    if not wall.keys() <= block | rim.keys() or not existing.isdisjoint(changed):
        raise ValueError("The new wall would leave a hole or change the old deck.")
    # Continue the original stone pattern, including when growing west
    # or north. Only the new area gets ground records and fertility edits.
    gfx = _grid(parts, b"GFXID", width, height, 2)
    i, j = _PAVING[unpack_from("<H", gfx, 2*(y*width+x))[0]]
    out = _write_shore(isle, parts, x-i, y-j, dimensions, owned, production,
                       True, block, raised, changed | set(rim), rim)
    if not any(d[:5] == merged for d in find_decks(out)):
        raise ValueError("The resulting deck would have an incomplete wall or shore connection.")
    return out, sites
