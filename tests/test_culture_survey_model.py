"""Verify depth-preserving Venetian survey assembly on synthetic and local inputs."""

from importlib.util import find_spec
from pathlib import Path
from struct import unpack_from
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from anno1503_overhaul.culture_buildings import compose, quay, survey_model as model
from anno1503_overhaul.culture_buildings.fountain import append_entries, entry_fields
from anno1503_overhaul.culture_buildings.structure_art import StructureArt
from test_culture_housing_native import hosts


class SurveyModelTests(unittest.TestCase):
    def test_signed_depth_opacity_and_long_runs_round_trip(self):
        rows = [[(i, i - 128, i, 3) for i in range(129)], [],
                [(294, 127, 254, 0), (295, -1, 255, 1), (296, 0, 3, 2)]]
        data = model._encode(rows)
        expected = [(x, y, z, color, alpha) for y, row in enumerate(rows)
                    for x, z, color, alpha in row]
        self.assertEqual(list(model._pixels(data, 297, 3)), expected)
        for bad in (data[:-1], data + b"\x00", data[:3], b"\xff"):
            with self.assertRaises(ValueError):
                list(model._pixels(bad, 297, 3))

    def test_invalid_depth_and_corrupt_donors_rejected(self):
        for depth in (-129, 128):
            with self.assertRaises(ValueError):
                model._encode([[(0, depth, 1, 3)]])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Anlagen.addon"
            path.write_bytes(b"ANNO")
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                model.survey_model(path)

    @unittest.skipUnless(find_spec("PIL"), "Pillow is optional for sprite decoding")
    def test_all_rotations_and_zooms_preserve_original_pixels_and_entries(self):
        for food, root in hosts():
            for name in compose.ARCHIVES:
                with self.subTest(food=food, archive=name), TemporaryDirectory() as tmp:
                    source = root / name
                    result = Path(tmp) / name
                    catalogue = append_entries(source, quay.water_entries(source))
                    result.write_bytes(model.append_survey_textures(source, catalogue))
                    del catalogue
                    with StructureArt(source) as before, StructureArt(result) as after:
                        self.assertEqual(set(after._entries) - set(before._entries), set(quay.IDS))
                        for ident, original in before._entries.items():
                            self.assertEqual(after._entries[ident], original)
                        self.assertEqual(before._palettes, after._palettes)
                        fields = entry_fields(after._entries[quay.SURVEY])
                        self.assertEqual(fields[b"HEAD"][:2], bytes((4, 4)))
                        self.assertEqual(fields[b"PRODTYPE"], b"ZIERDE\0")
                        tables = [block for tag, block in model._static(fields) if tag == b"TEXTURES"]
                        self.assertEqual(len(tables), 3)
                        for zoom, table in enumerate(tables):
                            start, stop = before._textures[zoom]
                            first, end = after._textures[zoom]
                            count, = unpack_from("<I", before._archive, start - 4)
                            self.assertEqual(unpack_from("<I", after._archive, first - 4), (count + 4,))
                            cursor = stop - start
                            self.assertTrue(memoryview(before._archive)[start:stop] ==
                                            memoryview(after._archive)[first:first + cursor])
                            images = set()
                            for turn in range(4):
                                record = model._FRAME.unpack_from(table, 8 + turn * model._FRAME.size)
                                self.assertEqual(record[7], cursor)
                                cursor += record[8]
                                image = after.sprite(quay.SURVEY, rotation=turn, zoom=zoom)
                                self.assertTrue(300 <= image.width << zoom <= 360)
                                self.assertTrue(210 <= image.height << zoom <= 280)
                                images.add(image.tobytes())
                            self.assertEqual(first + cursor, end)
                            self.assertEqual(len(images), 4)


if __name__ == "__main__":
    unittest.main()
