"""Split an empty deck or deepen a rectangular strip of open water.

The paid canal tool shares the removal proof with free demolition. Only
this tool may lower submerged shoals below their archived heights. A
positive depth result describes the local cross-section, not a ship route.
"""

from itertools import product
from struct import pack_into, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .quay_edges import SECTION_CATALOGUE, _PAVING, section_models
from .quay_shape import bounds
from .quay_trim import _clearance, _layers, trim
from .reclamation import _corners, _require_owned, _texture, TileError


def _lane(rect, levels, width, walls):
    """Prefer paired banks over aspect ratio, including short wide cuts."""
    x, y, w, h = rect
    lanes = []
    for swap in (False, True):
        u, v, length, span = (y, x, h, w) if swap else rect
        start, stop = u, u+length
        lo, hi = v+bool(walls), v+span-bool(walls)
        if lo >= hi:
            continue

        def point(i, j, swap=swap):
            return (j, i) if swap else (i, j)

        if walls:
            # A blind canal can end against a wall at one end.
            if all(point(start, j) in walls for j in range(lo, hi)):
                start += 1
            if all(point(stop-1, j) in walls for j in range(lo, hi)):
                stop -= 1
            if (start >= stop or
                    any(point(i, j) not in walls for i in range(start, stop) for j in (lo-1, hi))
                    or any(point(i, j) in walls for i, j in product(range(start, stop), range(lo, hi)))):
                continue
        paired = all(max(_corners(levels, width, *point(i, j))) >= 40
                     for i in range(start, stop) for j in (lo-1, hi))
        lanes.append(((paired, length), (point, start, stop, lo, hi)))
    if not lanes:
        raise ValueError("Cut a straight canal between two banks. Leave room for both walls and water.")
    return max(lanes, key=lambda lane: lane[0])[1]


def _recess(lane, selected, edits, dimensions, levels, width):
    """Dress a short blind inlet without changing its cut, cost or water."""
    point, start, stop, lo, hi = lane
    if not (2 <= stop-start <= 6 and 1 <= hi-lo <= 6):
        return False

    def closed(i):
        return all(point(i, j) in selected and edits.get(point(i, j), 1) != 1
                   for j in range(lo, hi))

    if closed(start-1) == closed(stop):
        return False
    back, mouth = (start-1, stop-1) if closed(start-1) else (stop, start)
    # A missing action may also be untouched land on the shore side.
    # Require submerged terrain across the whole mouth after dredging.
    outside = start-1 if back == stop else stop
    if any(edits.get(point(outside, j), 1) != 1 or max(_corners(levels, width, *point(outside, j))) > 32
           for j in range(lo, hi)):
        return False
    styles = {point(back, j): 3 if abs(2*j-(lo+hi-1)) <= 1 else 1 for j in range(lo, hi)}
    styles.update({point(mouth, j): 2 for j in (lo-1, hi)})
    for p, style in styles.items():
        word = edits.get(p, 1)
        if p not in selected or word == 1 or word & 0x3fff == 3981:
            return False
        if dimensions.get(section_models(*p)[style]) != (1, 1):
            raise ValueError("Unexpected Venetian landing footprint.")
    for p, style in styles.items():
        edits[p] = (edits[p] & 0xc000) | section_models(*p)[style]
    return True


