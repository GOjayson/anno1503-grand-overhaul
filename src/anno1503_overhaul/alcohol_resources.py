"""Localized names and native inventory sprites for the three Tavern drinks."""

from __future__ import annotations

from hashlib import sha256
import json
import re
import struct

from . import food_artwork as art
from .frozen_runner import source_directory


_NAMES = {
    "Eng": ("Vodka", "Beer", "Rum"),
    "Fra": ("Vodka", "Bière", "Rhum"),
    "Ger": ("Wodka", "Bier", "Rum"),
    "Ita": ("Vodka", "Birra", "Rum"),
    "Nl": ("Wodka", "Bier", "Rum"),
    "Spa": ("Vodka", "Cerveza", "Ron"),
}


def labels(locale: str, data: bytes) -> bytes:
    """Retain the positional text tables used by the native good-name lookup."""
    if locale not in _NAMES:
        raise ValueError("Unknown drink label language.")
    vodka, beer, rum = (word.encode("cp1252") for word in _NAMES[locale])
    for key, size in ((b"WARE_BEDARF", 15), (b"WARE_WAFFEN", 8)):
        pattern = rb"(?ms)^\[" + key + rb"\](\r?\n)(.*?)(?=^\[|\Z)"
        sections = list(re.finditer(pattern, data))
        if len(sections) != 1:
            raise ValueError("Missing or repeated drink label section.")
        section, = sections
        entries = list(re.finditer(rb"(?m)^[^\r\n]+", section[2]))
        if len(entries) != size:
            raise ValueError("Unexpected number of good names.")
        # 29 belongs to the consumer text block. 54 and 55 occupy unused
        # native IDs after the eight weapons, irrespective of display order.
        if key == b"WARE_BEDARF":
            a, b = entries[3].span()
            replacement = vodka
        else:
            a = b = entries[-1].end()
            replacement = section[1] + beer + section[1] + rum
        base = section.start(2)
        data = data[:base+a] + replacement + data[base+b:]
    return data


def icon_definitions(data: bytes) -> bytes:
    for name in (b"WARENICONS_BEDARF", b"WARENICONS_BEDARF_GREY"):
        pattern = rb'(?s)(Access:\s*"' + name + rb'"(?:(?!Access:).)*?Segments:\s*)15(?=\s*,\s*1\b)'
        data, count = re.subn(pattern, rb"\g<1>17", data)
        if count != 1:
            raise ValueError("Unexpected drink icon group.")
    return data


# Only the authored, transparent foregrounds ship with the recipe. Each
# native resolution is sampled separately from the original full-size art.
_ART_SHA256 = "aae0ac07e9ea8b7a48ea07518b6689122fe282facd1897201eb181f86d55777d"


def _artwork(size):
    raw = (source_directory() / "assets/tavern_goods.json").read_text(encoding="ascii").strip()
    if sha256(raw.encode("ascii")).hexdigest() != _ART_SHA256:
        raise ValueError("The Tavern artwork differs from the reviewed sprite sheet.")
    return json.loads(raw)[str(size)]


