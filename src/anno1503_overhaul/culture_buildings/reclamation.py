"""Shore-connected terrain for the experimental Venetian foundation.

The caller supplies one INSEL5 payload with the paid survey marker removed,
dimensions from the matching game copy and the city's local ID3 coverage.
All work is on a private copy. Nothing here opens or writes a save.
"""

from collections.abc import Mapping, Set
from itertools import product
from math import isfinite
from struct import iter_unpack, pack, pack_into, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .fountain import _chunk


Point = tuple[int, int]
_LAND = 48
_SIZE = 4
# A sloping shore, followed by two underwater steps back to sea level.
_PROFILE = (48, 32, 16, 8)
_EXTENT = "<HHBB"
_PLACEMENT = "<HBBbb"


def _corners(grid, stride, x, y):
    i = y * stride + x
    return grid[i], grid[i+1], grid[i+stride], grid[i+stride+1]


def _approach(x, y, side, w=_SIZE, h=_SIZE):
    if side == "N":
        return [(x+i, y-1) for i in range(w)]
    if side == "S":
        return [(x+i, y+h) for i in range(w)]
    if side == "W":
        return [(x-1, y+i) for i in range(h)]
    if side == "E":
        return [(x+w, y+i) for i in range(h)]
    raise ValueError("The land side must be N, E, S or W")


def _raise_shore(grid, width, x, y, owned, w=_SIZE, h=_SIZE, *, district=False):
    block = set(product(range(x, x+w), range(y, y+h)))
    # Only a surveyed district can project beyond the shallow shelf.
    for u, v in block:
        z = _corners(grid, width, u, v)
        if (not district and min(z) < 8) or max(z) > _LAND or min(z) == _LAND:
            raise ValueError("The entire site must lie on an unbuilt shore")
    if all(max(_corners(grid, width, *p)) >= 32 for p in block):
        raise ValueError("No submerged cells at the seaward end")

    raised = bytearray(grid)
    changed = set()
    for u, v in product(range(x-3, x+w+4), range(y-3, y+h+4)):
        distance = max(x-u, u-x-w, y-v, v-y-h, 0)
        if grid[v*width+u] < _PROFILE[distance]:
            raised[v*width+u] = _PROFILE[distance]
            # Each changed vertex belongs to four tiles, including the apron.
            changed.update(product((u-1, u), (v-1, v)))
    if not changed <= owned:
        raise ValueError("The city must own the complete shore and underwater slope")
    for p in changed:
        z = _corners(raised, width, *p)
        if p not in block and (max(z) > _LAND or min(z) == _LAND):
            raise ValueError("The new shore would join another plot or cliff")
    return block, raised, changed


def _texture(u, v, land, z, *, mooring=False):
    # GFXID stores two three-bit selectors and a two-bit rotation. Each
    # axis has six UV divisions. The 3x3 repeat follows Mercoli at (32,32).
    if land:
        # The Fels02 atlas provides neutral stone under ordinary roads and
        # houses without occupying their building slot.
        atlas = 20 if mooring else 120
        return (atlas << 8) | ((2-v % 3) << 5) | ((u % 3) << 2) | 1
    if mooring:
        # The deep row of Untiefen01 keeps sand from showing below the wall.
        return (23 << 8) | ((3+u % 3) << 5) | (5 << 2)
    bank = 25 if max(z) >= 32 else 23
    return (bank << 8) | ((1+u % 3) << 5) | ((3+v % 3) << 2)


def _check_features(tag, part, changed):
    """Some landscape objects have their own lists outside GELAENDE."""
    if tag == b"HIRSCH":
        if len(part) % 8 or any((u, v) in changed for u, v, _, _ in iter_unpack("<4H", part)):
            raise ValueError("Invalid or occupied wildlife sector")
    elif tag == b"BERGWERK2":
        if len(part) % 12:
            raise ValueError("Incomplete mine record")
        for header, value in iter_unpack("<8sI", part):
            u, v = value & 4095, value >> 12 & 4095
            a, b = (4, 3) if value & (1 << 24) else (3, 4)
            if header != b"ENTRY\0\x04\0" or not changed.isdisjoint(product(range(u, u+a), range(v, v+b))):
                raise ValueError("Invalid or occupied mine sector")
    elif tag == b"OCCUR":
        pos = 0
        while pos < len(part):
            if len(part)-pos < 8 or part[pos:pos+6] != b"ENTRY2":
                raise ValueError("Unknown resource record")
            size, = unpack_from("<H", part, pos+6)
            if size < 16 or pos+8+size > len(part):
                raise ValueError("Incomplete resource record")
            u, v = unpack_from("<ff", part, pos+12)
            if not (isfinite(u) and isfinite(v)) or (int(u), int(v)) in changed:
                raise ValueError("Invalid or occupied resource sector")
            pos += 8+size


