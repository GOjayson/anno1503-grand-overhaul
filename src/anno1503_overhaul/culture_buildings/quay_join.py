"""Build a rectangle or L, join nearby quays and restyle a verified wall.

Existing paving and dry ground are neither cleared nor charged. Automatic
joins can add only a row of confirmed piers backed by the old deck.
"""

from itertools import product
from struct import pack_into, unpack_from

from ..world_island_catalogue import _chunks
from .quay_edges import (SECTION_CATALOGUE, _PAVING, _PIERS, complete, find_shapes,
                         observed_style, openings, preserve_berths, section_models)
from .quay_shape import (_NORMAL, bounds, check_basin, coast_side, coastal_envelope,
                         enclosed, landing, pieces, shape_rim, styled_rim, surrounding)
from .quay_trim import _clearance, _layers, _texture_at, neighbours, seabed, verify
from .reclamation import _LAND, _corners, _require_owned, _safe_grade, TileError


_WATER = {0x1774, 0x1794, 0x17b4}
_FLAT = (_LAND,)*4


class UnchangedSection(ValueError):
    """The selected straight faces already have the requested finish."""


def elbow_selection(start, end, alternate, angle):
    """Keep the two arms inside the inclusive box, regardless of drag direction."""
    x, y, w, h = bounds((start, end))
    if angle not in range(4) or alternate not in (False, True) or max(w, h) >= 64:
        raise ValueError("This cut exceeds the live work area.")
    thickness = angle+1
    if min(w, h) <= thickness:
        raise ValueError("Choose two longer arms for the L-shaped quay.")
    # Horizontal first: start row and end column. Vertical first is
    # exactly the complementary bend obtained by reversing the two clicks.
    column, row = (start[0], end[1]) if alternate else (end[0], start[1])
    return {(u, v) for u, v in product(range(x, x+w), range(y, y+h))
            if abs(u-column) < thickness or abs(v-row) < thickness}


def _selection(selected, terrain, width, height, owned):
    x, y, w, h = bounds(selected)
    if max(w, h) >= 64:
        raise ValueError("Select one rectangle within the live work area.")
    if not (3 <= x and x+w <= width-4 and 3 <= y and y+h <= height-4):
        raise ValueError("Leave three tiles for the underwater slope.")
    _require_owned(selected, owned, "The settlement must own the complete selection.")
    wet = {p for p in selected if _corners(terrain, width, *p) != _FLAT}
    if not wet:
        raise TileError("This plot contains level land only. Include water.", (x, y))
    if len(wet) > 256:
        raise ValueError("Select at most 256 new quay tiles.")
    return wet


def _stitch(wet, nearby):
    """Fill just the intervening wall, never a diagonal corner or open water."""
    extra = set()
    for block, _, wall in nearby:
        for u, v in wet:
            for dx, dy in _NORMAL.values():
                p = u+dx, v+dy
                if p in wall and (u+2*dx, v+2*dy) in block:
                    extra.add(p)
    if len(wet | extra) > 256:
        raise ValueError("Select at most 256 new quay tiles.")
    return wet | extra


