"""Plan a complete Venetian crossing using existing walkable pier pieces.

The rectangle in the reply is always in row-major order. The original
clicks stay in the header so the city thread can independently verify them.
No seabed edits, state files or inferred bridge ownership are needed.
"""

from itertools import product
from struct import iter_unpack, pack, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .quay import AUTO_LOW, AUTO_RAISED, QUAY, REMOVE_BRIDGE
from .quay_edges import _PIERS
from .reclamation import _check_features, _corners, _require_owned, TileError
from .waterfront_set import BRIDGE_END, FOOTBRIDGE, POSTS, RAISED_BRIDGE, _COST


BRIDGE_BASE = 1420
ARCH_IDS = tuple(range(BRIDGE_BASE, BRIDGE_BASE+8))
# Ordered pairs of outside rails around an open middle. The last two
# entries carry a roof, including both ends of a short covered arch.
_RAMPS, _SPANS = ARCH_IDS[:3], ARCH_IDS[3:6]
_ROOF, _PORTAL = ARCH_IDS[6:]
_PIECES = (FOOTBRIDGE, RAISED_BRIDGE, BRIDGE_END)
_WIDE = (*_PIECES, QUAY, POSTS)
_STRAIGHT = _PIERS.keys() - {3981}
_FLAT = (48,)*4


class AmbiguousBridgeAxis(ValueError):
    """A low crossing needs its second point to determine its direction."""


def crossing_quote(ident, count, *, short=False, lanes=1):
    """Price each lane of a raised crossing as two ramps plus its span."""
    from .live_plan import LIMIT

    if ident not in (AUTO_LOW, AUTO_RAISED, REMOVE_BRIDGE) or not 1 <= count < LIMIT:
        raise ValueError("Invalid bridge length.")
    if type(lanes) is not int or not 1 <= lanes <= (3 if ident == AUTO_RAISED else 4) or count % lanes:
        raise ValueError("Invalid bridge width.")
    if ident == REMOVE_BRIDGE:
        return (0, 0, 0, 0)
    if ident == AUTO_LOW:
        return tuple(v*count for v in _COST[FOOTBRIDGE])
    if count < (2 if short else 3)*lanes:
        raise ValueError("Leave a bridge span between the two ramps.")
    return tuple(2*lanes*end + (count-2*lanes)*span
                 for end, span in zip(_COST[BRIDGE_END], _COST[RAISED_BRIDGE]))


def _objects(parts, dimensions, width, height):
    """Index real anchors and exclude every tile under larger objects."""
    occupied = {}
    for tag, data in parts:
        if tag not in (b"GELAENDE", b"PROD2", b"FLUESSE"):
            continue
        if len(data) < 6 or (len(data)-6) % 6:
            raise ValueError("Incomplete shore object list.")
        x, y = unpack_from("<HH", data)
        for word, flags, level, dx, dy in iter_unpack("<HBBbb", data[6:]):
            u, v = x+dx, y+dy
            a, b = dimensions.get(word & 0x3fff, (0, 0))
            if word & 0x4000:
                a, b = b, a
            if not (0 <= u < u+a <= width and 0 <= v < v+b <= height):
                raise ValueError("Unknown or out-of-bounds shore object.")
            if a == b == 1 and not flags and level == 48 and tag != b"FLUESSE":
                occupied[u, v] = word if (u, v) not in occupied else -1
            else:
                for p in product(range(u, u+a), range(v, v+b)):
                    occupied[p] = -1
    return occupied


def _landing(u, v, dx, dy, objects, levels, width, owned):
    """A straight quay wall must lead to the same dry ground as a beach."""
    from .live_plan import _PATHS

    point = u+dx, v+dy
    obj = objects.get(point, 0) & 0x3fff
    if obj in _STRAIGHT:
        z = _corners(levels, width, *point)
        angle = {(0, -1): 0, (-1, 0): 1, (0, 1): 2, (1, 0): 3}[dx, dy]
        if point not in owned or objects[point] >> 14 != angle or not 32 <= min(z) < max(z) == 48:
            return False
        point = u+2*dx, v+2*dy
        obj = objects.get(point, 0) & 0x3fff
    return (point in owned and (obj in (0, 2) or obj in _PATHS)
            and _corners(levels, width, *point) == _FLAT)


