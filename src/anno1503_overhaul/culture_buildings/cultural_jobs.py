"""Player jobs for additional cultural landmarks and services."""

from struct import iter_unpack, pack, pack_into, unpack_from

from .fountain import entry_fields, make_entry


PIRATE_BARRIERS = (3859, 3860, 3861, 3868, 3869, 3870)
CULTURAL_JOBS = {
    3959: 2246,  # Venetian lighthouse
    3503: 1310,  # Inuit fish display
    3607: 820,   # Native American paddock
    3507: 1341,  # Inuit snow well
    3708: 1341,  # Polynesian water hole
    3703: 2246,  # Polynesian square tower
    3706: 1020,  # Polynesian boatbuilder
    **dict.fromkeys(PIRATE_BARRIERS, 2558),
}

# The regular catalogue slots for these two models belong to upgraded chapels.
REMAPPED_JOBS = {3959: 1475, 3706: 1476}

JOB_ROLES = {
    1020: "Small shipyard|Kleine Werft|Kleine werf|Petit chantier naval|Piccolo cantiere navale|Astillero pequeño",
    2558: "Barricade|Barrikade|Barricade|Barricade|Barricata|Barricada",
}


def barricade_labels(source):
    """Distinguish permanent defensive barriers from inexpensive scenery."""
    from .full_cultures import _labels

    shape, variant = divmod(PIRATE_BARRIERS.index(source), 3)
    name = ("Corner barricade|Eckbarrikade|Hoekbarricade|Barricade d'angle|Barricata ad angolo|Barricada en esquina"
            if shape else JOB_ROLES[2558])
    return {lang: f"{label} {'I' * (variant + 1)}" for lang, label in _labels(name).items()}


def _barricade(entries, source, ident):
    """Defensive obstacles in fixed lengths, without a walkable wall top.

    The native MAUER pieces are single tiles with automatic substitutions
    and raised troop paths. Pirate models occupy 3×1 or 2×2 tiles. Use a
    standalone ZAUN barrier for movement and shot blocking, with the wall's
    progression gate, strength and cost per segment. A corner is L-shaped.
    """
    from .functional import _player_facade

    base = entries[2558]
    stock, wall = entry_fields(base), entry_fields(entries[2240])
    art = entry_fields(entries[source])
    size = (3, 1) if source < 3868 else (2, 2)
    if (stock[b"PRODTYPE"] != b"ZAUN\0" or wall[b"PRODTYPE"] != b"MAUER\0" or
            tuple(art[b"HEAD"][:2]) != size or art[b"SHOTMASK"] != art[b"WALKMASK"] or
            len(art[b"WALKMASK"]) != 12 * size[1] or
            wall[b"HEAD"][2:11] != pack("<6BHB", 0, 1, 0, 0, 0, 0, 50, 0)):
        raise ValueError(f"Unexpected barricade geometry or construction costs for {source}")
    head = bytearray(stock[b"HEAD"])
    head[:2] = bytes(size)
    head[3] = 3 * wall[b"HEAD"][3]
    pack_into("<H", head, 8, 3 * unpack_from("<H", wall[b"HEAD"], 8)[0])
    head[11] = 0
    head[19] = wall[b"HEAD"][19]
    head[20:24] = art[b"HEAD"][20:24]
    head[44:46] = wall[b"HEAD"][44:46]
    graphics, palettes = _player_facade(stock, art, source)
    return make_entry(base, ident, {
        b"HEAD": bytes(head), b"HAEUSER": graphics, b"COLORS": palettes,
        b"INFRAMIN": wall[b"INFRAMIN"], b"WALKMASK": art[b"WALKMASK"],
        b"SHOTMASK": art[b"SHOTMASK"], b"OWNMASK": bytes(12 * size[1]),
    })


def job_entry(entries, source, ident):
    """Construct fixed barricades and the oversize Polynesian watchtower."""
    from .functional import _player_facade

    if source in PIRATE_BARRIERS:
        return _barricade(entries, source, ident)
    if source != 3703:
        raise ValueError(f"Unknown special cultural job for {source}")
    base = entries[CULTURAL_JOBS[source]]
    stock, art = entry_fields(base), entry_fields(entries[source])
    head = bytearray(stock[b"HEAD"])
    points = tuple(iter_unpack("<ff", stock[b"ENTRANCE"]))
    if (head[:2] != bytes((1, 1)) or art[b"HEAD"][:2] != bytes((2, 2)) or
            len(points) != 4 or head[32:36] != bytes((1, 1, 1, 1))):
        raise ValueError("Unexpected watchtower entrances")
    head[:2] = bytes((2, 2))
    head[11] = 0
    head[20:24] = art[b"HEAD"][20:24]
    old = b"CONPO2" + pack("<H6B", 6, 0, 0, 3, 0, 2, 1)
    if not stock[b"OBJECTPOS"].endswith(old):
        raise ValueError("Unexpected watchtower connection points")
    # Keep the four entrances on the first tile of each road-facing side.
    # The original watchtower allows walkers at its corners and shots
    # through its centre. Expand those masks to six subcells on each side.
    graphics, palettes = _player_facade(stock, art, source)
    return make_entry(base, ident, {
        b"HEAD": bytes(head), b"HAEUSER": graphics, b"COLORS": palettes,
        b"ENTRANCE": b"".join(pack("<ff", x + (x > .5), y + (y > .5)) for x, y in points),
        b"OBJECTPOS": stock[b"OBJECTPOS"][:-6] + bytes((0, 0, 3, 0, 5, 1)),
        b"WALKMASK": pack("<6I", 30, 63, 63, 63, 63, 30),
        b"SHOTMASK": pack("<6I", 33, 0, 0, 0, 0, 33),
        b"OWNMASK": bytes(24),
    })
