"""Translate a pair of local corners into a deterministic simulation job.

The selection is transient UI state only. The second click resubmits both
corners to the planner with a fresh map, even after a green preview.
"""

from itertools import product
from struct import pack, unpack_from
from time import monotonic

from .live_plan import LIMIT, _rows, _snapshot, preview_key
from .quay import (AUTO_LOW, AUTO_RAISED, BERTH, CANAL, DISTRICT_TOOLS, DRAW,
                   L_ALTERNATE, L_CLOCKWISE, REMOVE_BRIDGE, RESTYLE, TRIM)
from .quay_edges import SECTION_CATALOGUE, _PAVING, _PIERS, find_shapes
from .quay_crossing import AmbiguousBridgeAxis
from .quay_join import UnchangedSection
from .quay_shape import bounds
from .quay_trim import trim
from .reclamation import TileError


MARK = b"QSEL" + bytes(4)
TOOLS = (TRIM, DRAW, CANAL, *DISTRICT_TOOLS)
JOBS = (b"QTRM", b"QDRW", b"QCAN", b"QBRG", b"QWAL")
CROSSINGS = (AUTO_RAISED, AUTO_LOW, REMOVE_BRIDGE)
NO_HISTORY = (*CROSSINGS, BERTH)
TOOL_NAMES = {TRIM: "trim", DRAW: "draw", CANAL: "canal", L_CLOCKWISE: "draw",
              L_ALTERNATE: "draw", AUTO_RAISED: "crossing", AUTO_LOW: "crossing",
              REMOVE_BRIDGE: "unbridge", RESTYLE: "restyle", BERTH: "berth"}


def selection(start, end):
    x, y, w, h = bounds((start, end))
    if w >= LIMIT or h >= LIMIT:
        raise ValueError("This cut exceeds the live work area.")
    return set(product(range(x, x+w), range(y, y+h)))


def _wall_job(start, end, edits, mode, *, section=False):
    x, y, w, h = bounds(edits.keys() | {start, end})
    if not edits or max(w, h) > LIMIT:
        raise ValueError("This wall exceeds the live work area.")
    body = pack("<8BHBB", x, y, w, h, *start, *end, len(edits), mode, section)
    body += b"".join(pack("<H", edits.get((u, v), 0)) for v in range(y, y+h) for u in range(x, x+w))
    return b"QWAL" + pack("<I", len(body)) + body


def job(header, payload, dimensions, reference, start, *, infrastructure=False, survey=None):
    island, owned, pending, _, _, objects, _ = _snapshot(
        header, payload, removal=True, index_objects=header[24:28] == pack("<I", RESTYLE))
    end, = pending
    ident, = unpack_from("<I", header, 24)
    if ident in CROSSINGS:
        from .quay_crossing import crossing
        return crossing(island, owned, dimensions, start, end, ident,
                        angle=header[18] if infrastructure else None)
    area = selection(start, end)
    if ident == BERTH:
        from .quay_berth import berth
        edits, opening = berth(island, owned, dimensions, start, end)
        return _wall_job(start, end, edits, opening)
    original, ground = reference
    if ident == RESTYLE:
        from .quay_join import next_style, restyle
        section = (infrastructure and SECTION_CATALOGUE in dimensions
                   and objects.get(start, 0) & 0x3fff in _PIERS)
        style = header[18] if section else next_style(island, start, dimensions if infrastructure else None)
        _, _, edits = restyle(island, original, owned, dimensions, start, end, style)
        return _wall_job(start, end, edits, style, section=section)
    width, height = unpack_from("<HH", island, 4)
    metadata = b""
    if ident in (DRAW, L_CLOCKWISE, L_ALTERNATE):
        from .quay_join import elbow, elbow_selection, join
        if ident == DRAW:
            levels, paint, edits, offshore = join(island, original, owned, dimensions, area,
                                                  snap=BERTH in dimensions,
                                                  style=(header[18] or None) if infrastructure else None)
        else:
            angle, = unpack_from("<H", header, 18)
            args = start, end, ident == L_ALTERNATE, angle
            area = elbow_selection(*args)
            levels, paint, edits, offshore = elbow(island, original, owned, dimensions, *args)
        count = sum(value == 2 for value in edits.values())
        if not 1 <= count <= 256:
            raise ValueError("Choose 1 to 256 wet tiles.")
        joined = sum(value == 2 and point not in area for point, value in edits.items())
        metadata = pack("<HBB", count, offshore, joined)
        soil = ground = bytes(width*height)
    elif ident == CANAL:
        from .quay_canal import canal
        if len(area) > 256:
            raise ValueError("Select up to 256 tiles.")
        levels, paint, edits, soil, lane = canal(island, original, owned, dimensions, area, survey=survey)
        metadata = pack("<HBB", len(area), lane, 0)
    else:
        levels, paint, edits, soil = trim(island, original, owned, dimensions, area)
    x, y, w, h = bounds(edits.keys() | area)
    w, h = w+1, h+1  # Include far vertices, never edit the outside row.
    if w > LIMIT or h > LIMIT or x+w > width or y+h > height:
        raise ValueError("This cut exceeds the live work area.")
    actions = b"".join(pack("<H", edits.get((u, v), 0)) for v in range(y, y+h) for u in range(x, x+w))
    terrain = bytes(ground[v*width+u] if edits.get((u, v)) == 1 else 0
                    for v in range(y, y+h) for u in range(x, x+w))
    body = (bytes((x, y, w, h, *start, *end)) + metadata + actions + _rows(paint, width, x, y, w, h, 2)
            + _rows(levels, width, x, y, w, h, 1) + _rows(soil, width, x, y, w, h, 1) + terrain)
    tag = {TRIM: b"QTRM", CANAL: b"QCAN"}.get(ident, b"QDRW")
    return tag + pack("<I", len(body)) + body


