"""Render native building sprites into the existing menu button frames."""

from functools import cached_property, lru_cache
from struct import unpack_from

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from . import menu
from .quay import CORNER_TOOLS, L_ALTERNATE, L_CLOCKWISE, PLAN_SIZES, SURVEY
from .selector_art import MARKER_ALIASES, badged, selector_picture
from .structure_art import StructureArt


ADDITIONAL_SIZES = ((39, 40),)


def _foundation_sprite(native):
    """Show the finished quay using the game's own stone, stairs and mooring pieces."""
    from .survey_model import SURVEY_LAYOUT
    # Native zoom-zero tiles are spaced by 42 × 21 pixels. Anchor the top
    # diamond, allowing for cropped poles and projecting steps at the edges.
    anchors = {(3982, 0): (43, 6), (3977, 0): (43, 7), (3977, 1): (79, 0)}
    models = {}
    scene = Image.new("RGBA", (336, 252))
    for row, tiles in enumerate(SURVEY_LAYOUT):
        for column, key in enumerate(tiles):
            if key not in models:
                models[key] = native.sprite(key[0], rotation=key[1])
            dx, dy = anchors.get(key, (43, 0))
            scene.alpha_composite(models[key], (168 + 42 * (column - row) - dx,
                                                21 * (column + row) - dy))
    return scene


def _backdrop(width, height):
    """A subdued, textured green behind the sprite keeps fine details visible."""
    image = Image.new("RGBA", (width, height))
    pixels = []
    for y in range(height):
        for x in range(width):
            distance = ((x - width * 0.49) / width) ** 2 + ((y - height * 0.47) / height) ** 2
            grain = ((17 * x + 31 * y + 13 * x * y) % 11) - 5
            light = round(23 * max(0, 1 - 2.5 * distance)) + grain
            pixels.append((61 + light, 66 + light, 50 + light, 255))
    image.putdata(pixels)
    return image


def _compose(sprite, size, aristocrat):
    width, height = size
    picture = _backdrop(width, height)
    bounds = sprite.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError("Culture building sprite has no visible pixels")
    sprite = sprite.crop(bounds)
    sprite = ImageOps.contain(sprite, (width - 4, height - 4), Image.Resampling.LANCZOS)
    x = (width - sprite.width) // 2
    y = (height - sprite.height) // 2
    alpha = sprite.getchannel("A")
    shadow = Image.new("RGBA", sprite.size, (30, 24, 18))
    shadow.putalpha(alpha.filter(ImageFilter.GaussianBlur(0.8)).point(lambda value: value // 3))
    picture.alpha_composite(shadow, (x + 1, y + 1))
    picture.alpha_composite(sprite, (x, y))
    if aristocrat:
        # The gilded corner identifies the separately gated housing option.
        draw = ImageDraw.Draw(picture)
        x = width - 6
        draw.polygon([(x, 1), (x + 4, 5), (x, 9), (x - 4, 5)], fill=(57, 39, 24))
        draw.polygon([(x, 2), (x + 3, 5), (x, 8), (x - 3, 5)], fill=(226, 172, 66))
        draw.point((x, 4), fill=(255, 233, 157))
    return picture.convert("RGB")


class BuildingIcons:
    """Share one native sprite lookup across all three UI texture atlases."""

    def __init__(self, native: StructureArt, sources: dict[int, tuple[int, bool]]):
        self.native = native
        self.sources = sources
        self.render = lru_cache(maxsize=None)(self._render)
        self.render_marker = lru_cache(maxsize=None)(self._render_marker)
        self.render_block = lru_cache(maxsize=None)(self._render_block)

    def _render(self, source, width, height, aristocrat, badge=""):
        return badged(_compose(self.native.sprite(source), (width, height), aristocrat), badge)

    def _render_marker(self, marker, width, height, badge=""):
        return badged(selector_picture(self.native, marker, (width, height)), badge)

    def _render_block(self, ident, width, height, badge):
        from .block_models import block_sprite
        sprite = ImageEnhance.Brightness(block_sprite(self.native, ident)).enhance(1.35)
        picture = _compose(sprite, (width, height), False)
        return badged(picture.filter(ImageFilter.UnsharpMask(1, 120, 3)), badge)

    @cached_property
    def _foundation(self):
        # Keep the fine masonry legible against the dark green inset at 33 px.
        return ImageEnhance.Brightness(_foundation_sprite(self.native)).enhance(1.35)

    def _render_foundation(self, width, height, badge):
        picture = _compose(self._foundation, (width, height), False)
        return badged(picture.filter(ImageFilter.UnsharpMask(1, 120, 3)), badge)

    @staticmethod
    def supports_marker(marker):
        return marker == "QUAY" or marker in MARKER_ALIASES

    def paint_marker(self, frame, marker, state, palettes, *, badge=""):
        if marker == "QUAY":
            return self._paint(frame, marker, state, palettes,
                               lambda w, h: self._render_foundation(w, h, "brick"))
        key = MARKER_ALIASES[marker]
        return self._paint(frame, key, state, palettes,
                           lambda width, height: self.render_marker(key, width, height, badge))

    def paint(self, frame, ident, state, palettes, *, badge=""):
        source, aristocrat = self.sources[ident]
        if ident in PLAN_SIZES and ident != SURVEY:
            return self._paint(frame, ident, state, palettes,
                               lambda w, h: self.render_block(ident, w, h, badge))
        # The unmodified donor has no survey model. Compose its miniature
        # from the original stone pieces before the shared sprite cache.
        if ident in (SURVEY, *CORNER_TOOLS, L_CLOCKWISE, L_ALTERNATE):
            return self._paint(frame, ident, state, palettes,
                               lambda w, h: self._render_foundation(w, h, badge))
        return self._paint(frame, ident, state, palettes,
                           lambda width, height: self.render(source, width, height, aristocrat, badge))

    @staticmethod
    def _paint(frame, ident, state, palettes, render):
        formats = menu.formats
        width, height, source_pixels = formats._decode(frame, additional_sizes=ADDITIONAL_SIZES)
        if -1 in source_pixels:
            raise ValueError(f"Unsupported culture thumbnail frame for {ident}")
        palette_id = next(unpack_from("<H", frame, start + 20)[0]
                          for tag, start, _ in formats._chunks(frame, 24) if tag == "HEAD")

        border = (4 if width == 50 else 3) if state == 1 else 2
        # All three states reserve the same interior, so the image never jumps.
        inset = 4 if width == 50 else 3
        inner_width, inner_height = width - 2 * inset, height - 2 * inset
        rendered = render(inner_width, inner_height)
        if state == 2:
            rendered = ImageEnhance.Brightness(ImageOps.grayscale(rendered)).enhance(0.75).convert("RGB")
        indexed = rendered.quantize(palette=palettes(palette_id), dither=Image.Dither.NONE)

        pixels = bytearray(source_pixels)
        backdrop = indexed.getpixel((0, 0))
        for y in range(border, height - border):
            start = y * width + border
            pixels[start:start + width - 2 * border] = bytes([backdrop]) * (width - 2 * border)
        rows = indexed.tobytes()
        for y in range(inner_height):
            start = (y + inset) * width + inset
            pixels[start:start + inner_width] = rows[y * inner_width:(y + 1) * inner_width]
        return formats._replace_body(frame, list(pixels), additional_sizes=ADDITIONAL_SIZES)


def indexed_palette(colors):
    palette = Image.new("P", (1, 1))
    palette.putpalette([value for color in colors for value in color])
    return palette
