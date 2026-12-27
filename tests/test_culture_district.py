"""Synthetic multi-survey districts with a through canal in both directions."""

from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.world_island_catalogue import _chunks
from anno1503_overhaul.world_island_rotation import _grid
import test_culture_foundation as lab
from test_culture_mooring import PIERS, SIZES
from test_culture_reclamation import ground, parts
from test_culture_waterfront_preview import objects


N = 40
TERRITORY = b"".join(pack("<HH", x, y//2) for x, y in product(range(0, N, 8), repeat=2))
NORTH = ((10, 10), (14, 10))
SOUTH = ((10, 24), (14, 24))
BOTH = NORTH + SOUTH


def save(*, sites=BOTH, vertical=False, south=24, bed=0, buildings=(), ownership=TERRITORY, **kwargs):
    """Two parallel shores. The first 4×4 site crosses both sector boundaries."""
    def depth(u, v):
        cross = u if vertical else v
        d = min(cross-10, south+4-cross)
        return max(bed if d >= 5 else 0, (48, 40, 32, 16, 8, 0)[max(0, min(5, d))])

    entries = [(1478, y, x) if vertical else (1478, x, y) for x, y in sites]
    entries.extend(buildings)
    island = pack("<4HI", 200, 80, N, N, 21)
    for (x, w), (y, h) in product(((0, 12), (12, N-12)), repeat=2):
        extent = pack("<HHBB", x, y, w, h)
        z = bytes(depth(u, v) for v in range(y, y+h) for u in range(x, x+w))
        placed = b"".join(pack("<HBBbb", ident, 0, 48, u-x, v-y)
                          for ident, u, v in entries if x <= u < x+w and y <= v < y+h)
        island += _chunk(b"HEIGHT", extent + z) + _chunk(b"GFXID", extent + bytes(w*h*2))
        island += _chunk(b"GELAENDE", extent) + _chunk(b"PROD2", extent + placed)
    island += _chunk(b"FRUCHTBAR", bytes([9]) * N*N)
    template = lab.save(ownership=ownership, **kwargs)
    return _chunk(b"ANNOADDON1", b"".join(
        _chunk(tag, island if tag == b"INSEL5" else data) for tag, data in _chunks(template, 16, len(template))
    ))


def convert(data, food=False):
    return foundation.complete_survey(data, dimensions=SIZES, food_overhaul=food, title="Port", district=True)


def level_cells(rows):
    z = _grid(rows, b"HEIGHT", N, N, 1)
    return {(x, y) for x, y in product(range(N-1), repeat=2)
            if all(z[y*N+x+d] == 48 for d in (0, 1, N, N+1))}


class DistrictTests(unittest.TestCase):
    def setUp(self):
        profiles = {food: sha256(data).hexdigest() for food, data in lab.WARES.items()}
        override = patch.dict(foundation.GOODS, profiles)
        override.start()
        self.addCleanup(override.stop)

    def test_paired_banks_have_interior_seams_free_and_a_clear_through_route(self):
        for food, vertical in product(lab.WARES, (False, True)):
            with self.subTest(food=food, vertical=vertical):
                def xy(x, y):
                    return (y, x) if vertical else (x, y)

                src = save(food=food, vertical=vertical, buildings=[(1477, 2, 2)])
                out, locations = convert(src, food)
                sides = ("W", "E") if vertical else ("N", "S")
                self.assertEqual(locations, tuple(sorted((*xy(x, y), sides[y == 24]) for x, y in BOTH)))
                before, after = (dict(_chunks(s, 16, len(s))) for s in (src, out))
                old, new = (parts(r.pop(b"INSEL5")) for r in (before, after))
                self.assertEqual(after.pop(b"ALIASNAME"), b"Port".ljust(128, b"\0"))
                before.pop(b"ALIASNAME")
                self.assertEqual(before, after)
                deck = {xy(x+i, y+j) for x, y in BOTH for i, j in product(range(4), repeat=2)}
                self.assertEqual(len(deck), 64)
                self.assertEqual(dict(ground(new)), {p: (2, 0, 48) for p in deck})
                paved = _grid(new, b"GFXID", N, N, 2)
                for x, y in deck:
                    self.assertEqual(paved[2*(y*N+x)+1], 20)
                rim = {xy(x, y) for x in range(9, 19) for y in (14, 23)}
                rim.update(xy(x, y) for x in (9, 18) for y in (*range(10, 14), *range(24, 28)))
                self.assertCountEqual([(x, y) for x, y, *_ in objects(new)], [*rim, (2, 2)])
                corners = {xy(9, 14): 1 if vertical else 3, xy(18, 14): 0,
                           xy(9, 23): 2, xy(18, 23): 3 if vertical else 1}
                self.assertEqual({(x, y): rot for x, y, ident, rot, *_ in objects(new) if ident == 3981}, corners)
                for x, y, ident, _, flags, height in objects(new):
                    self.assertIn(ident, PIERS if (x, y) in rim else (1477,))
                    self.assertEqual((flags, height), (0, 48))
                self.assertEqual(level_cells(new), level_cells(old) | deck)
                updated = _grid(new, b"HEIGHT", N, N, 1)
                for x, y in (xy(u, v) for u, v in product(range(N), range(15, 24))):
                    self.assertLess(updated[y*N+x], 48)
                with self.assertRaises(ValueError):
                    convert(out, food)

    def test_one_joined_bank_removes_only_the_two_markers_in_a_shared_sector(self):
        src = save(sites=((14, 10), (18, 10)), buildings=[(1477, 26, 8)])
        out, locations = convert(src)
        self.assertEqual(locations, ((14, 10, "N"), (18, 10, "N")))
        rows = parts(dict(_chunks(out, 16, len(out)))[b"INSEL5"])
        self.assertEqual(len(list(ground(rows))), 32)
        self.assertEqual([o for o in objects(rows) if o[2] not in PIERS], [(26, 8, 1477, 0, 0, 48)])
        self.assertEqual(len(list(objects(rows))), 19)
        for mooring in (False, True):
            with self.assertRaises(ValueError):
                foundation.complete_survey(src, dimensions=SIZES, food_overhaul=False, title="Port", mooring=mooring)

    def test_second_row_can_extend_a_joined_deck_into_owned_deep_water(self):
        square = tuple(product((10, 14), repeat=2))
        out, locations = convert(save(sites=square))
        self.assertEqual(locations, tuple((x, y, "N") for x, y in square))
        rows = parts(dict(_chunks(out, 16, len(out)))[b"INSEL5"])
        deck = set(product(range(10, 18), repeat=2))
        self.assertEqual(set(dict(ground(rows))), deck)
        self.assertTrue(deck.isdisjoint((x, y) for x, y, *_ in objects(rows)))
        self.assertEqual(len(list(objects(rows))), 26)

    def test_parallel_arms_form_an_open_slip_from_each_shore(self):
        for vertical, far in product((False, True), repeat=2):
            with self.subTest(vertical=vertical, far=far):
                def xy(x, y):
                    return (y, x) if vertical else (x, y)

                sites = tuple(product((10, 24), (20, 24) if far else (10, 14)))
                out, locations = convert(save(sites=sites, vertical=vertical))
                side = ("WE" if vertical else "NS")[far]
                self.assertEqual(locations, tuple(sorted((*xy(x, y), side) for x, y in sites)))
                rows = parts(dict(_chunks(out, 16, len(out)))[b"INSEL5"])
                deck = {xy(x+i, y+j) for x, y in sites for i, j in product(range(4), repeat=2)}
                self.assertEqual(set(dict(ground(rows))), deck)
                edge = {(x, y) for x, y, *_ in objects(rows)}
                self.assertEqual(len(edge), 44)
                self.assertTrue(edge.isdisjoint(deck))
                z = _grid(rows, b"HEIGHT", N, N, 1)
                for u, v in product(range(15, 23), range(17, 24) if far else range(14, 21)):
                    x, y = xy(u, v)
                    self.assertNotIn((x, y), edge)
                    self.assertLessEqual(z[y*N+x], 32)

    def test_dredge_shoals_with_a_taper_but_refuse_a_beach(self):
        out, _ = convert(save(bed=16))
        rows = parts(dict(_chunks(out, 16, len(out)))[b"INSEL5"])
        z = _grid(rows, b"HEIGHT", N, N, 1)
        for x in range(10, 19):
            self.assertEqual([z[y*N+x] for y in range(14, 25)], [48, 32, 16, 8, 8, 8, 8, 8, 16, 32, 48])
        self.assertEqual(z[19*N+2], 16)
        with self.assertRaises(ValueError):
            convert(save(bed=40))

    def test_refuse_misaligned_incomplete_and_too_close_banks(self):
        for sites in ((), NORTH[:1], NORTH*2, ((10, 10), (13, 10)), (*NORTH, (10, 14))):
            with self.subTest(sites=sites), self.assertRaises(ValueError):
                convert(save(sites=sites))
        with self.assertRaises(ValueError):
            convert(save(sites=(*NORTH, (10, 23), (14, 23)), south=23))

    def test_require_the_surveys_on_one_island_and_unambiguous_mode(self):
        src = save()
        island = dict(_chunks(src, 16, len(src)))[b"INSEL5"]
        second = _chunk(b"INSEL5", pack("<4HI", 0, 0, N, N, 22) + island[12:])
        with self.assertRaises(ValueError):
            convert(_chunk(b"ANNOADDON1", src[16:] + second))
        for option in (dict(mooring=True), dict(side="N")):
            with self.assertRaises(ValueError):
                foundation.complete_survey(src, dimensions=SIZES, food_overhaul=False, title="Port",
                                           district=True, **option)

    def test_protect_the_whole_district_including_the_channel(self):
        foreign_ship = lab.player(2, lab.field(b"SCHI64", pack("<12xff", 216.5, 99.5)))
        for changes in (dict(ownership=TERRITORY.replace(pack("<HH", 16, 12), b"")),
                        dict(food=True), dict(research=()), dict(boat=(213.5, 99.5)),
                        dict(extra=foreign_ship),
                        dict(orders=lab.field(b"ENTRY", pack("<HH", 17, 26))),
                        dict(buildings=[(1477, 17, 27)]), dict(buildings=[(1477, 18, 24)]),
                        dict(buildings=[(1477, 13, 19)])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                convert(save(**changes))

    def test_failed_conversion_leaves_no_partial_file(self):
        with TemporaryDirectory() as folder, patch.dict(lab.DIMENSIONS, SIZES):
            root = Path(folder)
            src, dst, archive = root/"Survey.sav", root/"Port.sav", root/"Anlagen.addon"
            archive.write_bytes(lab.archive())
            args = dict(archive=archive, food_overhaul=False, title="Port", district=True)
            bad = save(buildings=[(1477, 13, 19)])
            src.write_bytes(bad)
            with self.assertRaises(ValueError):
                foundation.commission(src, dst, **args)
            self.assertEqual(src.read_bytes(), bad)
            self.assertFalse(dst.exists())
            good = save()
            src.write_bytes(good)
            planned, sites = convert(good)
            self.assertEqual(foundation.commission(src, dst, **args), sites)
            with self.assertRaises(ValueError):
                foundation.commission(src, dst, **args)
            self.assertEqual(dst.read_bytes(), planned)
            self.assertEqual(src.read_bytes(), good)
