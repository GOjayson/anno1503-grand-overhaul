"""Synthetic waterfront scenes spanning four island sectors."""

from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import iter_unpack, pack, unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import waterfront_preview as preview
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.world_island_catalogue import _chunks
from test_culture_foundation import ALL, WARES, field, save
from test_culture_reclamation import DIMENSIONS, OWNER, ground, island, parts


X, Y = 8, 6  # Last level vertices are at y=10.
SIZES = {**DIMENSIONS, **{ident: (size, size) for model in preview.MODELS
                          for _, _, ident, _, size in preview.layout(model)}}


def convert(raw, model=preview.MODELS[0], food=False):
    return preview.preview(raw, island=21, x=X, y=Y, model=model, dimensions=SIZES, food_overhaul=food)


def objects(rows):
    for tag, sector in rows:
        if tag == b"PROD2":
            x, y = unpack_from("<HH", sector)
            for word, flags, level, dx, dy in iter_unpack("<HBBbb", sector[6:]):
                yield x+dx, y+dy, word & 0x3fff, word >> 14, flags, level


class WaterfrontPreviewTests(unittest.TestCase):
    def setUp(self):
        profiles = {food: sha256(data).hexdigest() for food, data in WARES.items()}
        override = patch.dict(preview.GOODS, profiles)
        override.start()
        self.addCleanup(override.stop)

    def test_models_cover_same_rectangle_without_overlap(self):
        expected = set(product(range(preview.WIDTH), range(preview.DEPTH)))
        layouts = set()
        for model in preview.MODELS:
            tiles = []
            layout = tuple(preview.layout(model))
            layouts.add(layout)
            for x, y, ident, rotation, size in layout:
                self.assertIn(rotation, range(4))
                self.assertEqual(SIZES[ident], (size, size))
                tiles.extend(product(range(x, x+size), range(y, y+size)))
            self.assertCountEqual(tiles, expected)
        self.assertEqual(len(layouts), len(preview.MODELS))
        with self.assertRaises(ValueError):
            tuple(preview.layout("unknown"))

    def test_reparse_placements_without_changing_players_or_terrain(self):
        for food, model in product(WARES, preview.MODELS):
            with self.subTest(food=food, model=model):
                raw = save(food=food, marker=b"")
                out = convert(raw, model, food)
                before, after = (dict(_chunks(s, 16, len(s))) for s in (raw, out))
                old, new = (parts(r.pop(b"INSEL5")) for r in (before, after))
                self.assertNotEqual(before.pop(b"ALIASNAME"), after.pop(b"ALIASNAME"))
                self.assertEqual(before, after)
                self.assertEqual([r for r in old if r[0] != b"PROD2"], [r for r in new if r[0] != b"PROD2"])
                placed = [(X+x, Y+y, ident, rot, 0, 48) for x, y, ident, rot, _ in preview.layout(model)]
                self.assertCountEqual(objects(new), [*objects(old), *placed])
                with self.assertRaises(ValueError):
                    convert(out, model, food)

    def test_requires_matching_profile_clear_site_and_complete_ownership(self):
        for changes in (dict(food=True), dict(ownership=ALL.replace(pack("<HH", 8, 4), b"")),
                        dict(orders=field(b"ENTRY", pack("<HH", X+preview.WIDTH-1, Y+preview.DEPTH-1))),
                        dict(boat=(210.0, 90.0)), dict(research=())):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                convert(save(marker=b"", **changes))

    def test_only_clears_grass_on_site_and_checks_rotated_footprints(self):
        def insert(*placements):
            return preview._insert(island(placements=placements), X, Y, preview.MODELS[0], SIZES, OWNER)

        rows = parts(insert((b"GELAENDE", 2, X+1, Y+1), (b"GELAENDE", 2, X-1, Y)))
        self.assertEqual(list(ground(rows)), [((X-1, Y), (2, 0, 40))])
        insert((b"PROD2", 500, X-2, Y))
        for obj in ((b"PROD2", 500 | 0x4000, X-2, Y), (b"GELAENDE", 11, X, Y+preview.DEPTH-1)):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                insert(obj)

    def test_rejects_truncated_headers_and_invalid_object_sectors(self):
        for size in (0, 9, 11):
            with self.subTest(size=size), self.assertRaises(ValueError):
                convert(save(marker=b"", extra=_chunk(b"INSEL5", bytes(size))))
        extent = pack("<HHBB", 0, 0, 8, 8)
        for block in (extent[:-1], extent+b"x", bytes(6), pack("<HHBB", 20, 20, 8, 8),
                      extent+pack("<HBBbb", 1477, 0, 48, 8, 0)):
            with self.subTest(block=block), self.assertRaises(ValueError):
                raw = island(extra=_chunk(b"FLUESSE", block))
                preview._insert(raw, X, Y, preview.MODELS[0], SIZES, OWNER)
