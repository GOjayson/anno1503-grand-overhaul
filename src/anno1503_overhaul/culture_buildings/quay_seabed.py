"""One immutable pre-construction terrain reference per world and island.

Only terrain and explicit ground types are recorded. No cash, player state,
simulation pointers or launcher clocks are part of the demolition input.
The file travels with the save profile. Earlier whole-world references
remain readable, but no quicksave is required for new foundations.
"""

from hashlib import sha256
from struct import iter_unpack, pack, unpack_from

from ..filesystem import safe_child
from ..world_island_catalogue import _chunks
from ..world_island_rotation import _grid
from .foundation import _one
from .fountain import _chunk
from .live_plan import _FERTILITY, _rows, _sectors, actions
from .quay_edges import _PAVING, _PIERS
from .quay_remove import _parse
from .quay_session import _player, _publish, _read


def _ground(isle):
    width, height = unpack_from("<HH", isle, 4)
    layer = bytearray(width*height)
    for tag, sector in _chunks(isle, 12, len(isle)):
        if tag != b"GELAENDE":
            continue
        x, y = unpack_from("<HH", sector)
        for word, flags, _, u, v in iter_unpack("<HBBbb", sector[6:]):
            if not flags and word & 16383 in (2, 11) and 0 <= x+u < width and 0 <= y+v < height:
                layer[(y+v)*width+x+u] = word & 16383
    return bytes(layer)


def _capture(identity, payload):
    width, height = unpack_from("<HH", identity, 20)
    n = width*height
    if len(payload) != 12*n+height:
        raise ValueError("Incomplete island grid.")
    # Keep one byte per vertex without the padded native row endings.
    levels = _rows(payload, width+1, 0, 0, width, height, 1)
    paint = payload[n+height:3*n+height]
    soil = payload[3*n+height:4*n+height].translate(_FERTILITY)
    ground = bytes(ident if ident in (2, 11) and not offset & 63 and attrs == 128 else 0
                   for ident, offset, attrs, _ in iter_unpack("<HBBI", payload[4*n+height:]))
    body = b"QSEA0001" + identity + levels + paint + soil + ground
    return body + sha256(body).digest()


def _decode(identity, data):
    w, h = unpack_from("<HH", identity, 20)
    n = w*h
    if (len(data) != 64+5*n or data[:32] != b"QSEA0001"+identity or
            sha256(data[:-32]).digest() != data[-32:]):
        raise ValueError("Invalid original shoreline.")
    island = bytearray(identity[16:] + bytes(4))
    island.extend(_chunk(b"FRUCHTBAR", data[32+3*n:32+4*n]))
    for x, y, a, b in _sectors(w, h):
        extent = pack("<HHBB", x, y, a, b)
        for tag, field, stride in ((b"HEIGHT", data[32:32+n], 1), (b"GFXID", data[32+n:32+3*n], 2)):
            island.extend(_chunk(tag, extent + _rows(field, w, x, y, a, b, stride)))
    return bytes(island), data[32+4*n:-32]


class Seabed:
    def __init__(self, directory, progress):
        self.directory, self.progress = directory, progress
        self._key = self._reference = None

    def check_build(self, identity, payload, reply, *, preview):
        """Only extend a bank whose original seabed is still available."""
        if not identity:
            raise ValueError("trim_history")
        w, h = unpack_from("<HH", identity, 20)
        cells = 4*w*h+h
        # A join replaces at least one seaward wall tile with paving.
        joins = [y*w+x for (x, y), action in actions(reply).items()
                 if action == 2 and unpack_from("<H", payload, cells+8*(y*w+x))[0] in _PIERS]
        if joins:
            original, _ = self.get(identity)
            paint = _grid(list(_chunks(original, 12, len(original))), b"GFXID", w, h, 2)
            # A different new deck may have caused a snapshot to be taken
            # after an older bank was built. Never treat that bank as sea.
            if any(unpack_from("<H", paint, 2*(i+d))[0] in _PAVING
                   for i in joins for d in (-1, 1, -w, w)):
                raise ValueError("trim_history")
        elif not preview:
            self.get(identity, capture=payload)

    def get(self, identity, *, capture=None):
        if len(identity) != 24 or not any(identity[:16]):
            raise ValueError("Missing world identity.")
        if self._key == identity:
            return self._reference
        guid = identity[:16].hex()
        path = safe_child(self.directory, f"Venice-{identity.hex()}.qshore")
        legacy = safe_child(self.directory, f"Venice-{guid}.qbase")
        if path.is_file():
            reference = _decode(identity, _read(path))
        elif legacy.is_file():
            _, rows = _parse(_read(legacy))
            _player(rows, self.directory)
            if _one(rows, b"GUID") != identity[:16]:
                raise ValueError("Different world in shoreline reference.")
            matches = [v for k, v in rows if k == b"INSEL5" and v[:8] == identity[16:]]
            if len(matches) != 1:
                raise ValueError("Missing original island.")
            reference = matches[0], _ground(matches[0])
        elif capture is not None:
            data = _capture(identity, capture)
            reference = _decode(identity, data)
            _publish(path, data)
            self.progress("Recorded the original shoreline before construction.")
        else:
            raise ValueError("Missing original shoreline.")
        self._key, self._reference = identity, reference
        return reference
