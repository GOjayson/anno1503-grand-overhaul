"""Translate a bounded map snapshot to a quay job. No game files or process access."""

from collections.abc import Set
from itertools import product
from struct import Struct, iter_unpack, pack, unpack_from

from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .district import build_district
from .foundation import _single
from .fountain import _chunk
from .quay import (BERTH, CANAL, DISTRICT_TOOLS, DRAW, L_ALTERNATE, L_CLOCKWISE, NEW_PLANS,
                   PAID_SURVEY, PLAN_SIZES, REMOVE_BRIDGE, RESTYLE, SURVEY, TRIM)
from .quay_crossing import ARCH_IDS
from .quay_edges import _PIERS, find_decks, find_shapes
from .quay_extension import _gap, clear_banks, extend, extend_shape
from .quay_shape import _NORMAL, coast_side, landing, shape_rim, styled_rim
from .reclamation import (_LAND, _approach, _corners, _mooring_rim, _raise_shore,
                          _require_owned, _safe_grade, _write_shore, TileError)

HEADER = Struct("<4sI8HII")
DECLINE = pack("<4sI", b"QNO2", 0)
# Synthetic sectors stay in memory. Offsets in their records are signed
# bytes, allowing 0..127. Larger rows reduce repeated grid conversions.
SECTOR = 128
LIMIT = 64
# A zero selection is the original 4×4 request. Only that plan can
# leave a marker in the world or be grouped with other pending plans.
_FOOTPRINTS = {0 if key == SURVEY else key: size for key, size in PLAN_SIZES.items()}
_INSTANT = _FOOTPRINTS.keys() - {0}
_TEMPORARY = _INSTANT.union((TRIM, DRAW, CANAL, *DISTRICT_TOOLS))
_RECORD = Struct("<HBBbb")
# Flat STRASSE definitions in the reviewed Add-On catalogue. Never
# replace a road, including the stock dirt paths and Venetian promenade.
_PATHS = {1482, *range(2500, 2504), *range(2505, 2509), *range(2520, 2529)}
_FLAT = (_LAND,)*4
_FERTILITY = bytes(value & 15 for value in range(256))
_OWNER = bytes((value >> 1) & 15 for value in range(256))


def preview_key(header, payload):
    """Exact planner inputs, independent of transient simulation flags.

    Keep the complete island, since another shore can have a pending plan.
    In each <HBBI> cell the planner reads the first four bytes verbatim,
    plus level (bits 0..7) and settlement (bits 25..28) of the status word.
    Split those planes with C-level slices instead of visiting 65,536 cells
    in Python on every hover. This is a comparison key, never a job payload.
    """
    w, h = unpack_from("<HH", header, 8)
    n = w*h
    if len(payload) != 12*n+h:
        return header, payload  # Let _snapshot reject an incomplete request.
    cells = 4*n+h
    return (header, payload[:cells-n], payload[cells-n:cells].translate(_FERTILITY),
            payload[cells::8], payload[cells+1::8], payload[cells+2::8],
            payload[cells+3::8], payload[cells+4::8], payload[cells+7::8].translate(_OWNER))


def _sectors(width, height):
    for y in range(0, height, SECTOR):
        for x in range(0, width, SECTOR):
            yield x, y, min(SECTOR, width-x), min(SECTOR, height-y)


def _rows(data, width, left, top, w, h, stride):
    return b"".join(data[i*stride:(i+w)*stride]
                    for i in range(top*width+left, (top+h)*width+left, width))


class _OwnedTiles(Set):
    """Look up ownership on demand instead of making a tuple for each tile."""

    def __init__(self, owners, city, width):
        self.owners, self.city, self.width = owners, city, width
        self.height = len(owners) // width

    def __contains__(self, point):
        x, y = point
        return (0 <= x < self.width and 0 <= y < self.height
                and self.owners[y*self.width+x] == self.city)

    def __len__(self):
        return self.owners.count(self.city)

    def __iter__(self):
        for i, owner in enumerate(self.owners):
            if owner == self.city:
                yield i % self.width, i // self.width


