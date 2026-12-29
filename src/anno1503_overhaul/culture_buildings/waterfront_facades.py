"""Venetian façades with a masonry base above the one-tile quay wall.

The player rotates a normal land ornament on the last row of paving. Only
its picture projects over the wall. The wall and water remain independent
of the ornament for placement, demolition, navigation and save loading.
"""

from functools import lru_cache
from hashlib import sha256
from struct import pack, pack_into, unpack_from

from ..filesystem import file_sha
from .fountain import _chunk, _chunks, entry_fields, make_entry, read_entries
from .full_cultures import _labels, _ornament
from .structure_art import StructureArt
from .survey_model import _ENCODING, _FRAME, _encode, _pixels, _static, _translation, _verified


ART = {1355: 3972, 1356: 3960, 1357: 3969}
IDS = tuple(ART)
SIZES = {1355: 2, 1356: 3, 1357: 3}
_NAMES = {
    1355: "Flower balcony tower|Turm mit Blumenbalkon|Toren met bloemenbalkon|Tour au balcon fleuri|Torre col balcone fiorito|Torre con balcón florido",
    1356: "Balcony palazzo|Palazzo mit Balkonen|Palazzo met balkons|Palais aux balcons|Palazzo con balconi|Palacio con balcones",
    1357: "Canal loggia|Loggia am Kanal|Loggia aan de gracht|Loggia du canal|Loggia sul canale|Logia del canal",
}
_HINT = _labels("Quay edge, balcony over water|Kaikante, Balkon über Wasser|"
                "Kaderand, balkon boven water|Bord du quai, balcon sur l'eau|"
                "Bordo riva, balcone sull'acqua|Borde del muelle, balcón sobre el agua")


def choices():
    from .culture_menu import CultureBuilding

    buildings = []
    for ident, source in ART.items():
        names = _labels(_NAMES[ident])
        size = SIZES[ident]
        tips = {k: f"{v} · {size}x{size} · {_HINT[k]}" for k, v in names.items()}
        buildings.append(CultureBuilding(ident, names, art_source=source, tooltips=tips))
    return tuple(buildings)


# The forward face is down-right in the first view. Work in full-zoom
# horizontal pixels along that axis. One tile is (42, 21, -16 depth).
# The setbacks of the three front doors on their donor plots differ.
_ADVANCE = {1355: 58, 1356: 68, 1357: 54}
_DIRECTIONS = ((1, 1), (-1, 1), (-1, -1), (1, -1))


def _base(fields):
    # Keep only the static building. The palazzo's second model is an
    # animated plume anchored to the unshifted chimney.
    model = fields[b"HAEUSER"]
    _, _, end = next(_chunks(model, 0, len(model)))
    return _static({b"HAEUSER": model[:end]})


def _source(art, fields, zoom, turn):
    table, = (data for tag, data in _base(fields)
              if tag == b"TEXTURES" and data[:8] == pack("<II", zoom, 4))
    w, h, slot, bits, encoding, cx, cy, off, length, flags = _FRAME.unpack_from(table, 8 + turn*_FRAME.size)
    start, stop = art._textures[zoom]
    if (bits != 8 or encoding != _ENCODING or flags or not length or start+off+length > stop
            or 4*slot >= len(fields[b"COLORS"])):
        raise ValueError("Unexpected waterfront façade texture")
    palette, = unpack_from("<I", fields[b"COLORS"], slot*4)
    raw = art._archive[start+off:start+off+length]
    return palette, ((x-cx, y-cy, z, c, a) for x, y, z, c, a in _pixels(raw, w, h))


def _frame(art, ident, turn, zoom, offset):
    size = SIZES[ident]
    sx, sy = _DIRECTIONS[turn]
    scale = 1 << zoom
    palette, house = _source(art, entry_fields(art._entries[ART[ident]]), zoom, turn)
    canvas = {}

    def place(pixels, forward, across, lift, colors=None):
        x0 = round((sx*forward - sy*across)/scale)
        y0 = round((sy*forward + sx*across - 2*lift)/(2*scale))
        dz = round(-16*(sy*forward + sx*across)/42 - lift/4)
        for x, y, d, colour, alpha in pixels:
            p = x+x0, y+y0
            if colors is None:
                # Cut the apron at the lip of the stone base. In the two
                # rear views restrict the cut to the ground plane, so the
                # receding edge never clips a window, balcony or roof.
                front = (sx*p[0] + sy*2*p[1])*scale
                # Depth disambiguates the near side of a rear-view door
                # from paving at the far side of the same projected row.
                if sy < 0:
                    front = sx*p[0]*scale + 2*(d+dz) - p[1]*scale/2
                if front > 42*size+94 and (sy > 0 or abs(21*d+16*y*scale) < 400):
                    continue
            else:
                colour = colors[colour]
            old = canvas.get(p)
            if old is None or d+dz <= old[0] or (colors is None and sy < 0):
                canvas[p] = d+dz, colour, alpha

    # Fill the rear courtyard with Venetian paving. Project the base six
    # pixels beyond the existing wall so coplanar faces never alternate.
    for source, rows in ((3965, (0, 1)), (3974, (size,))):
        table, tile = _source(art, entry_fields(art._entries[source]), zoom, turn)
        colors = _translation(art._palettes[table], art._palettes[palette])
        pixels = tuple(tile)
        for row in rows:
            forward = 21*(2*row+1-size) + (6 if row == size else 0)
            for col in range(size):
                place(pixels, forward, 21*(2*col+1-size), 0, colors)
    place(house, _ADVANCE[ident], 0, 2)
    cx = max(max(-x, x+1) for x, y in canvas)
    cy = -min(y for x, y in canvas)
    rows = [[] for _ in range(cy + max(y for x, y in canvas)+1)]
    for (x, y), pixel in canvas.items():
        rows[cy+y].append((cx+x, *pixel))
    body = _encode(sorted(row) for row in rows)
    return palette, _FRAME.pack(2*cx, len(rows), 0, 8, _ENCODING, cx, cy, offset, len(body), 0), body


