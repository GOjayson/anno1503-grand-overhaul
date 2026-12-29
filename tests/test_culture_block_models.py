"""Verify Venetian block footprint masks, four rotations and texture offsets."""

from importlib.util import find_spec
import os
from pathlib import Path
from struct import pack, unpack_from
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import block_models as blocks, compose, quay, survey_model as model
from anno1503_overhaul.culture_buildings.fountain import _entry_id, append_entries, entry_fields
from anno1503_overhaul.culture_buildings.structure_art import StructureArt


class BlockProjection(unittest.TestCase):
    def test_tile_centres_rotate_around_the_whole_footprint(self):
        def tile(ident, turn, zoom):
            # Only centre pixels carry a unique index and full opacity.
            return [(0, 0, 0, ident, 3), (-42, 0, 0, 1, 0), (41, 0, 0, 1, 0),
                    (0, -21, 0, 1, 0), (0, 90, 0, 1, 0)]

        for w, h in ((2, 2), (2, 4), (4, 4), (4, 8), (8, 8)):
            layout = [[(2 + y*w + x, 0) for x in range(w)] for y in range(h)]
            expected = {ident: (42*(x-y-(w-h)//2), 21*(x+y+1-(w+h)//2))
                        for y, row in enumerate(layout) for x, (ident, _) in enumerate(row)}
            if w != h:
                expected = {i: (2*y, -x//2) for i, (x, y) in expected.items()}
            for turn in range(4):
                record, data = model._frame(tile, turn, 0, 0, layout)
                width, height, _, _, _, cx, cy, *_ = model._FRAME.unpack(record)
                pixels = model._pixels(data, width, height)
                actual = {index: (x-cx, y-cy, depth) for x, y, depth, index, alpha in pixels if alpha == 3}
                self.assertEqual(actual, {i: (x, y, -16*(y//21)) for i, (x, y) in expected.items()})
                expected = {i: (-2*y, x//2) for i, (x, y) in expected.items()}

    def test_narrow_plan_centres_and_depth_stay_half_a_tile_from_the_pivot(self):
        layout = [[(2, 0)], [(3, 0)]]
        for zoom in range(3):
            for turn, (dx, dy) in enumerate(((21, 21), (-21, 21), (-21, -21), (21, -21))):
                def tile(ident, facing, z):
                    self.assertEqual(facing, (turn - 1) % 4)
                    return [(0, 0, 0, ident, 3), (-42 >> z, 0, 0, 1, 0), (41 >> z, 0, 0, 1, 0),
                            (0, -21 >> z, 0, 1, 0), (0, 90 >> z, 0, 1, 0)]

                record, data = model._frame(tile, turn, zoom, 0, layout)
                w, h, _, _, _, cx, cy, *_ = model._FRAME.unpack(record)
                centres = {i: (x-cx, y-cy, depth) for x, y, depth, i, a in model._pixels(data, w, h)
                           if a == 3}
                self.assertEqual(centres, {2: (-dx >> zoom, -dy >> (zoom+1), 8 * (dy//21)),
                                           3: (dx >> zoom, dy >> (zoom+1), -8 * (dy//21))})

    def test_long_quay_axis_and_pier_facings_match_the_footprint_at_each_zoom(self):
        layout = [[(2 + 4*y + x, x) for x in range(4)] for y in range(8)]
        for zoom in range(3):
            for turn, (dx, dy) in enumerate(((42, 21), (-42, 21), (-42, -21), (42, -21))):
                def tile(ident, facing, z):
                    self.assertEqual(facing, ((ident - 2) % 4 + turn - 1) % 4)
                    return [(0, 0, 0, ident, 3), (-42 >> z, 0, 0, 1, 0), (41 >> z, 0, 0, 1, 0),
                            (0, -21 >> z, 0, 1, 0), (0, 90 >> z, 0, 1, 0)]

                record, data = model._frame(tile, turn, zoom, 0, layout)
                w, h, *_ = model._FRAME.unpack(record)
                centres = {index: (x, y) for x, y, _, index, opacity in model._pixels(data, w, h)
                           if opacity == 3}
                # Four map-Y steps stay pixel-exact through the two zoom reductions.
                x, y = centres[2]
                self.assertEqual(centres[18], (x + (4*dx >> zoom), y + (4*dy >> zoom)))

    def test_bad_layout_does_not_read_sprites(self):
        for layout in [(), (((1, 0),),), (((1, 0), (2, 1)), ((1, 0),))]:
            with self.assertRaisesRegex(ValueError, "dimensions"):
                model._frame(self.fail, 0, 0, 0, layout)


@unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK") and find_spec("PIL"),
                     "Provide the stock Culture source root and Pillow.")
class LicensedBlockModels(unittest.TestCase):
    def test_masks_and_sprite_streams_on_all_stock_archives(self):
        root = Path(os.environ["ANNO_CULTURE_STOCK"])
        for name in compose.ARCHIVES:
            with self.subTest(archive=name), TemporaryDirectory() as tmp:
                source, result = root / name, Path(tmp) / name
                plans = blocks.block_entries(source)
                self.assertEqual(tuple(map(_entry_id, plans)), (1480, 1481, 1487, 1488, 1489))
                marker, *unchanged = blocks.block_entries(source, trim=True)
                self.assertEqual(tuple(unchanged), plans)
                self.assertEqual(_entry_id(marker), quay.TRIM)
                cursor = entry_fields(marker)
                trim, draw, canal, *unchanged = blocks.block_entries(source, canals=True)
                self.assertEqual((trim, *unchanged), (marker, *plans))
                self.assertEqual((_entry_id(draw), _entry_id(canal)), (1492, 1493))
                self.assertEqual(entry_fields(draw), cursor)
                self.assertEqual(entry_fields(canal), cursor)
                self.assertEqual(cursor[b"HEAD"][:12], bytes((1, 1)) + bytes(10))
                self.assertEqual(cursor[b"OWNMASK"], bytes(12))
                for kind in (b"WALKMASK", b"SHOTMASK"):
                    self.assertEqual(cursor[kind], pack("<I", 7) * 3)
                for kind in (b"PRODTYPE", b"FORSCHTYPE", b"INFRAMIN"):
                    self.assertEqual(cursor[kind], entry_fields(plans[2])[kind])
                self.assertEqual(cursor[b"HEAD"][28:30], pack("<H", 0x4087))
                for plan, (w, h) in zip(plans, ((2, 2), (4, 8), (1, 2), (2, 4), (8, 8)), strict=True):
                    fields = entry_fields(plan)
                    self.assertEqual(fields[b"PRODTYPE"], b"ZIERDE\0")
                    self.assertEqual(fields[b"FORSCHTYPE"], b"STEIN_BRUECKE\0")
                    self.assertEqual(fields[b"HEAD"][:12], bytes((w, h)) + bytes(10))
                    self.assertEqual(fields[b"HEAD"][28:30], pack("<H", 0x4087))
                    self.assertEqual(fields[b"OWNMASK"], bytes(h * 12))
                    for kind in (b"WALKMASK", b"SHOTMASK"):
                        self.assertEqual(fields[kind], pack("<I", (1 << (3*w)) - 1) * (3*h))
                catalogue = append_entries(source, (*quay.water_entries(source), *plans))
                result.write_bytes(model.append_survey_textures(source, catalogue))
                del catalogue
                with StructureArt(source) as before, StructureArt(result) as after:
                    self.assertEqual(before._palettes, after._palettes)
                    for ident, original in before._entries.items():
                        self.assertEqual(original, after._entries[ident])
                    for ident in blocks.LAYOUTS:
                        icon = blocks.block_sprite(before, ident)
                        preview = after.sprite(ident)
                        self.assertEqual((icon.size, icon.tobytes()), (preview.size, preview.tobytes()))
                    for zoom in range(3):
                        left, right = before._textures[zoom]
                        start, end = after._textures[zoom]
                        count, = unpack_from("<I", before._archive, left-4)
                        self.assertEqual(unpack_from("<I", after._archive, start-4), (count+24,))
                        offset = right-left
                        self.assertTrue(memoryview(before._archive)[left:right] ==
                                        memoryview(after._archive)[start:start+offset])
                        for ident in (quay.SURVEY, *blocks.LAYOUTS):
                            art = model._static(entry_fields(after._entries[ident]))
                            table = [body for tag, body in art if tag == b"TEXTURES"][zoom]
                            gfx = dict(art)[b"GFXDATA"]
                            width, second = unpack_from("<H6xH", gfx, 68)
                            self.assertEqual(width, second)
                            images = set()
                            for turn in range(4):
                                record = model._FRAME.unpack_from(table, 8 + turn * model._FRAME.size)
                                self.assertLessEqual(record[0], width)
                                self.assertEqual(record[7], offset)
                                offset += record[8]
                                images.add(after.sprite(ident, zoom=zoom, rotation=turn).tobytes())
                            self.assertEqual(len(images), 4)
                        self.assertEqual(start + offset, end)


if __name__ == "__main__":
    unittest.main()