def _changes(before, after, width, stride):
    """Compare every byte, only visiting individual tiles on changed rows."""
    row = width*stride
    for start in range(0, len(before), row):
        if before[start:start+row] == after[start:start+row]:
            continue
        for i in range(start, start+row, stride):
            if before[i:i+stride] != after[i:i+stride]:
                yield i // stride


def _snapshot(header, payload, *, removal=False, index_objects=True):
    """Use only the island's numeric terrain, occupancy and ownership planes."""
    if len(header) != HEADER.size:
        raise ValueError("Incomplete foundation request.")
    magic, size, w, h, x, y, city, angle, guard, flags, selection, reserved = HEADER.unpack(header)
    if (selection not in (TRIM, DRAW, CANAL, *DISTRICT_TOOLS) if removal else selection not in _FOOTPRINTS):
        raise ValueError("Invalid live foundation type.")
    margin = 3 if removal else 4
    pw, ph = (1, 1) if removal else _FOOTPRINTS[selection]
    if angle & 1:
        pw, ph = ph, pw
    if (magic != b"QPL2" or size != len(payload) or not 13 <= w <= 256 or not 13 <= h <= 256
            or not margin <= x <= w-pw-margin-1 or not margin <= y <= h-ph-margin-1 or city >= 15 or angle > 3):
        raise ValueError("Invalid live foundation request.")
    if guard or flags not in (0, 1) or reserved:
        raise ValueError(f"Single-player quay checks failed ({guard}, {flags}).")
    n = w*h
    if len(payload) != 12*n+h:
        raise ValueError("Incomplete island grid.")
    # The height plane has one padding byte per row in memory.
    heights = _rows(payload, w+1, 0, 0, w, h, 1)
    gfx = payload[n+h:3*n+h]
    fertility = payload[3*n+h:4*n+h].translate(_FERTILITY)
    cells = memoryview(payload)[4*n+h:]
    owners = _OwnedTiles(payload[4*n+h+7::8].translate(_OWNER), city, w)
    # Allocate two buckets per sector, not a throwaway bytearray per
    # occupied cell. The packed island still contains every anchor.
    sectors = tuple(_sectors(w, h))
    records = {(tag, a//SECTOR, b//SECTOR): bytearray()
               for a, b, _, _ in sectors for tag in (b"GELAENDE", b"PROD2")}
    pending, objects = [(x, y)], {}
    survey_tiles = 0
    for i, (ident, offset, attributes, status) in enumerate(iter_unpack("<HBBI", cells)):
        # The engine fills unsaved grass and shallow water with implicit
        # 2/11 cells. Only placed terrain has an anchor (attribute 0x80).
        if ident == 0 or (ident in (2, 11) and not offset and not attributes):
            continue
        if ident == PAID_SURVEY:
            raise ValueError("Finish the earlier paid surveys with F10 then F9 before building live.")
        if ident in _TEMPORARY:
            raise ValueError("Unexpected temporary foundation in the settlement.")
        if ident == SURVEY:
            if selection:
                raise ValueError("Finish or remove the pending 4×4 plans before changing foundation size.")
            survey_tiles += 1
        if offset & 63:
            continue
        u, v = i % w, i // w
        if ident == SURVEY:
            pending.append((u, v))
            continue
        word = ident | ((offset >> 6) << 14)
        if index_objects:
            objects[u, v] = word
        tag = b"GELAENDE" if ident in (2, 11) else b"PROD2"
        bucket = records[tag, u//SECTOR, v//SECTOR]
        bucket.extend(_RECORD.pack(word, attributes & 63, status & 255, u % SECTOR, v % SECTOR))
    if len(pending) > LIMIT or len(set(pending)) != len(pending):
        raise ValueError("Too many pending quay plans or a repeated site.")
    if survey_tiles != (len(pending)-1)*16:
        raise ValueError("An existing plan has an incomplete footprint.")
    for u, v in pending:
        if not (margin <= u <= w-pw-margin-1 and margin <= v <= h-ph-margin-1):
            raise ValueError("Leave four tiles for the underwater slope.")
        for dx, dy in product(range(pw), range(ph)):
            ident, offset, attrs, z = unpack_from("<HBBB", cells, ((v+dy)*w+u+dx)*8)
            if (u, v) == (x, y):
                if selection == REMOVE_BRIDGE and ident in (1477, 1484, 1485, 1486, 1490, *ARCH_IDS) and not offset & 63:
                    continue
                if (selection in (DRAW, L_CLOCKWISE, L_ALTERNATE, BERTH, RESTYLE)
                        and ident in _PIERS and not offset & 63):
                    continue
                if ((not removal or selection in (DRAW, L_CLOCKWISE, L_ALTERNATE, RESTYLE)) and flags == 1
                        and ident in _PATHS and not offset & 63 and z == _LAND
                        and _corners(heights, w, u+dx, v+dy) == _FLAT):
                    continue
                if ident not in (0, 2) and (ident, offset, attrs) != (11, 0, 0):
                    if ident == 11:
                        raise TileError("The chosen site contains an object (fish resource).", (u+dx, v+dy))
                    raise TileError("The chosen site contains an object.", (u+dx, v+dy))
            elif (ident != SURVEY or offset & 63 != dx+8*dy
                  or offset >> 6 != cells[(v*w+u)*8+2] >> 6
                  or (dx == dy == 0 and (attrs & 63 or z != 48))):
                raise ValueError("An existing plan has an incomplete footprint.")
    island = bytearray(pack("<4HI", 0, 0, w, h, 0))
    island.extend(_chunk(b"FRUCHTBAR", fertility))
    for a, b, s, t in sectors:
        extent = pack("<HHBB", a, b, s, t)
        for tag, plane, stride in ((b"HEIGHT", heights, 1), (b"GFXID", gfx, 2)):
            island.extend(_chunk(tag, extent + _rows(plane, w, a, b, s, t, stride)))
        for tag in (b"GELAENDE", b"PROD2"):
            island.extend(_chunk(tag, extent + records[tag, a//SECTOR, b//SECTOR]))
    return bytes(island), owners, pending, heights, gfx, objects, (pw, ph)


def _new_block(island, heights, width, anchor, footprint, dimensions, owned, existing=None):
    """Build a fresh quay with a complete wall and one owned shore."""
    x, y = anchor
    w, h = footprint
    sides = [s for s in "NESW" if all(_corners(heights, width, *p) == (_LAND,)*4
                                     for p in _approach(x, y, s, w, h))]
    if len(sides) != 1:
        raise ValueError("Place one full edge against level, owned land or an intact quay wall.")
    side, = sides
    _require_owned(_approach(x, y, side, w, h), owned, "The settlement must own the shore connection.")
    if existing is not None:
        clear_banks(x, y, w, h, existing)
    parts = list(_chunks(island, 12, len(island)))
    # Eight-tile blocks can reach beyond a regular shallow shelf.
    block, raised, changed = _raise_shore(heights, width, x, y, owned, w, h, district=max(w, h) == 8)
    rim = _mooring_rim(x, y, side, heights, width, parts, dimensions, w, h)
    result = _write_shore(island, parts, x, y, dimensions, owned, set(), True,
                          block, raised, changed, rim)
    if existing is not None:
        if (block, side, rim) not in find_shapes(result):
            raise ValueError("Choose a shore with room for an intact wall.")
        return result, ((x, y, side),)
    proposed = (x, y, w, h, side)
    decks = find_decks(result)
    if not any(d[:5] == proposed for d in decks):
        raise ValueError("Choose a shore with room for an intact wall.")
    if any(d[:5] != proposed and _gap(d, proposed) < 8 for d in decks):
        raise ValueError("Leave eight open water tiles between quay walls.")
    return result, ((x, y, side),)


def _island_block(island, heights, width, anchor, footprint, dimensions, owned, existing, dry, *, style=None):
    """Build only the wet part of a coastal plot, or close all four walls."""
    x, y = anchor
    w, h = footprint
    area = set(product(range(x, x+w), range(y, y+h)))
    _require_owned(area, owned, "The settlement must own the complete foundation.")
    block = area - dry
    if not block:
        raise TileError("This plot contains level land only. Include water.", anchor)
    remaining = set(block)
    queue = [remaining.pop()]
    while queue:
        u, v = queue.pop()
        for dx, dy in _NORMAL.values():
            point = u+dx, v+dy
            if point in remaining:
                remaining.remove(point)
                queue.append(point)
    if remaining:
        raise TileError("Land would split the paving into separate decks.", min(remaining))
    clear_banks(x, y, w, h, existing)
    side = coast_side(block, heights, width)
    _require_owned(landing(block, side, heights, width), owned, "The settlement must own the shore connection.")
    parts = list(_chunks(island, 12, len(island)))
    raised, changed = _safe_grade(block, heights, width, owned)
    rim = shape_rim(block, side, heights, width, parts, dimensions)
    if style is not None:
        rim = styled_rim(rim, style, dimensions)
    result = _write_shore(island, parts, x, y, dimensions, owned, set(), True,
                          block, raised, changed | rim.keys(), rim)
    if (block, side, rim) not in find_shapes(result, dimensions):
        raise ValueError("The resulting deck would have an incomplete wall or shore connection.")
    return result, ((x, y, side),)


def plan(header, payload, dimensions, *, flexible=None, infrastructure=False):
    """Keep earlier copies on the original whole-wall planning rules."""
    installed = all(dimensions.get(ident) == PLAN_SIZES[ident] for ident in NEW_PLANS)
    if flexible is None:
        flexible = installed
    if len(header) == HEADER.size and HEADER.unpack(header)[-2] in NEW_PLANS and not (installed and flexible):
        raise ValueError("Invalid live foundation type.")
    island, owned, pending, heights, gfx, objects, footprint = _snapshot(header, payload)
    width, height = unpack_from("<HH", island, 4)
    pw, ph = footprint
    islands = unpack_from("<H", header, 22)[0] == 1
    dry = set()
    if islands:
        if not (installed and flexible):
            raise ValueError("Invalid live foundation type.")
        x, y = pending[0]
        dry = {p for p in product(range(x, x+pw), range(y, y+ph))
               if _corners(heights, width, *p) == _FLAT}
        if dry and len(pending) > 1:
            raise ValueError("Finish or remove the pending 4×4 plans before using a mixed coast.")
    # A previously saved queue of 4×4 plans still uses its original
    # full-row and district rules. A fresh click can move part of a wall.
    # Square plans have four equivalent rotations. Keep rectangles free
    # to rotate for footprint selection. Zero inherits the bank's finish.
    style = (header[18] or None) if infrastructure and pw == ph else None
    shapes = find_shapes(island, dimensions if infrastructure else None) if flexible and len(pending) == 1 else None
    if shapes is None:
        joined = extend(island, pending, dimensions, owned, set(), footprint=footprint)
    else:
        joined = extend_shape(island, pending[0], footprint, dimensions, owned, shapes, islands=islands, style=style)
    if joined is not None:
        if dry:
            raise TileError("Land or a cliff blocks this wall extension.", min(dry))
        result, sites = joined
    elif islands and shapes is not None:
        result, sites = _island_block(island, heights, width, pending[0], footprint,
                                      dimensions, owned, shapes, dry, style=style)
    elif shapes is not None or footprint != (4, 4):
        result, sites = _new_block(island, heights, width, pending[0], footprint, dimensions, owned, shapes)
    elif len(pending) > 1:
        result, sites = build_district(island, pending, dimensions, owned, set())
    else:
        result, site = _single(island, *pending[0], None, dimensions, owned, set(), True)
        sites = (site,)

    if flexible and len(pending) > 1:
        # A queued district can share its island with an irregular bank
        # unknown to the earlier rectangular survey converter. Recheck
        # the finished outlines before offering the combined cost.
        completed = find_shapes(result)
        for u, v, side in sites:
            target = next((deck for deck in completed if (u, v) in deck[0] and side == deck[1]), None)
            if target is None:
                raise ValueError("The resulting deck would have an incomplete wall or shore connection.")
            clear_banks(u, v, pw, ph, (deck for deck in completed if deck is not target))

    parts = list(_chunks(result, 12, len(result)))
    terrain = _grid(parts, b"HEIGHT", width, height, 1)
    paint = _grid(parts, b"GFXID", width, height, 2)
    edits = {}
    for i in _changes(heights, terrain, width, 1):
        if terrain[i] < heights[i]:
            raise ValueError("Canal dredging still requires F10 then F9.")
        u, v = i % width, i // width
        for p in product((u-1, u), (v-1, v)):
            edits[p] = 1
    for u, v, _ in sites:
        for p in product(range(u, u+pw), range(v, v+ph)):
            if p not in dry:
                edits[p] = 2
    for tag, sector in parts:
        if tag != b"PROD2":
            continue
        a, b = unpack_from("<HH", sector)
        for word, _, _, dx, dy in iter_unpack("<HBBbb", sector[6:]):
            p = a+dx, b+dy
            if word & 0x3fff in _PIERS and (objects.get(p) != word or p in edits):
                edits[p] = word
    if (sum(action == 2 for action in edits.values()) + len(dry) != pw*ph*len(pending)
            or len(sites) != len(pending) or not dry.isdisjoint(edits)):
        raise ValueError("Overlapping foundation plans cannot be built.")
    _require_owned(edits, owned, "The settlement must own all tiles under the work.")
    xs, ys = zip(*(edits.keys() | dry))
    # Include the unchanged outer vertex row. The region also contains the
    # original marker if a finished wall is being moved one tile out.
    x, y = min(xs), min(ys)
    # A short extension over an existing apron can have few slope edits.
    # Include unchanged rows up to the native command's minimum job size.
    minimum = 3 if min(footprint) == 1 else 5
    w, h = max(minimum, max(xs)-x+2), max(minimum, max(ys)-y+2)
    if w > LIMIT or h > LIMIT or x+w > width or y+h > height:
        raise ValueError("This job exceeds the live work area. Try a smaller layout.")
    for i in _changes(gfx, paint, width, 2):
        if (i % width, i // width) not in edits:
            raise ValueError("Unexpected change outside the live work area.")
    actions = b"".join(pack("<H", edits.get((u, v), 0))
                       for v in range(y, y+h) for u in range(x, x+w))
    # Alignment for U16 is provided by putting the byte-height plane last.
    offshore = sites[0][2] == "O"
    body = (pack("<8B", x, y, w, h, len(sites), offshore, len(dry), 0) + actions
            + _rows(paint, width, x, y, w, h, 2) + _rows(terrain, width, x, y, w, h, 1))
    return pack("<4sI", b"QOK2", len(body)) + body


def actions(reply):
    """Decode a planner result into local tiles, leaving preserved cells out."""
    if len(reply) < 16:
        raise ValueError("Missing live foundation job.")
    magic, size, x, y, w, h, count, offshore, dry, reserved = unpack_from("<4sI8B", reply)
    if (magic != b"QOK2" or size != 8+5*w*h or len(reply) != 8+size
            or not 1 <= count <= LIMIT or reserved or offshore > 1 or dry > 63
            or (offshore and dry) or (count > 1 and (offshore or dry))
            or not 1 <= w <= LIMIT or not 1 <= h <= LIMIT):
        raise ValueError("Invalid live foundation job.")
    return {(x+i % w, y+i // w): action
            for i, (action,) in enumerate(iter_unpack("<H", reply[16:16+2*w*h])) if action}


def responder(dimensions, progress):
    def respond(header, payload):
        try:
            result = plan(header, payload, dimensions)
        except ValueError as error:
            instant = len(header) == HEADER.size and HEADER.unpack(header)[-2] in _INSTANT
            islands = len(header) == HEADER.size and HEADER.unpack(header)[9] == 1
            if islands and not instant and str(error).startswith("Incomplete row."):
                progress(f"Kept as a free plan. {error}")
                return b"QWT2" + bytes(4)
            label = "No foundation built or charged." if instant or islands else "Kept as a free plan."
            progress(f"{label} {error}")
            return DECLINE
        progress(f"Live quay approved for {result[12]} plan(s).")
        return result

    return respond
