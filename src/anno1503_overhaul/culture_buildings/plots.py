"""Place art-specific effects on plots that keep player road and worker access."""

from math import isfinite
from struct import iter_unpack, pack, unpack_from


# Both market upgrade levels and both jobs of the Mongolian workshop keep
# their base plot. A larger building must never expand during an upgrade.
LARGER_PLOTS = {3950: (5, 4), 3000: (4, 4), 3214: (4, 4)}


def fire_positions(art, fallback):
    """Native effect coordinates are relative to the centre of the model."""
    effects = art.get(b"OBJECTPOS", b"").partition(b"CONPO2")[0]
    if not effects:
        return fallback
    if (not effects.startswith(b"FIRE\0\0") or len(effects) < 24
            or len(effects) - 8 != unpack_from("<H", effects, 6)[0]
            or (len(effects) - 8) % 16):
        raise ValueError("Unexpected cultural fire attachment list")
    for _, x, height, y in iter_unpack("<Ifff", effects[8:]):
        if not all(isfinite(v) for v in (x, height, y)):
            raise ValueError("Invalid cultural fire position")
    return effects


def larger_plot(head, stock, art, source):
    """Insert a strip through the interior, preserving every outside edge.

    The game records arrows in tiles, masks and connection points in thirds
    of a tile, and worker entrances in floating-point tile coordinates.
    Repeating the central strip across all three representations leaves
    doors and the perimeter path joined, including on rotated plots.
    """
    w, h = head[:2]
    width, height = LARGER_PLOTS[source]
    if ((w, h) != ((3, 3) if source == 3214 else (4, 3))
            or tuple(art[b"HEAD"][:2]) != (width, height)):
        raise ValueError(f"Unexpected original plot for {source}")
    head[:2] = bytes((width, height))
    head[20:24] = art[b"HEAD"][20:24]

    def stretch(bits, old, new, unit):
        split = (old // 2) * unit
        lower = (1 << split) - 1
        delta = (new - old) * unit
        fill = (1 << delta) - 1 if bits & (1 << split) else 0
        return (bits & lower) | (fill << split) | ((bits & ~lower) << delta)

    for i, (old, new) in enumerate(((w, width), (h, height)) * 2, 32):
        head[i] = stretch(head[i], old, new, 1)
    geometry = {}
    for key in (b"WALKMASK", b"SHOTMASK", b"OWNMASK"):
        rows = [stretch(bits, w, width, 3) for bits, in iter_unpack("<I", stock[key])]
        if len(rows) != 3 * h or any(bits >= 1 << (width * 3) for bits in rows):
            raise ValueError(f"Unexpected subcell grid for {source}")
        split = 3 * (h // 2)
        rows[split:split] = [rows[split]] * (3 * (height - h))
        geometry[key] = pack(f"<{len(rows)}I", *rows)

    def move(x, y, unit):
        return (x + (width - w) * unit if x >= w // 2 * unit else x,
                y + (height - h) * unit if y >= h // 2 * unit else y)

    geometry[b"ENTRANCE"] = b"".join(pack("<ff", *move(x, y, 1))
                                      for x, y in iter_unpack("<ff", stock[b"ENTRANCE"]))
    effects, marker, access = stock[b"OBJECTPOS"].partition(b"CONPO2")
    if not marker or len(access) < 5 or unpack_from("<H", access)[0] != len(access) - 2:
        raise ValueError(f"Invalid entrance list for {source}")
    exits = b"".join(pack("<BBB", *move(x, y, 3), side)
                     for x, y, side in iter_unpack("<BBB", access[2:]))
    geometry[b"OBJECTPOS"] = fire_positions(art, effects) + marker + access[:2] + exits
    return geometry
