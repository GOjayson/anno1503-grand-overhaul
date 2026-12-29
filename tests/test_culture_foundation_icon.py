"""The foundation has its own button and leaves both warehouse icons unchanged."""

from importlib.util import find_spec
from itertools import product
from pathlib import Path
from struct import pack
import sys
import unittest
from unittest.mock import Mock, call

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(find_spec("PIL"), "Pillow is optional for thumbnail composition")
class FoundationIconTests(unittest.TestCase):
    def test_survey_does_not_consume_or_replace_the_shared_warehouse_sprite(self):
        from PIL import Image
        from anno1503_overhaul.culture_buildings import building_icons, menu, quay

        venice = quay.water_categories()[0]
        sources = {b.ident: (b.art_source, False) for b in (*venice.functional, *venice.buildings)
                   if b.art_source == quay.SITE}
        self.assertIn(quay.SURVEY, sources)
        warehouses = set(sources) - {quay.SURVEY}
        self.assertEqual(len(warehouses), 2)
        palette = building_icons.indexed_palette(product(range(0, 256, 51), repeat=3))
        formats = menu.formats
        for w, h in ((39, 39), (39, 40), (40, 39), (50, 50)):
            with self.subTest(size=(w, h)):
                native = Mock()
                native.sprite.return_value = Image.new("RGBA", (86, 111), "#977733")
                painter = building_icons.BuildingIcons(native, sources)
                head = formats._chunk("HEAD", pack("<HHHH", w, h, 9, 8))
                body = formats._chunk("BODY", formats._encode(w, h, bytes([13]) * (w * h)))
                frame = formats._chunk("TEXTURE", pack("<II", 0, 90) + head + body)

                def paint(ident, state):
                    # Use the same badge to ensure the actual pictures differ.
                    return painter.paint(frame, ident, state, lambda _: palette, badge="brick")

                survey = [paint(quay.SURVEY, state) for state in range(3)]
                models = ((3974, 0), (3988, 1), (3981, 0), (3982, 0), (3982, 1),
                          (3977, 0), (3977, 1), (3983, 0))
                self.assertCountEqual(native.sprite.call_args_list,
                                      [call(model, rotation=turn) for model, turn in models])
                native.sprite.reset_mock()
                self.assertEqual(len(set(survey)), 3)
                for state, icon in enumerate(survey):
                    original, decorative = (paint(ident, state) for ident in sorted(warehouses))
                    self.assertEqual(original, decorative)
                    self.assertNotEqual(original, icon)
                    self.assertEqual(paint(quay.SURVEY, state), icon)
                    self.assertEqual(icon[16:24 + len(head)], frame[16:24 + len(head)])
                    width, height, pixels = formats._decode(icon, additional_sizes=((39, 40),))
                    self.assertEqual((width, height), (w, h))
                    self.assertNotIn(-1, pixels)
                native.sprite.assert_called_once_with(quay.SITE)


if __name__ == "__main__":
    unittest.main()