def _banks(wet, nearby, base, width, parts, dimensions, owned, styles, pools, style):
    """Keep distinct banks apart by two walls and at least one water tile."""
    adjacent = {(u+dx, v+dy) for u, v in wet for dx, dy in _NORMAL.values()}
    joined, separate = [], {}
    merged = set(wet)
    for block, _, wall in nearby:
        if not block.isdisjoint(adjacent):
            joined.append(block)
            merged.update(block)
        else:
            for u, v in sorted(wet):
                if not block.isdisjoint(product(range(u-3, u+4), range(v-3, v+4))):
                    raise TileError("Leave room for two walls and water or include the wall to join.", (u, v))
            separate.update(wall)

    # A strip across a road can contain two wet fragments. Only accept it
    # if existing paving already connects them without taking over the road.
    fragments = list(pieces(merged))
    if len(fragments) != 1:
        raise TileError("Land would split the paving into separate decks.", min(map(min, fragments)))
    side = coast_side(merged, base, width)
    _require_owned(landing(merged, side, base, width), owned,
                   "The settlement must own the shore connection.")
    envelope = coastal_envelope(merged, base, width) if side == "C" else merged
    # Protect existing channels inside a bank. A strip between two separate
    # banks can deliberately close the gap between them.
    existing = set()
    for block in joined or [set()]:
        water = check_basin(block, envelope, pools=pools or bool(block))
        if water and block:
            old = coastal_envelope(block, base, width) if coast_side(block, base, width) == "C" else block
            existing.update(enclosed(old))
    pool = water - existing
    if pool and not pools:
        raise TileError("The new wall would leave a closed pool.", min(pool))
    _require_owned(pool, owned, "The settlement must own the complete basin.")
    rim = shape_rim(merged, side, base, width, parts, dimensions)
    if joined and style is None:
        # A merger adopts the largest bank's style. Break ties by map
        # position, independent of click direction and snapshot ordering.
        primary = min(joined, key=lambda group: (-len(group), min(group)))
        style = styles[primary]
    if style is not None:
        rim = styled_rim(rim, style, dimensions)
    if not separate.keys().isdisjoint(rim):
        raise ValueError("The walls of separate quays cannot overlap.")
    for block, _, wall in nearby:
        if block in joined:
            rim = preserve_berths(rim, wall, rebuild=True, reshape=True)
    return merged, side, rim | separate, pool


def _replay(nearby, width, terrain, base, paint, sea, fertility, owned, parts, dimensions):
    """Verify each old paving phase before normalising a newly joined bank."""
    groups, styles = {}, {}
    previous, old_wall = set(), {}
    for block, side, wall in nearby:
        a, b = min(block)
        if _corners(base, width, a, b) == _FLAT or coast_side(block, base, width) != side:
            raise ValueError("The original shoreline must predate both quays.")
        styles[block] = observed_style(block, side, base, width, parts, dimensions, wall)
        i, j = _PAVING[unpack_from("<H", paint, 2*(b*width+a))[0]]
        phase = (a-i) % 3, (b-j) % 3
        tiles, walls = groups.setdefault(phase, (set(), {}))
        tiles.update(block)
        walls.update(complete(wall))
        old_wall.update(wall)
    for phase, (tiles, walls) in groups.items():
        _, work = verify(tiles, walls, phase, terrain, base, paint, sea, fertility, owned, width)
        previous.update(work)
    # Stable tie break independent of the order of selection. Repaint the
    # smaller bank when two independent texture patterns meet.
    phase = min(groups, key=lambda p: (-len(groups[p][0]), p), default=(0, 0))
    return previous, old_wall, phase, styles


def join(island, original, owned, dimensions, selected, *, snap=False, style=None):
    """Build the wet part of a rectangle. A single tile is always exact."""
    selected = frozenset(selected)
    w, h = bounds(selected)[2:] if selected else (0, 0)
    if not selected or len(selected) != w*h:
        raise ValueError("Select one rectangle within the live work area.")
    return _build(island, original, owned, dimensions, selected, snap, style)


def elbow(island, original, owned, dimensions, start, end, alternate, angle, *, style=None):
    """Build two orthogonal legs at the chosen width in one transaction."""
    selected = elbow_selection(start, end, alternate, angle)
    return _build(island, original, owned, dimensions, selected, True, style)


