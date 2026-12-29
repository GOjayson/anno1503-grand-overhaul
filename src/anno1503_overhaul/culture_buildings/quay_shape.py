"""Water-facing walls for one connected, irregular Venetian deck.

Use exactly the same geometry to preview a join and to recognize the deck
after a reload. No placement history or inferred rectangles are needed.
"""

from itertools import product

from .quay import BERTH
from .reclamation import _LAND, _corners, _mooring_rim, _trim_tips, TileError


_NORMAL = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
_NEAR = tuple(product((-1, 0, 1), repeat=2))
# New catalogues include section-aware wall commands and corner finishes.
SECTION_CATALOGUE = 1355
# Each point is a direction *towards the paving*, as seen from the wall.
_STRAIGHT = {(0, -1): 0, (-1, 0): 1, (0, 1): 2, (1, 0): 3}
_CORNER = {(-1, -1): 0, (-1, 1): 1, (1, 1): 2, (1, -1): 3}


def surrounding(block):
    return {(x+dx, y+dy) for x, y in block for dx, dy in _NEAR} - block


def bounds(block):
    xs, ys = zip(*block)
    x, y = min(xs), min(ys)
    return x, y, max(xs)-x+1, max(ys)-y+1


def landing(block, side, grid=None, width=None):
    """Return original shore contacts, never vertices shared only diagonally."""
    if side == "O":
        return set()
    if side == "C":
        neighbours = {(u+dx, v+dy) for u, v in block for dx, dy in _STRAIGHT} - block
        return {p for p in neighbours if _corners(grid, width, *p) == (_LAND,)*4}
    dx, dy = _NORMAL[side]
    outer = max(dx*x+dy*y for x, y in block)
    points = {(x+dx, y+dy) for x, y in block if dx*x+dy*y == outer}
    _, _, w, h = bounds(points)
    if w*h != len(points):
        return set()
    return points


def coast_side(block, grid, width):
    """Classify by permanent terrain alone, before building or after loading.

    Preserve the old open-sided model on a full landing, including its
    two short landward tips. Other coastlines omit only actual dry tiles.
    """
    dry = {p for p in surrounding(block) if _corners(grid, width, *p) == (_LAND,)*4}
    if not dry:
        return "O"
    if not landing(block, "C", grid, width):
        raise TileError("The coast blocks the wall. Diagonal land is not an entrance.", min(dry))
    for side, (dx, dy) in _NORMAL.items():
        edge = landing(block, side)
        if edge and edge <= dry:
            front = max(dx*u+dy*v for u, v in block)
            if all(dx*u+dy*v >= front for u, v in dry):
                return side
    return "C"


def coastal_envelope(block, grid, width):
    """Include dry inlets for the basin check only. They are never paid paving."""
    x, y, w, h = bounds(block)
    return block | {p for p in product(range(x, x+w), range(y, y+h))
                    if p not in block and _corners(grid, width, *p) == (_LAND,)*4}


def _piece(local, u, v, left, top):
    """Inside turns touch two edges. Outside turns touch one diagonal."""
    adjacent = [(a, b) for a, b in _STRAIGHT if (u+a, v+b) in local]
    if len(adjacent) == 1:
        direction = _STRAIGHT[adjacent[0]]
        if direction == 0:
            end = (u+1, v-1) not in local
            ident = 3983 if end else (3982, 3977, 3977, 3983)[(u-left) % 4]
        elif direction == 2:
            ident = 3974
        else:
            models = (3974, 3975, 3974, 3988) if direction == 1 else (3974, 3988, 3974, 3975)
            ident = models[(v-top) % 4]
        return ident, direction
    if len(adjacent) == 2:
        corner = tuple(map(sum, zip(*adjacent)))
        if corner in _CORNER and (u+corner[0], v+corner[1]) in local:
            return 3981, _CORNER[corner]
    if not adjacent:
        diagonal = [angle for (a, b), angle in _CORNER.items() if (u+a, v+b) in local]
        if len(diagonal) == 1:
            return 3981, diagonal[0]
    raise ValueError("The new wall would leave an ambiguous corner.")


def _original_rim(block, side, grid, width, parts, dimensions):
    x, y, w, h = bounds(block)
    if side in ("O", "C"):
        rim = {}
        for point in surrounding(block):
            if _corners(grid, width, *point) == (_LAND,)*4:
                if side == "O":
                    raise TileError("Leave clear water around an offshore island.", point)
                continue
            ident, direction = _piece(block, *point, x, y)
            if dimensions.get(ident) != (1, 1):
                raise ValueError(f"Unexpected Venetian pier footprint for {ident}")
            rim[point] = ident | direction << 14
        if not any(word & 0x3fff == 3981 for word in rim.values()):
            raise ValueError("The coast blocks the wall. Choose a site with an open corner.")
        return rim
    if len(block) == w*h:
        return _mooring_rim(x, y, side, grid, width, parts, dimensions, w, h)
    # Rotate into the model's north-shore frame and back. This keeps the
    # seaward stairs, post sequences and handed corners on the correct side.
    dx, dy = _NORMAL[side]
    turns = "NESW".index(side)
    local = {(-dy*x+dx*y, -dx*x-dy*y) for x, y in block}
    left, top, _, _ = bounds(local)
    first, last = min(u for u, v in local if v == top), max(u for u, v in local if v == top)
    rim, tips = {}, set()
    for u, v in surrounding(local):
        if v < top:
            continue
        point = -dy*u-dx*v, dx*u-dy*v
        if v == top and u in (first-1, last+1):
            tips.add(point)
            if _corners(grid, width, *point) == (_LAND,)*4:
                continue
        ident, direction = _piece(local, u, v, left, top)
        if dimensions.get(ident) != (1, 1):
            raise ValueError(f"Unexpected Venetian pier footprint for {ident}")
        rim[point] = ident | ((direction-turns) % 4) << 14
    return _trim_tips(rim, tips, parts)


