"""Player roads and walkable water tiles for the live Venetian construction set."""

from hashlib import sha256
from struct import pack, unpack_from

from .fountain import entry_fields, make_entry, read_entries
from .full_cultures import ASSETS, _labels


PROMENADE = 1482
STAIRS = 1483
POSTS = 1484
FOOTBRIDGE = 1485
RAISED_BRIDGE = 1486
BRIDGE_END = 1490
PIERS = (STAIRS, POSTS, FOOTBRIDGE, RAISED_BRIDGE, BRIDGE_END)
IDS = (PROMENADE, *PIERS)
OLD_IDS = tuple(ident for ident in IDS if ident != BRIDGE_END)

# Both spans keep walkable pier behaviour on top. The live world
# separately checks the water underneath the raised span for ships.
_ART = {PROMENADE: 3965, STAIRS: 3977, POSTS: 3982, FOOTBRIDGE: 3998,
        RAISED_BRIDGE: 3991, BRIDGE_END: 3990}
_COST = {
    PROMENADE: (40, 1, 0, 0),
    FOOTBRIDGE: (250, 4, 2, 1), RAISED_BRIDGE: (400, 6, 4, 2),
    BRIDGE_END: (250, 4, 2, 1),
}
_NAMES = {
    PROMENADE: "Stone promenade|Steinpromenade|Stenen promenade|Promenade pavée|Passeggiata in pietra|Paseo de piedra",
    STAIRS: "Quay stairs|Kaitreppe|Kadetrap|Escalier de quai|Scalinata di riva|Escalera de muelle",
    POSTS: "Mooring posts|Anlegepfähle|Meerpalen|Pieux d'amarrage|Pali d'ormeggio|Postes de amarre",
    FOOTBRIDGE: "Venetian footbridge|Venezianischer Steg|Venetiaanse voetbrug|Passerelle vénitienne|Ponte veneziano|Pasarela veneciana",
    RAISED_BRIDGE: "Raised canal bridge|Hohe Kanalbrücke|Hoge kanaalbrug|Pont surélevé|Ponte alto sul canale|Puente alto de canal",
    BRIDGE_END: ASSETS[_ART[BRIDGE_END]],
}
_GROUND = _labels("Road|Straße|Weg|Route|Strada|Camino")
_SHORE = _labels("Shallows|Flachwasser|Ondiep water|Eau peu profonde|Bassi fondali|Aguas someras")
_SPAN = _labels("No ships|Keine Schiffe|Geen schepen|Sans navire|Navi escluse|Sin barcos")
_PASSAGE = _labels("Ships below|Schiffsdurchfahrt|Doorvaart|Passage naval|Passaggio navi|Paso naval")

# Hash only the nine source ENTRYs in this order. The copy builder
# independently verifies the full archive and its compiled output.
_DONORS = (2500, 2509, 2516, 3965, 3977, 3982, 3990, 3991, 3998)
_DIGESTS = {
    "Anlagen.addon": "d67e22a921f2c82fc4734c968f9e8f4b9232baa9d0cd0acb326bcef70ab640d7",
    "Anlagen.classic": "cbfa68ca790fe11b50535312003242c4a976ce3ddabd8624664791bcfff09a2e",
    "Anlagen.dat": "141513e28a855f59fd7b4fff1672a4a89717dc3846e711d76fb2d2c51f92561b",
}


def waterfront_choices(*, legacy_spans=False, legacy_blocks=False):
    from .culture_menu import CultureBuilding
    from .quay import BRIDGE

    choices = []
    for ident in OLD_IDS if legacy_blocks else IDS:
        labels = _labels(_NAMES[ident])
        hint = _GROUND if ident == PROMENADE else _SHORE if ident in (STAIRS, POSTS) else _SPAN
        if ident == RAISED_BRIDGE and not legacy_spans:
            hint = _PASSAGE
        tips = {lang: f"{title} · {hint[lang]} · {BRIDGE[lang]}" for lang, title in labels.items()}
        choices.append(CultureBuilding(ident, labels, "industry", art_source=_ART[ident], tooltips=tips))
    return tuple(choices)


def _level_span(pixels, turn, zoom):
    """Rebase the Ponte deck to the quay, retaining the original piles and ironwork."""
    from .survey_model import _encode

    scale = 1 << zoom
    canvas = dict(pixels)
    # Repeat the pair of centre posts at both ends. Adjacent spans
    # share the same post at the join. Invert the depth projection
    # to select the two stone uprights without copying the paving.
    for (x, y), (d, colour, opacity) in pixels.items():
        dx, dy = (x+.5)*scale, (y+.5)*scale
        h = -(d+dy*16/21)/(16/21+.30)
        u, v = (dy+h-dx/2)/42, (dy+h+dx/2)/42
        for _ in range(turn):
            u, v = -v, u
        if h < 16 or abs(u) > .076+.01*zoom or abs(abs(v)-.4) > .078+.01*zoom:
            continue
        for side in (-1, 1):
            a, b = side, 0
            for _ in range(turn):
                a, b = b, -a
            point = x+(21*(b-a) >> zoom), y+(21*(a+b) >> (zoom+1))
            depth = d-8*(a+b)
            if point not in canvas or depth < canvas[point][0]:
                canvas[point] = depth, colour, opacity

    # Closest zoom centre-line height is 15.6 px. Lowering by 16 px
    # moves the signed depth back by round(16 * .30) at every zoom.
    cx = max(max(-x, x+1) for x, y in canvas)
    cy = -min(y for x, y in canvas)
    rows = [[] for _ in range(cy + max(y for x, y in canvas)+1)]
    for (x, y), (depth, colour, opacity) in canvas.items():
        rows[cy+y].append((cx+x, depth+5, colour, opacity))
    return 2*cx, len(rows), cx, cy-(16 >> zoom), _encode(sorted(row) for row in rows)


