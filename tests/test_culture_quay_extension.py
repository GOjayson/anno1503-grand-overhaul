"""Join marker-cleared survey strips to existing quays in synthetic islands."""

from itertools import product
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings.district import build_district
from anno1503_overhaul.culture_buildings.quay_edges import find_decks
from anno1503_overhaul.culture_buildings.quay_extension import extend
from anno1503_overhaul.world_island_rotation import _grid
import test_culture_district as district
from test_culture_mooring import PIERS, SIZES
from test_culture_quay_edges import _deck, _edit, _island
from test_culture_reclamation import N, OWNER, SITE, ground, island, level_cells, parts
from test_culture_waterfront_preview import objects


DIMENSIONS = {**SIZES, 2500: (1, 1), 2508: (1, 1), 1620: (3, 3)}
EAST = ((15, 10),)


def _place(data, point, word):
    return _edit(data, b"PROD2", point, lambda _, pos: pack("<HBB", word, 0, 48) + pos)


def _levels(data):
    return level_cells(_grid(parts(data), b"HEIGHT", N, N, 1))


class QuayExtensionTests(unittest.TestCase):
    def test_move_each_water_wall_by_four_tiles_at_every_rotation(self):
        for side, edge in product("NESW", repeat=2):
            if side == edge:
                continue
            with self.subTest(land=side, extend=edge):
                dx, dy = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}[edge]
                before = _deck(side)
                marker = 10 + 5*dx, 10 + 5*dy
                after, sites = extend(before, (marker,), DIMENSIONS, OWNER, set())
                self.assertEqual(sites, ((10 + 4*dx, 10 + 4*dy, side),))
                deck, = find_decks(after)
                self.assertEqual(deck[:5], (min(10, sites[0][0]), min(10, sites[0][1]),
                                            4 + 4*abs(dx), 4 + 4*abs(dy), side))
                added = {(x + 4*dx, y + 4*dy) for x, y in SITE}
                self.assertEqual(_levels(after), _levels(before) | added)
                self.assertEqual(set(dict(ground(parts(after)))), SITE | added)
                self.assertCountEqual(objects(parts(after)), [
                    (x, y, word & 0x3fff, word >> 14, 0, 48) for (x, y), word in deck[5].items()
                ])

    def test_occupied_old_tiles_keep_their_house_roads_and_production(self):
        data = _deck()
        occupied = set(product(range(10, 13), range(11, 14))) | {(10, 10), (11, 10)}
        for point in occupied:
            data = _edit(data, b"GELAENDE", point, lambda *_: b"")
        for point, word in (((10, 11), 1620 | 0x4000), ((10, 10), 2508), ((11, 10), 2500)):
            data = _place(data, point, word)
        orders = {(10, 11)}
        after, sites = extend(data, EAST, DIMENSIONS, OWNER, orders)
        self.assertEqual(sites, ((14, 10, "N"),))
        self.assertEqual(orders, {(10, 11)})
        self.assertCountEqual([row for row in objects(parts(after)) if row[2] not in PIERS],
                              [(10, 11, 1620, 1, 0, 48), (10, 10, 2508, 0, 0, 48),
                               (11, 10, 2500, 0, 0, 48)])
        self.assertEqual(set(dict(ground(parts(after)))), set(product(range(10, 18), range(10, 14))) - occupied)
        self.assertEqual(find_decks(after)[0][:5], (10, 10, 8, 4, "N"))
        for layer, stride in ((b"HEIGHT", 1), (b"GFXID", 2)):
            original, extended = (_grid(parts(raw), layer, N, N, stride) for raw in (data, after))
            for x, y in SITE:
                pos = stride*(y*N+x)
                self.assertEqual(original[pos:pos+stride], extended[pos:pos+stride])

    def test_second_extension_uses_the_moved_origin_and_sorts_all_sites(self):
        wider, _ = extend(_deck(), ((5, 10),), DIMENSIONS, OWNER, set())
        self.assertEqual(find_decks(wider)[0][:5], (6, 10, 8, 4, "N"))
        larger, sites = extend(wider, ((10, 15), (6, 15)), DIMENSIONS, OWNER, set())
        self.assertEqual(sites, ((6, 14, "N"), (10, 14, "N")))
        deck, = find_decks(larger)
        self.assertEqual(deck[:5], (6, 10, 8, 8, "N"))
        self.assertEqual(len(deck[5]), 26)
        self.assertEqual(set(dict(ground(parts(larger)))), set(product(range(6, 14), range(10, 18))))

    def test_missing_and_damaged_quays_cannot_supply_a_wall(self):
        self.assertIsNone(extend(island(), EAST, DIMENSIONS, OWNER, set()))
        data = _deck()
        self.assertIsNone(extend(data, ((5, 5),), DIMENSIONS, OWNER, set()))
        for point in ((14, 11), (11, 14), (9, 14)):
            damaged = _edit(data, b"PROD2", point, lambda *_: b"")
            with self.subTest(missing=point):
                self.assertIsNone(extend(damaged, EAST, DIMENSIONS, OWNER, set()))

    def test_full_edge_required_and_only_one_side_per_operation(self):
        data = _deck()
        wider, _ = extend(data, EAST, DIMENSIONS, OWNER, set())
        for source, anchors in ((wider, ((10, 15),)), (data, ((15, 10), (10, 15))),
                                (data, ((15, 10), (15, 10))), (data, ((15, 11),)),
                                (data, ((10, 5),))):
            with self.subTest(anchors=anchors), self.assertRaises(ValueError):
                extend(source, anchors, DIMENSIONS, OWNER, set())

    def test_obstructions_and_missing_ownership_block_the_join(self):
        data = _deck()
        for source, ownership, active in (
                (_place(data, (16, 11), 1477), OWNER, set()),
                (_place(data, (18, 12), 1477), OWNER, set()),
                (data, OWNER, {(16, 11)}),
                (data, OWNER - {(11, 11)}, set()),
                (data, OWNER - {(16, 9)}, set()),
                (data, OWNER - {(14, 11)}, set()),
                (data, OWNER - {(17, 12)}, set()),
                (data, OWNER - {(18, 12)}, set())):
            with self.assertRaises(ValueError):
                extend(source, EAST, DIMENSIONS, ownership, active)

    def test_existing_eight_tile_canal_cannot_be_narrowed(self):
        owned = set(product(range(district.N), repeat=2))
        for vertical in (False, True):
            with self.subTest(vertical=vertical):
                def rotate(points):
                    return tuple((y, x) if vertical else (x, y) for x, y in points)

                source = _island(district.save(sites=(), vertical=vertical))
                banks, _ = build_district(source, rotate(district.BOTH), DIMENSIONS, owned, set())
                self.assertEqual(len(find_decks(banks)), 2)
                with self.assertRaisesRegex(ValueError, "canal"):
                    extend(banks, rotate(((10, 15), (14, 15))), DIMENSIONS, owned, set())


if __name__ == "__main__":
    unittest.main()