def _span(start, end, tool, objects, levels, width, height, owned, angle, arches):
    a, b = start
    c, d = end
    if a != c and b != d:
        raise ValueError("Align both bridge ends on one straight line.")
    modern = angle is not None
    lanes = 1+angle if modern and tool == AUTO_LOW else 1
    if arches and tool == AUTO_RAISED and angle in (1, 2):
        lanes = 1+angle
    vertical = int(b != d)
    x, y = min(a, c), min(b, d)
    count = 1+abs(a-c)+abs(b-d)
    if tool == REMOVE_BRIDGE:
        word = objects.get(start, 0)
        if arches and word & 0x3fff in ARCH_IDS:
            pieces = ARCH_IDS
        else:
            pieces = _WIDE if modern and word & 0x3fff in (FOOTBRIDGE, POSTS, QUAY) else _PIECES
        if word & 0x3fff not in pieces:
            raise TileError("Choose a complete bridge.", start)
        if start == end:
            vertical = word >> 14 & 1
        dx, dy = 1-vertical, vertical
        if start == end:
            while objects.get((x-dx, y-dy), 0) & 0x3fff in pieces:
                x, y = x-dx, y-dy
            while objects.get((x+count*dx, y+count*dy), 0) & 0x3fff in pieces:
                count += 1
        if pieces != _PIECES:
            # A crossing is a complete rectangle. Verify all stone pieces,
            # opposed posts and any historical rails before removing it.
            while objects.get((x-dy, y-dx), 0) & 0x3fff in pieces:
                x, y = x-dy, y-dx
            while objects.get((x+lanes*dy, y+lanes*dx), 0) & 0x3fff in pieces:
                lanes += 1
            if lanes > 4:
                raise TileError("Select a complete bridge including both ends.", start)
    elif start == end and tool == AUTO_LOW:
        axes = [j for j in (0, 1)
                if all(_landing(x, y, (1-j)*s, j*s, objects, levels, width, owned) for s in (-1, 1))]
        if len(axes) != 1:
            raise AmbiguousBridgeAxis("Choose two clear bridge ends.")
        vertical, = axes
    crossing_quote(tool, count*lanes, short=modern, lanes=lanes)
    dx, dy = 1-vertical, vertical
    w, h = (lanes, count) if vertical else (count, lanes)
    if not (3 <= x <= width-w-4 and 3 <= y <= height-h-4):
        raise ValueError("Keep the crossing inside the island's terrain boundary.")
    clear = False
    for lane in range(lanes):
        through = True
        for i, sign in ((0, -1), (count-1, 1)):
            u, v = x+dx*i+dy*lane, y+dy*i+dx*lane
            if not _landing(u, v, sign*dx, sign*dy, objects, levels, width, owned):
                raise TileError("Choose a clear, owned bridge landing at each end.", (u, v))
            # The bollard's 000/111/111 walk mask is open along the wall
            # only. A wider bridge can use another unobstructed lane.
            if objects.get((u+sign*dx, v+sign*dy), 0) & 0x3fff == 3988:
                through = False
                blocked = u, v
        clear |= through
    if modern and tool != REMOVE_BRIDGE and not clear:
        raise TileError("Choose a clear bridge landing away from the bollard.", blocked)
    return vertical, count, lanes, (x, y, w, h)


def _surviving_sides(objects, origin, axis, length, lanes):
    """Recognise only complete bank-to-bank lanes left by native demolition.

    The first ramp identifies each lane. Require an ordered subset of the
    three possible sides and validate all other pieces against it below.
    Never reconstruct missing cells, broaden the footprint or infer ownership.
    """
    x, y = origin
    sides = []
    for lane in range(lanes):
        point = x+lane*axis, y+lane*(1-axis)
        piece = objects.get(point, 0) & 0x3fff
        side = piece-BRIDGE_BASE if axis else BRIDGE_BASE+2-piece
        if not 0 <= side <= 2 or (sides and side <= sides[-1]):
            raise TileError("Select a complete bridge including both ends.", point)
        sides.append(side)
    # A centre lane can only have belonged to a three-lane crossing.
    original = 3 if 1 in sides else 2
    crossing_quote(REMOVE_BRIDGE, length*original, lanes=original)
    return sides


def _piece(high, axis, length, lanes, pos, lane, rails, covered, sides=None):
    """Keep the axis in every piece's rotation for removal after reload."""
    entrance = pos in (0, length-1)
    if high:
        # Recorded ramp pairs are 2/0 on X and 1/3 on Y. A short arch
        # places them back to back with no navigable middle piece.
        angle = (3*axis if pos else 2-axis) if entrance else axis
        if covered:
            piece = _PORTAL if entrance else _ROOF
        elif sides is not None or lanes > 1:
            # The opposite ramp is rotated 180 degrees. Reverse the
            # artwork order at that end to keep the rail on the outside.
            side = sides[lane] if sides is not None else (0 if lane == 0 else 2 if lane == lanes-1 else 1)
            piece = (_RAMPS if entrance else _SPANS)[2-side if angle >= 2 else side]
        else:
            piece = BRIDGE_END if entrance else RAISED_BRIDGE
        return piece | angle << 14
    if lanes == 1:
        return FOOTBRIDGE | axis << 14
    if lane in (0, lanes-1):
        if rails and (length < 3 or not entrance):
            return FOOTBRIDGE | (axis+2 if lane else axis) << 14
        # A continuous stone walkway with pairs of posts pointing out
        # over the water. Give long runs one or two extra pairs only.
        inset = (length-1)//3 if length >= 10 else length//2 if length >= 7 and length%2 else -1
        if entrance or min(pos, length-1-pos) == inset:
            return POSTS | (axis if lane else axis+2) << 14
    return QUAY | (axis+2) << 14


