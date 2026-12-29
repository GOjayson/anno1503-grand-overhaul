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
    **{key: key for key in ("BACK", "PREV", "NEXT", "HOME", "SHOP", "AREA", "PORT", "CIVIC", "ROADS")},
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


def _direction(key):
    """The hooked return arrow stays distinct from a page turn at 33px."""
    picture = _shield((52, 94, 84) if key == "BACK" else (51, 74, 108))
    draw = ImageDraw.Draw(picture)
    if key == "BACK":
        outline = [(17, 36), (43, 14), (43, 28), (61, 28), (73, 34), (79, 45),
                   (79, 66), (64, 66), (64, 49), (59, 43), (43, 43), (43, 58)]
        draw.polygon(outline, fill=HIGHLIGHT, outline=SHADOW, width=2)
        draw.line(outline[:5], fill=(253, 232, 173), width=2)
    else:
        for x in (20, 42):
            points = [(x, 23), (x + 14, 23), (x + 36, 47), (x + 14, 71),
                      (x, 71), (x + 20, 47)]
            if key == "PREV":
                points = [(96 - a, b) for a, b in points]
            draw.polygon(points, fill=HIGHLIGHT, outline=SHADOW, width=2)
            draw.line(points[:3], fill=(253, 232, 173), width=2)
    return picture


def _shop():
    picture = _shield((83, 69, 48))
    draw = ImageDraw.Draw(picture)
    for x in (22, 68):
        draw.rectangle((x, 36, x + 5, 68), fill=RIM, outline=SHADOW)
    draw.rectangle((20, 57, 75, 70), fill=(163, 106, 52), outline=SHADOW, width=2)
    draw.rectangle((18, 54, 77, 59), fill=HIGHLIGHT, outline=SHADOW)
    for i in range(6):
        x = 18 + 10 * i
        fill = (201, 72, 51) if not i % 2 else (246, 224, 172)
        draw.polygon([(24 + i * 8, 21), (32 + i * 8, 21), (x + 10, 39),
                      (x + 10, 45), (x + 5, 48), (x, 45), (x, 39)], fill=fill, outline=SHADOW)
    return picture


def selector_picture(native, marker, size):
    """Render a culture page, a mode, or the main culture index emblem."""
    key = MARKER_ALIASES[marker]
    if key in ("BACK", "PREV", "NEXT"):
        picture = _direction(key)
    elif key == "HOME":
        picture = _shield((73, 94, 71))
        _sprite(picture, native, 3953, (34, 11, 48, 57))
        _sprite(picture, native, 3952, (12, 27, 44, 49))
    elif key == "SHOP":
        picture = _shop()
    elif key == "CIVIC":
        picture = _shield((125, 68, 46))
        _sprite(picture, native, 3973, (20, 10, 58, 65))
    elif key == "ROADS":
        picture = _shield((42, 87, 100))
        _sprite(picture, native, 3991, (10, 10, 75, 66))
    elif key == "AREA":
        picture = _shield((125, 68, 46))
        _sprite(picture, native, 3969, (26, 10, 59, 63))
        _sprite(picture, native, 3971, (12, 41, 38, 36))
    elif key == "PORT":
        picture = _shield((28, 87, 116))
        _sprite(picture, native, 3989, (11, 12, 74, 65))
        _sprite(picture, native, 3982, (10, 43, 26, 33))
    elif key == "DECORATIVE":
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


