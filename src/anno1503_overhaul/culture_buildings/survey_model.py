"""Assemble survey models from the local Venetian pier sprites.

One static HAEUSER model supplies both the large construction preview and the
placed marker. Its twelve frames point past the original data in the three
TEXTURES chunks. No existing pixel stream, palette or warehouse is replaced.
"""

from functools import lru_cache
from hashlib import sha256
from struct import Struct, pack, pack_into, unpack_from

from ..filesystem import file_sha
from ..food_world_policy import FOOD_FILES
from .fountain import _archive_catalogue, _catalogue_entries, _chunk, _chunks, entry_fields
from .structure_art import StructureArt

_FRAME = Struct("<4H12s2h3I")
_ENCODING = b"BSH_RGBAZ".ljust(12, b"\0")
_STONE = (3974, 0)
SURVEY_LAYOUT = (
    (_STONE, _STONE, _STONE, (3982, 0)),
    ((3988, 1), _STONE, _STONE, (3977, 0)),
    (_STONE, _STONE, _STONE, (3983, 0)),
    ((3982, 1), (3977, 1), (3977, 1), (3981, 0)),
)


@lru_cache(maxsize=12)
def _translation(source, target):
    """Reuse the 4×4 donor's palette, which contains both red and blue poles."""
    result = bytearray()
    for r, g, b in source:
        def distance(index):
            u, v, w = target[index]
            return (u - r)**2 + (v - g)**2 + (w - b)**2
        # The first two indices are the native key colours.
        result.append(min(range(2, 256), key=distance))
    return bytes(result)


def _pixels(body, width, height):
    """Decode native RGBAZ without discarding the signed depth or run opacity."""
    offset = x = y = 0
    while offset < len(body):
        skip = body[offset]
        offset += 1
        if skip == 255:
            if offset == len(body) and y == height - 1:
                return
            break
        if skip == 254:
            x, y = 0, y + 1
            continue
        if offset == len(body):
            break
        control = body[offset]
        offset += 1
        x += skip
        count = control & 63
        if x + count > width or y >= height or offset + 2 * count > len(body):
            break
        for _ in range(count):
            depth, index = body[offset], body[offset + 1]
            yield x, y, depth if depth < 128 else depth - 256, index, control >> 6
            offset += 2
            x += 1
    raise ValueError("Invalid Venetian pier pixel stream")


def _encode(rows):
    """Write sorted (x, depth, colour, opacity) rows as RGBAZ runs."""
    body = bytearray()
    for row in rows:
        cursor = 0
        header = None
        for x, depth, index, opacity in row:
            gap = x - cursor
            if gap < 0 or not -128 <= depth <= 127 or not 0 <= opacity <= 3:
                raise ValueError("Invalid survey sprite coordinates or depth")
            if header is None or gap or body[header] >> 6 != opacity or body[header] & 63 == 63:
                while gap >= 254:
                    body.extend((253, 0))
                    gap -= 253
                body.extend((gap, opacity << 6))
                header = len(body) - 1
            body[header] += 1
            body.extend((depth & 255, index))
            cursor = x + 1
        body.append(254)
    if not body:
        raise ValueError("Missing survey sprite rows")
    body[-1] = 255
    return bytes(body)


def _static(fields):
    graphics = fields[b"HAEUSER"]
    if (list(_chunks(graphics, 0, len(graphics))) != [(b"ENTRY", 0, len(graphics))]
            or graphics[16:32] != pack("<4I", 0x20000, 0, 0, 0)):
        raise ValueError("Expected one static Venetian model")
    return [(tag, graphics[start + 16:end]) for tag, start, end in _chunks(graphics, 32, len(graphics))]


def _tile(art, target, ident, turn, zoom):
    fields = entry_fields(art._entries[ident])
    if fields[b"HEAD"][:2] != b"\1\1" or fields[b"PRODTYPE"] != b"PIER\0":
        raise ValueError("Expected a single Venetian pier tile")
    table, = (data for tag, data in _static(fields) if tag == b"TEXTURES" and data[:8] == pack("<II", zoom, 4))
    w, h, slot, bits, encoding, cx, cy, offset, length, flags = _FRAME.unpack_from(table, 8 + turn * _FRAME.size)
    first, last = art._textures[zoom]
    if (encoding != _ENCODING or bits != 8 or flags or not length or first + offset + length > last
            or slot * 4 >= len(fields[b"COLORS"])):
        raise ValueError("Unexpected Venetian pier frame")
    palette, = unpack_from("<I", fields[b"COLORS"], slot * 4)
    colors = _translation(art._palettes[palette], target)
    data = art._archive[first + offset:first + offset + length]
    return [(x - cx, y - cy, depth, colors[index], opacity)
            for x, y, depth, index, opacity in _pixels(data, w, h)]