def crossing(island, owned, dimensions, start, end, ident, angle=None):
    """Plan a row of spans or a one- to four-tile wide pedestrian crossing.

    With no angle the district release keeps its legacy single-lane rules.
    Width expands along increasing map coordinates, independent of click order.
    Only archives with the complete matching raised set use its new rotations.
    """
    if angle is not None and (type(angle) is not int or not 0 <= angle <= 3):
        raise ValueError("Invalid bridge rotation.")
    if len(island) < 12:
        raise ValueError("Incomplete bridge crossing map.")
    width, height = unpack_from("<HH", island, 4)
    if not (13 <= width <= 256 and 13 <= height <= 256 and all(
            3 <= x < width-4 and 3 <= y < height-4 for x, y in (start, end))):
        raise ValueError("Keep the crossing inside the island's terrain boundary.")
    parts = list(_chunks(island, 12, len(island)))
    levels = _grid(parts, b"HEIGHT", width, height, 1)
    objects = _objects(parts, dimensions, width, height)
    arches = angle is not None and any(i in dimensions for i in ARCH_IDS)
    if arches and any(dimensions.get(i) != (1, 1) for i in ARCH_IDS):
        raise ValueError("Unexpected bridge arch dimensions.")
    axis, length, lanes, rect = _span(start, end, ident, objects, levels, width, height, owned, angle, arches)
    left, top, w, h = rect
    count = w*h
    remove = ident == REMOVE_BRIDGE
    first = objects.get((left, top), 0) & 0x3fff
    high = ident == AUTO_RAISED or remove and first in (BRIDGE_END, *_RAMPS, _PORTAL)
    covered = arches and (first == _PORTAL if remove else ident == AUTO_RAISED and angle == 3)
    pieces = _PIECES if high or angle is None else _WIDE
    if any(dimensions.get(piece) != (1, 1) for piece in pieces):
        raise ValueError("Unexpected bridge span dimensions.")
    footprint = set(product(range(left, left+w), range(top, top+h)))
    _require_owned(footprint, owned, "The settlement must own the complete bridge.")
    for tag, data in parts:
        _check_features(tag, data, footprint)
    if high and (lanes > (1 if covered else 3) or length < (2 if angle is not None else 3)):
        raise ValueError("Choose a complete bridge with both ends.")
    sides = None
    if remove and arches and first in _RAMPS:
        sides = _surviving_sides(objects, (left, top), axis, length, lanes)
    # Only a complete old layout may contain rails. Never fall back to
    # accepting a different design for an individual missing stone.
    rails = remove and lanes > 1 and any(objects.get(p, 0) & 0x3fff == FOOTBRIDGE for p in footprint)
    words = []
    clear = high and not remove and length >= 10
    neighbours = (*pieces, *ARCH_IDS)
    for row in range(count):
        x, y = left+row%w, top+row//w
        i, lane = (y-top, x-left) if axis else (x-left, y-top)
        word = _piece(high, axis, length, lanes, i, lane, rails, covered, sides)
        p = x, y
        z = _corners(levels, width, x, y)
        if max(z) > 48 or min(z) >= 48 or max(z)-min(z) > 16:
            raise TileError("Place the bridge on clear water.", p)
        if i in (0, length-1) and not any(16 <= v < 48 for v in z):
            raise TileError("Choose a shallow bridge landing.", p)
        if remove:
            if objects.get(p) != word:
                raise TileError("Select a complete bridge including both ends.", p)
        elif p in objects:
            raise TileError("Shore occupied by an object on the bridge crossing.", p)
        if any(objects.get((x+s*axis, y+s*(1-axis)), 0) & 0x3fff in neighbours
               for s in (-1, 1) if not 0 <= lane+s < lanes):
            raise TileError("Keep the bridge crossing separate from adjacent bridges.", p)
        words.append(word)
        # A ship crosses the whole deck perpendicular to the walkway.
        # Evaluate the central channel at every lane, in either axis.
        mid = i-length//2
        if (-4 <= mid < 4 and max(z) > 32) or (-2 <= mid < 2 and max(z) > 8):
            clear = False
    body = pack("<8BHBB", *rect, *start, *end, count, clear, lanes-1) + pack(f"<{count}H", *words)
    return b"QBRG" + pack("<I", len(body)) + body
