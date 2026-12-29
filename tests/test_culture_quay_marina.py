"""Replay independent harbour openings, occupied docks and mixed wall finishes."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan
from anno1503_overhaul.culture_buildings.quay import BERTH
from anno1503_overhaul.culture_buildings.quay_berth import berth
from anno1503_overhaul.culture_buildings.quay_canal import canal
from anno1503_overhaul.culture_buildings.quay_edges import complete, find_shapes, openings
from anno1503_overhaul.culture_buildings.quay_extension import extend_shape
from anno1503_overhaul.culture_buildings.quay_join import elbow, join, next_style, restyle
from anno1503_overhaul.culture_buildings.quay_trim import trim
from anno1503_overhaul.culture_buildings.reclamation import TileError
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_berth import _toggle
from test_culture_quay_canal import _water
from test_culture_quay_elbow import _apply
from test_culture_quay_join import _ocean, _read
from test_culture_quay_shape import _block


PORT = {**SHAPES, BERTH: (1, 1), 2769: (3, 4), 2805: (4, 4)}
SOUTH = _block(7, 14, 9, 1)
NORTH = _block(7, 7, 3, 1)
SPARE = {(7, 14), (11, 14)}
OCCUPIED = SOUTH - SPARE


def _wall(state):
    (_, _, wall), = find_shapes(_read(state)[0], PORT)
    return wall


class Harbour(unittest.TestCase):
    def setUp(self):
        state = _ocean()
        self.base = _read(state)[0]
        self.state, _, _ = _apply(state, self.base, join, _block(6, 8, 11, 6), dimensions=PORT)

    def toggle(self, state, gap, opening=True):
        return _toggle(self, state, min(gap), max(gap), opening, PORT)[0]

    def docked(self):
        state = self.toggle(self.state, SOUTH)
        # Two anchors on retained paving. Their seaward rows cover seven
        # missing faces, leaving room beside and between the buildings.
        state.place(8, 13, 2769)
        state.place(12, 13, 2805)
        return self.toggle(state, NORTH)

    def check_docks(self, state, remaining):
        wall = _wall(state)
        self.assertEqual(openings(wall).keys(), remaining)
        self.assertEqual(wall.occupied, OCCUPIED)
        self.assertTrue(wall.keys().isdisjoint(remaining))
        anchors = _read(state)[5]
        self.assertEqual((anchors[8, 13], anchors[12, 13]), (2769, 2805))

    def test_select_independent_gaps_after_a_fresh_snapshot(self):
        state = self.state
        original = _read(state)[0]
        gaps = SOUTH, NORTH, _block(12, 7, 4, 1), _block(5, 9, 1, 3)
        missing = set()
        for gap in gaps:
            state = self.toggle(state, gap)
            missing.update(gap)
            self.assertEqual(openings(_wall(state)).keys(), missing)
            self.assertEqual(complete(_wall(state)), _wall(self.state))
            self.assertFalse(find_shapes(_read(state)[0]))
        for gap in gaps[1::2] + gaps[::2]:
            state = self.toggle(state, gap, False)
            missing.difference_update(gap)
            self.assertEqual(openings(_wall(state)).keys(), missing)
        self.assertEqual(_read(state)[0], original)

    def test_docks_split_empty_sections_and_can_be_closed_after_demolition(self):
        state = self.docked()
        self.check_docks(state, SOUTH | NORTH)
        data, owned, *_ = _read(state)
        with self.assertRaisesRegex(TileError, "occupied") as error:
            berth(data, owned, PORT, (9, 14), (12, 14))
        self.assertEqual(error.exception.tile, (9, 14))
        with self.assertRaisesRegex(TileError, "complete empty"):
            berth(data, owned, PORT, (7, 7), (8, 7))
        with self.assertRaisesRegex(TileError, "own"):
            berth(data, set(owned)-{(9, 14)}, PORT, (15, 7), (16, 7))
        for point in SPARE:
            state = self.toggle(state, {point}, False)
        self.check_docks(state, OCCUPIED | NORTH)
        state.place(8, 13, 2)
        state = self.toggle(state, _block(8, 14, 3, 1), False)
        self.assertEqual(_wall(state).occupied, _block(12, 14, 4, 1))
        state.place(12, 13, 2)
        state = self.toggle(state, _block(12, 14, 4, 1), False)
        state = self.toggle(state, NORTH, False)
        self.assertEqual(_read(state)[0], _read(self.state)[0])

    def test_only_a_complete_and_correctly_rotated_harbour_footprint_can_fill_a_gap(self):
        for angle, anchor, gap in ((0, (8, 13), _block(8, 14, 3, 1)),
                                   (1, (16, 9), _block(17, 9, 1, 3)),
                                   (2, (8, 5), _block(8, 7, 3, 1)),
                                   (3, (3, 9), _block(5, 9, 1, 3))):
            with self.subTest(angle=angle):
                state = self.toggle(self.state, gap)
                state.place(*anchor, 2769 | (angle << 14))
                self.assertEqual(_wall(state).occupied, gap)
                state.place(*anchor, 2769 | ((angle ^ 2) << 14))
                self.assertFalse(find_shapes(_read(state)[0], PORT))
        for gap, anchor, word in ((SOUTH, (9, 14), 2500), (SOUTH, (9, 14), 11),
                                  (SOUTH, (8, 14), 2769),
                                  (_block(8, 14, 2, 1), (8, 13), 2769),
                                  (SOUTH, (5, 7), 0), (NORTH, (8, 7), 3975)):
            with self.subTest(anchor=anchor):
                state = self.toggle(self.state, gap)
                state.place(*anchor, word)
                self.assertFalse(find_shapes(_read(state)[0], PORT))
        overlap = self.docked()
        overlap.place(9, 13, 2769)
        self.assertFalse(find_shapes(_read(overlap)[0], PORT))

    def test_draw_and_fixed_extension_restore_only_unused_dock_flanks(self):
        state = self.docked()
        data, owned, *_ = _read(state)
        for style in (None, 0, 1, 2, 3):
            with self.subTest(style=style):
                drawn, edits, _ = _apply(state, self.base, join, _block(17, 9, 2, 2),
                                         style=style, dimensions=PORT)
                self.assertTrue(SPARE <= edits.keys())
                self.assertTrue(edits.keys().isdisjoint(NORTH | OCCUPIED))
                fixed, sites = extend_shape(data, (18, 9), (2, 2), PORT, owned,
                                            find_shapes(data, PORT), islands=True, style=style)
                self.assertEqual(sites, ((17, 9, "O"),))
                fixed = Snapshot(fixed)
                self.check_docks(drawn, NORTH | OCCUPIED)
                self.check_docks(fixed, NORTH | OCCUPIED)
                self.assertEqual(_wall(drawn), _wall(fixed))
                self.assertEqual(next_style(_read(drawn)[0], (10, 9), PORT), ((style or 0)+1) % 4)

    def test_fixed_live_job_requests_no_clear_or_place_on_existing_berths(self):
        state = self.docked()
        for angle in range(4):
            job = live_plan.plan(*state.request(12, 5, angle, 1480, islands=True),
                                 PORT, infrastructure=True)
            edits = live_plan.actions(job)
            self.assertEqual({p for p, action in edits.items() if action == 2}, _block(12, 6, 2, 2))
            self.assertTrue(SPARE <= edits.keys())
            self.assertTrue(edits.keys().isdisjoint(NORTH | OCCUPIED))

    def test_narrow_cut_and_shipping_lane_keep_both_berths_through_rejoining(self):
        state = _water(24)
        base = _read(state)[0]
        state, _, _ = _apply(state, base, join, _block(10, 16, 16, 8), dimensions=PORT)
        left, right = _block(10, 24, 3, 1), _block(23, 15, 3, 1)
        state = self.toggle(state, left)
        state.place(10, 23, 2769)
        state = self.toggle(state, right)
        for width in (3, 10):
            channel = _block(13, 16, width, 8)
            cut, edits, (_, shipping) = _apply(state, base, canal, channel, dimensions=PORT)
            self.assertEqual(shipping, width == 10)
            self.assertTrue(edits.keys().isdisjoint(left | right))
            west, east = find_shapes(_read(cut)[0], PORT)
            self.assertEqual(west[2].occupied, left)
            self.assertEqual(openings(east[2]).keys(), right)
            joined, edits, _ = _apply(cut, base, join, channel, dimensions=PORT)
            self.assertTrue(edits.keys().isdisjoint(left | right))
            self.assertEqual(_wall(joined), _wall(state))
            self.assertEqual(_wall(joined).occupied, left)
            self.assertEqual(openings(_wall(joined)).keys(), left | right)

    def test_trim_and_restyle_on_another_bank_preserve_all_gaps(self):
        state = self.docked()
        state, edits, _ = _apply(state, self.base, restyle, (10, 9), (10, 9), 2, dimensions=PORT)
        self.assertTrue(edits.keys().isdisjoint(SOUTH | NORTH))
        self.check_docks(state, SOUTH | NORTH)
        state, _, _ = _apply(state, self.base, trim, _block(15, 8, 2, 2), dimensions=PORT)
        self.check_docks(state, SOUTH | NORTH)
        data, owned, *_ = _read(state)
        self.assertEqual(next_style(data, (10, 9), PORT), 3)
        for operation, p in ((trim, (7, 8)), (join, (7, 7)), (join, (10, 14))):
            with self.assertRaisesRegex(TileError, "berth") as error:
                operation(data, self.base, owned, PORT, {p})
            self.assertIn(error.exception.tile, NORTH | SOUTH)

    def test_inner_returns_have_plain_stone_outer_corners_have_posts_and_legacy_loads(self):
        elbow_args = (_ocean(), self.base, elbow, (7, 7), (15, 15), False, 2)
        old, _, _ = _apply(*elbow_args)
        fresh, _, _ = _apply(*elbow_args, dimensions=PORT)
        original = _wall(old)
        corners = _wall(fresh)
        self.assertEqual(original, find_shapes(_read(old)[0])[0][2])
        self.assertNotEqual(corners, original)
        self.assertEqual({p: w >> 14 for p, w in corners.items()},
                         {p: w >> 14 for p, w in original.items()})
        for p in ((6, 6), (12, 10)):
            self.assertEqual(corners[p] & 0x3fff, 3981)
        for p in ((11, 10), (12, 11)):
            self.assertEqual(corners[p] & 0x3fff, 3974)
        for p in ((6, 7), (7, 6)):
            self.assertEqual(corners[p] & 0x3fff, 3975)
        (block, _, strict), = find_shapes(_read(fresh)[0])
        self.assertEqual(strict, corners)
        cleared, _, _ = _apply(fresh, self.base, trim, block, dimensions=PORT)
        self.assertEqual(_read(cleared)[0], self.base)


if __name__ == "__main__":
    unittest.main()
