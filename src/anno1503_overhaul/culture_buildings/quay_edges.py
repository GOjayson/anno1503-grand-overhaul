"""Identify intact commissioned quays in one INSEL5 payload, without modifying it.

Ordinary houses and roads can replace the grass on a deck. The underlying
paving, grading and the native, oriented seaward piers survive that change.
The caller still has to verify city ownership and the new work area.
"""

from itertools import product
from struct import iter_unpack, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .quay import BERTH, FERRY, IDS
from .quay_shape import (SECTION_CATALOGUE, _STRAIGHT, bounds, check_basin, coast_side, coastal_envelope, finish_corners,
                         landing, shape_rim, styled_rim, surrounding, wall_style)
from .reclamation import _LAND, _corners, _texture, TileError


_PIERS = dict.fromkeys((3974, 3975, 3977, 3981, 3982, 3983, 3988), (1, 1))
_PRIVATE = set(_PIERS).union(IDS)
_PAVING = {_texture(i, j, True, (), mooring=True): (i, j) for i, j in product(range(3), repeat=2)}
_FLAT = (_LAND,) * 4
# Player fishing huts, whalers, shipyards and trading posts, including
# cultural variants. A land building or a loose pier never proves a berth.
_DOCKS = {810, 821, 1020, 1021, 1302, 1304, 1306, FERRY, *range(1460, 1472),
          1476, 2769, 2805, 2828, 2848, 2913, 2916, 2948, 2955}


class _Wall(dict):
    """Only real pier records are iterable. Infer gaps and finishes per snapshot."""

    def __init__(self, wall, expected, missing, occupied):
        super().__init__(wall)
        self.missing = {p: expected[p] for p in missing}
        self.occupied = occupied
        self.sections = {p: word for p, word in wall.items() if expected[p] != word}


def openings(wall):
    return wall.missing if isinstance(wall, _Wall) else {}


def complete(wall):
    """Virtual full wall for slope, texture and style checks only."""
    return wall | wall.missing if isinstance(wall, _Wall) else wall


def _run(point, missing):
    """Return one straight, uninterrupted opening, never crossing a turn."""
    angle = missing[point] >> 14
    result = {point}
    for sign in (-1, 1):
        dx, dy = (0, sign) if angle & 1 else (sign, 0)
        u, v = point
        while True:
            u, v = u+dx, v+dy
            if missing.get((u, v), -1) >> 14 != angle:
                break
            result.add((u, v))
    return result


def preserve_berths(rim, wall, *, rebuild=False, reshape=False):
    """Omit intentional openings from the proposed wall, protecting every dock.

    A run containing a building can be finished up to its actual footprint.
    A separate empty run remains available for a future building. Moving a
    berth onto another edge, round a corner or under paving is never implicit.
    """
    if not isinstance(wall, _Wall):
        return rim
    if reshape:
        # A shape change keeps custom faces where the same bank survives.
        # A deliberate whole-deck style change replaces all straight faces.
        rim = rim | {p: word for p, word in wall.sections.items() if p in rim
                     and rim[p] & 0x3fff != 3981 and rim[p] >> 14 == word >> 14}
    keep = set(wall.missing)
    if rebuild:
        for point in wall.occupied:
            if point in keep:
                keep.difference_update(_run(point, wall.missing))
        keep.update(wall.occupied)
    for p in sorted(wall.missing):
        if (p not in rim or rim[p] & 0x3fff == 3981 or
                rim[p] >> 14 != wall.missing[p] >> 14):
            raise TileError("Keep the berth clear or close it first.", p)
    return {p: word for p, word in rim.items() if p not in keep}


def _occupied(parts, dimensions, missing, rim):
    """Check all intersecting footprints, including rotated and off-wall anchors."""
    occupied, seen = set(), set()
    left, top, width, height = bounds(missing)
    directions = {angle: delta for delta, angle in _STRAIGHT.items()}
    for tag, data in parts:
        if tag not in (b"PROD2", b"GELAENDE", b"FLUESSE"):
            continue
        x, y = unpack_from("<HH", data)
        for raw, _, _, dx, dy in iter_unpack("<HBBbb", data[6:]):
            ident = raw & 0x3fff
            w, h = dimensions.get(ident, (1, 1))
            if raw & 0x4000:
                w, h = h, w
            u, v = x+dx, y+dy
            if u+w <= left or u >= left+width or v+h <= top or v >= top+height:
                continue
            if w == h == 1 and (u, v) not in missing:
                continue
            face = missing.intersection(product(range(u, u+w), range(v, v+h)))
            if not face:
                continue
            # A large building crossing a sector boundary can occur twice
            # in a save. Distinct anchors may never claim the same opening.
            if (tag, u, v, raw) in seen:
                continue
            seen.add((tag, u, v, raw))
            a, b = directions[raw >> 14]
            if (tag != b"PROD2" or ident not in _DOCKS or min(w, h) < 2 or
                    not occupied.isdisjoint(face) or
                    len(face) != (h if raw & 0x4000 else w) or
                    any(rim[s, t] >> 14 != raw >> 14 or not
                        (u <= s+a < u+w and v <= t+b < v+h) for s, t in face)):
                raise TileError("The berth is occupied.", min(face))
            occupied.update(face)
    return frozenset(occupied)


