"""Flexible waterfronts tested at the QPL2/QOK2 boundary on synthetic islands."""

from itertools import product
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes, find_decks
from anno1503_overhaul.culture_buildings.quay_shape import check_basin
from anno1503_overhaul.culture_buildings.reclamation import _corners
import test_culture_district as district
from test_culture_live_plan import Snapshot, SHAPES, SIZES
from test_culture_quay_edges import _island
from test_culture_reclamation import island


def _block(x, y, w, h):
    return set(product(range(x, x+w), range(y, y+h)))


def _water(*, vertical=False, south=26):
    return Snapshot(_island(district.save(sites=(), vertical=vertical, south=south)))


def _isle(state):
    return live_plan._snapshot(*state.request(4, 4))[0]


def _rotate(x, y, turns, w=1, h=1):
    for _ in range(turns):
        x, y, w, h = district.N-y-h, x, h, w
    return x, y


class FlexibleQuays(unittest.TestCase):
    def test_new_sizes_on_every_shore_and_angle(self):
        for side, ident, angle in product("NESW", (1487, 1488, 1489), range(4)):
            with self.subTest(side=side, ident=ident, angle=angle):
                state = Snapshot(island(side))
                w, h = SHAPES[ident]
                if angle % 2:
                    w, h = h, w
                x, y = 14-w if side == "E" else 10, 14-h if side == "S" else 10
                reply = live_plan.plan(*state.request(x, y, angle, ident), SHAPES)
                edits = state.apply(self, x, y, angle=angle, ident=ident, sizes=SHAPES)
                self.assertEqual(live_plan.actions(reply), edits)
                (tiles, shore, rim), = find_shapes(_isle(state))
                self.assertEqual((tiles, shore), (_block(x, y, w, h), side))
                self.assertEqual({p: a for p, a in edits.items() if a > 2}, rim)
                self.assertEqual(sum(a & 0x3fff == 3981 for a in rim.values()), 2)
                self.assertTrue(tiles.isdisjoint(rim))

    def test_l_then_u_then_narrow_extension_survive_snapshot_round_trips(self):
        for turns, shore in enumerate("NESW"):
            state = _water(vertical=bool(turns % 2))
            occupied = set()
            expected = set()
            for step, (x, y, ident, angle, corner_count) in enumerate((
                    (12, 10, 1489, 0, 2), (12, 19, 1488, 0, 4), (18, 19, 1488, 0, 6),
                    (12, 23, 1487, 1, 6))):
                with self.subTest(shore=shore, step=step):
                    w, h = SHAPES[ident]
                    if angle % 2:
                        w, h = h, w
                    site = _rotate(x, y, turns, w, h)
                    edits = state.apply(self, *site, angle=(turns+angle) % 4, ident=ident, sizes=SHAPES)
                    new = {_rotate(u, v, turns) for u, v in _block(x, y-int(step > 0), w, h)}
                    self.assertTrue(expected.isdisjoint(edits))
                    self.assertEqual({p for p, a in edits.items() if a == 2}, new)
                    expected.update(new)
                    if step == 0:
                        state.place(*_rotate(14, 12, turns, 3, 3), 1620)
                        state.place(*_rotate(13, 10, turns), 2500)
                        occupied = {_rotate(14, 12, turns, 3, 3), _rotate(13, 10, turns)}
                    data = _isle(state)
                    (tiles, side, wall), = find_shapes(data)
                    self.assertEqual((tiles, side), (expected, shore))
                    self.assertTrue(occupied <= tiles)
                    self.assertTrue(tiles.isdisjoint(wall))
                    corners = {p: word >> 14 for p, word in wall.items() if word & 0x3fff == 3981}
                    self.assertEqual(len(corners), corner_count)
                    if step >= 1:
                        self.assertEqual(corners[_rotate(14, 18, turns)], (0-turns) % 4)
                        self.assertFalse(find_decks(data))
                    if step >= 2:
                        self.assertEqual(corners[_rotate(17, 18, turns)], (3-turns) % 4)
                        for u, v in _block(15, 19, 2, 4):
                            self.assertNotIn(_rotate(u, v, turns), tiles | wall.keys())
                    # No cached shape or stored metadata in the next request.
                    state = Snapshot(data)
                    self.assertEqual(find_shapes(_isle(state)), ((tiles, side, wall),))

    def test_side_projection_uses_water_in_the_bounding_box_and_no_fictitious_shore(self):
        state = _water()
        state.apply(self, 14, 10, ident=1489, sizes=SHAPES)
        state.apply(self, 9, 16, ident=1488, angle=1, sizes=SHAPES)
        (tiles, side, rim), = find_shapes(_isle(state))
        self.assertEqual(tiles, _block(14, 10, 8, 8) | _block(10, 16, 4, 2))
        self.assertEqual(side, "N")
        self.assertNotIn((10, 10), tiles | rim.keys())
        self.assertEqual(rim[11, 15] >> 14, 2)
        self.assertEqual(rim[9, 15], 3981 | (2 << 14))

    def test_one_column_overhang_leaves_room_for_both_bridge_ends_and_a_span(self):
        state = _water()
        state.apply(self, 10, 10, ident=1489, sizes=SHAPES)
        for x in (10, 17):
            state.apply(self, x, 19, ident=1488, sizes=SHAPES)
        data, _, _, heights, *_ = live_plan._snapshot(*state.request(4, 4))
        (deck, _, rim), = find_shapes(data)
        self.assertEqual((len(deck), len(rim)), (80, 44))
        # A plain walkable pier faces the approaches on either side.
        self.assertEqual([rim[x, 20] & 0x3fff for x in (12, 16)], [3974, 3974])
        for x, word in ((13, 1490), (14, 1486), (15, 1490 | 0x8000)):
            self.assertNotIn((x, 20), deck | rim.keys())
            self.assertTrue(any(16 <= level < 48 for level in _corners(heights, state.width, x, 20)))
            state.place(x, 20, word)
        self.assertEqual(find_shapes(_isle(state)), find_shapes(data))

    def test_standard_partial_extension_and_legacy_full_row(self):
        state = _water()
        state.apply(self, 10, 10, ident=1481, angle=1)
        request = state.request(10, 15)
        with self.assertRaisesRegex(ValueError, "Incomplete row"):
            live_plan.plan(*request, SIZES)
        with self.assertRaisesRegex(ValueError, "Incomplete row"):
            live_plan.plan(*request, SHAPES, flexible=False)
        partial = live_plan.actions(live_plan.plan(*request, SHAPES))
        self.assertEqual({p for p, a in partial.items() if a == 2}, _block(10, 14, 4, 4))
        state.place(10, 15, 1479)
        state.apply(self, 14, 15, sizes=SHAPES, count=2)
        (tiles, _, _), = find_shapes(_isle(state))
        self.assertEqual(tiles, _block(10, 10, 8, 8))

    def test_protect_navigable_u_and_separate_banks(self):
        state = _water()
        for x, y, ident, angle in ((10, 10, 1481, 1), (19, 10, 1481, 1),
                                    (10, 15, 1488, 0), (22, 15, 1479, 0)):
            state.apply(self, x, y, ident=ident, angle=angle, sizes=SHAPES)
        with self.assertRaisesRegex(ValueError, "eight open"):
            live_plan.plan(*state.request(13, 16, 0, 1487), SHAPES)
        separated = _water(south=24)
        separated.apply(self, 10, 10, sizes=SHAPES)
        separated.apply(self, 10, 24, sizes=SHAPES)
        with self.assertRaisesRegex(ValueError, "eight open"):
            live_plan.plan(*separated.request(10, 15, 1, 1487), SHAPES)
        # A proposed loop enclosing its own basin is never an open U.
        pool = _block(1, 1, 10, 10) - _block(3, 3, 6, 6)
        with self.assertRaisesRegex(ValueError, "closed pool"):
            check_basin(set(), pool)

    def test_queued_district_cannot_squeeze_a_new_narrow_quay(self):
        state = _water()
        state.apply(self, 10, 10, ident=1487, sizes=SHAPES)
        state.place(20, 10, 1479)
        with self.assertRaisesRegex(ValueError, "eight open"):
            live_plan.plan(*state.request(24, 10), SHAPES)
        state.place(20, 10, 2)
        with self.assertRaisesRegex(ValueError, "incomplete footprint"):
            live_plan.plan(*state.request(24, 10), SHAPES)
        for u, v in _block(20, 10, 4, 4):
            state.place(u, v, 0)
        state.place(21, 10, 1479)
        state.apply(self, 25, 10, count=2, sizes=SHAPES)
        self.assertEqual(len(find_shapes(_isle(state))), 2)

    def test_incomplete_or_substituted_walls_are_not_owned_by_the_planner(self):
        for point, word in (((12, 18), 0), ((12, 18), 3981 | (3 << 14)),
                            ((18, 18), 1490), ((9, 21), 1477)):
            with self.subTest(point=point, word=word):
                state = _water()
                state.apply(self, 10, 10, ident=1489, sizes=SHAPES)
                state.apply(self, 10, 19, ident=1488, sizes=SHAPES)
                state.place(*point, word)
                self.assertFalse(find_shapes(_isle(state)))
                with self.assertRaises(ValueError):
                    live_plan.plan(*state.request(16, 19, 0, 1488), SHAPES)

    def test_tile_feedback_covers_new_deck_wall_slope_and_existing_ownership(self):
        for point, obstruction in (((16, 17), 11), ((13, 18), 11), ((12, 19), 1490),
                                   ((15, 12), 1490)):
            with self.subTest(point=point, obstruction=obstruction):
                state = _water()
                state.place(*point, obstruction)
                with self.assertRaises(ValueError) as error:
                    live_plan.plan(*state.request(ident=1489), SHAPES)
                self.assertEqual(error.exception.tile, point)
        state = _water()
        state.apply(self, 10, 10, ident=1489, sizes=SHAPES)
        state.place(16, 13, 2, owner=15)
        with self.assertRaisesRegex(ValueError, "must own") as error:
            live_plan.plan(*state.request(10, 19, 0, 1488), SHAPES)
        self.assertEqual(error.exception.tile, (16, 13))

    def test_new_sizes_require_matching_installed_entries_and_leave_no_plans(self):
        for ident in (1487, 1488, 1489):
            state = _water()
            request = state.request(ident=ident)
            for stale in (SIZES, {**SHAPES, ident: (1, 1)}):
                with self.assertRaisesRegex(ValueError, "Invalid live foundation type"):
                    live_plan.plan(*request, stale)
            state.place(23, 10, 1479)
            messages = []
            reply = live_plan.responder(SHAPES, messages.append)(*state.request(ident=ident))
            self.assertEqual(reply, live_plan.DECLINE)
            self.assertIn("No foundation built or charged", messages[-1])
            self.assertIn("pending 4×4", messages[-1])
        for bad in (live_plan.DECLINE, bytes(16)):
            with self.assertRaises(ValueError):
                live_plan.actions(bad)


if __name__ == "__main__":
    unittest.main()
