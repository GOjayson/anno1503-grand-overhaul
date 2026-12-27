"""Visual comparison scenes in a separate single-player Add-On lab save.

Local coordinates start at the landward left house. Water is in the +Y
direction. Only the production and grass lists change on the island.
"""
from hashlib import sha256
from itertools import product
from struct import iter_unpack, pack, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .foundation import GOODS, _access, _one
from .fountain import _chunk
from .full_cultures import OBJECT_IDS
from .reclamation import _check_features, _corners

MODELS = ("plain", "stone", "mooring")
WIDTH, DEPTH = 9, 9
MAX_SAVE_BYTES = 64 * 1024**2


def layout(model):
    """Yield anchor, decorative/road ID, rotation and square size."""
    if model not in MODELS:
        raise ValueError("Unknown Venetian quay model")
    for x, art in enumerate((3953, 3979, 3960)):
        yield x * 3, 0, OBJECT_IDS[art], 0, 3
    for x in range(WIDTH):
        yield x, 3, 2500, 0, 1
    # Mercoli faces the sea with rotation 0 and turns left with rotation 3.
    # The two stair tiles are independent, with a solid landing behind.
    front = [3981, 3974, 3977, 3977, 3974, 3974, 3974, 3974, 3981]
    if model == "mooring":
        front = [3981, 3988, 3977, 3977, 3982, 3975, 3988, 3983, 3981]
    for y in range(4, DEPTH):
        for x in range(WIDTH):
            art = front[x] if y == DEPTH - 1 else 3974
            if model == "stone" and art == 3974:
                art = 3996
            rotation = 3 if x == 0 else int(x == WIDTH - 1 and y < DEPTH - 1)
            yield x, y, OBJECT_IDS[art], rotation, 1


def _sector(block, width, height):
    """Validate the six-byte extent and signed tile offsets before repacking."""
    if len(block) < 6 or (len(block) - 6) % 6:
        raise ValueError("Incomplete waterfront object sector")
    left, top, w, h = unpack_from("<HHBB", block)
    if not (0 < w <= 128 and 0 < h <= 128 and left+w <= width and top+h <= height):
        raise ValueError("Invalid waterfront sector bounds")
    return left, top, w, h


def _insert(isle, x, y, model, dimensions, owned):
    if len(isle) < 12:
        raise ValueError("Incomplete preview island header")
    width, height = unpack_from("<HH", isle, 4)
    if not (0 <= x <= width-WIDTH-1 and 0 <= y <= height-DEPTH-1 and max(width, height) <= 256):
        raise ValueError("The waterfront must fit inside the island")
    parts = list(_chunks(isle, 12, len(isle)))
    heights = _grid(parts, b"HEIGHT", width, height, 1)
    plot = set(product(range(x, x+WIDTH), range(y, y+DEPTH)))
    if not plot <= owned:
        raise ValueError("The entire preview plot must be owned")
    placements = {}
    for u, v, ident, rotation, size in layout(model):
        if dimensions.get(ident) != (size, size):
            raise ValueError(f"Unexpected waterfront footprint for {ident}")
        placements[x+u, y+v] = ident | rotation << 14
    for u, v in plot:
        z = _corners(heights, width, u, v)
        if max(z) > 48 or (v < y+4 and min(z) != 48) or (v == y+DEPTH-1 and max(z) > 32):
            raise ValueError("Expected four level rows with a submerged outer edge")

    coverage = {b"GELAENDE": set(), b"PROD2": set()}
    result = bytearray(isle[:12])
    for key, block in parts:
        _check_features(key, block, plot)
        if key in coverage or key == b"FLUESSE":
            left, top, w, h = _sector(block, width, height)
            cells = {p for p in plot if left <= p[0] < left+w and top <= p[1] < top+h}
            if key in coverage:
                if cells & coverage[key]:
                    raise ValueError("Overlapping preview sectors")
                coverage[key].update(cells)
            records = []
            for row in iter_unpack("<HBBbb", block[6:]):
                word, flags, _, dx, dy = row
                if not (0 <= dx < w and 0 <= dy < h):
                    raise ValueError("Waterfront object outside its sector")
                u, v = left+dx, top+dy
                a, b = dimensions.get(word & 0x3fff, (0, 0))
                if word & 0x4000:
                    a, b = b, a
                if not (a and b and 0 <= u < u+a <= width and 0 <= v < v+b <= height):
                    raise ValueError("Unknown or out-of-range object on preview island")
                if u < x+WIDTH and u+a > x and v < y+DEPTH and v+b > y:
                    if key == b"GELAENDE" and word == 2 and not flags and a == b == 1:
                        continue
                    raise ValueError(f"Occupied waterfront tile at {(u, v)}")
                records.append(row)
            if cells:
                if key == b"PROD2":
                    records.extend((placements[p], 0, 48, p[0]-left, p[1]-top)
                                   for p in cells if p in placements)
                records.sort(key=lambda r: (r[4], r[3]))
                block = block[:6] + b"".join(pack("<HBBbb", *r) for r in records)
        result += _chunk(key, block)
    if any(cells != plot for cells in coverage.values()):
        raise ValueError("Missing preview sectors")
    return bytes(result)


def preview(raw, *, island, x, y, model, dimensions, food_overhaul):
    """Create a lab scene without changing elevations, textures or city data."""
    if not isinstance(raw, bytes) or len(raw) > MAX_SAVE_BYTES:
        raise ValueError("Unsupported save size")
    if type(food_overhaul) is not bool or any(type(n) is not int for n in (island, x, y)):
        raise ValueError("Invalid preview profile or coordinates")
    root = _one(list(_chunks(raw, 0, len(raw))), b"ANNOADDON1")
    if len(root) + 16 != len(raw):
        raise ValueError("Expected a standalone Add-On save")
    rows = list(_chunks(root, 0, len(root)))
    if sha256(_one(rows, b"WARETYPE")).hexdigest() != GOODS[food_overhaul]:
        raise ValueError("Preview save and Food profile differ")
    if len(_one(rows, b"ALIASNAME")) != 128:
        raise ValueError("Invalid save title")
    matches = []
    for i, (tag, body) in enumerate(rows):
        if tag != b"INSEL5":
            continue
        if len(body) < 12:
            raise ValueError("Incomplete preview island header")
        if unpack_from("<I", body, 8)[0] == island:
            matches.append(i)
    if len(matches) != 1:
        raise ValueError("Select exactly one island")
    index, = matches
    isle = rows[index][1]
    owned = _access(rows, isle, x, y, plot_width=WIDTH, plot_height=DEPTH)
    rows[index] = b"INSEL5", _insert(isle, x, y, model, dimensions, owned)
    title = f"Riva {model} {'on' if food_overhaul else 'off'}".encode("ascii")
    return _chunk(b"ANNOADDON1", b"".join(
        _chunk(k, title.ljust(128, b"\0") if k == b"ALIASNAME" else v) for k, v in rows))
