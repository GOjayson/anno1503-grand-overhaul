"""Replay custom elbows, adjacent joins and wall presets without placement metadata."""

from itertools import product
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes
from anno1503_overhaul.culture_buildings.quay_join import (elbow, elbow_selection, join,
                                                         next_style, restyle)
from anno1503_overhaul.culture_buildings.quay_shape import enclosed
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_join import _ocean, _read
from test_culture_quay_shape import _block, _water
from test_culture_quay_trim import _cut
from test_culture_reclamation import island


def _apply(state, original, planner, *args, dimensions=SHAPES, **kwargs):
    data, owned, *_ = _read(state)
    levels, paint, edits, *rate = planner(data, original, owned, dimensions, *args, **kwargs)
    saved = Snapshot(data)
    for (x, y), action in edits.items():
        if action != 3:
            saved.place(x, y, 0 if action == 1 else action)
            saved.soil[y*state.width+x] &= 0xf0
    for y in range(state.height):
        i = y*state.width
        saved.terrain[i+y:i+y+state.width] = levels[i:i+state.width]
    saved.textures[:] = paint
    if rate and isinstance(rate[0], bytes):
        saved.soil[:] = rate[0]
    return Snapshot(_read(saved)[0]), edits, rate


class Elbows(unittest.TestCase):
    def test_exact_width_and_bend_for_both_directions_in_all_quadrants(self):
        state = _ocean()
        original = _read(state)[0]
        for angle, alternate, dx, dy in product(range(4), (False, True), (-1, 1), (-1, 1)):
            with self.subTest(angle=angle, alternate=alternate, dx=dx, dy=dy):
                start = (10 if dx > 0 else 18, 10 if dy > 0 else 17)
                end = start[0]+8*dx, start[1]+7*dy
                width = angle+1
                area = elbow_selection(start, end, alternate, angle)
                self.assertEqual(area, elbow_selection(end, start, not alternate, angle))
                self.assertEqual(len(area), width*(9+8-width))
                self.assertIn((start[0], end[1]) if alternate else (end[0], start[1]), area)
                self.assertNotIn((end[0], start[1]) if alternate else (start[0], end[1]), area)
                saved, edits, rate = _apply(state, original, elbow, start, end, alternate, angle)
                self.assertEqual(rate, [True])
                self.assertEqual({p for p, action in edits.items() if action == 2}, area)
                (block, side, wall), = find_shapes(_read(saved)[0])
                self.assertEqual((block, side), (area, "O"))
                self.assertEqual(sum(v & 0x3fff == 3981 for v in wall.values()), 6)
                self.assertEqual(_read(_cut(self, saved, original, area))[0], original)

    def test_shore_path_outside_inside_corner_and_invalid_arms(self):
        state = _water(south=31)
        state.place(11, 9, 2500)
        state.place(12, 16, 11)
        original, owned, *_ = _read(state)
        saved, edits, rate = _apply(state, original, elbow, (10, 9), (19, 19), False, 2)
        self.assertEqual(rate, [False])
        self.assertTrue(edits.keys().isdisjoint({(11, 9), (12, 16)}))
        area = elbow_selection((10, 9), (19, 19), False, 2)
        self.assertEqual({p for p, v in edits.items() if v == 2}, {p for p in area if p[1] > 9})
        self.assertEqual(find_shapes(_read(saved)[0])[0][1], "N")
        for end, angle in (((7, 7), 0), ((9, 15), 2), ((10, 10), 3), ((19, 19), 4), ((70, 10), 1)):
            with self.assertRaises(ValueError):
                elbow_selection((7, 7), end, False, angle)
        with self.assertRaisesRegex(ValueError, "must own"):
            elbow(original, original, set(owned)-{(18, 18)}, SHAPES, (10, 9), (19, 19), False, 2)

    def test_snap_is_one_paid_wall_row_only_never_diagonal_or_single_tile(self):
        state = _ocean()
        original = _read(state)[0]
        state, _, _ = _apply(state, original, join, _block(7, 10, 4, 4))
        data, owned, *_ = _read(state)
        for area in (_block(12, 11, 1, 1), _block(13, 11, 2, 2), _block(12, 15, 2, 2)):
            with self.assertRaises(ValueError):
                join(data, original, owned, SHAPES, area, snap=True)
        for area, extra in ((_block(12, 11, 3, 2), {(11, 11), (11, 12)}), ({(11, 11)}, set())):
            saved, edits, _ = _apply(state, original, join, area, snap=True)
            self.assertEqual({p for p, v in edits.items() if v == 2}, area | extra)
            self.assertEqual(_read(_cut(self, saved, original, area | extra))[0], data)
        state.place(11, 11, 0)
        with self.assertRaises(ValueError):
            join(_read(state)[0], original, owned, SHAPES, _block(12, 11, 3, 2), snap=True)

    def test_two_elbows_close_only_small_verified_empty_basins(self):
        for gap in (3, 7, 8):
            state = _ocean()
            original = _read(state)[0]
            start, end = (9, 9), (10+gap, 10+gap)
            state, _, _ = _apply(state, original, elbow, start, end, False, 0)
            if gap == 8:
                with self.assertRaisesRegex(ValueError, "closed pool"):
                    _apply(state, original, elbow, start, end, True, 0)
                continue
            saved, _, _ = _apply(state, original, elbow, start, end, True, 0)
            (block, _, _), = find_shapes(_read(saved)[0])
            self.assertEqual(enclosed(block), _block(11, 11, gap-2, gap-2))
            self.assertEqual(_read(_cut(self, saved, original, block))[0], original)
            state.place(11, 11, 11)
            with self.assertRaisesRegex(ValueError, "fish"):
                _apply(state, original, elbow, start, end, True, 0)

    def test_existing_ship_channel_cannot_be_capped_to_form_a_short_pool(self):
        state = _water(south=31)
        original = _read(state)[0]
        state, _, _ = _apply(state, original, elbow, (8, 16), (19, 23), False, 0)
        state, _, _ = _apply(state, original, join, _block(8, 16, 1, 8), snap=True)
        with self.assertRaisesRegex(ValueError, "eight open"):
            _apply(state, original, join, _block(8, 23, 12, 1), snap=True)


