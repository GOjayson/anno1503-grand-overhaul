"""Plan the inverse of a live quay build, including shared underwater slopes.

All coordinates are island-local. The caller supplies an authenticated
pre-construction terrain snapshot and is responsible for checking moving
units at commit time. No save slots, clock, pointer state or player profile
participate in this calculation.
"""

from itertools import product
from struct import iter_unpack, pack_into, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .quay_crossing import ARCH_IDS
from .quay_edges import (_PAVING, _PIERS, find_shapes, observed_style,
                         openings, preserve_berths)
from .quay_extension import _without_wall
from .quay_shape import (_NORMAL, _STRAIGHT, check_basin, coast_side, coastal_envelope,
                         enclosed, landing, pieces, shape_rim, styled_rim)
from .reclamation import (_LAND, _check_features, _corners, _records, _require_owned,
                          _safe_grade, _texture, TileError)
from .waterfront_set import PIERS


# The reviewed Add-On catalogue's PIER, RAMPE/LOW/HIGH and BRUECKE entries.
_SUPPORTS = {1477, *PIERS, *ARCH_IDS, *range(2509, 2520), 2529, *range(2534, 2538),
             3955, 3956, 3961, *_PIERS, 3976, *range(3990, 3999)}
_WATER = {_texture(x, 0, False, (), mooring=True) for x in range(3)}


def neighbours(shapes, block):
    """Include all banks whose four-tile underwater tapers can overlap."""
    peers, pending = [], list(shapes)
    while block and pending:
        rows = {(x+dx, y) for x, y in block for dx in range(-8, 9)}
        near = {(x, y+dy) for x, y in rows for dy in range(-8, 9)}
        block = set()
        for deck in pending[:]:
            if not near.isdisjoint(deck[0]):
                block.update(deck[0])
                pending.remove(deck)
                peers.append(deck)
    return tuple(peers)


def seabed(terrain, base, paint, sea, width):
    """Keep exposed dredged seabed below the pre-construction reference.

    Only the two channel grades on submerged vertices can persist. The
    expected walls, grades, textures and soil are still checked separately.
    Paving over a dredged vertex hides its depth. Subsequent demolition
    there returns to the archived shore, never an inferred land height.
    """
    result = bytearray(base)
    graphics = bytearray(sea)
    for i, (z, natural) in enumerate(zip(terrain, base)):
        if z in (8, 16) and z < natural <= 32:
            x, y = i % width, i // width
            if (0 < x < width-1 and 0 < y < len(base)//width-1
                    and all(max(_corners(terrain, width, u, v)) <= 32
                            and unpack_from("<H", paint, 2*(v*width+u))[0] in _WATER
                            for u, v in product((x-1, x), (y-1, y)))):
                result[i] = z
                for u, v in product((x-1, x), (y-1, y)):
                    at = 2*(v*width+u)
                    pack_into("<H", graphics, at, _texture(u, v, False, (), mooring=True))
    return result, graphics


def _survivors(block, side, base, width, parts, dimensions, owned, style, pools):
    """Each remaining bank must have a complete wall and owned access."""
    _require_owned(landing(block, side, base, width), owned,
                   "The settlement must own the shore connection.")
    envelope = coastal_envelope(block, base, width) if side == "C" else block
    if not check_basin(set(), envelope, pools=True) <= pools:
        raise ValueError("The new wall would leave a closed pool.")
    return styled_rim(shape_rim(block, side, base, width, parts, dimensions), style, dimensions)


def _texture_at(point, phase, natural, touches, deck, border, levels):
    # Match the beach blend in reclamation._write_shore.
    if point in touches and (point in deck or point in border or max(levels) <= 32):
        x, y = point
        return _texture(x-phase[0], y-phase[1], point in deck, levels, mooring=True)
    return natural


def _clearance(parts, width, height, dimensions, edits, selected, wall, rim, raised, *, protect=()):
    """Ignore buildings on retained paving. Protect the new wall and slopes."""
    moved = {p: word for p, word in wall.items() if p in edits}
    approaches = {(x+dx, y+dy) for x, y in moved.keys() | set(protect) for dx, dy in _NORMAL.values()}
    for tag, data in _without_wall(parts, moved):
        _check_features(tag, data, edits.keys())
        if tag not in (b"GELAENDE", b"PROD2", b"FLUESSE"):
            continue
        # Check rotated footprints, including those anchored outside the
        # selection. A fish resource can stay on a slope but never on a wall.
        _records(tag, data, width, height, dimensions, edits.keys(), selected, raised, rim,
                 validate_only=True)
        if tag == b"PROD2":
            left, top = unpack_from("<HH", data)
            for word, _, _, dx, dy in iter_unpack("<HBBbb", data[6:]):
                ident = word & 0x3fff
                u, v = left+dx, top+dy
                if ident not in _SUPPORTS or (u, v) in wall:
                    continue
                a, b = dimensions[ident]
                if word & 0x4000:
                    a, b = b, a
                if not approaches.isdisjoint(product(range(u, u+a), range(v, v+b))):
                    raise TileError("Remove the bridge or pier at this landing first.", (u, v))


def _layers(parts, width, height):
    soils = [data for key, data in parts if key == b"FRUCHTBAR"]
    if len(soils) != 1 or len(soils[0]) != width*height:
        raise ValueError("Missing or invalid fertility grid.")
    return (_grid(parts, b"HEIGHT", width, height, 1),
            _grid(parts, b"GFXID", width, height, 2), bytearray(soils[0]))


