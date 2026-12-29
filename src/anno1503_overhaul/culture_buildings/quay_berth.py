"""Open and restore independent straight strips of a Venetian quay."""

from itertools import product
from struct import iter_unpack, unpack_from

from ..world_island_catalogue import _chunks
from .fountain import _chunk
from .quay import BERTH
from .quay_edges import _PAVING, _anchors, _plots, _run, complete, find_shapes, openings
from .quay_shape import (_STRAIGHT, bounds, coast_side, landing, shape_rim, styled_rim,
                         surrounding, wall_style)
from .quay_trim import _clearance, _layers
from .reclamation import _LAND, _corners, _records, _require_owned, TileError


def _straight(area, wall):
    """All selected faces must look towards the same row of paving."""
    if not area <= wall.keys() or any(wall[p] & 0x3fff == 3981 for p in area):
        return False
    angles = {wall[p] >> 14 for p in area}
    if len(angles) != 1:
        return False
    _, _, w, h = bounds(area)
    return (w if angles.pop() & 1 else h) == 1


def _repaired(island, parts, width, height, dimensions, terrain, edits):
    """Insert only the proposed replacement faces into a private validation copy."""
    result = bytearray(island[:12])
    for tag, body in parts:
        if tag == b"PROD2":
            body = _records(tag, body, width, height, dimensions, set(), set(), terrain, edits)
        result.extend(_chunk(tag, body))
    return bytes(result)


def _recover(island, parts, width, height, dimensions, terrain, paint, area, piers):
    """Accept a gap only if replacing it reconstructs one complete known wall."""
    paving = {(i % width, i // width) for i, (word,) in enumerate(iter_unpack("<H", paint))
              if word in _PAVING}
    matches = []
    for *_, block in _plots(paving, width, height, True):
        if not area <= surrounding(block):
            continue
        try:
            side = coast_side(block, terrain, width)
            canonical = shape_rim(block, side, terrain, width, parts, dimensions)
        except ValueError:
            continue
        if not _straight(area, canonical):
            continue
        # A tiny deck can lose the only piece differentiating plain stone
        # from the original pattern. Prefer the stock pattern in that case.
        for style in range(4):
            wall = styled_rim(canonical, style, dimensions)
            if any(p not in area and piers.get(p) != word for p, word in wall.items()):
                continue
            edits = {p: wall[p] for p in area}
            restored = _repaired(island, parts, width, height, dimensions, terrain, edits)
            if (block, side, wall) in find_shapes(restored):
                matches.append((block, side, wall))
                break
    if len(matches) != 1:
        raise ValueError("Select the complete empty gap in one quay wall.")
    return matches[0]


def berth(island, owned, dimensions, start, end):
    """Return original oriented pier words and True to remove or False to restore.

    No receipt is needed after reloading. Each open run is inferred from
    the surviving wall, paving and slope. A dock divides a long run into
    separately closable gaps on its two flanks.
    """
    x, y, w, h = bounds((start, end))
    width, height = unpack_from("<HH", island, 4)
    if (min(w, h) != 1 or max(w, h) >= 64 or not
            (2 <= x and x+w <= width-3 and 2 <= y and y+h <= height-3)):
        raise TileError("Select a straight strip of quay wall without corners.", end)
    area = set(product(range(x, x+w), range(y, y+h)))
    _require_owned(area, owned, "The settlement must own the complete selection.")
    parts = list(_chunks(island, 12, len(island)))
    terrain, paint, _ = _layers(parts, width, height)
    if BERTH in dimensions:
        target = next((deck for deck in find_shapes(island, dimensions)
                       if start in complete(deck[2])), None)
        if target is None:
            raise TileError("Select a straight strip of quay wall without corners.", start)
        block, side, real = target
        wall = complete(real)
        if not _straight(area, wall):
            raise TileError("Select a straight strip of quay wall without corners.", end)
        opening = start in real
        if opening and not area <= real.keys():
            raise TileError("Select a straight strip of quay wall without corners.", min(area-real.keys()))
        if not opening:
            occupied = area.intersection(real.occupied)
            if occupied:
                raise TileError("The berth is occupied.", min(occupied))
            free = {p: word for p, word in openings(real).items() if p not in real.occupied}
            run = _run(start, free)
            if area != run:
                raise TileError("Select the complete empty gap in one quay wall.", min(area ^ run))
    else:
        _, piers = _anchors(parts, width, height)
        opening = not area.isdisjoint(piers)
        if opening:
            target = next((deck for deck in find_shapes(island) if area <= deck[2].keys()), None)
            if target is None or not _straight(area, target[2]):
                raise TileError("Select a straight strip of quay wall without corners.", end)
            block, side, wall = target
            wall_style(shape_rim(block, side, terrain, width, parts, dimensions), wall, dimensions)
        else:
            block, side, wall = _recover(island, parts, width, height, dimensions, terrain, paint, area, piers)
        real = wall if opening else {p: word for p, word in wall.items() if p not in area}
    _require_owned(block | wall.keys() | landing(block, side, terrain, width), owned,
                   "Your settlement must own the complete existing deck and its walls.")
    edits = {p: wall[p] for p in sorted(area)}
    for (u, v), word in edits.items():
        dx, dy = next(delta for delta, angle in _STRAIGHT.items() if angle == word >> 14)
        z = _corners(terrain, width, u, v)
        if (u+dx, v+dy) not in block or not 32 <= min(z) < max(z) == _LAND:
            raise TileError("The edge of the existing quay has changed.", (u, v))
    after = {p: word for p, word in real.items() if p not in area} if opening else real | edits
    _clearance(parts, width, height, dimensions, edits, area, real, after, terrain, protect=area)
    return edits, opening