def _mooring_rim(x, y, side, grid, width, parts, dimensions, w=_SIZE, h=_SIZE):
    """Orient native Venetian PIER pieces around the outside of a deck."""
    turns = "NESW".index(side)
    span, depth = (w, h) if turns % 2 == 0 else (h, w)
    rim = {}
    tips = set()

    def pier(u, v, ident, direction):
        if dimensions.get(ident) != (1, 1):
            raise ValueError(f"Unexpected Venetian pier footprint for {ident}")
        tip = v == 0
        for edge in (depth, span, depth)[:turns]:
            u, v = edge-1-v, u
        point = x+u, y+v
        if tip:
            tips.add(point)
            if _corners(grid, width, *point) == (_LAND,)*4:
                return
        rim[point] = ident | ((direction-turns) % 4) << 14

    # Mercoli corners at the left and right ends face rotations 3 and 0.
    pier(-1, depth, 3981, 3)
    pier(span, depth, 3981, 0)
    for i in range(span):
        pier(i, depth, (3982, 3977, 3977, 3983)[i % 4], 0)
    for i in range(depth):
        left, right = ((3974, 3974), (3988, 3975), (3974, 3974), (3975, 3988))[i % 4]
        pier(-1, i, left, 3)
        pier(span, i, right, 1)

    # Natural shores can reach one tile farther on one side. Shorten only
    # the two landward ends to leave existing fishing grounds intact.
    for tag, part in parts:
        if tag != b"GELAENDE":
            continue
        if len(part) < 6 or (len(part)-6) % 6:
            raise ValueError("Incomplete shore object list")
        ox, oy, _, _ = unpack_from(_EXTENT, part)
        for raw, flags, _, dx, dy in iter_unpack(_PLACEMENT, part[6:]):
            point = ox+dx, oy+dy
            if point in tips and raw & 0x3fff == 11 and not flags:
                rim.pop(point, None)
    return rim


def _records(tag, chunk, width, height, dimensions, affected, block, raised, rim):
    if len(chunk) < 6 or (len(chunk)-6) % 6:
        raise ValueError("Incomplete shore object list")
    x, y, w, h = unpack_from(_EXTENT, chunk)
    if not w or not h or x+w > width or y+h > height:
        raise ValueError("Object sector exceeds the island")
    ground = tag == b"GELAENDE"
    new_grass = {(u-x, v-y) for u, v in block if x <= u < x+w and y <= v < y+h} if ground else set()
    records = [(word, 0, _LAND, u-x, v-y) for (u, v), word in rim.items()
               if tag == b"PROD2" and x <= u < x+w and y <= v < y+h]
    if any(max(dx, dy) > 127 for _, _, _, dx, dy in records) or any(
            max(dx, dy) > 127 for dx, dy in new_grass):
        raise ValueError("Foundation exceeds its sector's signed offsets")
    touched = bool(new_grass or records)
    for raw, flags, level, dx, dy in iter_unpack(_PLACEMENT, chunk[6:]):
        ident = raw & 0x3fff
        a, b = dimensions.get(ident, (0, 0))
        if raw & 0x4000:
            a, b = b, a
        u, v = x+dx, y+dy
        # A multi-tile anchor can be repeated across a sector boundary.
        if not (a and b and 0 <= u < u+a <= width and 0 <= v < v+b <= height):
            raise ValueError(f"Unknown or out-of-bounds shore object {ident}")
        if (a == b == 1 and (u, v) in affected) or (
            (a, b) != (1, 1) and not affected.isdisjoint(product(range(u, u+a), range(v, v+b)))
        ):
            # A bare grass square is replaceable. A fish resource may stay
            # on a sloped bank but must never become dry or be deleted.
            if not ground or (a, b) != (1, 1) or ident not in (2, 11) or flags:
                raise ValueError(f"Shore occupied by object {ident} at {(u, v)}")
            if (u, v) in block or (u, v) in rim:
                if ident != 2:
                    raise ValueError("Reclamation would cover a fish resource")
                continue
            touched = True
            level = sum(_corners(raised, width, u, v)) // 4
        records.append((raw, flags, level, dx, dy))
    if not touched:
        return chunk
    records.extend((2, 0, _LAND, dx, dy) for dx, dy in new_grass)
    records.sort(key=lambda r: (r[4], r[3]))
    return chunk[:6] + b"".join(pack(_PLACEMENT, *r) for r in records)


