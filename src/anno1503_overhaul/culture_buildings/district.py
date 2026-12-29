"""Join Venetian foundation plans and keep shipping lanes clear between banks."""

from dataclasses import dataclass
from itertools import product
from struct import unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .reclamation import (_LAND, _SIZE, _approach, _corners, _mooring_rim,
                          _raise_shore, _write_shore)


@dataclass(frozen=True)
class _Bank:
    x: int
    y: int
    w: int
    h: int
    side: str


def _banks(anchors, grid, width, height, owned):
    remaining = set(anchors)
    if len(remaining) != len(anchors):
        raise ValueError("Duplicate foundation survey")
    for x, y in sorted(remaining):
        if not (4 <= x <= width-9 and 4 <= y <= height-9):
            raise ValueError(f"Survey at {(x, y)} is too close to the island's terrain boundary. "
                             "Move the outer row of surveys toward the shore. "
                             "Leave four tiles for the underwater slope.")
    directions = {}
    banks = []
    while remaining:
        group = set()
        queue = [remaining.pop()]
        while queue:
            u, v = queue.pop()
            group.add((u, v))
            for p in ((u-4, v), (u+4, v), (u, v-4), (u, v+4)):
                if p in remaining:
                    remaining.remove(p)
                    queue.append(p)
        xs, ys = zip(*group)
        x, y = min(xs), min(ys)
        w, h = max(xs)-x+_SIZE, max(ys)-y+_SIZE
        if w*h != len(group)*_SIZE**2:
            raise ValueError("Join surveys along full edges to form a solid rectangle")
        options = [s for s in "NESW" if all(
            p in owned and _corners(grid, width, *p) == (_LAND,)*4
            for p in _approach(x, y, s, w, h))]
        if len(options) != 1:
            raise ValueError(f"The {w}×{h} bank at {(x, y)} needs exactly one full side against "
                             "level, owned land. Keep all plan tiles on the water side. "
                             "For an extension, check that the original wall is intact. "
                             "Roads can replace wall pieces with ordinary piers.")
        banks.append(_Bank(x, y, w, h, options[0]))
        directions.update({p: options[0] for p in group})
    return banks, tuple((x, y, directions[x, y]) for x, y in sorted(anchors))


def _lanes(banks):
    """Yield cross-section bounds and long-axis extent in a common frame."""
    if len(banks) == 1:
        return
    sides = {b.side for b in banks}
    opposing = sides in ({"N", "S"}, {"W", "E"})
    if not opposing and len(sides) != 1:
        raise ValueError("Use opposing shores or parallel quays along one shore")
    # Normalize to water running along the horizontal axis.
    swap = sides == {"W", "E"} or sides in ({"N"}, {"S"})
    ordered = sorted((b.y, b.x, b.h, b.w, b.side) if swap else
                     (b.x, b.y, b.w, b.h, b.side) for b in banks)
    if len({(x, w) for x, y, w, h, side in ordered}) != 1:
        raise ValueError("Align the full length of the canal banks")
    x, _, w, _, _ = ordered[0]
    start, stop = x-3, x+w+3
    if opposing:
        if [b[-1] for b in ordered] != list("WE" if swap else "NS"):
            raise ValueError("The two seaward fronts must face each other")
    else:
        # A slip has one mouth and ends at the original shore.
        if w < 8:
            raise ValueError("Project parallel banks at least two surveys from shore")
        if sides <= {"W", "N"}:
            start = x+3
        else:
            stop = x+w-3
    for a, b in zip(ordered, ordered[1:]):
        lo, hi = a[1]+a[3]+1, b[1]-1
        if hi-lo < 8:
            raise ValueError("Leave at least eight open water tiles between pier walls")
        yield swap, start, stop, lo, hi


def _dredge(banks, raised, width, changed):
    """Lower submerged shoals only. Preserve both tapered walls and dry land."""
    channel = set()
    for swap, start, stop, lo, hi in _lanes(banks):
        def point(u, v):
            return (v, u) if swap else (u, v)

        # The middle four tiles are deep. The two rows on either side
        # accommodate the outer steps of the foundation's underwater slope.
        mid = (lo+hi)//2
        for u, v in product(range(start, stop), range(lo, hi)):
            p = point(u, v)
            if max(_corners(raised, width, *p)) > 32:
                raise ValueError(f"Canal blocked by land or a beach at {p}")
            channel.add(p)
        for u, v in product(range(start, stop+1), range(mid-3, mid+4)):
            x, y = point(u, v)
            limit = 16 if abs(v-mid) == 3 or u in (start, stop) else 8
            i = y*width+x
            if raised[i] > limit:
                raised[i] = limit
                changed.update(product((x-1, x), (y-1, y)))
        for p in changed:
            z = _corners(raised, width, *p)
            if max(z)-min(z) > 16:
                raise ValueError(f"Choose a gentler underwater slope near {p}")
    return channel


def build_district(isle, anchors, dimensions, owned, production):
    width, height = unpack_from("<HH", isle, 4)
    if max(width, height) > 256:
        raise ValueError("Unsupported island size")
    parts = list(_chunks(isle, 12, len(isle)))
    grid = _grid(parts, b"HEIGHT", width, height, 1)
    banks, sites = _banks(anchors, grid, width, height, owned)
    raised = bytearray(grid)
    block, changed, rim = set(), set(), {}
    for bank in banks:
        x, y, w, h = bank.x, bank.y, bank.w, bank.h
        deck, raised, affected = _raise_shore(raised, width, x, y, owned, w, h, district=True)
        edge = _mooring_rim(x, y, bank.side, grid, width, parts, dimensions, w, h)
        if not affected.isdisjoint(changed) or not edge.keys().isdisjoint(rim):
            raise ValueError("District banks or slopes overlap")
        block.update(deck)
        changed.update(affected)
        rim.update(edge)
    channel = _dredge(banks, raised, width, changed)
    result = _write_shore(isle, parts, min(b.x for b in banks), min(b.y for b in banks),
                          dimensions, owned, production, True, block, raised, changed, rim, channel)
    return result, sites
