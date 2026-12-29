"""Custom quay rectangles over independent and previously occupied banks."""

from itertools import product
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan, live_trim
from anno1503_overhaul.culture_buildings.quay import DRAW
from anno1503_overhaul.culture_buildings.quay_edges import _PAVING, find_shapes
from anno1503_overhaul.culture_buildings.quay_join import join
from anno1503_overhaul.culture_buildings.quay_trim import trim
from anno1503_overhaul.culture_buildings.reclamation import _corners
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_shape import _block, _water
from test_culture_reclamation import island, N


def _read(state):
    return live_plan._snapshot(*state.request(4, 4, ident=DRAW, islands=True), removal=True)


def _ocean():
    return Snapshot(island(edits=dict.fromkeys(product(range(N), repeat=2), 0)))


class CustomQuays(unittest.TestCase):
    def apply(self, state, original, area, *, offshore=False, remove=False):
        data, owned, _, terrain, paint, *_ = _read(state)
        width = state.width
        if remove:
            levels, gfx, edits, soil = trim(data, original, owned, SHAPES, area)
            state.soil[:] = soil
        else:
            levels, gfx, edits, premium = join(data, original, owned, SHAPES, area)
            self.assertEqual(premium, offshore)
            wet = {p for p in area if _corners(terrain, width, *p) != (48,)*4}
            self.assertEqual({p for p, action in edits.items() if action == 2}, wet)
            self.assertEqual((levels, gfx, edits, premium),
                             join(data, original, owned, SHAPES, reversed(sorted(area))))
        for pos in range(width*state.height):
            x, y = point = pos % width, pos // width
            action = edits.get(point, 0)
            if action in (0, 3) and x+1 < width and y+1 < state.height:
                self.assertEqual(_corners(terrain, width, x, y), _corners(levels, width, x, y))
            if not action:
                self.assertEqual(gfx[2*pos:2*pos+2], paint[2*pos:2*pos+2])
            elif action == 3:
                old, = unpack_from("<H", paint, 2*pos)
                new, = unpack_from("<H", gfx, 2*pos)
                self.assertNotEqual(old, new)
                atlas = _PAVING if old in _PAVING else (0x1774, 0x1794, 0x17b4)
                self.assertIn(old, atlas)
                self.assertIn(new, atlas)
            else:
                if not remove:
                    state.soil[pos] = 0
                state.place(x, y, 0 if action == 1 else action)
        for i in range(0, len(levels), width):
            pos = i+i//width
            state.terrain[pos:pos+width] = levels[i:i+width]
        state.textures[:] = gfx
        # Strip synthetic metadata by replaying the next live request.
        return Snapshot(_read(state)[0]), edits

    def test_merge_independent_patterns_without_rebuilding_occupied_paving(self):
        for vertical in (False, True):
            state = _water(vertical=vertical, south=31)
            original = _read(state)[0]

            def at(x, y):
                return (y, x) if vertical else (x, y)

            for x in (8, 22):
                state.apply(self, *at(x, 16), islands=True, sizes=SHAPES, offshore=True)
            occupants = {at(8, 16): 1620, at(23, 16): 1620, at(11, 17): 2500, at(22, 18): 1482}
            for point, word in occupants.items():
                state.place(*point, word)
            start, end = at(11, 17), at(22, 18)
            area = live_trim.selection(start, end)
            job = live_trim.job(*state.request(*end, ident=DRAW, islands=True),
                                SHAPES, (original, bytes(state.width*state.height)), start)
            self.assertEqual(job[:4], b"QDRW")
            self.assertEqual(unpack_from("<HBB", job, 16), (20, 1, 0))
            state, edits = self.apply(state, original, area, offshore=True)
            self.assertIn(3, edits.values())
            after, _, _, _, _, objects, _ = _read(state)
            for point, word in occupants.items():
                self.assertEqual(objects[point], word)
                self.assertIn(edits.get(point, 0), (0, 3))
            (deck, side, wall), = find_shapes(after)
            self.assertEqual((len(deck), side), (52, "O"))
            self.assertTrue(area <= deck)
            self.assertTrue(area.isdisjoint(wall))
            state, _ = self.apply(state, original, {at(8, 19)}, remove=True)
            self.assertEqual(len(find_shapes(_read(state)[0])[0][0]), 51)

    def test_coastal_connection_and_dry_path_are_excluded_from_the_offshore_rate(self):
        state = _water(south=31)
        state.place(11, 9, 2500)
        original = _read(state)[0]
        state, edits = self.apply(state, original, _block(10, 9, 4, 5))
        self.assertNotIn((11, 9), edits)
        state.apply(self, 10, 24, islands=True, sizes=SHAPES, offshore=True)
        state, edits = self.apply(state, original, _block(10, 14, 4, 10))
        self.assertEqual(list(edits.values()).count(2), 40)
        (tiles, side, _), = find_shapes(_read(state)[0])
        self.assertEqual((tiles, side), (_block(10, 10, 4, 18), "N"))
        state, _ = self.apply(state, original, tiles, remove=True)
        self.assertEqual(_read(state)[0], original)

    def test_split_rejoin_and_remove_both_banks_preserves_shared_slopes(self):
        for gap in (3, 5, 7):
            with self.subTest(gap=gap):
                state = _water(south=31)
                original = _read(state)[0]
                whole, cut = _block(10, 16, 12, 8), _block(12, 16, gap, 8)
                state, _ = self.apply(state, original, whole, offshore=True)
                before = _read(state)[0]
                state, _ = self.apply(state, original, cut, remove=True)
                self.assertEqual(len(find_shapes(_read(state)[0])), 2)
                state, _ = self.apply(state, original, cut, offshore=True)
                self.assertEqual(_read(state)[0], before)
                state, _ = self.apply(state, original, whole, remove=True)
                self.assertEqual(_read(state)[0], original)

    def test_close_independent_decks_keep_one_open_tile_and_remove_in_either_order(self):
        for first, last in ((10, 17), (17, 10)):
            state = _water(south=31)
            original = _read(state)[0]
            state, _ = self.apply(state, original, _block(10, 16, 4, 4), offshore=True)
            current, owned, *_ = _read(state)
            for x in (15, 16):
                with self.assertRaisesRegex(ValueError, "include the wall"):
                    join(current, original, owned, SHAPES, _block(x, 16, 4, 4))
            state, _ = self.apply(state, original, _block(17, 16, 4, 4), offshore=True)
            decks = find_shapes(_read(state)[0])
            self.assertEqual(len(decks), 2)
            for _, _, wall in decks:
                self.assertTrue(_block(15, 16, 1, 4).isdisjoint(wall))
            state, _ = self.apply(state, original, _block(first, 16, 4, 4), remove=True)
            self.assertEqual(find_shapes(_read(state)[0])[0][0], _block(last, 16, 4, 4))
            state, _ = self.apply(state, original, _block(last, 16, 4, 4), remove=True)
            self.assertEqual(_read(state)[0], original)

    def test_three_tile_margin_keeps_boundary_vertices_intact(self):
        for point in product((3, N-5), repeat=2):
            state = _ocean()
            original = _read(state)[0]
            state, _ = self.apply(state, original, {point}, offshore=True)
            data, _, _, levels, *_ = _read(state)
            self.assertEqual(find_shapes(data)[0][0], {point})
            for x, y in product(range(N), repeat=2):
                if x in (0, N-1) or y in (0, N-1):
                    self.assertEqual(levels[y*N+x], 0)
                if x < N-1 and y < N-1:
                    z = _corners(levels, N, x, y)
                    self.assertLessEqual(max(z)-min(z), 16)
            state, _ = self.apply(state, original, {point}, remove=True)
            self.assertEqual(_read(state)[0], original)

    def test_reject_stale_shore_occupied_wall_and_bad_selection(self):
        state = _ocean()
        original, owned, *_ = _read(state)
        for area in (set(), {(3, 3), (4, 4)}, {(2, 9)}, {(9, N-4)}, _block(3, 3, 17, 16)):
            with self.assertRaises(ValueError):
                join(original, original, owned, SHAPES, area)
        job = join(original, original, owned, SHAPES, _block(3, 3, 16, 16))
        self.assertEqual(list(job[2].values()).count(2), 256)
        state, _ = self.apply(state, original, _block(7, 7, 4, 4), offshore=True)
        data, owned, *_ = _read(state)
        addition = _block(10, 7, 4, 4)
        with self.assertRaisesRegex(ValueError, "original shoreline"):
            join(data, data, owned, SHAPES, addition)
        with self.assertRaisesRegex(ValueError, "own"):
            join(data, original, set(owned)-{(14, 8)}, SHAPES, addition)
        with self.assertRaisesRegex(ValueError, "level land"):
            join(data, original, owned, SHAPES, _block(7, 7, 4, 4))
        for point, word in (((11, 8), 0), ((12, 8), 11), ((12, 8), 1490), ((14, 9), 1486)):
            altered = Snapshot(data)
            altered.place(*point, word)
            with self.subTest(point=point, word=word), self.assertRaises(ValueError):
                join(_read(altered)[0], original, owned, SHAPES, addition)


if __name__ == "__main__":
    unittest.main()