@lru_cache(maxsize=3)
def _build(path, digest, offsets):
    models = {}
    with StructureArt(path) as art:
        if sha256(art._archive).hexdigest() != digest or ART.keys() & art._entries.keys():
            raise ValueError("Changed façade donor or occupied waterfront façade ID")
        positions = [art._textures[z][1]-art._textures[z][0]+offsets[z] for z in range(3)]
        for ident, source in ART.items():
            fields = entry_fields(art._entries[source])
            if fields[b"HEAD"][:2] != bytes([SIZES[ident]])*2 or fields[b"PRODTYPE"] != b"PIONIER\0":
                raise ValueError("Unexpected waterfront façade source")
            model = fields[b"HAEUSER"]
            name = f"VeRiva{ident}".encode("ascii")
            tails, chunks, palettes = [], [], set()
            widest = 0
            for tag, data in _base(fields):
                if tag == b"TEXTURES":
                    zoom = len(tails)
                    if zoom > 2 or data[:8] != pack("<II", zoom, 4):
                        raise ValueError("Unexpected façade zoom or rotation count")
                    table, tail = bytearray(data[:8]), bytearray()
                    for turn in range(4):
                        palette, frame, body = _frame(art, ident, turn, zoom, positions[zoom]+len(tail))
                        palettes.add(palette)
                        widest = max(widest, unpack_from("<H", frame)[0])
                        table.extend(frame)
                        tail.extend(body)
                    data = bytes(table)
                    positions[zoom] += len(tail)
                    tails.append(bytes(tail))
                elif tag == b"TITLE":
                    data = name + b"\0"
                chunks.append((tag, data))
            if len(tails) != 3 or len(palettes) != 1:
                raise ValueError("Incomplete waterfront façade textures")
            encoded = []
            for tag, data in chunks:
                if tag == b"GFXDATA":
                    # Preserve the source rectangle centre and select the
                    # only palette in the new static model.
                    left, width, second = unpack_from("<H2xH6xH", data, 64)
                    if width != second or len(data) != 84 or widest < width:
                        raise ValueError("Invalid façade image bounds")
                    data = bytearray((name + b"_01.tga").ljust(64, b"\0") + data[64:])
                    pack_into("<H", data, 64, left + width//2 - widest//2)
                    pack_into("<H", data, 68, widest)
                    pack_into("<H", data, 76, widest)
                    pack_into("<H", data, 80, 0)
                encoded.append(_chunk(tag, data))
            graphics = _chunk(b"ENTRY", model[16:32]+b"".join(encoded))
            models[ident] = graphics, pack("<I", palettes.pop()), tuple(tails)
    return models


def facade_models(path, previous):
    offsets = tuple(sum(len(tails[z]) for _, _, tails in previous.values()) for z in range(3))
    return _build(path, file_sha(path), offsets)


def entries(path):
    """Append after the reviewed surveys and arches without moving their frames."""
    from .bridge_models import arch_models

    previous = _verified(path, blocks=True)
    previous.update(arch_models(path, previous))
    stock = read_entries(path)
    results = []
    for ident, (graphics, palette, _) in facade_models(path, previous).items():
        base = _ornament(stock[2564], stock[ART[ident]], ident)
        # No donor doors or street connections. The rear courtyard is
        # walkable. Block the strip adjoining the inaccessible pier.
        n = 3*SIZES[ident]
        mask = bytes(12) + pack("<I", (1 << n)-1)*(n-3)
        results.append(make_entry(base, ident, {
            b"HAEUSER": graphics, b"COLORS": palette, b"WALKMASK": mask, b"SHOTMASK": mask,
        }))
    return tuple(results)
