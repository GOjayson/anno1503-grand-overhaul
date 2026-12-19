"""Heraldic selector artwork using landmarks from the locally installed game."""

from math import cos, pi, sin

from PIL import Image, ImageDraw, ImageOps


# Each landmark is chosen for its silhouette at the small native button size.
# The colours identify the menu pages without using historical national flags.
LANDMARKS = {
    "VENETIAN": ((3973, 3958), (117, 48, 42)),  # Basilica and campanile
    "AFRICAN": ((3301,), (136, 91, 33)),        # Conical hall
    "MOORISH": ((3002,), (55, 109, 104)),       # Mosque
    "BEDOUIN": ((3110,), (137, 83, 52)),        # Prayer tent
    "MONGOLIAN": ((3205,), (67, 87, 136)),      # Yurt
    "AZTEC": ((3405,), (69, 111, 63)),          # Stepped temple
    "INUIT": ((3501,), (64, 106, 139)),         # Igloo
    "NATIVEAM": ((3601,), (148, 77, 41)),       # Tipi
    "POLYNESIAN": ((3700,), (76, 105, 46)),     # Chief's hall
    "PIRATE": ((3850,), (77, 73, 70)),          # Pirate market
}
MARKER_ALIASES = {
    **{key: key for key in LANDMARKS},
    **{key[:3]: key for key in LANDMARKS},
    "DEC": "DECORATIVE", "DECORATIVE": "DECORATIVE",
    "FUN": "FUNCTIONAL", "FUNCTIONAL": "FUNCTIONAL",
    "CULT": "CULTURES", "CULTURES": "CULTURES",
}

# Draw the emblem at a common scale, then fit it inside any native frame.
SIDE = 96
RIM = (151, 110, 53)
HIGHLIGHT = (227, 194, 117)
SHADOW = (46, 32, 24)


def _shield(color):
    """Paint an inset, bevelled medallion within the game's existing border."""
    picture = Image.new("RGBA", (SIDE, SIDE), (57, 48, 36, 255))
    draw = ImageDraw.Draw(picture)
    outline = [(19, 3), (77, 3), (92, 18), (92, 68), (79, 81),
               (48, 93), (17, 81), (4, 68), (4, 18)]
    middle = [(20, 7), (76, 7), (88, 19), (88, 67), (77, 78),
              (48, 89), (19, 78), (8, 67), (8, 19)]
    inset = [(22, 10), (74, 10), (85, 21), (85, 65), (75, 75),
             (48, 85), (21, 75), (11, 65), (11, 21)]
    draw.polygon(outline, fill=SHADOW)
    draw.polygon(middle, fill=RIM)
    draw.line(middle[:3], fill=HIGHLIGHT, width=2)
    draw.line([middle[-1], middle[0]], fill=HIGHLIGHT, width=2)
    draw.polygon(inset, fill=SHADOW)

    mask = Image.new("L", picture.size)
    ImageDraw.Draw(mask).polygon(inset, fill=255)
    field = Image.new("RGB", picture.size)
    pixels = []
    for y in range(SIDE):
        for x in range(SIDE):
            glow = round(15 - 33 * (((x - 46) / 58) ** 2 + ((y - 43) / 62) ** 2))
            grain = ((17 * x + 23 * y + x * y) % 7) - 3
            pixels.append(tuple(max(0, min(255, base + glow + grain)) for base in color))
    field.putdata(pixels)
    picture.paste(field, (0, 0), mask)
    return picture