class WallStyles(unittest.TestCase):
    def test_cycle_preserves_elevation_paving_objects_corners_and_orientation(self):
        for side in "NESW":
            state = Snapshot(island(side))
            original = _read(state)[0]
            state.apply(self, 10, 10, sizes=SHAPES, islands=True)
            state.place(10, 10, 1620)
            state.place(12, 13, 1482)
            before, _, _, levels, paint, *_ = _read(state)
            (block, _, canonical), = find_shapes(before)
            point = (13, 13)
            for style, models in ((1, {3974}), (2, {3982, 3983}), (3, {3977}), (0, None)):
                data = _read(state)[0]
                self.assertEqual(next_style(data, point), style)
                state, edits, rate = _apply(state, original, restyle, point, point, style)
                self.assertEqual(rate, [])
                after, _, _, z, gfx, objects, _ = _read(state)
                self.assertEqual((z, gfx), (levels, paint))
                self.assertEqual((objects[10, 10], objects[12, 13]), (1620, 1482))
                (deck, shore, wall), = find_shapes(after)
                self.assertEqual((deck, shore), (block, side))
                previous = find_shapes(data)[0][2]
                self.assertEqual({p: v for p, v in wall.items() if previous[p] != v}, edits)
                for p, word in wall.items():
                    self.assertEqual(word >> 14, canonical[p] >> 14)
                    if canonical[p] & 0x3fff == 3981:
                        self.assertEqual(word, canonical[p])
                    elif models:
                        self.assertIn(word & 0x3fff, models)
            self.assertEqual(_read(state)[0], before)

    def test_restyle_then_fixed_extension_snap_and_trim_keep_the_same_style(self):
        state = _water(south=31)
        original = _read(state)[0]
        state.apply(self, 10, 10, sizes=SHAPES, islands=True)
        point = (10, 10)
        state, _, _ = _apply(state, original, restyle, point, point, 2)
        state.apply(self, 10, 15, sizes=SHAPES, islands=True)
        self.assertEqual(next_style(_read(state)[0], point), 3)
        state, _, _ = _apply(state, original, join, _block(15, 12, 3, 4), snap=True)
        self.assertEqual(next_style(_read(state)[0], point), 3)
        state = _cut(self, state, original, _block(15, 12, 3, 4))
        self.assertEqual(next_style(_read(state)[0], point), 3)
        block = find_shapes(_read(state)[0])[0][0]
        self.assertEqual(_read(_cut(self, state, original, block))[0], original)

    def test_reject_foreign_mutated_mismatched_and_bridge_dependent_piers(self):
        state = _ocean()
        original = _read(state)[0]
        point = (8, 8)
        state, _, _ = _apply(state, original, join, _block(7, 7, 4, 4))
        data, owned, *_ = _read(state)
        for end, angle in (((9, 8), 1), (point, 4), (point, 0)):
            with self.assertRaises(ValueError):
                restyle(data, original, owned, SHAPES, point, end, angle)
        with self.assertRaisesRegex(ValueError, "own"):
            restyle(data, original, set(owned)-{(7, 6)}, SHAPES, point, point, 1)
        with self.assertRaisesRegex(ValueError, "shoreline"):
            restyle(data, data, owned, SHAPES, point, point, 1)
        changed = Snapshot(data)
        changed.place(7, 6, 3983 | (2 << 14))
        self.assertFalse(find_shapes(_read(changed)[0]))
        state.place(7, 5, 1490)
        with self.assertRaisesRegex(ValueError, "landing"):
            _apply(state, original, restyle, point, point, 3)


if __name__ == "__main__":
    unittest.main()
