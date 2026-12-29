"""Venetian live foundation previews in the stock archive's own palette."""

from functools import lru_cache
from struct import pack, unpack_from

from .fountain import entry_fields, make_entry, read_entries
from .full_cultures import _ornament
from .quay import LARGE, MEDIUM, NARROW, PLAN_SIZES, SITE, SMALL, SQUARE, SURVEY, _cost, _research
from .survey_model import _STONE, _frame, _tile, _verified


_STAIRS = (3977, 0)
_POSTS = (3982, 0)
_CORNER = (3981, 0)
LAYOUTS = {
    SMALL: (
        (_STONE, _POSTS),
        ((3982, 1), _CORNER),
    ),
    LARGE: (
        (_STONE, _STONE, _STONE, _POSTS),
        ((3988, 1), _STONE, _STONE, _STAIRS),
        (_STONE, _STONE, _STONE, (3983, 0)),
        (_STONE, _STONE, _STONE, _STONE),
        (_STONE, _STONE, _STONE, _POSTS),
        ((3988, 1), _STONE, _STONE, _STAIRS),
        (_STONE, _STONE, _STONE, (3983, 0)),
        ((3982, 1), (3977, 1), (3977, 1), _CORNER),
    ),
    NARROW: (
        (_STONE,),
        (_POSTS,),
    ),
    MEDIUM: (
        (_STONE, _POSTS),
        (_STONE, _STAIRS),
        (_STONE, (3983, 0)),
        ((3982, 1), _CORNER),
    ),
    SQUARE: (
        (_STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _STONE, (3983, 0)),
        ((3988, 1), _STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _POSTS),
        (_STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _STAIRS),
        (_STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _STONE, (3983, 0)),
        (_STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _POSTS),
        ((3988, 1), _STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _STAIRS),
        (_STONE, _STONE, _STONE, _STONE, _STONE, _STONE, _STONE, (3983, 0)),
        ((3983, 1), (3982, 1), (3977, 1), (3983, 1), (3982, 1), (3977, 1), (3983, 1), _CORNER),
    ),
}


def block_entries(path, *, trim=False, canals=False, districts=False):
    """Make zero-cost neutral plans. The live command pays for the actual deck."""
    if set(LAYOUTS) != PLAN_SIZES.keys() - {SURVEY}:
        raise ValueError("Incomplete Venetian preview set")
    models = _verified(path, blocks=True)
    entries = read_entries(path)
    if LAYOUTS.keys() & entries.keys():
        raise ValueError("A Venetian block plan ID is occupied")
    bridge = entry_fields(entries[2516])
    results = []
    if trim or canals or districts:
        from .quay import CORNER_TOOLS, DISTRICT_TOOLS, TRIM, TRIM_ART
        # All corner tools use a neutral one-tile cursor. The live command
        # consumes both selections and charges once for the resulting work.
        tools = CORNER_TOOLS + DISTRICT_TOOLS if districts else CORNER_TOOLS if canals else (TRIM,)
        if entries.keys() & set(tools) or entry_fields(entries[TRIM_ART])[b"HEAD"][:2] != bytes((1, 1)):
            raise ValueError("Invalid quay tool or marker")
        marker = _ornament(entries[2564], entries[TRIM_ART], TRIM)
        head = bytearray(entry_fields(marker)[b"HEAD"])
        _cost(head, 0)
        solid = pack("<I", 7) * 3
        for tool in tools:
            results.append(_research(make_entry(marker, tool, {
                b"HEAD": bytes(head), b"WALKMASK": solid, b"SHOTMASK": solid, b"OWNMASK": bytes(12),
            }), bridge))
    for ident, layout in LAYOUTS.items():
        width, height = len(layout[0]), len(layout)
        if (width, height) != PLAN_SIZES[ident]:
            raise ValueError("The Venetian preview does not match the plan footprint")
        template = _ornament(entries[2564], entries[SITE], ident)
        head = bytearray(entry_fields(template)[b"HEAD"])
        head[:2] = bytes((width, height))
        _cost(head, 0)
        # A mask row holds three bits per map tile. Three rows per tile
        # cover the unrotated block, the engine handles quarter turns.
        solid = pack("<I", (1 << (3*width)) - 1) * (3*height)
        graphics, palette, _ = models[ident]
        plan = make_entry(template, ident, {
            b"HEAD": bytes(head), b"WALKMASK": solid, b"SHOTMASK": solid,
            b"OWNMASK": bytes(len(solid)), b"HAEUSER": graphics, b"COLORS": palette,
        })
        results.append(_research(plan, bridge))
    return tuple(results)


def block_sprite(native, ident):
    """Use exactly the unrotated full-size preview as the button's source."""
    from PIL import Image
    from .structure_art import _decode_frame

    palette, = unpack_from("<I", entry_fields(native._entries[SITE])[b"COLORS"])
    target = native._palettes[palette]

    @lru_cache(maxsize=None)
    def tile(source, turn, zoom):
        return _tile(native, target, source, turn, zoom)

    _, body = _frame(tile, 0, 0, 0, LAYOUTS[ident])
    size, pixels = _decode_frame(body, target, True)
    sprite = Image.frombytes("RGBA", size, pixels)
    return sprite.crop(sprite.getbbox())
