"""Selector icons retain native frame dimensions and state-specific borders."""

from importlib.util import find_spec
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(find_spec("PIL"), "Pillow is optional for thumbnail composition")
class SelectorArtTests(unittest.TestCase):
    def test_landmarks_and_mode_badges_are_distinct_and_use_native_sprites(self):
        from PIL import Image, ImageDraw
        from anno1503_overhaul.culture_buildings import building_icons, selector_art

        class FakeArt:
            def __init__(self):
                self.sources = []

            def sprite(self, source):
                self.sources.append(source)
                sprite = Image.new("RGBA", (20, 20))
                draw = ImageDraw.Draw(sprite)
                draw.rectangle((4, 4, 16, 16), fill=(source % 255, 170, 127))
                return sprite

        native = FakeArt()
        painter = building_icons.BuildingIcons(native, {})
        markers = ("CULTURES", "DECORATIVE", "FUNCTIONAL", *selector_art.LANDMARKS)
        images = set()
        for marker in markers:
            with self.subTest(marker=marker):
                self.assertTrue(painter.supports_marker(marker))
                image = painter.render_marker(marker, 33, 34)
                self.assertEqual(image.size, (33, 34))
                images.add(image.tobytes())
        self.assertEqual(len(images), len(markers))
        self.assertTrue(painter.supports_marker("DEC"))
        self.assertTrue(painter.supports_marker("FUN"))
        self.assertTrue(all(painter.supports_marker(key[:3]) for key in selector_art.LANDMARKS))
        self.assertFalse(painter.supports_marker("<"))
        self.assertFalse(painter.supports_marker(">"))
        self.assertFalse(painter.supports_marker(""))
        self.assertTrue({source for sources, _ in selector_art.LANDMARKS.values() for source in sources}
                        .issubset(native.sources))

    def test_marker_triplets_preserve_metadata_and_asymmetric_native_frames(self):
        from anno1503_overhaul.culture_buildings import building_icons, menu

        formats = menu.formats
        painter = building_icons.BuildingIcons(None, {})
        palette = building_icons.indexed_palette([(n, n, n) for n in range(256)])
        for width, height in ((39, 39), (39, 40), (40, 39), (50, 50)):
            with self.subTest(size=(width, height)):
                states = []
                for state in range(3):
                    border = (4 if width == 50 else 3) if state == 1 else 2
                    old = bytes(
                        13 if min(x, y, width - x - 1, height - y - 1) < border else 55
                        for y in range(height) for x in range(width)
                    )
                    head = formats._chunk("HEAD", struct.pack("<HHHH", width, height, 9, 8))
                    prefix = struct.pack("<II", 0, 90 + state)
                    body = formats._chunk("BODY", formats._encode(width, height, old))
                    frame = formats._chunk("TEXTURE", prefix + head + body)
                    updated = painter.paint_marker(frame, "DEC", state, lambda _: palette)
                    self.assertEqual(updated[16:24 + len(head)], prefix + head)
                    w, h, pixels = formats._decode(updated, additional_sizes=((39, 40),))
                    self.assertEqual((w, h), (width, height))
                    self.assertNotIn(-1, pixels)
                    self.assertTrue(all(pixels[i] == 13 for i, value in enumerate(old) if value == 13))
                    self.assertNotEqual(list(old), pixels)
                    self.assertEqual(updated, painter.paint_marker(frame, "DECORATIVE", state, lambda _: palette))
                    self.assertNotEqual(updated, painter.paint_marker(frame, "FUNCTIONAL", state, lambda _: palette))
                    states.append(bytes(pixels))
                self.assertEqual(len(set(states)), 3)


if __name__ == "__main__":
    unittest.main()
