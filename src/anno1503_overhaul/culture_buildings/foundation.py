"""Validate foundation plans and pay only in the completed Add-On save."""

from hashlib import sha256
from math import isfinite
from pathlib import Path
from struct import iter_unpack, unpack_from

from ..filesystem import checked_path
from ..world_island_catalogue import _chunks
from ..world_island_rotation import definition_dimensions
from .fountain import _chunk
from .quay import PAID_SURVEY, SURVEY
from .reclamation import reclaim

GOODS = {
    False: "c28dc27a28c401e65b3965c69a5d787be16ffb6889763ac3d5f4f21336bac903",
    True: "2da6f62bb51b15c8f8a7a092b4aeabe8f08931bb560a1e401a8e643a6762d1bc",
}


def _one(rows, key):
    values = [body for tag, body in rows if tag == key]
    if len(values) != 1:
        raise ValueError(f"Expected one {key!r} in the survey save")
    return values[0]


def _fields(data, pos):
    """Read the short and extended 6-byte tags used inside player chunks."""
    if len(data) < pos:
        raise ValueError("Missing player field prefix")
    while pos < len(data):
        if len(data) - pos < 8:
            raise ValueError("Incomplete player field")
        tag, size = unpack_from("<6sH", data, pos)
        pos += 8
        if size >= 0xff00:
            if len(data) - pos < 2:
                raise ValueError("Incomplete extended player field")
            size = ((size & 255) << 16) | unpack_from("<H", data, pos)[0]
            pos += 2
        if pos + size > len(data):
            raise ValueError("Player field exceeds container")
        yield tag.rstrip(b"\0"), data[pos:pos+size]
        pos += size


def _coverage(data, width, height):
    """The ID3 origin uses full column numbers and half row numbers."""
    tiles = set()
    offset = 0
    while offset < len(data):
        if len(data) - offset < 4:
            raise ValueError("Invalid ownership origin")
        x, code = unpack_from("<HH", data, offset)
        y = (code & 0x3fff) * 2
        offset += 4
        if x % 8 or y % 8 or x >= width or y >= height or code & 0x8000:
            raise ValueError("Invalid ownership sector")
        masks = bytes([255]) * 8
        if code & 0x4000:
            masks = data[offset:offset+8]
            if len(masks) != 8:
                raise ValueError("Incomplete ownership mask")
            offset += 8
        for row, bits in enumerate(masks):
            for col in range(8):
                if bits & (1 << col):
                    point = (x + col, y + row)
                    if point in tiles or x + col >= width or y + row >= height:
                        raise ValueError("Invalid city territory")
                    tiles.add(point)
    return tiles


def _sites(rows):
    sites = []
    for index, (tag, isle) in enumerate(rows):
        if tag != b"INSEL5":
            continue
        if len(isle) < 12:
            raise ValueError("Incomplete island")
        for key, sector in _chunks(isle, 12, len(isle)):
            if key != b"PROD2":
                continue
            if len(sector) < 6 or (len(sector) - 6) % 6:
                raise ValueError("Invalid building sector")
            ox, oy, w, h = unpack_from("<HHBB", sector)
            for i, (word, flags, level, dx, dy) in enumerate(iter_unpack("<HBBbb", sector[6:])):
                if word & 0x3fff not in (PAID_SURVEY, SURVEY):
                    continue
                if flags or level != 48 or not (0 <= dx < w and 0 <= dy < h):
                    raise ValueError("Invalid survey marker")
                sites.append((index, sector, 6 + i*6, ox + dx, oy + dy))
    return sites