def section_models(u, v):
    """The rotation selects a finish. Geometry alone determines its orientation."""
    return 3975, 3974, 3982 + ((u+v) & 1), 3977


def _landing_faces(canonical, wall):
    """Keep the back and posts of a short blind inlet when the repeat shifts.

    An individual stair or post can coincide with the old deck's default
    pattern. Recover the group from verified geometry, even if a berth
    interrupted one side. Never supply an absent face or claim a corner.
    """
    straight = {p: word for p, word in canonical.items() if word & 0x3fff != 3981}
    corners = canonical.keys() - straight.keys()
    directions = {angle: delta for delta, angle in _STRAIGHT.items()}
    seen = set()
    for stair, word in wall.items():
        if word & 0x3fff != 3977 or stair in seen:
            continue
        back = sorted(_run(stair, straight))
        seen.update(back)
        n = len(back)
        if n > 6 or not any(wall.get(p, 0) & 0x3fff == 3977 for p in back[(n-1)//2:n//2+1]):
            continue
        dx, dy = directions[word >> 14]
        # Walk from the two inner turns towards the opening. The banks
        # face away from one another until both meet the outer turns.
        sides = [(x+sx, y+sy, _STRAIGHT[sx, sy]) for (x, y), (sx, sy) in (
            (back[0], (-abs(dy), -abs(dx))), (back[-1], (abs(dy), abs(dx))))]
        if any((x, y) not in corners for x, y, _ in sides):
            continue
        for depth in range(1, 7):
            posts = [(x-depth*dx, y-depth*dy) for x, y, _ in sides]
            if any(straight.get(p, -1) >> 14 != side[2] for p, side in zip(posts, sides)):
                break
            if depth >= 2 and all((x-dx, y-dy) in corners for x, y in posts):
                if any(wall.get(p, 0) & 0x3fff == section_models(*p)[2] for p in posts):
                    for p in back + posts:
                        if p in wall and wall[p] & 0x3fff in section_models(*p):
                            yield p, wall[p]
                break


def _match(block, canonical, wall, dimensions):
    """Recognize the closest intact pattern plus legal straight-face replacements."""
    natural = finish_corners(block, canonical, dimensions)
    if SECTION_CATALOGUE in dimensions:
        # Match the current treatment, older corners or a full preset.
        # Irregular posts and 3988 must still match the underlying pattern.
        if any(dimensions.get(word & 0x3fff) != (1, 1) for word in wall.values()):
            raise ValueError("Unexpected Venetian pier footprint.")
        if all(natural[p] == word for p, word in wall.items()):
            return 0, natural
        patterns = [(0, natural), (0, finish_corners(block, canonical, _PIERS)), (0, canonical)]
        patterns.extend((i, styled_rim(canonical, i, dimensions)) for i in (1, 2, 3))
        custom = set()
        for (u, v), word in wall.items():
            ref = canonical[u, v]
            if (ref & 0x3fff != 3981 and word >> 14 == ref >> 14
                    and word & 0x3fff in section_models(u, v)):
                custom.add((u, v))
        best, distance = None, len(wall)+1
        for style, pattern in patterns:
            changed = {p for p, word in wall.items() if pattern[p] != word}
            if len(changed) < distance and changed <= custom:
                best, distance = (style, pattern), len(changed)
        if best is None:
            raise ValueError("The edge of the existing quay has changed.")
        return best
    if natural != canonical and all(natural[p] == word for p, word in wall.items()):
        return 0, natural
    style = wall_style({p: canonical[p] for p in wall}, wall, dimensions)
    return style, styled_rim(canonical, style, dimensions)


def observed_style(block, side, grid, width, parts, dimensions, wall):
    canonical = shape_rim(block, side, grid, width, parts, _PIERS)
    restored = complete(wall)
    if restored.keys() != canonical.keys():
        raise ValueError("The edge of the existing quay has changed.")
    return _match(block, canonical, restored, dimensions)[0]


def _anchors(parts, width, height):
    """Only a unique 1×1 record in its own sector can be a removable pier."""
    seen, restricted, piers = set(), set(), {}
    for tag, data in parts:
        if tag not in (b"PROD2", b"GELAENDE", b"FLUESSE"):
            continue
        if len(data) < 6 or (len(data)-6) % 6:
            raise ValueError("Incomplete object sector on the shore")
        x, y, w, h = unpack_from("<HHBB", data)
        if not w or not h or x+w > width or y+h > height:
            raise ValueError("Object sector exceeds the island")
        for raw, flags, level, dx, dy in iter_unpack("<HBBbb", data[6:]):
            point = x+dx, y+dy
            ident = raw & 0x3fff
            if tag == b"PROD2" and ident in _PRIVATE:
                restricted.add(point)
            if point in seen:
                piers.pop(point, None)
            elif (tag == b"PROD2" and ident in _PIERS and not flags and level == _LAND
                  and 0 <= dx < w and 0 <= dy < h):
                piers[point] = raw
            seen.add(point)
    return restricted, piers


def _plots(paving, width, height, flexible):
    """Always validate the whole connected group, even after a partial extension."""
    while paving:
        group = set()
        queue = [paving.pop()]
        while queue:
            u, v = queue.pop()
            group.add((u, v))
            for p in ((u-1, v), (u+1, v), (u, v-1), (u, v+1)):
                if p in paving:
                    paving.remove(p)
                    queue.append(p)
        x, y, w, h = bounds(group)
        # Older plans require even-sided rectangles. A coastal footprint
        # preserves dry tiles, so even one new wet tile is possible.
        margin = 3 if flexible else 4
        if ((flexible or (w*h == len(group) and not w % 2 and not h % 2))
                and margin <= x < width-w-margin and margin <= y < height-h-margin):
            yield x, y, w, h, group


def find_decks(isle):
    """Return (x, y, width, height, land side, exact rim words) for each safe match."""
    return _find(isle, flexible=False)


def find_shapes(isle, dimensions=None):
    """Return paving, shore side and real piers. Berths need a live catalogue."""
    return _find(isle, flexible=True, dimensions=dimensions)


def _find(isle, *, flexible, dimensions=None):
    if not isinstance(isle, bytes) or not 12 <= len(isle) <= 64 * 1024**2:
        raise ValueError("Invalid INSEL5 payload")
    width, height = unpack_from("<HH", isle, 4)
    if not (0 < width <= 256 and 0 < height <= 256):
        raise ValueError("Unsupported island size")
    parts = list(_chunks(isle, 12, len(isle)))
    restricted, piers = _anchors(parts, width, height)
    if sum(word & 0x3fff == 3981 for word in piers.values()) < (1 if flexible else 2):
        return ()
    grid = _grid(parts, b"HEIGHT", width, height, 1)
    graphics = _grid(parts, b"GFXID", width, height, 2)
    layers = [data for tag, data in parts if tag == b"FRUCHTBAR"]
    if len(layers) != 1 or len(layers[0]) != width*height:
        raise ValueError("Missing or invalid fertility grid")
    fertility, = layers

    def texture(u, v):
        return unpack_from("<H", graphics, 2*(v*width+u))[0]

    paving = {(i % width, i // width) for i, (word,) in enumerate(iter_unpack("<H", graphics))
              if word in _PAVING}
    decks = []
    for x, y, w, h, block in _plots(paving, width, height, flexible):
        # Districts share a single paving origin, which can be on another bank.
        a, b = min(block)  # The top left corner can be open water.
        i, j = _PAVING[texture(a, b)]
        if (not restricted.isdisjoint(block) or any(
                fertility[v*width+u] or _corners(grid, width, u, v) != _FLAT
                or texture(u, v) != _texture(u-a+i, v-b+j, True, (), mooring=True)
                for u, v in block)):
            continue
        try:
            if flexible:
                # Trimming one corner can leave an odd number of offshore
                # tiles. Verify the complete wall and slope for every size.
                side = coast_side(block, grid, width)
            else:
                sides = [s for s in "NESW" if (approach := landing(block, s))
                         and all(_corners(grid, width, *p) == _FLAT for p in approach)]
                if len(sides) != 1:
                    continue
                side, = sides
            if len(block) != w*h:
                check_basin(set(), coastal_envelope(block, grid, width) if side == "C" else block,
                            pools=flexible)
            canonical = shape_rim(block, side, grid, width, parts, _PIERS)
            rim = {p: piers[p] for p in canonical if p in piers}
            missing = canonical.keys() - rim.keys()
            if missing and (not dimensions or BERTH not in dimensions
                            or any(canonical[p] & 0x3fff == 3981 for p in missing)):
                continue
            _, expected = _match(block, canonical, rim, dimensions or _PIERS)
            landings = dict(_landing_faces(canonical, rim)) if dimensions and SECTION_CATALOGUE in dimensions else {}
            if missing or rim != expected or landings:
                occupied = _occupied(parts, dimensions, missing, canonical) if missing else frozenset()
                rim = _Wall(rim, expected, missing, occupied)
                rim.sections.update(landings)
        except ValueError:
            continue
        if any(fertility[v*width+u] or not 32 <= min(_corners(grid, width, u, v)) < _LAND
               or max(_corners(grid, width, u, v)) != _LAND
               or texture(u, v) != _texture(u-a+i, v-b+j, False, (), mooring=True)
               for u, v in canonical):
            continue
        # A dry or fish-bearing landward tip may have been left open. Never
        # treat a private pier at an omitted tip as part of this commission.
        if restricted.intersection(surrounding(block)) != rim.keys():
            continue
        if flexible:
            decks.append((frozenset(block), side, rim))
        else:
            decks.append((x, y, w, h, side, rim))
    if flexible:
        return tuple(sorted(decks, key=lambda d: min(d[0])))
    return tuple(sorted(decks))
