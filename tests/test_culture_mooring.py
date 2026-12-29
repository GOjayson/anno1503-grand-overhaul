"""Paid mooring platforms in synthetic single-player saves."""

from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation
from anno1503_overhaul.culture_buildings.reclamation import reclaim
from anno1503_overhaul.world_island_catalogue import _chunks
from anno1503_overhaul.world_island_rotation import _grid
import test_culture_foundation as lab
from test_culture_reclamation import DIMENSIONS, N, OWNER, SITE, ground, island, level_cells, parts
from test_culture_waterfront_preview import objects


PIERS = (3974, 3975, 3977, 3981, 3982, 3983, 3988)
SIZES = {**DIMENSIONS, **{model: (1, 1) for model in PIERS}}


def convert(raw, food=False, sizes=SIZES):
    return foundation.complete_survey(raw, dimensions=sizes, food_overhaul=food, title="Riva", mooring=True)


def platform(data, owned=OWNER):
    return parts(reclaim(data, 10, 10, "N", dimensions=SIZES, owned=owned, mooring=True))


def north_rim():
    # Land is north. The stairs and poles face south, the left corner faces southwest.
    for y, model in enumerate((3974, 3988, 3974, 3975), 10):
        yield 9, y, model, 3, 0, 48
    for y, model in enumerate((3974, 3975, 3974, 3988), 10):
        yield 14, y, model, 1, 0, 48
    for x, model in enumerate((3981, 3982, 3977, 3977, 3983, 3981), 9):
        yield x, 14, model, 3 if x == 9 else 0, 0, 48