# Nine-pixel silhouettes remain legible on a 39-pixel button. The profession
# mark is independent of the localized name, and survives the disabled tint.
_GLYPHS = {
    "random": ("111111111", "100000001", "101000101", "100000001", "100010001",
               "100000001", "101000101", "100000001", "111111111"),
    "elbow_x": ("111111111", "111111111", "111111111", "000000111", "000000111",
                "000000111", "000000111", "000000111", "000000111"),
    "elbow_y": ("111000000", "111000000", "111000000", "111000000", "111000000",
                "111000000", "111111111", "111111111", "111111111"),
    "raised": ("001111100", "011111110", "110000011", "110000011", "100010001",
               "100111001", "101111101", "000000000", "110011011"),
    "low": ("000000000", "100010001", "111111111", "111111111", "110000011",
            "110000011", "000000000", "011100011", "110011110"),
    "anchor": ("000111000", "000101000", "000111000", "011111110", "000010000",
               "110010011", "100010001", "011111110", "000111000"),
    "cup": ("111111000", "111111110", "100001011", "100001011", "100001011",
            "100001110", "100001000", "111111000"),
    "add": ("000111000", "000111000", "000111000", "111111111", "111111111", "111111111",
            "000111000", "000111000", "000111000"),
    "waves": ("011100011", "111111111", "100011100", "000000000",
              "011100011", "111111111", "100011100"),
    "remove": ("110000011", "111000111", "011101110", "001111100", "000111000", "001111100",
               "011101110", "111000111", "110000011"),
    "II": ("1111111", "0110110", "0110110", "0110110", "0110110", "0110110", "1111111"),
    "III": ("111111111", "110011011", "110011011", "110011011", "110011011", "110011011", "111111111"),
    "A": ("0011100", "0110110", "1100011", "1100011", "1111111", "1100011", "1100011"),
    "B": ("1111110", "1100011", "1100011", "1111110", "1100011", "1100011", "1111110"),
    "basket": ("000111000", "001000100", "010000010", "111111111", "011111110", "010101010",
               "011111110", "001111100"),
    "cloth":  ("011111110", "110000011", "110111111", "110000011", "110111111", "110000011",
               "011111110", "001010100"),
    "gem":    ("001111100", "010010010", "100101001", "111111111", "010101010", "001010100",
               "000111000", "000010000"),
    "spice":  ("000011000", "000001000", "000111110", "001111110", "001111110", "001111100",
               "011110000", "111000000"),
    "oil":    ("000010000", "000111000", "000111000", "001111100", "011111110", "010111110",
               "010011110", "011111110", "001111100"),
    "coat":   ("001000100", "011101110", "111111111", "111111111", "101111101", "001111100",
               "001111100", "001111100"),
    "shoe":   ("000001110", "000001110", "000001110", "000011110", "001111110", "111111110",
               "111111110", "111100110"),
    "sword":  ("000000011", "000000111", "000001110", "000011100", "010111000", "001110000",
               "001100000", "010010000", "100000000"),
    "bow":    ("001100000", "010111000", "010001100", "010000110", "010000010", "010000110",
               "010001100", "010111000", "001100000"),
    "brick":  ("111101111", "111101111", "000000000", "101111101", "101111101", "000000000",
               "111101111", "111101111"),
    "iron":   ("000111110", "001111101", "011111011", "100000111", "111110111", "111110110",
               "111110100", "111111000"),
}


def badged(picture, badge):
    """Paint a job, fixed appearance or page number inside the native border."""
    if not badge:
        return picture
    width, height = picture.size
    if "/" in badge or (len(badge) == 3 and badge[1] == "X"):
        from .culture_menu import MARKER_FONT
        length = len(badge) * 4 + 3
        left, top = (width - length) // 2, height - 10
        draw = ImageDraw.Draw(picture)
        draw.rounded_rectangle((left, top, left + length - 1, top + 8), 2, SHADOW, RIM)
        for i, char in enumerate(badge):
            for y, row in enumerate(MARKER_FONT[char]):
                for x in range(3):
                    if row & (4 >> x):
                        draw.point((left + 2 + i * 4 + x, top + y + 2), fill=(255, 242, 195))
        return picture
    glyph = _GLYPHS[badge]
    stamp = Image.new("RGB", (13, 13), SHADOW)
    draw = ImageDraw.Draw(stamp)
    background = {"remove": (164, 34, 20), "add": (26, 105, 47), "anchor": (12, 73, 118),
                  "elbow_x": (26, 105, 47), "elbow_y": (26, 105, 47),
                  "raised": (38, 88, 125), "low": (126, 67, 33),
                  "waves": (19, 84, 146)}.get(badge, (49, 39, 28))
    draw.rounded_rectangle((0, 0, 12, 12), 2, fill=background, outline=RIM)
    color = {"gem": (118, 228, 250), "spice": (255, 128, 88), "oil": (251, 195, 79),
             "coat": (169, 214, 254), "brick": (247, 137, 83)}.get(badge, (255, 239, 184))
    x0, y0 = (13 - len(glyph[0])) // 2, (13 - len(glyph)) // 2
    for y, row in enumerate(glyph):
        for x, bit in enumerate(row):
            if bit == "1":
                draw.point((x0 + x, y0 + y), fill=color)
    if width >= 40:
        stamp = stamp.resize((16, 16), Image.Resampling.NEAREST)
    picture.paste(stamp, (width - stamp.width, height - stamp.height))
    return picture