def _city_access(rows, isle, x, y, plot_width, plot_height, *, historical=False):
    west, north, width, height = unpack_from("<4H", isle)
    humans, owners, research = [], [], []
    for tag, player in rows:
        if tag != b"SPIELER":
            continue
        if len(player) < 8 or player[:4] != bytes(4):
            raise ValueError("Unsupported player header")
        seat = unpack_from("<I", player, 4)[0]
        for kind, body in _fields(player, 8):
            if kind == b"ALIAS" and body.startswith(b"HUMAN"):
                humans.append(seat)
            elif kind == b"FORSCH" and seat == 0:
                # STEIN_BRUECKE is technology 53 in both approved profiles.
                research.extend(v for k, v in _fields(body, 0) if k == b"ENTRY" and v[:1] == bytes((53,)))
            elif kind in (b"SCHIFF", b"SCHI64"):
                offset = 8 if kind == b"SCHIFF" else 12
                if len(body) < offset+8:
                    raise ValueError("Invalid ship position")
                sx, sy = unpack_from("<ff", body, offset)
                if (not isfinite(sx) or not isfinite(sy)
                        or (not historical and x-6 <= sx-west < x+plot_width+6
                            and y-6 <= sy-north < y+plot_height+6)):
                    raise ValueError("Move ships at least six tiles away from the entire work site and save again.")
            elif kind == b"STADT2":
                if len(body) < 6:
                    raise ValueError("Invalid city header")
                cx, cy = unpack_from("<HH", body, 2)
                if west <= cx < west + width and north <= cy < north + height:
                    owners.append((seat, body))
    if humans != [0] or len(owners) != 1 or owners[0][0] != 0:
        raise ValueError("Use a single-player save on an island settled only by the human player")
    if len(research) != 1 or len(research[0]) != 4 or research[0][1] != 3:
        raise ValueError("Stone bridge research must be complete")
    fields = list(_fields(owners[0][1], 6))
    production = set()
    for tag, record in _fields(_one(fields, b"PROD"), 0):
        if tag != b"ENTRY" or len(record) < 4:
            raise ValueError("Invalid production record")
        production.add(unpack_from("<HH", record))
    return _coverage(_one(fields, b"ID3"), width, height), production


def _access(rows, isle, x, y, *, plot_width=4, plot_height=4):
    owned, production = _city_access(rows, isle, x, y, plot_width, plot_height)
    if any(x <= u < x+plot_width and y <= v < y+plot_height for u, v in production):
        raise ValueError("A production record still occupies the waterfront site")
    return owned