class MooringTests(unittest.TestCase):
    def test_existing_foot_quay_on_submerged_slope_retains_its_water_depth_range(self):
        from anno1503_overhaul.culture_buildings.reclamation import _records

        # A far corner of an existing paid pier rises from 8 to 16.
        original = bytes((8, 8, 16, 16))
        after = bytes((16, 8, 16, 16))
        tile = {(0, 0)}
        sector = pack("<HHBBHBBbb", 0, 0, 2, 2, 1477, 0, 48, 0, 0)

        def apply(*, heights=after, block=frozenset(), rim=None, channel=frozenset(), data=sector):
            return _records(b"PROD2", data, 2, 2, SIZES, tile, block, heights, rim or {},
                            original=original, channel=channel)

        self.assertEqual(apply(), sector)
        for change in (dict(heights=bytes((32, 8, 16, 16))), dict(heights=bytes([16])*4),
                       dict(heights=bytes((48, 48, 48, 48))), dict(channel=tile),
                       dict(block=tile), dict(rim={(0, 0): 3974}),
                       dict(data=sector[:9] + bytes((40, 0, 0)))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                apply(**change)

    def setUp(self):
        profiles = {food: sha256(data).hexdigest() for food, data in lab.WARES.items()}
        override = patch.dict(foundation.GOODS, profiles)
        override.start()
        self.addCleanup(override.stop)

    def test_paid_platform_preserves_city_and_leaves_sixteen_buildable_tiles(self):
        for food in lab.WARES:
            for side in "NESW":
                with self.subTest(food=food, side=side):
                    source = lab.save(side=side, food=food)
                    out, site = convert(source, food)
                    self.assertEqual(site, (10, 10, side))
                    before, after = (dict(_chunks(raw, 16, len(raw))) for raw in (source, out))
                    old, new = (parts(r.pop(b"INSEL5")) for r in (before, after))
                    self.assertEqual(after.pop(b"ALIASNAME"), b"Riva".ljust(128, b"\0"))
                    before.pop(b"ALIASNAME")
                    self.assertEqual(before, after)
                    original, raised = (level_cells(_grid(r, b"HEIGHT", N, N, 1)) for r in (old, new))
                    self.assertEqual(raised - original, SITE)
                    self.assertFalse(original - raised)
                    placed = list(objects(new))
                    gfx = _grid(new, b"GFXID", N, N, 2)
                    fertility = dict(new)[b"FRUCHTBAR"]
                    for x, y in SITE:
                        self.assertEqual(gfx[2*(y*N+x)+1], 20)
                        self.assertEqual(fertility[y*N+x], 0)
                    self.assertTrue(SITE.isdisjoint((x, y) for x, y, *_ in placed))
                    rim = list(north_rim())
                    for _ in range("NESW".index(side)):
                        rim = [(N-1-y, x, model, (rot-1) % 4, flags, level)
                               for x, y, model, rot, flags, level in rim]
                    self.assertCountEqual(placed, [(2, 2, 1477, 0, 0, 40), *rim])
                    for x, y, *_ in rim:
                        offset = 2*(y*N+x)
                        self.assertEqual(gfx[offset+1], 23)
                        self.assertEqual((gfx[offset] >> 2) & 7, 5)
                    with self.assertRaises(ValueError):
                        convert(out, food)

    def test_commission_writes_a_separate_mooring_save_only_on_success(self):
        with TemporaryDirectory() as folder, patch.dict(lab.DIMENSIONS, SIZES):
            root = Path(folder)
            source, out, archive = root/"Survey.sav", root/"Quay.sav", root/"Anlagen.addon"
            archive.write_bytes(lab.archive())
            source.write_bytes(lab.save(food=True))
            args = dict(archive=archive, title="Riva", mooring=True)
            with self.assertRaises(ValueError):
                foundation.commission(source, out, food_overhaul=False, **args)
            self.assertFalse(out.exists())
            result = foundation.commission(source, out, food_overhaul=True, **args)
            expected, site = convert(lab.save(food=True), food=True)
            self.assertEqual((out.read_bytes(), result), (expected, site))
            for dest in source, out:
                with self.assertRaises(ValueError):
                    foundation.commission(source, dest, food_overhaul=True, **args)
            self.assertEqual(source.read_bytes(), lab.save(food=True))
            self.assertEqual(out.read_bytes(), expected)

    def test_requires_matching_profile_marker_research_ownership_and_clear_apron(self):
        for settings in (dict(food=True), dict(marker=b""), dict(marker=lab.MARKER * 2),
                         dict(research=()), dict(boat=(210.0, 90.0)), dict(ownership=b"")):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                convert(lab.save(**settings))
        for obj in ((b"PROD2", 1477, 10, 14), (b"PROD2", 1477, 9, 10),
                    (b"PROD2", 500 | 0x4000, 7, 10)):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                platform(island(placements=[obj]))
        for x, y, *_ in north_rim():
            with self.subTest(unowned=(x, y)), self.assertRaises(ValueError):
                platform(island(), OWNER - {(x, y)})

    def test_orders_on_the_rim_block_construction_but_the_landward_approach_can_stay_busy(self):
        def ordered(x, y):
            return lab.save(orders=lab.field(b"ENTRY", pack("<HH", x, y)))

        self.assertEqual(convert(ordered(11, 9))[1], (10, 10, "N"))
        for x, y, *_ in north_rim():
            with self.subTest(order=(x, y)), self.assertRaises(ValueError):
                convert(ordered(x, y))

    def test_only_landward_tips_may_be_omitted_for_fish_or_level_land(self):
        for x, vertices in ((9, (9, 10)), (14, (14, 15))):
            expected = [r for r in north_rim() if r[:2] != (x, 10)]
            with self.subTest(tip=x):
                rows = platform(island(placements=[(b"GELAENDE", 11, x, 10)]))
                self.assertCountEqual(objects(rows), expected)
                self.assertEqual(dict(ground(rows))[x, 10][0], 11)
                dry = island(edits={(u, 11): 48 for u in vertices})
                self.assertCountEqual(objects(platform(dry)), expected)
        for x, y, *_ in north_rim():
            if y != 10:
                with self.subTest(fish=(x, y)), self.assertRaises(ValueError):
                    platform(island(placements=[(b"GELAENDE", 11, x, y)]))

    def test_rejects_missing_or_oversized_pier_definition(self):
        for sizes in (DIMENSIONS, {**SIZES, 3981: (1, 2)}):
            with self.assertRaises(ValueError):
                convert(lab.save(), sizes=sizes)