def _build(island, original, owned, dimensions, selected, snap, style):
    """Return full heights, graphics, sparse actions and offshore status.

    Only action 2 is new paving. Action 3 changes the texture phase under
    an existing surface without touching its objects, collision or soil.
    """
    if not selected or len(original) < 12 or original[4:8] != island[4:8]:
        raise ValueError("Select a rectangle with a matching original shoreline.")
    width, height = unpack_from("<HH", island, 4)
    parts = list(_chunks(island, 12, len(island)))
    terrain, paint, fertility = _layers(parts, width, height)
    wet = _selection(selected, terrain, width, height, owned)
    base, sea, soil = _layers(list(_chunks(original, 12, len(original))), width, height)
    base, sea = seabed(terrain, base, paint, sea, width)
    shapes = find_shapes(island, dimensions)
    nearby = neighbours(shapes, wet)
    if snap and len(selected) > 1:
        expanded = _stitch(wet, nearby)
        if expanded != wet:
            wet = _selection(selected | expanded, terrain, width, height, owned)
            nearby = neighbours(shapes, wet)
    previous, old_wall, phase, styles = _replay(nearby, width, terrain, base, paint, sea,
                                                fertility, owned, parts, dimensions)
    merged, side, rim, pool = _banks(wet, nearby, base, width, parts, dimensions, owned, styles, snap, style)
    all_tiles = wet.union(*(deck for deck, _, _ in nearby))
    for u, v in surrounding(merged):
        if (u, v) not in all_tiles and unpack_from("<H", paint, 2*(v*width+u))[0] in _PAVING:
            raise TileError("The adjacent quay is incomplete.", (u, v))
    if not old_wall.keys() <= rim.keys() | wet:
        raise ValueError("The new wall would leave a hole in the existing quay.")

    raised, work = _safe_grade(all_tiles, base, width, owned)
    # A missing pier still has the original water texture underneath.
    border = set(rim)
    for _, _, wall in nearby:
        border.update(openings(wall))
    work.update(border)
    _require_owned(work, owned, "The settlement must own all tiles under the work.")
    if not previous <= work:
        raise ValueError("The new shore would undermine the existing quay.")
    edits = {}
    for point in sorted(work):
        u, v = point
        pos = v*width+u
        old, new = _corners(terrain, width, u, v), _corners(raised, width, u, v)
        natural, = unpack_from("<H", sea, 2*pos)
        current, = unpack_from("<H", paint, 2*pos)
        if point not in previous:
            # A dredged slope can return to its original depth as an
            # adjacent wall is added then removed. The marker may remain
            # only on bare submerged ground with all four levels intact.
            dredged = max(old) <= 32 and current in _WATER and not fertility[pos]
            if old != _corners(base, width, u, v) or (
                    not dredged and (current != natural or fertility[pos] != soil[pos])):
                raise TileError("This site no longer matches the original shoreline.", point)
        if any(a > b for a, b in zip(old, new)):
            raise TileError("The new shore would lower an existing tile.", point)
        if point in border and not (32 <= min(new) < max(new) == _LAND):
            raise TileError("The new wall would have an invalid slope.", point)
        graphic = _texture_at(point, phase, natural, work, all_tiles, border, new)
        if point in wet:
            edits[point] = 2
        elif old != new or old_wall.get(point) != rim.get(point):
            if max(new)-min(new) > 16:
                raise TileError("Choose a gentler underwater slope.", point)
            edits[point] = rim.get(point, 1)
        elif current != graphic:
            atlas = _PAVING if point in all_tiles else _WATER
            if point not in previous or current not in atlas or graphic not in atlas:
                raise TileError("Unexpected change to the original shoreline.", point)
            edits[point] = 3
        pack_into("<H", paint, 2*pos, graphic)
    if {p for p, action in edits.items() if action == 2} != wet:
        raise ValueError("Incomplete paving in the new selection.")
    if max(bounds(selected | edits.keys())[2:]) >= 64:
        raise ValueError("This combined quay exceeds the live work area.")
    physical = {p: action for p, action in edits.items() if action != 3}
    if pool:
        # The actor guard covers the two-click box plus six cells, not
        # the potentially much larger box containing every wall edit.
        # Never strand a vessel or close around another pier or resource.
        x, y, w, h = bounds(selected)
        for u, v in sorted(pool):
            if (not (x-6 <= u < x+w+6 and y-6 <= v < y+h+6) or
                    max(_corners(terrain, width, u, v)) > 32 or
                    max(_corners(raised, width, u, v)) > 32):
                raise TileError("The new wall would leave a closed pool.", (u, v))
        _clearance(parts, width, height, dimensions, dict.fromkeys(pool, 1), pool, {}, {}, raised)
    _clearance(parts, width, height, dimensions, physical, wet, old_wall, rim, raised)
    for u, v in physical:
        pos = v*width+u
        terrain[pos] = raised[pos]
    return bytes(terrain), bytes(paint), edits, side == "O"


