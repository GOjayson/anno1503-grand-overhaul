"""Verify three-drink atlas composition against both Culture menu modes."""
from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import alcohol_culture_art as combined, alcohol_resources, food_artwork as art
from anno1503_overhaul.culture_buildings import culture_menu, full_cultures, menu, reviewed
from anno1503_overhaul.vanilla import LOCALES


class AtlasPolicy(unittest.TestCase):
    def test_exact_inventory_and_six_language_templates(self):
        names = {path.with_suffix(ext).as_posix() for path, _ in menu.atlas_paths(("Nl",))
                 for ext in (".inc", ".tex")}
        self.assertEqual(combined.OUTPUT_SHA256.keys(), names)
        self.assertEqual(combined.OUTPUT_SIZES.keys(), names)
        for locale in LOCALES:
            self.assertEqual(combined._TEMPLATES[f"Languages/{locale}/ToolGfx/fenster.inc"],
                             "Languages/Nl/ToolGfx/fenster.inc")
        for name in names:
            self.assertNotEqual(reviewed.file_policy(True)[name]["after_sha256"],
                                combined.OUTPUT_SHA256[name])

    def test_reject_unknown_pairs_before_reading_any_frames(self):
        with patch.object(alcohol_resources, "sprites") as render:
            for name in ("ToolGfx/fenster.inc", "Languages/Nl/ToolGfx/fenster.inc",
                         "Languages/Other/ToolGfx/fenster.inc", "ToolGfx/fenster.tex", None):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    combined.sprites(name, b"wrong", b"wrong")
            render.assert_not_called()


@unittest.skipUnless(os.environ.get("ANNO_ALCOHOL_CULTURE_ART"),
                     "Set ANNO_ALCOHOL_CULTURE_ART to the reviewed Food + Culture copy.")
class CombinedMenuArt(unittest.TestCase):
    def test_every_culture_and_food_link_resolves_to_the_same_sprite(self):
        root = Path(os.environ["ANNO_ALCOHOL_CULTURE_ART"])
        selector = culture_menu._selector(full_cultures.categories())
        for atlas, _ in menu.atlas_paths(("Nl",)):
            with self.subTest(atlas=atlas):
                index = atlas.with_suffix(".inc")
                old_index, old_tex = (root / index).read_bytes(), (root / atlas).read_bytes()
                new_index, new_tex = combined.sprites(index.as_posix(), old_index, old_tex)
                for path, data in ((index, new_index), (atlas, new_tex)):
                    self.assertEqual(sha256(data).hexdigest(), combined.OUTPUT_SHA256[path.as_posix()])
                old, new = dict(art._access(old_index)), dict(art._access(new_index))
                before, after = art._frames(old_tex), art._frames(new_tex)
                self.assertEqual(old.keys(), new.keys())
                self.assertEqual(len(after), len(before) + 4)

                def preserved(group, offset):
                    previous, current = old[group] + offset, new[group] + offset
                    self.assertEqual(art._identify(after[current], previous), before[previous])

                # Classic and Add-On links, then each cell's three states on
                # every decorative, functional and navigation page.
                for grid in menu.ORNAMENT_GRIDS:
                    for state in range(3):
                        preserved(grid.art, grid.link_slot * 3 + state)
                for grid in selector.grids:
                    self.assertEqual(new[grid.art], old[grid.art] + 4)
                    for i in range(len(grid.cells) * 3):
                        preserved(grid.art, i)
                for key in (art.SUMMARY_ACCESS, art.SUMMARY_GREY_ACCESS):
                    preserved(key, 0)
                for key in ("WARENICONS_BEDARF", "WARENICONS_BEDARF_GREY"):
                    for i in range(15):
                        if i != 3:
                            preserved(key, i)
                    drinks = [tuple(art._decode(after[new[key]+i])[2]) for i in (3, 15, 16)]
                    self.assertEqual(len(set(drinks)), 3)

                # Reject reapplication and one-byte mutations independently.
                with self.assertRaises(ValueError):
                    combined.sprites(index.as_posix(), new_index, new_tex)
                with self.assertRaises(ValueError):
                    combined.sprites(index.as_posix(), old_index, old_tex[:-1] + bytes([old_tex[-1] ^ 1]))