def _deepen(levels, width, height, lane):
    """Keep 48→32→16→8 shoulders and a gentle transition at each mouth."""
    point, start, stop, lo, hi = lane
    margin = min(2, (hi-lo)//2)
    core = {point(u, v) for u, v in product(range(start, stop+1), range(lo+margin, hi-margin+1))}
    shoulder = {(x+dx, y+dy) for x, y in core for dx, dy in product((-1, 0, 1), repeat=2)}
    deep = bytearray(levels)
    changed = set()
    # First lower to 16 only if every touching tile is submerged. Never
    # touch land, beaches, pier faces or the outer terrain vertices.
    for target, vertices in ((16, shoulder), (8, core)):
        for x, y in vertices:
            pos = y*width+x
            if not (0 < x < width-1 and 0 < y < height-1) or deep[pos] <= target:
                continue
            tiles = set(product((x-1, x), (y-1, y)))
            if any(max(_corners(deep, width, *p)) > target+16 for p in tiles):
                continue
            deep[pos] = target
            changed.update(tiles)
    for p in changed:
        z = _corners(deep, width, *p)
        if max(z) > 32 or max(z)-min(z) > 16:
            raise TileError("Choose a gentler underwater slope.", p)
    return bytes(deep), changed


def _shipping(lane, levels, width):
    """Eight clear water tiles with a continuous four-tile deep centre."""
    point, start, stop, lo, hi = lane
    if hi-lo < 8:
        return False
    mid = (lo+hi)//2
    return all(max(_corners(levels, width, *point(u, v))) <= (8 if mid-2 <= v < mid+2 else 32)
               for u, v in product(range(start, stop), range(lo, hi)))


def canal(island, original, owned, dimensions, selected, *, survey=None):
    """Return heights, graphics, sparse actions, fertility and local ship depth."""
    selected = frozenset(selected)
    if not selected or len(selected) > 256 or len(original) < 12 or original[4:8] != island[4:8]:
        raise ValueError("Select up to 256 canal tiles with a matching original shoreline.")
    width, height = unpack_from("<HH", island, 4)
    rect = x, y, w, h = bounds(selected)
    if (len(selected) != w*h or not (3 <= x <= width-w-4 and 3 <= y <= height-h-4)):
        raise ValueError("Keep the canal inside the island's terrain boundary.")
    _require_owned(selected, owned, "The settlement must own the entire canal.")
    parts = list(_chunks(island, 12, len(island)))
    levels, paint, soil = _layers(parts, width, height)
    before = levels
    cut = any(unpack_from("<H", paint, 2*(v*width+u))[0] in _PAVING for u, v in selected)
    edits = {}
    if cut:
        levels, paint, edits, soil = trim(island, original, owned, dimensions, selected,
                                          allow_island=True)
    else:
        for p in selected:
            if max(_corners(levels, width, *p)) > 32:
                raise TileError("Dredge submerged water or cut an empty quay.", p)
    walls = {p for p, action in edits.items() if action != 1}
    if cut and not walls:
        raise ValueError("Leave a quay on each side of the canal.")
    lane = _lane(rect, levels, width, walls)
    deep, changed = _deepen(levels, width, height, lane)
    landing = cut and SECTION_CATALOGUE in dimensions and _recess(lane, selected, edits, dimensions, deep, width)
    if survey:
        if landing:
            survey(lane, deep, width, landing=True)
        else:
            survey(lane, deep, width)
    if not cut and changed.isdisjoint(selected):
        raise ValueError("No shoal to dredge here.")
    if not walls.isdisjoint(changed):
        raise ValueError("Dredging would undermine a quay wall.")
    _require_owned(changed, owned, "The settlement must own the entire canal slope.")
    # Demolition has already checked all old piers and the new banks.
    # Also check every other water tile, including the mouths and any
    # stationary cells inside a water-only selection.
    extra = (changed | selected) - edits.keys()
    if extra:
        _clearance(parts, width, height, dimensions, dict.fromkeys(extra, 1), extra, {}, {}, deep)
    edits.update(dict.fromkeys(changed, 1))
    base = _grid(list(_chunks(original, 12, len(original))), b"HEIGHT", width, height, 1)
    paint = bytearray(paint)
    for u, v in changed:
        # A slope shared with the bank keeps its own texture phase.
        if all(z <= natural for z, natural in zip(_corners(deep, width, u, v),
                                                 _corners(base, width, u, v))):
            pack_into("<H", paint, 2*(v*width+u), _texture(u, v, False, (), mooring=True))
    for (u, v), action in edits.items():
        new = _corners(deep, width, u, v)
        if max(new)-min(new) > 16:
            raise TileError("Choose a gentler underwater slope.", (u, v))
        if not (x-4 <= u < x+w+4 and y-4 <= v < y+h+4):
            # Only replacing an existing wall model may reach further,
            # when its repeat restarts at a newly cut corner.
            if action == 1 or new != _corners(before, width, u, v):
                raise ValueError("This cut exceeds the live work area.")
    return deep, bytes(paint), edits, bytes(soil), _shipping(lane, deep, width)