def _sprite(frame, plate, palette, sheet, name, grey):
    width, height, _ = art._decode(frame)
    side = sheet["side"]
    item = sheet[name]
    colors = list(struct.iter_unpack("4B", bytes.fromhex(item["palette_rgba"])))
    indices = bytes.fromhex(item["pixels"])
    if width != height or len(indices) != side ** 2 or side > width - 6:
        raise ValueError("Unexpected Tavern icon dimensions.")
    pixels = plate.copy()
    inset = (width - side) // 2
    rgba = [(0, 0, 0, 0)] * len(plate)
    for i, index in enumerate(indices):
        y, x = divmod(i, side)
        rgba[(inset + y) * width + inset + x] = colors[index]

    # Reuse the native plate and its exact beveled border. Light comes from
    # the upper left. Diffuse the silhouette just behind the object so thin
    # glass edges, the handle and the grain stalks do not get black outlines.
    mapped = {}
    border = 3 * width // 50
    for y in range(border, height - border):
        for x in range(border, width - border):
            pos = y * width + x
            r, g, b, alpha = rgba[pos]
            shadow = sum(rgba[(y-dy)*width+x-dx][3] for dy in (0, 1, 2) for dx in (1, 2, 3)
                         if x >= dx) // 18
            if not (alpha or shadow):
                continue
            if grey:
                # The disabled goods in the native consumer row retain about
                # 30% of their chroma, including the amber and copper tones.
                light = (77*r + 150*g + 29*b + 128) // 256
                r, g, b = ((7*light + 3*value + 5) // 10 for value in (r, g, b))
            background = palette[plate[pos]]
            rgb = tuple((channel * alpha + base * (255-shadow) * (255-alpha) // 255 + 127) // 255
                        for channel, base in zip((r, g, b), background))
            if rgb not in mapped:
                red, green, blue = rgb
                mapped[rgb] = min(range(256), key=lambda i:
                                  2*(palette[i][0]-red)**2 + 4*(palette[i][1]-green)**2 + (palette[i][2]-blue)**2)
            pixels[pos] = mapped[rgb]
    return art._replace_body(frame, pixels)


def _house_plate(frame: bytes, icon_width: int) -> bytes:
    """Make room for a fourth goods row above the services on the house panel."""
    # Plate-local coordinates. At full size the plate starts at panel y=55.
    # The gold tip rises two pixels above the bar and its shadow. The 800px
    # skin has its own raster, with a 42px pitch instead of 54px.
    if icon_width == 50:
        size, pitch, top, bottom = (244, 469), 54, 345, 356
        tip, bar = (120, 129), (40, 209)
    elif icon_width == 39:
        size, pitch, top, bottom = (191, 366), 42, 269, 278
        tip, bar = (94, 101), (31, 164)
    else:
        raise ValueError("Unexpected house icon size.")
    width, height, pixels = art._decode(frame, additional_sizes=(size,))
    # Both original skins share this run of nine gold indices at the center.
    center = (top + 2) * width + width // 2
    if (width, height) != size or pixels[center-5:center+4] != [139] * 9:
        raise ValueError("Expected the original house divider.")

    # Exchange native strips, preserving the indexed background, borders,
    # portrait, counters and upper divider without adding a palette or frame.
    for y in range(top - 2, bottom):
        left, right = tip if y < top else bar
        old = slice(y * width + left, y * width + right)
        new = slice((y + pitch) * width + left, (y + pitch) * width + right)
        pixels[old], pixels[new] = pixels[new], pixels[old]
    return art._replace_body(frame, pixels, additional_sizes=(size,))


def sprites(index: bytes, texture: bytes) -> tuple[bytes, bytes]:
    """Extend both consumer runs and reposition the house divider in each skin."""
    entries = art._access(index)
    access = dict(entries)
    frames = art._frames(texture)
    colour = access["WARENICONS_BEDARF"]
    grey = access["WARENICONS_BEDARF_GREY"]
    material = access["WARENICONS_BAUMATERIAL"]
    if grey - colour != 15 or material - grey != 15:
        raise ValueError("Expected the two Food 0.6 consumer sprite runs.")

    def shifted(ident):
        return ident + 2 * (ident >= grey) + 2 * (ident >= material)

    def palette_for(frame):
        return art._palette(texture, struct.unpack_from("<H", art._parts(frame)["HEAD"], 4)[0])[1]

    summary = access[art.SUMMARY_ACCESS]
    palette = palette_for(frames[summary])
    width, height, plate, donors, _ = art._plate(frames, summary, palette)
    sheet = _artwork(width)
    disabled = frames[access[art.SUMMARY_GREY_ACCESS]]
    grey_pixels = art._decode(disabled)[2]
    grey_plate = [grey_pixels[n] for _, n in donors]
    additions = {}
    house = access["WOHNHAUS_PLATTE"]
    replacements = {house: _house_plate(frames[house], width)}
    for start, background, colours in ((colour, plate, palette), (grey, grey_plate, palette_for(disabled))):
        template = frames[start]
        if art._decode(template)[:2] != (width, height):
            raise ValueError("Mismatched drink icon size.")
        vodka, beer, rum = (_sprite(template, background, colours, sheet, name, start == grey)
                            for name in ("vodka", "beer", "rum"))
        replacements[start+3] = vodka
        additions[start+15] = (beer, rum)
    parts = []
    for tag, a, b in art._chunks(texture):
        block = texture[a:b]
        if tag == "TEXTURE":
            ident, = struct.unpack_from("<I", block, 20)
            for i, frame in enumerate(additions.get(ident, ())):
                parts.append(art._identify(frame, shifted(ident) - 2 + i))
            block = art._identify(replacements.get(ident, block), shifted(ident))
        parts.append(block)
    new_index = art._chunk("ANNO", art._chunk("ACCESS", b"".join(
        f"{name},{shifted(ident)}\0".encode("ascii") for name, ident in entries)))
    new_texture = art._chunk("ANNO", b"".join(parts))
    result = art._frames(new_texture)
    if len(result) != len(frames) + 4 or any(
            art._identify(result[shifted(i)], i) != value
            for i, value in frames.items() if i not in replacements):
        raise ValueError("The drink icons displaced unrelated artwork.")
    return new_index, new_texture
