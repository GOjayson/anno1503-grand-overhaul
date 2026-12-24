"""Append the captain panel's original overlays to verified local HE sheets.

The existing texture IDs, palettes and ACCESS entries keep their exact bytes.
Only the added pixels and their layout come from the submod.
"""
from hashlib import sha256
from struct import pack, pack_into, unpack_from

from . import food_artwork as art
from .filesystem import safe_child
from .vanilla import VANILLA_UI_HASHES, _ui_items

ACCESS = 'NAVY_CAPTAIN'


def names(folder):
    """Include the main, low-resolution and every installed locale pair."""
    return tuple(name for name, *_ in _ui_items(folder))


def _texture(template, ident, palette_id, colors, sprite, small):
    w, h, pixels = sprite
    if not (1 <= w <= 253 and 1 <= h <= 510 and len(pixels) == w * h):
        raise ValueError('Invalid captain sprite dimensions.')
    # fenster8 uses the 800 / 1024 scale. Sample pixel centres so the
    # outlines on opposite sides have the same weight after reduction.
    width, height = w, h
    if small:
        width, height = (max(1, (n * 25 + 16) // 32) for n in (w, h))
    xs = [(2*x + 1) * w // (2*width) for x in range(width)]
    ys = [(2*y + 1) * h // (2*height) for y in range(height)]
    indexed = [colors[pixels[y*w + x]] for y in ys for x in xs]
    head = bytearray(template)
    pack_into('<HHH', head, 0, width, height, palette_id)
    body = art._encode(width, height, indexed)
    frame = art._chunk('TEXTURE', pack('<II', 0, ident) +
                       art._chunk('HEAD', bytes(head)) + art._chunk('BODY', body))
    if art._decode(frame, additional_sizes=((width, height),)) != (width, height, indexed):
        raise ValueError('Captain sprite did not survive native encoding.')
    return frame


def _append(index, texture, sprites):
    access = dict(art._access(index))
    if ACCESS in access or not sprites:
        raise ValueError('Expected a new captain sprite group.')
    frames = art._frames(texture)
    # Use the school tile's zero origin and the ship-route colour palette.
    # The localized index follows fenster8 IDs even at full resolution.
    template = art._parts(frames[access['FORSCHUNGMILITAR2']])['HEAD']
    size = unpack_from('<HH', template)
    if size not in ((50, 50), (39, 39)):
        raise ValueError('Unknown research tile size.')
    route = art._parts(frames[access['SCHIFF_ROUTE']])['HEAD']
    palette_id, = unpack_from('<H', route, 4)
    _, palette = art._palette(texture, palette_id)
    colors = {None: -1}  # transparent pixels use the native skip count
    for _, _, pixels in sprites:
        for color in pixels:
            if color not in colors:
                r, g, b = color
                colors[color] = min(range(256), key=lambda i: (
                    (palette[i][0] - r)**2 + (palette[i][1] - g)**2 + (palette[i][2] - b)**2))
    start = max(frames) + 1
    extra = b''.join(_texture(template, start+i, palette_id, colors, sprite, size == (39, 39))
                     for i, sprite in enumerate(sprites))
    entry = f'{ACCESS},{start}\0'.encode('ascii')
    return (art._chunk('ANNO', art._chunk('ACCESS', index[32:] + entry)),
            art._chunk('ANNO', texture[16:] + extra))


def outputs(folder, originals=None):
    """Reconstruct reviewed variants from the fresh clone or its stock backups."""
    from .navy_badges import frames

    sprites = list(frames())
    generated, cache = {}, {}
    for name in names(folder):
        if not name.endswith('.inc'):
            continue
        pair = (name, name[:-4] + '.tex')
        inputs = []
        for path in pair:
            source = originals[path] if originals is not None else safe_child(folder, path, exists=True)
            data = source.read_bytes()
            if sha256(data).hexdigest() != VANILLA_UI_HASHES[path]:
                raise ValueError('Unexpected stock captain panel input ' + path)
            inputs.append(data)
        # All currently supported localized sheets share one checked pair.
        key = tuple(VANILLA_UI_HASHES[path] for path in pair)
        if key not in cache:
            cache[key] = _append(*inputs, sprites)
        generated.update(zip(pair, cache[key]))
    return generated
