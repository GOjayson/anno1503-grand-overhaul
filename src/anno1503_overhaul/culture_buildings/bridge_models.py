"""Stone arcade geometry for the single-player Venetian waterfront.

Render at build time into the local archive's native palette and signed depth
format. Dimensions are tile fractions along/across the bridge and vertical
pixels at the closest zoom. No external images or rendering library.
"""

from functools import lru_cache
from hashlib import sha256
from math import ceil, sqrt
from struct import pack

from ..filesystem import file_sha
from .fountain import _chunk, _entry_id, entry_fields, make_entry
from .quay_crossing import ARCH_IDS, BRIDGE_BASE
from .structure_art import StructureArt
from .survey_model import _ENCODING, _FRAME, _encode, _static, _verified
from .waterfront_set import BRIDGE_END, RAISED_BRIDGE

_STONE = (196, 184, 159)
_LIGHT = (228, 218, 195)
_TREAD = (143, 137, 128)
_DARK = (111, 89, 69)
_BRICK = (158, 95, 65)
_RED = (149, 76, 48)
_PIER = (151, 138, 119)
_WET = (92, 91, 82)
_GOLD = (236, 166, 68)
_TIMBER = (87, 52, 33)


def _shade(rgb, percent):
    return tuple(min(255, v * percent // 100) for v in rgb)


def _geometry(piece):
    """Emit planar faces. Opposite ramps reverse both map axes."""
    ramp = piece in (0, 1, 2, 7)
    roof = piece >= 6
    edges = (-1, 1) if roof else ((-1,), (), (1,))[piece % 3]
    faces = []

    def height(u):
        return 17 * (.5-u) if ramp else 17

    def strip(u0, u1, v0, v1, z0, z1, colour):
        faces.append((colour, ((u0, v0, z0), (u1, v0, z1), (u1, v1, z1), (u0, v1, z0))))

    def side(u0, u1, v, bottom0, bottom1, top0, top1, colour):
        faces.append((colour, ((u0, v, bottom0), (u1, v, bottom1),
                               (u1, v, top1), (u0, v, top0))))

    def end(u, v0, v1, bottom, top, colour):
        faces.append((colour, ((u, v0, bottom), (u, v1, bottom),
                               (u, v1, top), (u, v0, top))))

    def beam(a, b, left, right, base, cap, colour, *, slope=True):
        ha, hb = (height(a), height(b)) if slope else (0, 0)
        for v in (left, right):
            side(a, b, v, ha+base, hb+base, ha+cap, hb+cap, colour)
        for u, h in ((a, ha), (b, hb)):
            end(u, left, right, h+base, h+cap, colour)
        strip(a, b, left, right, ha+cap, hb+cap, _shade(colour, 113))

    # A two-cell bridge forms one full arch out of opposing half arches.
    # A short run of voussoirs follows the underside of each longer span.
    def soffit(u):
        if ramp:
            return -19 + 27 * sqrt(max(0, 1 - ((u+.5)/.88)**2))
        return -10 + 19 * sqrt(max(0, 1 - (u/.46)**2))

    for i in range(16):
        a, b = i/16-.5, (i+1)/16-.5
        lo, hi = soffit(a), soffit(b)
        for sign in edges:
            strip(a, b, sign*.442, sign*.478, lo, hi, _shade(_DARK, 57+4*(i % 3)))
            side(a, b, sign*.478, lo, hi, height(a)-2, height(b)-2, _BRICK)
            side(a, b, sign*.487, lo, hi, lo+4, hi+4, _DARK)
            side(a, b-.010, sign*.490, lo, hi, lo+3.7, hi+3.7, _shade(_STONE, 85 + (i*17 % 26)))
            if (ramp and i == 0) or (not ramp and i in (7, 8)):
                side(a, b, sign*.499, lo-1, hi-1, lo+5, hi+5, _LIGHT)
    for sign in edges:
        v = sign*.437
        for a, b in (((.34, .5),) if ramp else ((-.5, -.43), (.43, .5))):
            # Paired half-piers, salt-stained plinths, projecting capitals.
            beam(a, b, v-.055, v+.055, -35, -6, _PIER, slope=False)
            beam(a, b, v-.063, v+.063, -35, -23, _WET, slope=False)
            for z, colour in ((-24, _TREAD), (-12, _DARK), (-10, _STONE), (-8, _LIGHT)):
                beam(a, b, v-.063, v+.063, z, z+1.6, colour, slope=False)
        beam(-.5, .5, v-.041, v+.062, -5, -3, _DARK)
        beam(-.5, .5, v-.062, v+.062, -3, .1, _STONE)
        for i in range(12):
            c = (i+.5)/12-.5
            beam(c-.020, c+.020, v-.060, v+.060, -5, -3, _STONE)

    # Offset flags, worn stair nosings and inset paving bands at the rails.
    shade = 77 if roof else 100
    steps = 8 if ramp else 7
    # Each tile's origin rounds separately at reduced zoom. Extend the
    # bedding under adjoining tiles by less than one far-zoom pixel,
    # leaving the outside edges and the feet of the stairs unchanged.
    lo, hi = -.58, .5 if ramp else .58
    left = -.5 if -1 in edges else lo
    right = .5 if 1 in edges else -lo
    bedding = _shade(_TREAD, shade-10)
    if ramp:
        strip(lo, -.5, left, right, 16, 16, bedding)
    strip(-.5 if ramp else lo, hi, left, right, 16, height(hi)-1, bedding)
    for i in range(steps):
        a, b = i/steps-.5, (i+1)/steps-.5
        z = height((a+b)/2)
        strip(a, b, -.502, .502, z, z, _DARK)
        if ramp:
            # The first tread is half a step below the adjoining span.
            if i == 0:
                end(a, -.5, .5, z, height(a), _TREAD)
            end(b, -.5, .5, z-3, z, _TREAD)
        for j in range(-1, 5):
            v = j/5-.5+(i % 2)*.1
            near, far = max(-.501, v+.008), min(.501, v+.2)
            if near >= far:
                continue
            tone = shade-15+(i*11+j*7+piece*5) % 30
            strip(a+.009, b, near, far, z+.1, z+.1, _shade(_TREAD, tone))
            strip(a+.009, a+.023, near, far, z+.18, z+.18, _shade(_TREAD, tone+19))
        if ramp:
            strip(b-.024, b, -.5, .5, z+.3, z+.3, _shade(_STONE, shade))
        for sign in edges:
            for mid, width, colour in ((.35, .036, _DARK), (.35, .018, _STONE), (.41, .028, _DARK)):
                strip(a, b, sign*mid-width, sign*mid+width, z+.38, z+.38, _shade(colour, shade))
    # Recessed diamond inlays along the centre course of the broad bridge.
    if piece == 4:
        for radius, colour, level in ((.32, _DARK, .3), (.28, _LIGHT, .4),
                                      (.23, _BRICK, .5), (.14, _LIGHT, .6), (.09, _DARK, .7)):
            faces.append((colour, tuple((u, v, 17+level) for u, v in
                                        ((-radius, 0), (0, radius), (radius, 0), (0, -radius)))))
    for sign in edges:
        v = sign*.449
        beam(-.5, .5, v-.046, v+.046, 0, 2, _TREAD)
        beam(-.5, .5, v-.049, v+.049, 2, 3, _LIGHT)
        beam(-.5, .5, v-.037, v+.037, 10, 11, _DARK)
        beam(-.5, .5, v-.047, v+.047, 11, 12.5, _STONE)
        for i in range(8):
            c = i/8-.5
            beam(c+.005, c+.123, v-.049, v+.049, 12.5, 13.2, _LIGHT)
        for i in range(9):
            c = i/8-.5
            post = i % 4 == 0
            width = .042 if post else .017
            a, b = max(-.5, c-width), min(.5, c+width)
            beam(a, b, v-width, v+width, 3, 10, _STONE if post else _LIGHT)
            if not post:
                beam(c-.027, c+.027, v-.026, v+.026, 4, 6, _LIGHT)
                beam(c-.023, c+.023, v-.024, v+.024, 8.5, 10, _STONE)
                continue
            beam(a, b, v-.048, v+.048, 12, 14.5, _STONE)
            if roof:
                beam(a, b, v-.033, v+.033, 14, 33, _TIMBER)
                for z, col in ((14, _LIGHT), (16, _DARK), (27, _DARK), (29, _STONE)):
                    beam(a, b, v-.041, v+.041, z, z+1.8, col)
                # Timber knee braces and recessed spandrels above each bay.
                for s in (-1, 1):
                    d = c+s*.163
                    if -.5 <= d <= .5:
                        side(c, d, v, height(c)+24, height(d)+31, height(c)+27, height(d)+33, _TIMBER)
            elif i == 4:
                beam(a, b, v-.048, v+.048, 14.5, 15.5, _DARK)
                beam(a, b, v-.047, v+.047, 15.5, 17, _LIGHT)
                # Cast-bronze collars and gilt knobs on the end newels.
                if ramp:
                    beam(a+.018, b-.018, v-.023, v+.023, 17, 21, _TIMBER)
                    beam(a+.012, b-.012, v-.030, v+.030, 20, 23, _GOLD)
        if roof:
            beam(-.5, .5, v-.037, v+.037, 31, 35, _TIMBER)
            beam(-.5, .5, v-.046, v+.046, 32, 33, _STONE)
            for j in range(12):
                a, b = j/12-.5, (j+1)/12-.5
                beam(a, a+.032, v-.05, v+.05, 33, 35, _TIMBER)
            # Corrugated coppi with lapped courses and a dark eave.
            # Continuous clay backing closes the gaps between tile lips.
            # Taper the overlap at the eaves to stay inside the depth range.
            faces.append((_shade(_RED, 65), tuple(
                (u, sign*t, height(max(-.5, u))+46-21*t)
                for u, t in ((lo, 0), (-.54, .5), (min(.54, hi), .5), (hi, 0)))))
            for j in range(14):
                for band, end_t, lift, tone in ((0, .22, 0, 68), (.22, .58, 1.6, 125), (.58, 1, .6, 95)):
                    a, b = (j+band)/14-.5, (j+end_t)/14-.5
                    for k in range(6):
                        near, far = k/12, (k+1)/12
                        tile = _shade(_RED, tone-9+(j*17+k*5) % 20)
                        faces.append((tile, tuple((u, sign*t, height(u)+46-21*t+lift+lip)
                                                  for u, t, lip in ((a, near, 0), (a, far, .7),
                                                                    (b, far, .7), (b, near, 0)))))
            if ramp:
                faces.append((_TIMBER, ((.5, 0, 33), (.5, .5*sign, 33),
                                        (.5, .5*sign, 35.5), (.5, 0, 46))))
                for i in range(6):
                    a, b = i/12, (i+1)/12
                    end(.501, a*sign, b*sign, 35, 44-18*a, _shade(_TIMBER, 110+i % 3*17))
    if roof:
        for i in range(10):
            a = i/10-.5
            beam(a, a+.095, -.030, .030, 45, 47.8, _shade(_RED, 119+i % 3*8))
    return faces


def _surface(rgb, x, y, depth, turn, ramp, edges):
    """Use world-aligned brick courses and a fine grain at the native resolution."""
    # Sample the same pixel centre as the rasteriser. The horizontal
    # projection has twice the scale of the vertical projection.
    dx, dy = (x+.5)/2, y+.5
    h = -(depth + dy*16/42) / (32/42+.30)
    u, v = (dy+2*h-dx)/84, (dy+2*h+dx)/84
    for _ in range(turn):
        u, v = -v, u
    # Two scales of variation keep smooth highlights on stone and chipped
    # edges on individual flags. The pattern is fixed across all builds.
    grain = ((x//2 * 2179) ^ (y//2 * 1163) ^ (x//2*y//2 * 757)) % 35 - 17
    tone = 100 + grain*2//3
    if rgb in (_BRICK, _PIER, _WET):
        size = 4 if rgb == _BRICK else 6
        row = int((h+48)//size)
        offset = u*(6 if rgb == _BRICK else 4) + (row % 2)*.5
        tone += (row*47+int(offset+16)*31) % 25 - 12
        if (h+48) % size < .7 or offset % 1 < .07:
            tone -= 32
        elif (h+48) % size < 1.4:
            tone += 18
        if h < -15:
            tone -= 10
    elif rgb == _TIMBER:
        tone += (int((u+v)*100)*7) % 24-12
    deck = 17*(.5-u) if ramp else 17
    # Keep geometric depth so the front parapet can hide walkers' feet.
    if abs(h-deck) <= 1.7 and any(.24 < v*s < .37 for s in edges):
        tone -= 12
    if h > deck+35 and v*(-1 if turn in (1, 2) else 1) > 0:
        tone -= 17
    return depth, *_shade(rgb, tone)


def _render(piece, turn):
    """Supersample once. Interpolate depth on every face before reduction."""
    def project(u, v, h):
        for _ in range(turn):
            u, v = v, -u
        return 84*(v-u), 42*(u+v)-2*h, -16*(u+v)-.30*h

    image = {}
    ramp = piece in (0, 1, 2, 7)
    outer = (-1, 1) if piece >= 6 else ((-1,), (), (1,))[piece % 3]
    for rgb, face in _geometry(piece):
        points = [project(*p) for p in face]
        edges = [(p, q) if p[1] < q[1] else (q, p) for p, q in zip(points, points[1:]+points[:1])]
        direction = points[1][0]-points[0][0]
        if rgb not in (_BRICK, _PIER, _WET) and (all(p[0] == face[0][0] for p in face) or all(p[1] == face[0][1] for p in face)):
            rgb = _shade(rgb, 76 if direction < 0 else 91)
        y0, y1 = [ceil(fn(p[1] for p in points)-.5) for fn in (min, max)]
        for y in range(y0, y1):
            cuts = []
            for (x, yb, z), (x2, yt, z2) in edges:
                if yb <= y+.5 < yt:
                    f = (y+.5-yb)/(yt-yb)
                    cuts.append((x+f*(x2-x), z+f*(z2-z)))
            if len(cuts) < 2:
                continue
            (x0, d0), (x1, d1) = min(cuts), max(cuts)
            for x in range(ceil(x0-.5), ceil(x1-.5)):
                depth = d0 + (x+.5-x0)*(d1-d0)/(x1-x0)
                if (x, y) not in image or image[x, y][0] >= depth:
                    image[x, y] = (depth, rgb)
    return {p: _surface(c, p[0], p[1], d, turn, ramp, outer) for p, (d, c) in image.items()}


@lru_cache(maxsize=1)
def _frames(palette):
    @lru_cache(maxsize=None)
    def nearest(r, g, b):
        return min(range(2, 256), key=lambda i: sum((a-b)**2 for a, b in zip(palette[i], (r, g, b))))

    frames = {}
    for piece in range(8):
        for turn in range(4):
            image = _render(piece, turn)
            for zoom in range(3):
                scale = 2 << zoom
                canvas = {}
                for (x, y), pixel in image.items():
                    canvas.setdefault((x//scale, y//scale), []).append(pixel)
                cx = max(max(-x, x+1) for x, y in canvas)
                cy = -min(y for x, y in canvas)
                rows = [[] for _ in range(cy + max(y for x, y in canvas)+1)]
                for (x, y), pixels in canvas.items():
                    d, *rgb = (round(sum(c)/len(c)) for c in zip(*pixels))
                    colour = nearest(*(v//6*6 for v in rgb))
                    samples = scale*scale
                    alpha = min(3, (len(pixels)*4 + samples//2)//samples)
                    rows[cy+y].append((cx+x, d, colour, alpha))
                frames[piece, turn, zoom] = (cx, cy, len(rows), _encode(sorted(r) for r in rows))
    return frames


@lru_cache(maxsize=3)
def _build(path, digest, offsets):
    with StructureArt(path) as art:
        if sha256(art._archive).hexdigest() != digest or set(ARCH_IDS) & art._entries.keys():
            raise ValueError("Unexpected bridge donor or occupied bridge definitions")
        fields = entry_fields(art._entries[3990])
        palette = 113  # Limestone greys, clay reds and warm brass in a single native table.
        frames = _frames(art._palettes[palette])
        positions = [art._textures[z][1]-art._textures[z][0]+offsets[z] for z in range(3)]
        models = {}
        for ident in ARCH_IDS:
            name = f"VeArc{ident}".encode("ascii")
            chunks, tails = [], []
            for tag, data in _static(fields):
                if tag == b"TEXTURES":
                    zoom = len(tails)
                    if zoom > 2 or data[:8] != pack("<II", zoom, 4):
                        raise ValueError("Invalid Venetian bridge texture table")
                    table, tail = bytearray(data[:8]), bytearray()
                    for turn in range(4):
                        cx, cy, h, body = frames[ident-BRIDGE_BASE, turn, zoom]
                        table.extend(_FRAME.pack(cx*2, h, 0, 8, _ENCODING, cx, cy,
                                                  positions[zoom]+len(tail), len(body), 0))
                        tail.extend(body)
                    data = bytes(table)
                    positions[zoom] += len(tail)
                    tails.append(bytes(tail))
                elif tag == b"TITLE":
                    data = name + b"\0"
                elif tag == b"GFXDATA":
                    data = (name + b"_01.tga").ljust(64, b"\0") + data[64:]
                chunks.append(_chunk(tag, data))
            if len(tails) != 3:
                raise ValueError("Missing Venetian bridge zoom levels")
            graphics = _chunk(b"ENTRY", fields[b"HAEUSER"][16:32]+b"".join(chunks))
            models[ident] = graphics, pack("<I", palette), tuple(tails)
        return models


def arch_models(path, plans):
    offsets = tuple(sum(len(tails[z]) for _, _, tails in plans.values()) for z in range(3))
    return _build(path, file_sha(path), offsets)


def arch_entries(path, additions):
    donors = {_entry_id(entry): entry for entry in additions}
    entries = []
    for ident, (graphics, palette, _) in arch_models(path, _verified(path, blocks=True)).items():
        source = BRIDGE_END if ident-BRIDGE_BASE in (0, 1, 2, 7) else RAISED_BRIDGE
        entries.append(make_entry(donors[source], ident, {b"HAEUSER": graphics, b"COLORS": palette}))
    return tuple(entries)