def _sprite(picture, native, source, area):
    x, y, width, height = area
    sprite = native.sprite(source)
    bounds = sprite.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError(f"Empty culture landmark {source}")
    sprite = ImageOps.contain(sprite.crop(bounds), (width, height), Image.Resampling.LANCZOS)
    left = x + (width - sprite.width) // 2
    top = y + height - sprite.height
    shadow = Image.new("RGBA", sprite.size, SHADOW)
    shadow.putalpha(sprite.getchannel("A").point(lambda value: value // 2))
    picture.alpha_composite(shadow, (left + 1, top + 2))
    picture.alpha_composite(sprite, (left, top))


def _pirate_flag(picture):
    draw = ImageDraw.Draw(picture)
    draw.line((81, 11, 81, 52), fill=SHADOW, width=3)
    draw.line((80, 11, 80, 52), fill=HIGHLIGHT, width=1)
    draw.polygon([(79, 12), (43, 14), (48, 28), (43, 43), (79, 40)],
                 fill=(32, 29, 27), outline=RIM, width=1)
    draw.ellipse((53, 17, 69, 30), fill=(242, 228, 188))
    draw.rectangle((57, 27, 65, 34), fill=(242, 228, 188))
    draw.rectangle((56, 22, 59, 25), fill=SHADOW)
    draw.rectangle((63, 22, 66, 25), fill=SHADOW)
    draw.line((51, 32, 72, 39), fill=HIGHLIGHT, width=2)
    draw.line((51, 39, 72, 32), fill=HIGHLIGHT, width=2)


def _decorative(picture):
    """A flowering ornamental urn, in the same inset shield as the landmarks."""
    draw = ImageDraw.Draw(picture)
    draw.line((48, 28, 48, 65), fill=SHADOW, width=6)
    draw.line((47, 28, 47, 65), fill=(171, 189, 87), width=3)
    for points in ([(46, 52), (26, 38), (20, 42), (23, 50), (31, 56)],
                   [(49, 56), (62, 39), (73, 38), (71, 48), (62, 55)]):
        draw.polygon(points, fill=(136, 170, 72), outline=SHADOW, width=2)
    for box in ((38, 12, 57, 30), (49, 21, 66, 39), (37, 31, 54, 46),
                (29, 21, 46, 39)):
        draw.ellipse(box, fill=(224, 172, 65), outline=SHADOW, width=2)
    draw.ellipse((40, 23, 54, 36), fill=(251, 221, 130), outline=RIM, width=2)
    draw.polygon([(27, 61), (69, 61), (66, 68), (61, 70), (55, 76),
                  (56, 80), (61, 83), (35, 83), (40, 80), (41, 76), (35, 70),
                  (30, 68)], fill=(185, 138, 67), outline=SHADOW, width=2)
    draw.line((29, 62, 67, 62), fill=(245, 215, 143), width=3)
    draw.line((39, 68, 43, 76), fill=HIGHLIGHT, width=2)
    draw.line((36, 81, 60, 81), fill=HIGHLIGHT, width=2)


def _functional(picture):
    """A brass gear and a hammer recall the active workshops and services."""
    draw = ImageDraw.Draw(picture)
    teeth = []
    for step in range(32):
        angle = pi * step / 16
        radius = 23 if step % 4 in (1, 2) else 18
        teeth.append((round(39 + radius * cos(angle)), round(52 + radius * sin(angle))))
    draw.polygon(teeth, fill=(209, 157, 73), outline=SHADOW, width=2)
    draw.ellipse((24, 37, 54, 67), outline=HIGHLIGHT, width=2)
    draw.ellipse((31, 44, 47, 60), fill=(42, 63, 65), outline=SHADOW, width=2)
    draw.polygon([(30, 81), (66, 34), (74, 40), (37, 85)],
                 fill=(143, 88, 46), outline=SHADOW, width=2)
    draw.line((34, 80, 68, 36), fill=HIGHLIGHT, width=2)
    draw.polygon([(46, 21), (53, 12), (83, 33), (75, 45), (67, 39), (64, 34)],
                 fill=(178, 184, 176), outline=SHADOW, width=2)
    draw.line((53, 15, 79, 34), fill=(239, 230, 193), width=3)
    draw.line((48, 23, 73, 41), fill=(89, 93, 88), width=2)


def selector_picture(native, marker, size):
    """Render a culture page, a mode, or the main culture index emblem."""
    key = MARKER_ALIASES[marker]
    if key == "DECORATIVE":
        picture = _shield((60, 110, 57))
        _decorative(picture)
    elif key == "FUNCTIONAL":
        picture = _shield((59, 92, 110))
        _functional(picture)
    elif key == "CULTURES":
        picture = _shield((111, 87, 54))
        _sprite(picture, native, 3958, (8, 8, 27, 64))
        _sprite(picture, native, 3405, (30, 22, 57, 51))
        _sprite(picture, native, 3601, (14, 33, 44, 48))
    else:
        sources, color = LANDMARKS[key]
        picture = _shield(color)
        if key == "VENETIAN":
            _sprite(picture, native, sources[1], (57, 8, 32, 71))
            _sprite(picture, native, sources[0], (7, 12, 65, 69))
        else:
            _sprite(picture, native, sources[0], (7, 10, 82, 72))
        if key == "PIRATE":
            _pirate_flag(picture)
    return picture.resize(size, Image.Resampling.LANCZOS).convert("RGB")