def reclaim(isle: bytes, x: int, y: int, side: str, *,
            dimensions: Mapping[int, Point], owned: Set[Point], mooring: bool = False,
            production: Set[Point] = frozenset()) -> bytes:
    """Raise exactly 4×4 tiles from the local upper left (x,y) in owned shallows."""
    if type(mooring) is not bool:
        raise ValueError("Choose either an ordinary foundation or a mooring quay")
    if not isinstance(isle, bytes) or not 12 <= len(isle) <= 64 * 1024 * 1024:
        raise ValueError("Invalid INSEL5 payload")
    width, height = unpack_from("<HH", isle, 4)
    if not (type(x) is int and type(y) is int and 4 <= x <= width-9 and 4 <= y <= height-9
            and width <= 256 and height <= 256):
        raise ValueError("A 4x4 site and taper must fit inside the island")
    parts = list(_chunks(isle, 12, len(isle)))
    grid = _grid(parts, b"HEIGHT", width, height, 1)
    for p in _approach(x, y, side):
        if p not in owned or _corners(grid, width, *p) != (_LAND,)*4:
            raise ValueError("The land side must touch four owned level tiles")
    block, raised, changed = _raise_shore(grid, width, x, y, owned)
    rim = _mooring_rim(x, y, side, grid, width, parts, dimensions) if mooring else {}
    return _write_shore(isle, parts, x, y, dimensions, owned, production, mooring,
                        block, raised, changed, rim)


def _write_shore(isle, parts, x, y, dimensions, owned, production, mooring,
                 block, raised, changed, rim, channel=frozenset()):
    """Apply a complete plan once, checking the banks and shipping lane together."""
    width, height = unpack_from("<HH", isle, 4)
    graphics = bytearray(_grid(parts, b"GFXID", width, height, 2))
    if sum(tag == b"FRUCHTBAR" for tag, _ in parts) != 1:
        raise ValueError("Missing or repeated fertility grid")
    fertility = bytearray(dict(parts)[b"FRUCHTBAR"])
    if len(fertility) != width*height:
        raise ValueError("Invalid fertility grid")
    affected = changed.union(rim, channel)
    if not production.isdisjoint(affected if mooring else block):
        raise ValueError("A production record still occupies the waterfront site")
    if not affected <= owned:
        raise ValueError("The city must own the complete mooring quay")
    for u, v in changed:
        z = _corners(raised, width, u, v)
        at = 2*(v*width+u)
        # Keep the original beach where the sides blend into the shore.
        if not mooring or (u, v) in block or (u, v) in rim or max(z) <= 32:
            texture = _texture(u-x, v-y, (u, v) in block, z, mooring=mooring)
            pack_into("<H", graphics, at, texture)
        # Fill has no agricultural bonus.
        fertility[v*width+u] = 0

    result = bytearray(isle[:12])
    layers = {b"GELAENDE": set(), b"PROD2": set()}
    for tag, part in parts:
        if tag in (b"HEIGHT", b"GFXID"):
            tx, ty, tw, th = unpack_from(_EXTENT, part)
            data, unit = (raised, 1) if tag == b"HEIGHT" else (graphics, 2)
            part = part[:6] + b"".join(
                data[(j*width+tx)*unit:(j*width+tx+tw)*unit] for j in range(ty, ty+th)
            )
        elif tag == b"FRUCHTBAR":
            part = bytes(fertility)
        elif tag in (b"HIRSCH", b"BERGWERK2", b"OCCUR"):
            _check_features(tag, part, affected)
        elif tag in (b"GELAENDE", b"PROD2", b"FLUESSE"):
            part = _records(tag, part, width, height, dimensions, affected, block, raised, rim)
            if tag in layers:
                tx, ty, tw, th = unpack_from(_EXTENT, part)
                covered = {p for p in affected if tx <= p[0] < tx+tw and ty <= p[1] < ty+th}
                if covered & layers[tag]:
                    raise ValueError("Overlapping object sectors on the shore")
                layers[tag].update(covered)
        result += _chunk(tag, part)
    if any(covered != affected for covered in layers.values()):
        raise ValueError("Missing object sectors on the shore")
    return bytes(result)