def _frame(tile, turn, zoom, offset, layout=SURVEY_LAYOUT):
    from .quay import PLAN_SIZES

    # At full zoom the centre of an adjacent tile moves by (±42, 21).
    # Depth is signed, in world units. It is independent of sprite zoom.
    w, h = len(layout[0]) if layout else 0, len(layout)
    if (w, h) not in PLAN_SIZES.values() or any(len(row) != w for row in layout):
        raise ValueError("Unexpected quay model dimensions")
    # At angle zero a rectangular footprint extends down-right along map Y.
    # Turn the artwork and its pier facings together to match that axis.
    if w != h:
        turn = (turn + 3) % 4
    canvas = {}
    for y, row in enumerate(layout):
        for x, (ident, rotation) in enumerate(row):
            # Keep half-tile units through projection so the 1×2's centre
            # falls between its tiles, even after a quarter turn.
            u, v = 2*x + 1 - w, 2*y + 1 - h
            for _ in range(turn):
                u, v = -v, u
            dx, dy = 21 * (u - v) >> zoom, 21 * (u + v) >> (zoom + 1)
            for a, b, depth, color, opacity in tile(ident, (rotation + turn) % 4, zoom):
                point = dx + a, dy + b
                z = depth - 8 * (u + v)
                old = canvas.get(point)
                if old is None or z < old[0] or (z == old[0] and opacity > old[2]):
                    canvas[point] = z, color, opacity
    cx = max(max(-x, x + 1) for x, y in canvas)
    cy = -min(y for x, y in canvas)
    height = max(y for x, y in canvas) + cy + 1
    half_width = 21 * (w+h)
    if not (half_width-8 <= cx << zoom <= half_width+16
            and half_width//2-12 <= cy << zoom <= half_width//2+44
            and half_width+32 <= height << zoom <= half_width+132):
        raise ValueError("Unexpected survey projection")
    rows = [[] for _ in range(height)]
    for (x, y), (depth, index, opacity) in canvas.items():
        # The 8×8's extreme corners reach ±112 plus the donor's edge
        # pixels (-17..16). Saturate that final unit after z-compositing,
        # never wrap a foreground pixel to the back of the model.
        if w == h == 8 and depth in (-129, 128):
            depth = -128 if depth < 0 else 127
        rows[y + cy].append((x + cx, depth, index, opacity))
    data = _encode(sorted(row) for row in rows)
    return _FRAME.pack(2 * cx, height, 0, 8, _ENCODING, cx, cy, offset, len(data), 0), data