def finish_corners(block, rim, dimensions):
    """Keep the original oriented turns and finish their two shoulders.

    Recesses have two flush stones on each return. Projecting turns get
    a single post on the clockwise flank. Flush stone wins overlaps on a
    short run. Keep both post shoulders for pre-section catalogues.
    """
    shoulders = {}
    for (x, y), word in rim.items():
        if word & 0x3fff != 3981:
            continue
        inside = any((x+dx, y+dy) in block for dx, dy in _STRAIGHT)
        for dx, dy in _STRAIGHT:
            point = x+dx, y+dy
            if point in rim and rim[point] & 0x3fff != 3981:
                flush = inside
                if SECTION_CATALOGUE in dimensions:
                    # Follow the same handedness even if the coast rotates.
                    flush |= (rim[point] >> 14) == (_STRAIGHT[dx, dy]+1) % 4
                    other = x+2*dx, y+2*dy
                    if (inside and other in rim and rim[other] & 0x3fff != 3981
                            and rim[other] >> 14 == rim[point] >> 14):
                        shoulders[other] = True
                shoulders[point] = flush or shoulders.get(point, False)
    if any(dimensions.get(i) != (1, 1) for i in (3974, 3975)):
        raise ValueError("Unexpected Venetian pier footprint at the corner.")
    return rim | {point: (rim[point] & 0xc000) | (3974 if flush else 3975)
                  for point, flush in shoulders.items()}


def shape_rim(block, side, grid, width, parts, dimensions):
    rim = _original_rim(block, side, grid, width, parts, dimensions)
    return finish_corners(block, rim, dimensions) if BERTH in dimensions else rim


def styled_rim(rim, style, dimensions):
    """Keep the original corners and all four orientations, changing only straight runs."""
    if style not in range(4):
        raise ValueError("Choose a Venetian wall style.")
    if not style:
        return rim
    result = {}
    for (u, v), word in rim.items():
        ident = word & 0x3fff
        if ident != 3981:
            ident = (3974, 3982 + ((u+v) & 1), 3977)[style-1]
        if dimensions.get(ident) != (1, 1):
            raise ValueError(f"Unexpected Venetian pier footprint for {ident}")
        result[u, v] = (word & 0xc000) | ident
    return result


def wall_style(canonical, wall, dimensions):
    """Recognize only a complete, correctly oriented preset, never a mix of loose piers."""
    for style in range(4):
        if styled_rim(canonical, style, dimensions) == wall:
            return style
    raise ValueError("The edge of the existing quay has changed.")


def _gaps(block, swap):
    """Water runs bounded by paving at both ends, including both wall tiles."""
    lines = {}
    for u, v in block:
        if swap:
            u, v = v, u
        lines.setdefault(v, []).append(u)
    for v, line in lines.items():
        line.sort()
        for a, b in zip(line, line[1:]):
            if b > a+1:
                yield v, a+1, b


def pieces(block):
    """Split paving or water at cardinal connections only."""
    unseen = set(block)
    while unseen:
        queue = [unseen.pop()]
        piece = set(queue)
        while queue:
            u, v = queue.pop()
            for dx, dy in _STRAIGHT:
                point = u+dx, v+dy
                if point in unseen:
                    unseen.remove(point)
                    piece.add(point)
                    queue.append(point)
        yield piece


def check_basin(old, merged, *, pools=False):
    """Keep compact recesses open and protect existing navigable channels."""
    channels = set()
    for swap in (False, True):
        # Ten cells between the two runs of paving leave eight for water.
        protected = {((v, u) if swap else (u, v))
                     for v, start, end in _gaps(old, swap) if end-start >= 10
                     for u in range(start, end)}
        channels.update(protected)
        for v, start, end in _gaps(merged, swap):
            point = (v, start) if swap else (start, v)
            if end-start < 3:
                raise TileError("The new wall would leave an ambiguous corner.", point)
            if end-start < 10 and point in protected:
                raise TileError("Leave eight open water tiles between canal walls.", point)

    # Distinguish enclosed water from open canals. Legacy construction
    # tools still reject every closed pool. New tools can opt into small
    # decorative basins, and separately check their ownership and actors.
    free = enclosed(merged)
    if free and not pools:
        raise TileError("The new wall would leave a closed pool.", min(free))
    # Capping the mouth of a wide U can trap water without narrowing
    # any of its individual cross-sections. Do not lose that route.
    if not free.isdisjoint(channels):
        trapped = (free & channels) - enclosed(old)
        if trapped:
            raise TileError("Leave eight open water tiles between canal walls.", min(trapped))
    for pool in pieces(free):
        if min(bounds(pool)[2:]) > 5:
            raise TileError("The new wall would leave a closed pool.", min(pool))
    return free


def enclosed(merged):
    # Flood-fill the open water in the padded box only, never the island.
    x, y, w, h = bounds(merged)
    free = set(product(range(x-2, x+w+2), range(y-2, y+h+2))) - merged - surrounding(merged)
    queue = [(x-2, y-2)]
    free.remove(queue[0])
    while queue:
        u, v = queue.pop()
        for a, b in _STRAIGHT:
            point = u+a, v+b
            if point in free:
                free.remove(point)
                queue.append(point)
    return free