def foot_model(path, previous=None):
    """Append private frames after the survey, raised bridge and façade textures."""
    from .fountain import _chunk
    from .survey_model import StructureArt, _ENCODING, _FRAME, _pixels, _static, _verified

    if previous is None:
        from .bridge_models import arch_models
        from .waterfront_facades import facade_models
        previous = _verified(path, blocks=True)
        previous.update(arch_models(path, previous))
        previous.update(facade_models(path, previous))
    with StructureArt(path) as art:
        source = entry_fields(art._entries[_ART[FOOTBRIDGE]])
        name = b"VeFoot1485"
        chunks, tails = [], []
        for tag, data in _static(source):
            if tag == b"TEXTURES":
                zoom = len(tails)
                if zoom > 2 or data[:8] != pack("<II", zoom, 4) or len(data) != 8+4*_FRAME.size:
                    raise ValueError("Unexpected low bridge frames")
                first, last = art._textures[zoom]
                start = last-first+sum(len(parts[zoom]) for _, _, parts in previous.values())
                table, tail = bytearray(data[:8]), bytearray()
                for turn in range(4):
                    w, h, slot, bits, encoding, cx, cy, offset, n, flags = _FRAME.unpack_from(data, 8+turn*_FRAME.size)
                    if slot or bits != 8 or encoding != _ENCODING or flags or first+offset+n > last:
                        raise ValueError("Unexpected low bridge texture")
                    body = art._archive[first+offset:first+offset+n]
                    pixels = {(x-cx, y-cy): (d, c, a) for x, y, d, c, a in _pixels(body, w, h)}
                    width, height, x, y, frame = _level_span(pixels, turn, zoom)
                    table.extend(_FRAME.pack(width, height, 0, 8, _ENCODING, x, y, start+len(tail), len(frame), 0))
                    tail.extend(frame)
                data = bytes(table)
                tails.append(bytes(tail))
            elif tag == b"TITLE":
                data = name + b"\0"
            elif tag == b"GFXDATA":
                data = (name + b"_01.tga").ljust(64, b"\0") + data[64:]
            chunks.append(_chunk(tag, data))
        if len(tails) != 3:
            raise ValueError("Missing low bridge zoom levels")
        model = _chunk(b"ENTRY", source[b"HAEUSER"][16:32]+b"".join(chunks))
        return model, source[b"COLORS"], tuple(tails)


def waterfront_entries(path, *, raised_lanes=False):
    """Use only the Venetian art, retaining player road or pier behaviour."""
    from .quay import PRICE, _research

    entries = read_entries(path)
    if set(IDS).intersection(entries) or not set(_DONORS) <= entries.keys():
        raise ValueError("Missing or conflicting Venetian street definitions")
    if sha256(b"".join(entries[i] for i in _DONORS)).hexdigest() != _DIGESTS.get(path.name):
        raise ValueError("Unknown Venetian street donor")

    bridge = entry_fields(entries[2516])
    result = []
    for ident in IDS:
        template = entries[2500 if ident == PROMENADE else 2509]
        source = entry_fields(entries[_ART[ident]])
        head = bytearray(entry_fields(template)[b"HEAD"])
        coins, bricks, wood, tools = _COST.get(ident, PRICE)
        # HEAD[11] is a variant selector. Cloning the stock street's 0x44
        # would randomly turn a promenade into neighbouring water tiles.
        head[2:12] = pack("<6BHBB", 0, bricks, wood, tools, 0, 0, coins, 0, 0)
        head[19] = 0xff
        model = source[b"HAEUSER"]
        if raised_lanes and ident == FOOTBRIDGE:
            model, _, _ = foot_model(path)
        if ident == RAISED_BRIDGE:
            # The stock bridge lifts its middle section above the water.
            # Our player piers already share the ramps' deck elevation.
            if model[16:32] != pack("<IIfI", 0x20000, 0, 0.65, 0):
                raise ValueError("Unexpected Venetian bridge model offset")
            model = model[:24] + bytes(4) + model[28:]
        fields = {b"HEAD": bytes(head), b"HAEUSER": model, b"COLORS": source[b"COLORS"]}
        if raised_lanes and ident in (FOOTBRIDGE, RAISED_BRIDGE, BRIDGE_END):
            # One longitudinal path through each tile. HE rotates the 3x3
            # mask with the model. A full-width pier lets shoppers leave
            # sideways onto a walkable beach before reaching the landing.
            # Stone and covered pieces inherit this from their donors.
            # Older causeway rails still connect end to end. Their flat
            # paving and posts, like the new wide causeways, remain open.
            fields[b"WALKMASK"] = pack("<3I", 7, 0, 7)
        entry = make_entry(template, ident, fields)
        result.append(_research(entry, bridge))
    return tuple(result)