@lru_cache(maxsize=18)
def _build(path, digest, layout, title, offsets):
    from .quay import SITE

    with StructureArt(path) as art:
        if sha256(art._archive).hexdigest() != digest:
            raise ValueError("Venetian survey donor changed during assembly")
        site = entry_fields(art._entries[SITE])
        palette, = unpack_from("<I", site[b"COLORS"])
        target = art._palettes[palette]
        @lru_cache(maxsize=None)
        def tile(ident, rotation, zoom):
            return _tile(art, target, ident, rotation, zoom)

        chunks, tails = [], []
        widest = 0
        for tag, data in _static(site):
            if tag == b"TEXTURES":
                zoom = len(tails)
                if data[:8] != pack("<II", zoom, 4) or zoom > 2:
                    raise ValueError("Unexpected Venetian survey frame table")
                first, last = art._textures[zoom]
                table, tail = bytearray(data[:8]), bytearray()
                for turn in range(4):
                    record, body = _frame(tile, turn, zoom, last - first + offsets[zoom] + len(tail), layout)
                    if not zoom:
                        widest = max(widest, unpack_from("<H", record)[0])
                    table.extend(record)
                    tail.extend(body)
                data = bytes(table)
                tails.append(bytes(tail))
            elif tag == b"TITLE":
                data = title + b"\0"
            elif tag == b"GFXDATA":
                data = (title + b"_01.tga").ljust(64, b"\0") + data[64:]
            chunks.append((tag, data))
        if len(tails) != 3:
            raise ValueError("Incomplete Venetian survey zoom set")
        encoded = []
        for tag, data in chunks:
            if tag == b"GFXDATA":
                # Keep the source rectangle centred when the long plan
                # extends past the warehouse's stock 4×4 image bounds.
                left, width, second = unpack_from("<H2xH6xH", data, 64)
                if width != second:
                    raise ValueError("Unexpected survey image bounds")
                if widest > width:
                    data = bytearray(data)
                    pack_into("<H", data, 64, left + width//2 - widest//2)
                    pack_into("<H", data, 68, widest)
                    pack_into("<H", data, 76, widest)
            encoded.append(_chunk(tag, data))
        graphics = _chunk(b"ENTRY", site[b"HAEUSER"][16:32] + b"".join(encoded))
        return graphics, site[b"COLORS"], tuple(tails)


def _verified(path, *, blocks=False):
    from .quay import SURVEY

    if path.name not in ("Anlagen.dat", "Anlagen.addon", "Anlagen.classic"):
        raise ValueError("Unknown Venetian survey archive")
    policy = FOOD_FILES[path.name]
    digest = file_sha(path)
    if digest not in (policy["before_sha256"], policy["after_sha256"]):
        raise ValueError("Unrecognized Venetian survey donor")
    models = {SURVEY: _build(path, digest, SURVEY_LAYOUT, b"VeSurvey01", (0, 0, 0))}
    if blocks:
        from .block_models import LAYOUTS
        # All models share one growing texture section per zoom.
        for ident, layout in LAYOUTS.items():
            offsets = tuple(sum(len(tails[z]) for _, _, tails in models.values()) for z in range(3))
            models[ident] = _build(path, digest, layout, f"VeQuay{ident}".encode("ascii"), offsets)
    return models


def survey_model(path):
    """Return visual fields for the survey only, preserving its neutral behaviour."""
    from .quay import SURVEY

    graphics, palette, _ = _verified(path)[SURVEY]
    return {b"HAEUSER": graphics, b"COLORS": palette}


def append_survey_textures(path, catalogue_bytes):
    """Finish the expanded catalogue by appending only the referenced frames."""
    from .block_models import LAYOUTS
    from .quay import SITE, SURVEY

    begin, end = _archive_catalogue(catalogue_bytes)
    entries = _catalogue_entries(catalogue_bytes, begin, end)
    if SURVEY not in entries or SITE not in entries:
        raise ValueError("Missing survey or warehouse definition")
    blocks = LAYOUTS.keys() & entries.keys()
    if blocks and blocks != LAYOUTS.keys():
        raise ValueError("Incomplete set of Venetian block models")
    models = _verified(path, blocks=bool(blocks))
    from .quay_crossing import ARCH_IDS
    if entries.keys() & set(ARCH_IDS):
        if not blocks or not set(ARCH_IDS) <= entries.keys():
            raise ValueError("Incomplete Venetian bridge models")
        from .bridge_models import arch_models
        models.update(arch_models(path, models))
    from .waterfront_facades import SIZES, facade_models
    from .waterfront_set import FOOTBRIDGE, foot_model
    if entries.keys() & SIZES.keys():
        if not SIZES.keys() <= entries.keys() or not set(ARCH_IDS) <= models.keys():
            raise ValueError("Incomplete waterfront façade or bridge models")
        models.update(facade_models(path, models))
        if FOOTBRIDGE not in entries:
            raise ValueError("Missing Venetian low bridge")
        models[FOOTBRIDGE] = foot_model(path, models)
    for ident, (graphics, palette, _) in models.items():
        survey = entry_fields(entries[ident])
        if ident in SIZES:
            size = bytes([SIZES[ident]])*2
        elif ident in ARCH_IDS or ident == FOOTBRIDGE:
            size = b"\1\1"
        else:
            layout = SURVEY_LAYOUT if ident == SURVEY else LAYOUTS[ident]
            size = bytes((len(layout[0]), len(layout)))
        if (survey[b"HAEUSER"] != graphics or survey[b"COLORS"] != palette
                or survey[b"HEAD"][:2] != size):
            raise ValueError("Survey definition does not match the assembled model")
    tails = tuple(b"".join(parts[z] for _, _, parts in models.values()) for z in range(3))
    view = memoryview(catalogue_bytes)
    with StructureArt(path) as art:
        left, right = _archive_catalogue(art._archive)
        if (entries[SITE] != art._entries[SITE] or begin != left
                or view[16:begin] != memoryview(art._archive)[16:left]
                or view[end:] != memoryview(art._archive)[right:]):
            raise ValueError("Unexpected changes to the Venetian survey donor")
    chunks = [view[:12], pack("<I", len(view) - 16 + sum(map(len, tails))), view[16:end]]
    sections = list(_chunks(catalogue_bytes, end, len(view)))
    if len(sections) != len(tails):
        raise ValueError("Expected three texture sections")
    for zoom, (tag, start, stop) in enumerate(sections):
        index, count = unpack_from("<II", view, start + 16)
        if tag != b"TEXTURES" or zoom != index:
            raise ValueError("Invalid texture section order")
        chunks.extend((view[start:start + 12], pack("<III", stop - start - 16 + len(tails[zoom]),
                                                    zoom, count + 4*len(models)), view[start + 24:stop], tails[zoom]))
    return b"".join(chunks)