def verify(block, wall, phase, terrain, base, paint, sea, fertility, owned, width):
    """Replay all banks sharing a slope from the same reference."""
    before, previous = _safe_grade(block, base, width, owned)
    previous.update(wall)
    _require_owned(previous, owned, "The settlement must own the entire quay and slope.")
    for u, v in sorted(previous):
        point = u, v
        pos = v*width+u
        old = _corners(before, width, u, v)
        natural, = unpack_from("<H", sea, 2*pos)
        expected = _texture_at(point, phase, natural, previous, block, wall, old)
        if (_corners(terrain, width, u, v) != old or fertility[pos] or
                unpack_from("<H", paint, 2*pos)[0] != expected):
            raise TileError("This shore no longer matches the original construction.", point)
    return before, previous


def trim(island, original, owned, dimensions, selected, *, allow_island=False):
    """Return (heights, graphics, actions, fertility) from an exact paving cut.

    Action 1 restores clear ground or water. Other actions are packed piers.
    No keep-side grass, road or building gets a replacement action.
    """
    selected = frozenset(selected)
    if not selected or len(original) < 12 or original[4:8] != island[4:8]:
        raise ValueError("Select quay paving with a matching original shoreline.")
    shapes = find_shapes(island, dimensions)
    target = next((deck for deck in shapes if selected <= deck[0]), None)
    if target is None:
        raise ValueError("Select paving on one intact quay.")
    block, side, _ = target
    for (x, y), word in sorted(openings(target[2]).items()):
        dx, dy = next(delta for delta, angle in _STRAIGHT.items() if angle == word >> 14)
        if (x+dx, y+dy) in selected:
            raise TileError("Keep the berth clear or close it first.", (x, y))
    width, height = unpack_from("<HH", island, 4)
    parts = list(_chunks(island, 12, len(island)))
    terrain, paint, fertility = _layers(parts, width, height)
    base, sea, soil = _layers(list(_chunks(original, 12, len(original))), width, height)
    base, sea = seabed(terrain, base, paint, sea, width)
    keep = block - selected
    rim = {}
    pools = enclosed(coastal_envelope(block, base, width) if side == "C" else block)
    style = observed_style(block, side, base, width, parts, dimensions, target[2])
    banks = list(pieces(keep))
    if len(banks) > 1:
        # A decorative cut leaves room for both walls and at least one
        # water tile. Never share corners between disconnected banks.
        check_basin(set(), keep, pools=True)
    # A paid cross-cut may create one complete offshore bank. At least
    # one half must still retain the original land connection.
    sides = [coast_side(piece, base, width) for piece in banks]
    if side != "O" and sides.count("O") > int(allow_island and len(banks) == 2):
        raise ValueError("Keep the quay connected to the shore.")
    for piece, new_side in zip(banks, sides):
        edge = _survivors(piece, new_side, base, width, parts, dimensions, owned, style, pools)
        if not rim.keys().isdisjoint(edge):
            raise ValueError("The new wall would leave an ambiguous corner.")
        rim.update(edge)
    rim = preserve_berths(rim, target[2], reshape=True)

    # A previous cut can leave two banks sharing underwater vertices.
    # Preserve the other bank and include its contribution to both grades.
    a, b = min(block)
    i, j = _PAVING[unpack_from("<H", paint, 2*(b*width+a))[0]]
    phase = a-i, b-j
    wall, gaps = {}, {}
    for tiles, shore, edge in neighbours(shapes, block):
        if coast_side(tiles, base, width) != shore:
            raise ValueError("The original shoreline does not match this quay.")
        wall.update(edge)
        gaps.update(openings(edge))
        if tiles != target[0]:
            observed_style(tiles, shore, base, width, parts, dimensions, edge)
            block |= tiles
            keep |= tiles
            rim.update(edge)

    # Each tile shares four vertices with its neighbours. Replaying both
    # grades from the same seabed keeps the highest contribution at each
    # vertex even where several wings meet or a new corner is exposed.
    before, previous = verify(block, wall | gaps, phase, terrain, base, paint, sea, fertility, owned, width)
    after, remaining = _safe_grade(keep, base, width, owned)
    border = rim.keys() | gaps.keys()
    remaining.update(border)
    if not remaining <= previous:
        raise ValueError("The new wall would extend beyond the original quay.")
    edits = {}
    for u, v in sorted(previous):
        point = u, v
        pos = v*width+u
        old = _corners(before, width, u, v)
        new = _corners(after, width, u, v)
        natural, = unpack_from("<H", sea, 2*pos)
        if old != new or wall.get(point) != rim.get(point):
            if point in border and not (32 <= min(new) < max(new) == _LAND):
                raise TileError("The new wall would have an invalid slope.", point)
            graphic = _texture_at(point, phase, natural, remaining, keep, border, new)
            if graphic in _PAVING:
                raise TileError("The original shore contains ambiguous paving.", point)
            edits[point] = rim.get(point, 1)
            fertility[pos] = 0 if point in remaining else soil[pos]
            pack_into("<H", paint, 2*pos, graphic)
    if not selected <= edits.keys() or not keep.isdisjoint(edits):
        raise ValueError("This cut would undermine the remaining deck.")
    _clearance(parts, width, height, dimensions, edits, selected, wall, rim, after,
               protect=rim.keys() - wall.keys() if allow_island else ())
    # Delay all height changes until every bordering vertex has been checked.
    # Keep unrelated terrain (including other quays built later) intact.
    for u, v in edits:
        pos = v*width+u
        terrain[pos] = after[pos]
    return bytes(terrain), bytes(paint), edits, bytes(fertility)
