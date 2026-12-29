"""Retain the first matching shoreline and target one deck through quickload.

Watch the quicksave only while the narrow plan is over dry ground.
F10 there previews removal. F9 on the same spot confirms it. Never wait
for a dialog while the game is blocked on a synchronous quickload.
"""
from hashlib import sha256
from struct import unpack_from
from time import monotonic

from ..filesystem import safe_child
from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .foundation import _one
from .live_plan import _rows
from .quay import NARROW
from .quay_edges import find_shapes
from .quay_remove import _parse


class ShoreHistory:
    def __init__(self, directory, progress, dimensions):
        self.directory, self.progress, self.dimensions = directory, progress, dimensions
        self._reset()
        self._saved = None

    def _base(self, rows):
        guid = _one(rows, b"GUID").hex()
        return safe_child(self.directory, f"Venice-{guid}.qbase")

    def record(self, header, payload, reply):
        """Keep at most one read-only reference per world, never a playable slot."""
        from .quay_session import _player, _publish, _read
        self._reset()
        try:
            path = safe_child(self.directory, "Lastgame.sav", exists=True)
            stamp = path.stat().st_mtime_ns
            if stamp == self._saved:
                return
            data, rows = _parse(_read(path))
            _player(rows, self.directory)
            base = self._base(rows)
            if not base.exists():
                # Quickloads from a different map can leave an unrelated
                # LastGame in the profile. Require matching terrain first.
                w, h = unpack_from("<HH", header, 8)
                heights = _rows(payload, w+1, 0, 0, w, h, 1)
                gfx = payload[w*h+h:3*w*h+h]
                for key, isle in rows:
                    if key != b"INSEL5" or isle[4:8] != header[8:12]:
                        continue
                    parts = list(_chunks(isle, 12, len(isle)))
                    if (_grid(parts, b"HEIGHT", w, h, 1) == heights and
                            _grid(parts, b"GFXID", w, h, 2) == gfx and _read(path) == data):
                        _publish(base, data)
                        self.progress("Saved the original shoreline for quay removal.")
                        break
                else:
                    raise ValueError("No matching pre-construction quicksave.")
            self._saved = stamp
        except (ValueError, RuntimeError, OSError) as exc:
            self.progress(f"Quay built. Shore history unavailable. {exc}")

    def _reset(self):
        self._hover = self._offer = self._stamp = None
        self._next_poll = 0

    def hover(self, header):
        if header[:4] != b"QPV2" or unpack_from("<HHI", header, 20) != (5, 1, NARROW):
            self._reset()
            return
        w, h, x, y = unpack_from("<4H", header, 8)
        west, north = unpack_from("<HH", header, 28)
        if not (4 <= x < w-4 and 4 <= y < h-4):
            self._reset()
            return
        # A plan across the tide line can add only one tile. Allow it
        # under either end of the preview, including on rotated strips.
        horizontal = unpack_from("<H", header, 18)[0] & 1
        points = ((west+x, north+y), (west+x+horizontal, north+y+1-horizontal))
        now = monotonic()
        if not self._hover or self._hover[1] != points or now-self._hover[0] > 4:
            self._reset()
        self._hover = now, points
        if self._offer and now-self._offer[0] > 60:
            self._offer = None
        if now < self._next_poll:
            return
        # The in-game F10 writes Lastgame synchronously. Inspect it once
        # per change, never while moving the cursor to a different tile.
        self._next_poll = now + 0.2
        try:
            from .quay_session import _read
            path = safe_child(self.directory, "Lastgame.sav")
            stamp = path.stat().st_mtime_ns if path.is_file() else 0
            old, self._stamp = self._stamp, stamp
            if old is None or old == stamp:
                return
            self._offer = None
            if not stamp:
                return
            data = _read(path)
            candidate = self._prepare(data, points)
            if candidate and path.stat().st_mtime_ns == stamp:
                tiles, result = candidate
                self._offer = monotonic(), tiles, sha256(data).digest(), result
                self.progress(f"F9 to remove {tiles} tiles in a separate save. Move away to cancel.")
        except (ValueError, RuntimeError, OSError) as exc:
            self._offer = now, 0, None, None
            self.progress(f"Cannot remove the quay. {exc}")

    def status(self):
        if self._offer is None:
            return "remove", 0
        tiles = self._offer[1]
        return ("remove_confirm" if tiles else "remove_blocked"), tiles

    def confirm(self, data):
        """One-shot reply for exactly the previewed F10. Never write the source."""
        item, hover = self._offer, self._hover
        self._reset()
        now = monotonic()
        if (item and hover and item[1] and now-hover[0] < 0.65
                and 0.4 <= now-item[0] <= 60 and sha256(data).digest() == item[2]):
            self.progress(f"Removing the empty quay ({item[1]} tiles) in a new save.")
            return item[3]
        return None

    def _prepare(self, data, points):
        """Check the full inverse before displaying the confirmation."""
        from .quay_remove import _remove
        from .quay_session import _player, _read
        _, rows = _parse(data)
        _player(rows, self.directory)
        for tag, isle in rows:
            if tag != b"INSEL5":
                continue
            west, north, w, h = unpack_from("<4H", isle)
            if not all(west <= x < west+w and north <= y < north+h for x, y in points):
                continue
            for block, _, _ in find_shapes(isle):
                point = next(((x, y) for x, y in points if (x-west, y-north) in block), None)
                if point is None:
                    continue
                base = self._base(rows)
                if not base.is_file():
                    raise ValueError("Missing original seabed. Quicksave before building your first quay.")
                _, previous = _parse(_read(base))
                _player(previous, self.directory)
                result, _ = _remove(rows, previous, self.dimensions, "Venice - quay removed", point=point)
                return len(block), result
        return None