def _surface(header, payload):
    width, height, x, y = unpack_from("<4H", header, 8)
    if len(payload) != 12*width*height+height or x >= width or y >= height:
        raise ValueError("Invalid live selection.")
    return unpack_from("<H", payload, width*height+height+2*(y*width+x))[0]


def _check_start(header, payload, dimensions=None):
    word = _surface(header, payload)
    width, height, x, y = unpack_from("<4H", header, 8)
    ident, = unpack_from("<I", header, 24)
    island, owned, _, heights, _, objects, _ = _snapshot(
        header, payload, removal=True, index_objects=ident == REMOVE_BRIDGE)
    if (x, y) not in owned:
        raise TileError("Your settlement must own the site.", (x, y))
    if ident == REMOVE_BRIDGE and dimensions is not None:
        # A click on a high railing can pick the water behind it. Never
        # remember that empty tile as the first end of a removal.
        from .quay_crossing import ARCH_IDS, _WIDE
        if objects.get((x, y), 0) & 0x3fff not in (*_WIDE, *ARCH_IDS):
            raise TileError("Choose a complete bridge.", (x, y))
    if ident in (DRAW, L_CLOCKWISE, L_ALTERNATE, *NO_HISTORY):
        return
    if word not in _PAVING:
        if ident == RESTYLE and dimensions and SECTION_CATALOGUE in dimensions:
            if any((x, y) in wall and wall[x, y] & 0x3fff != 3981
                   for _, _, wall in find_shapes(island, dimensions)):
                return
            raise TileError("Select a straight strip of quay wall without corners.", (x, y))
        if ident == CANAL:
            from .reclamation import _corners
            if max(_corners(heights, width, x, y)) <= 32:
                return
            raise TileError("Choose clear water or paving.", (x, y))
        raise TileError("Select quay paving.", (x, y))
    if (x, y) not in owned or not any((x, y) in deck for deck, _, _ in find_shapes(island, dimensions)):
        raise ValueError("Select paving on one intact quay.")


class TrimSelection:
    """Two clicks mark a rectangle. Moving out of the tool cancels it."""

    def __init__(self, *, infrastructure=False):
        self.infrastructure = infrastructure
        self.reset()

    def reset(self):
        self.start = self.binding = self.ready = None
        self.cached = None
        self.last = 0
        self.channel = None

    def hover(self, identity, header):
        binding = identity, header[16:20], header[24:28]  # world, island, city, rotation and tool
        now = monotonic()
        if binding != self.binding or now-self.last > 1.5:
            self.reset()
        self.binding, self.last = binding, now

    def measure(self, lane, levels, width, *, landing=False):
        from .lagoon import channel
        self.channel = channel(lane, levels, width, landing=landing)

    def _declined(self, key, error):
        # A red site can cost as much to check as a green one. Keep only
        # the geometry diagnosis, never a traceback or a failed history read.
        if key is not None and type(error) in (TileError, ValueError):
            self.cached = key, None, (str(error), getattr(error, "tile", None))

    def propose(self, header, payload, dimensions, history):
        preview = header[:4] == b"QPV2"
        header = b"QPL2" + header[4:]
        end = unpack_from("<HH", header, 12)
        # Cache only geometry. Native occupancy and actor checks run even
        # for a stationary pointer. A click always rebuilds from the map.
        key = (self.start, preview_key(header, payload)) if preview else None
        if preview and self.cached and self.cached[0] == key:
            _, reply, error = self.cached
            if error is not None:
                message, tile = error
                if tile is not None:
                    raise TileError(message, tile)
                raise ValueError(message)
            return reply
        self.cached = self.channel = None
        ident, = unpack_from("<I", header, 24)
        if self.start is None:
            try:
                _check_start(header, payload, dimensions if self.infrastructure else None)
            except ValueError as exc:
                self._declined(key, exc)
                raise
            if ident == TRIM:
                history.get(self.binding[0])
            elif not preview and ident not in NO_HISTORY:
                history.get(self.binding[0], capture=payload)
            if not preview:
                self.start = end
            reply = MARK
        elif preview and end == self.start and (
                ident in (L_CLOCKWISE, L_ALTERNATE, AUTO_RAISED)
                or (ident == CANAL and _surface(header, payload) in _PAVING)):
            # An inlet needs two banks and water. A single water tile for
            # dredging is still eligible for a real depth and price check.
            # The first click leaves the cursor on the starting tile. Keep
            # the second-point prompt until the player starts measuring.
            reply = MARK
        else:
            reference = None if ident in NO_HISTORY else history.get(self.binding[0])
            try:
                reply = job(header, payload, dimensions, reference, self.start,
                            infrastructure=self.infrastructure, survey=self.measure if self.infrastructure else None)
            except (AmbiguousBridgeAxis, UnchangedSection):
                # The first wall face can already match the desired style.
                # A one-tile bridge gap may still have a real price or an
                # obstruction. Wait only when its axis is undetermined.
                if not (preview and end == self.start):
                    raise
                reply = MARK
            except ValueError as exc:
                self._declined(key, exc)
                raise
            if not preview:
                # Consume the confirmation before the pipe sends the job.
                # A lost completion status must not authorize another click.
                ready, self.ready = self.ready, None
                if ready != (end, reply):
                    raise ValueError("The edge of the existing quay has changed.")
        if preview:
            self.cached = key, reply, None
        return reply