def complete_survey(raw, *, food_overhaul, dimensions, title, side=None, mooring=False,
                    district=False):
    """Only earlier survey ID 1478 has already been paid for at placement."""
    if not isinstance(raw, bytes) or len(raw) > 64 * 1024**2:
        raise ValueError("Unsupported survey save size")
    if type(food_overhaul) is not bool:
        raise ValueError("Choose the matching Food Overhaul profile")
    root = _one(list(_chunks(raw, 0, len(raw))), b"ANNOADDON1")
    if len(root) + 16 != len(raw):
        raise ValueError("Only a standalone Add-On save is supported")
    rows = list(_chunks(root, 0, len(root)))
    if sha256(_one(rows, b"WARETYPE")).hexdigest() != GOODS[food_overhaul]:
        raise ValueError("Survey save and selected food profile do not match")
    alias = title.encode("cp1252")
    if (len(_one(rows, b"ALIASNAME")) != 128 or not 1 <= len(alias) <= 31
            or any(c < 32 for c in alias)):
        raise ValueError("Use a short, printable game title (1 to 31 characters)")
    if type(district) is not bool or (district and (mooring or side is not None)):
        raise ValueError("A district determines its own moorings and shore directions")
    sites = _sites(rows)
    if district:
        if len(sites) < 2 or len({site[0] for site in sites}) != 1:
            raise ValueError("Place two or more foundation plans on one island")
    elif len(sites) != 1:
        raise ValueError("Place exactly one Venetian foundation survey or use --district")
    index = sites[0][0]
    isle = rows[index][1]
    anchors = sorted((u, v) for _, _, _, u, v in sites)
    xs, ys = zip(*anchors)
    x, y = min(xs), min(ys)
    if len(set(anchors)) != len(anchors):
        raise ValueError("Overlapping foundation plans cannot be built.")
    remove = {}
    for _, sector, pos, _, _ in sites:
        remove.setdefault(sector, set()).add(pos)
    cleared = bytearray(isle[:12])
    for key, value in _chunks(isle, 12, len(isle)):
        if key == b"PROD2" and value in remove:
            offsets = remove[value]
            value = value[:6] + b"".join(value[i:i+6] for i in range(6, len(value), 6)
                                        if i not in offsets)
        cleared.extend(_chunk(key, value))
    cleared = bytes(cleared)
    # Check both the marker positions and the extension's shifted footprint.
    # Ships must clear the former wall and the new outer edge.
    owned, production = _city_access(rows, isle, x, y, max(xs)-x+4, max(ys)-y+4)
    extension = None
    if district or (mooring and side is None):
        from .quay_extension import extend
        extension = extend(cleared, anchors, dimensions, owned, production)
    if extension is not None:
        raised, shifted = extension
        xx, yy, _ = zip(*shifted)
        _city_access(rows, isle, min(xx), min(yy), max(xx)-min(xx)+4, max(yy)-min(yy)+4)
        site = shifted if district else shifted[0]
    elif district:
        from .district import build_district
        raised, site = build_district(cleared, anchors, dimensions, owned, production)
    else:
        raised, site = _single(cleared, x, y, side, dimensions, owned, production, mooring)
    unpaid = sum(unpack_from("<H", sector, pos)[0] & 0x3fff == SURVEY
                 for _, sector, pos, _, _ in sites)
    if unpaid:
        from .quay_payment import charge
        rows = charge(rows, isle, unpaid)
    rows[index] = (b"INSEL5", raised)
    payload = b"".join(_chunk(k, alias.ljust(128, b"\0") if k == b"ALIASNAME" else v) for k, v in rows)
    return _chunk(b"ANNOADDON1", payload), site


def _single(isle, x, y, side, dimensions, owned, production, mooring):
    if side is None:
        # A valid site needs one complete, level and owned landward edge.
        from ..world_island_rotation import _grid
        from .reclamation import _approach
        width, height = unpack_from("<HH", isle, 4)
        if max(width, height) > 256:
            raise ValueError("Unsupported island size")
        heights = _grid(list(_chunks(isle, 12, len(isle))), b"HEIGHT", width, height, 1)
        options = [s for s in "NESW" if all(
            (u, v) in owned and u+1 < width and v+1 < height
            and all(heights[v*width+u+d] == 48 for d in (0, 1, width, width+1))
            for u, v in _approach(x, y, s))]
        if not options:
            raise ValueError("Place one full side against four level, owned land tiles. "
                             "For an extension, check that the original wall is intact. "
                             "Roads can replace wall pieces with ordinary piers.")
        side = options[0]
    raised = reclaim(isle, x, y, side, dimensions=dimensions, owned=owned,
                     mooring=mooring, production=production)
    return raised, (x, y, side)


def commission(source: Path, output: Path, *, archive: Path, food_overhaul: bool, title: str,
               mooring: bool = False, district: bool = False):
    """Never update a save in place or replace an existing destination."""
    source = checked_path(source)
    output = checked_path(output, exists=False)
    if source.suffix.lower() != ".sav" or output.suffix.lower() != ".sav" or output.exists():
        raise ValueError("Specify a .sav source and a new .sav destination")
    if source.stat().st_size > 64 * 1024**2:
        raise ValueError("Unsupported survey save size")
    before = source.read_bytes()
    result, site = complete_survey(before, food_overhaul=food_overhaul,
                                   dimensions=definition_dimensions(archive), title=title,
                                   mooring=mooring, district=district)
    if source.read_bytes() != before:
        raise ValueError("The survey save changed. Wait for saving to finish")
    with output.open("xb") as stream:
        stream.write(result)
    return site