def _target(shapes, point):
    for deck in shapes:
        if point in deck[0]:
            return deck
    raise TileError("Select paving on one intact quay.", point)


def next_style(island, start, dimensions=None):
    """Return the next distinct model preset using only the observed wall."""
    block, side, wall = _target(find_shapes(island, dimensions), start)
    dimensions = dimensions or _PIERS
    width, height = unpack_from("<HH", island, 4)
    parts = list(_chunks(island, 12, len(island)))
    terrain, _, _ = _layers(parts, width, height)
    canonical = shape_rim(block, side, terrain, width, parts, dimensions)
    style = observed_style(block, side, terrain, width, parts, dimensions, wall)
    for step in (1, 2, 3):
        candidate = (style+step) % 4
        if preserve_berths(styled_rim(canonical, candidate, dimensions), wall) != wall:
            return candidate
    raise ValueError("This wall already has the selected style.")


def restyle(island, original, owned, dimensions, start, end, angle):
    """Replace straight piers on one intact deck, preserving every other plane."""
    if len(original) < 12 or original[4:8] != island[4:8]:
        raise ValueError("The original shoreline does not match this quay.")
    shapes = find_shapes(island, dimensions)
    section = None
    if SECTION_CATALOGUE in dimensions:
        section = next((deck for deck in shapes if start in deck[2]), None)
    block, side, wall = section or _target(shapes, start)
    if not section and start != end:
        raise TileError("Click the same paving tile to confirm the wall style.", end)
    width, height = unpack_from("<HH", island, 4)
    parts = list(_chunks(island, 12, len(island)))
    terrain, paint, fertility = _layers(parts, width, height)
    base, sea, _ = _layers(list(_chunks(original, 12, len(original))), width, height)
    base, sea = seabed(terrain, base, paint, sea, width)
    _replay(neighbours(shapes, block), width, terrain, base, paint, sea,
            fertility, owned, parts, dimensions)
    _require_owned(landing(block, side, base, width), owned,
                   "The settlement must own the shore connection.")
    selected = set()
    if section:
        if angle not in range(4):
            raise ValueError("Choose a Venetian wall style.")
        x, y, w, h = bounds((start, end))
        facing = wall[start] >> 14
        if max(w, h) >= 64 or (w if facing & 1 else h) != 1:
            raise TileError("Select a straight strip of quay wall without corners.", end)
        rim = dict(wall)
        for u, v in product(range(x, x+w), range(y, y+h)):
            word = wall.get((u, v))
            if word is None or word & 0x3fff == 3981 or word >> 14 != facing:
                raise TileError("Select a straight strip of quay wall without corners.", (u, v))
            selected.add((u, v))
            ident = section_models(u, v)[angle]
            if dimensions.get(ident) != (1, 1):
                raise ValueError(f"Unexpected Venetian pier footprint for {ident}")
            rim[u, v] = (facing << 14) | ident
    else:
        canonical = shape_rim(block, side, base, width, parts, dimensions)
        rim = preserve_berths(styled_rim(canonical, angle, dimensions), wall)
    edits = {p: word for p, word in rim.items() if word != wall[p]}
    if not edits:
        error = UnchangedSection if section else ValueError
        raise error("This wall already has the selected style.")
    if max(bounds(edits.keys() | {start})[2:]) >= 64:
        raise ValueError("This combined quay exceeds the live work area.")
    _clearance(parts, width, height, dimensions, edits, set(), wall, rim, terrain, protect=selected)
    return bytes(terrain), bytes(paint), edits
