"""Check the house panel's fourth goods row on both native skins."""

from importlib.util import find_spec
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import alcohol_resources as resources, food_artwork as art
from anno1503_overhaul.culture_buildings import culture_menu, full_cultures, menu
from anno1503_overhaul.vanilla import installed_locales

FOOD = Path(os.environ.get("ANNO_ALCOHOL_FOOD", ROOT / ".local/game-copies/Food 0.6 Development"))


class HousePlate(unittest.TestCase):
    def check_layout(self, before, after, low):
        size = (191, 366) if low else (244, 469)
        width, _, original = art._decode(before, additional_sizes=(size,))
        _, _, result = art._decode(after, additional_sizes=(size,))
        self.assertEqual(art._parts(before)["HEAD"], art._parts(after)["HEAD"])
        # Plate-local bounds inclusive of the tip, horizontal line and shadow.
        pitch = 42 if low else 54
        regions = ((94, 267, 101, 269), (31, 269, 164, 278)) if low else (
            (120, 343, 129, 345), (40, 345, 209, 356))
        untouched = set(range(len(original)))
        for left, top, right, bottom in regions:
            for y in range(top, bottom):
                start, stop = y * width + left, y * width + right
                dest = pitch * width
                self.assertEqual(result[start+dest:stop+dest], original[start:stop])
                self.assertEqual(result[start:stop], original[start+dest:stop+dest])
                untouched.difference_update(range(start, stop), range(start+dest, stop+dest))
        self.assertTrue(all(original[i] == result[i] for i in untouched))
        self.assertNotEqual(original, result)

    def test_move_only_divider_once_at_each_native_size(self):
        for width, height, line, icon in ((244, 469, 347, 50), (191, 366, 271, 39)):
            with self.subTest(width=width):
                pixels = [i % 251 for i in range(width * height)]
                center = line * width + width // 2
                pixels[center-5:center+4] = [139] * 9
                head = art._chunk("HEAD", struct.pack("<4H", width, height, 34, 8))
                body = art._chunk("BODY", art._encode(width, height, pixels))
                frame = art._chunk("TEXTURE", bytes(8) + head + body)
                moved = resources._house_plate(frame, icon)
                self.check_layout(frame, moved, icon == 39)
                with self.assertRaises(ValueError):
                    resources._house_plate(moved, icon)
                with self.assertRaises(ValueError):
                    resources._house_plate(frame, 50 if icon == 39 else 39)

    def check_atlases(self, read):
        for path, _ in menu.atlas_paths(installed_locales(FOOD)):
            with self.subTest(atlas=path):
                index = read(path.with_suffix(".inc"))
                texture = read(path)
                new_index, new_texture = resources.sprites(index, texture)
                old_access, new_access = dict(art._access(index)), dict(art._access(new_index))
                before, after = art._frames(texture), art._frames(new_texture)
                name = "WOHNHAUS_PLATTE"
                self.check_layout(before[old_access[name]], after[new_access[name]], path.stem == "fenster8")

    @unittest.skipUnless((FOOD / "ToolGfx/fenster8.tex").is_file(), "Requires a Food 0.6 fixture")
    def test_food_and_localized_template(self):
        self.check_atlases(lambda path: (FOOD / path).read_bytes())

    @unittest.skipUnless((FOOD / "Anlagen.addon").is_file() and find_spec("PIL"),
                         "Requires a Food 0.6 fixture and Pillow for Culture menus")
    def test_culture_and_localized_template(self):
        atlases = culture_menu.plan_building_icons(FOOD, full_cultures.categories())
        self.check_atlases(atlases.__getitem__)
