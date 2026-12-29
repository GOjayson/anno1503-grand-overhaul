"""Replay narrow splits and paid dredging against the live island planes."""

from itertools import product
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan, live_trim
from anno1503_overhaul.culture_buildings.quay import CANAL
from anno1503_overhaul.culture_buildings.quay_canal import canal
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes
from anno1503_overhaul.culture_buildings.quay_join import join
from anno1503_overhaul.culture_buildings.quay_trim import trim
from anno1503_overhaul.culture_buildings.reclamation import _corners
from test_culture_district import save
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_edges import _island
import test_culture_quay_join as joining
from test_culture_quay_shape import _block, _isle
from test_culture_quay_trim import _cut


def _water(bed=0, vertical=False):
    return Snapshot(_island(save(sites=(), south=31, bed=bed, vertical=vertical)))


class Canals(unittest.TestCase):
    def replay(self, state, original, area, *, free=False, lane=False):
        data, owned, _, terrain, paint, *_ = live_plan._snapshot(*state.request(4, 4))
        planner = trim if free else canal
        job = planner(data, original, owned, SHAPES, area)
        self.assertEqual(job, planner(data, original, owned, SHAPES, reversed(sorted(area))))
        heights, gfx, edits, soil, *shipping = job
        self.assertEqual(shipping, [] if free else [lane])
        width = state.width
        for i, z in enumerate(heights):
            x, y = point = i % width, i // width
            self.assertLessEqual(z, terrain[i])
            if point not in edits:
                self.assertEqual(gfx[2*i:2*i+2], paint[2*i:2*i+2])
                self.assertEqual(soil[i], state.soil[i] & 15)
                if x < width-1 and y < state.height-1:
                    self.assertEqual(_corners(heights, width, x, y), _corners(terrain, width, x, y))
            else:
                action = edits[point]
                state.place(x, y, 0 if action == 1 else action)
            state.terrain[i+y] = z
        state.soil[:] = soil
        state.textures[:] = gfx
        return Snapshot(_isle(state))

    def test_free_split_shares_slopes_then_either_bank_can_be_removed(self):
        for coast, gap in product((False, True), range(3, 8)):
            with self.subTest(coast=coast, gap=gap):
                state = _water()
                original = _isle(state)
                y = 10 if coast else 16
                for x in (10, 19):
                    state.apply(self, x, y, ident=1489, sizes=SHAPES, islands=True, offshore=not coast)
                state = self.replay(state, original, _block(12, y, gap, 8), free=True)
                banks = _block(10, y, 2, 8), _block(12+gap, y, 14-gap, 8)
                self.assertEqual(tuple(deck for deck, _, _ in find_shapes(_isle(state))), banks)
                for left, right in (banks, banks[::-1]):
                    saved = _cut(self, Snapshot(_isle(state)), original, left)
                    self.assertEqual(_isle(_cut(self, saved, original, right)), original)

    def test_paid_cut_deepens_only_the_lane_and_allows_rejoining_in_both_axes(self):
        for vertical, gap in product((False, True), (3, 5, 9, 10, 11)):
            with self.subTest(vertical=vertical, gap=gap):
                state = _water(24, vertical)
                original = _isle(state)
                def xy(x, y):
                    return (y, x) if vertical else (x, y)

                for x in (10, 19):
                    state.apply(self, *xy(x, 16), ident=1489, sizes=SHAPES, islands=True, offshore=True)
                area = {xy(x, y) for x, y in _block(12, 16, gap, 8)}
                state = self.replay(state, original, area, lane=gap >= 10)
                data, owned, _, levels, *_ = live_plan._snapshot(*state.request(4, 4))
                self.assertEqual(len(find_shapes(data)), 2)
                if gap == 10:
                    self.assertEqual([levels[v*state.width+u] for u, v in (xy(i, 20) for i in range(12, 23))],
                                     [48, 32, 16, 8, 8, 8, 8, 8, 16, 32, 48])
                heights, _, edits, offshore = join(data, original, owned, SHAPES, area)
                self.assertTrue(offshore)
                self.assertEqual({p for p, action in edits.items() if action == 2}, area)
                self.assertTrue(all(_corners(heights, state.width, *p) == (48,)*4 for p in area))
                # The paid changes must also leave both halves removable.
                for deck, _, _ in find_shapes(data):
                    state = _cut(self, state, original, deck)
                self.assertEqual(find_shapes(_isle(state)), ())

    def test_water_only_keeps_terrain_texture_and_depth_after_snapshot(self):
        state = _water(32)
        original = _isle(state)
        area = _block(15, 18, 8, 8)
        survey = []
        def capture(lane, deep, width):
            survey.append((lane[1:], deep, width))
        data, owned, *_ = live_plan._snapshot(*state.request(4, 4))
        heights = canal(data, original, owned, SHAPES, area, survey=capture)[0]
        self.assertEqual(len(survey), 1)
        self.assertEqual(survey[0][1:], (heights, state.width))
        job = live_trim.job(*state.request(22, 25, ident=CANAL, islands=True),
                            SHAPES, (original, bytes(state.width*state.height)), (15, 18))
        self.assertEqual(job[:4], b"QCAN")
        self.assertEqual(unpack_from("<HBB", job, 16), (64, 1, 0))
        state = self.replay(state, original, area, lane=True)
        data, owned, _, levels, paint, *_ = live_plan._snapshot(*state.request(4, 4))
        self.assertEqual(find_shapes(data), ())
        for x, y in area:
            z = _corners(levels, state.width, x, y)
            self.assertLessEqual(max(z)-min(z), 16)
            self.assertEqual(paint[2*(y*state.width+x)+1], 23)
        with self.assertRaisesRegex(ValueError, "No shoal"):
            canal(data, original, owned, SHAPES, area, survey=capture)
        self.assertEqual(survey, [survey[0]]*2)

    def test_paid_crosscut_can_create_one_island_and_protects_bridge_approaches(self):
        for vertical in (False, True):
            with self.subTest(vertical=vertical):
                def xy(x, y):
                    return (y, x) if vertical else (x, y)

                state = _water(24, vertical)
                original = _isle(state)
                for y in (10, 19):
                    state.apply(self, *xy(10, y), ident=1489, sizes=SHAPES, islands=True)
                area = {xy(x, y) for x, y in _block(10, 12, 8, 10)}
                data, owned, *_ = live_plan._snapshot(*state.request(4, 4))
                with self.assertRaisesRegex(ValueError, "connected"):
                    trim(data, original, owned, SHAPES, area)
                for y in (11, 22):
                    occupied = Snapshot(data)
                    occupied.place(*xy(13, y), 1490)
                    with self.assertRaisesRegex(ValueError, "landing"):
                        canal(_isle(occupied), original, owned, SHAPES, area)
                state.place(*xy(13, 24), 1490)
                state = self.replay(state, original, area, lane=True)
                data, _, _, _, _, objects, _ = live_plan._snapshot(*state.request(4, 4))
                self.assertEqual(objects[xy(13, 24)], 1490)
                self.assertEqual([side for _, side, _ in find_shapes(data)], ["W" if vertical else "N", "O"])

    def test_water_selection_rejects_land_unowned_resources_and_occupied_mouth(self):
        state = _water(24)
        original = _isle(state)
        data, owned, *_ = live_plan._snapshot(*state.request(4, 4))
        area = _block(15, 18, 8, 8)
        for invalid in (set(), _block(13, 9, 8, 8), _block(2, 16, 8, 8), _block(4, 4, 17, 16),
                        area - {(16, 18)}):
            with self.assertRaises(ValueError):
                canal(data, original, owned, SHAPES, invalid)
        with self.assertRaisesRegex(ValueError, "own"):
            canal(data, original, set(owned) - {(14, 20)}, SHAPES, area)
        for pos, ident in (((16, 19), 11), ((17, 18), 1477), ((23, 21), 1486)):
            occupied = Snapshot(data)
            occupied.place(*pos, ident)
            with self.assertRaises(ValueError):
                canal(_isle(occupied), original, owned, SHAPES, area)
        clear = _water()
        with self.assertRaisesRegex(ValueError, "No shoal"):
            canal(_isle(clear), _isle(clear), owned, SHAPES, area)

    def test_fill_dredged_water_remove_and_build_wider_over_the_old_shoulder(self):
        helper = joining.CustomQuays()
        for bed in (16, 24, 32):
            with self.subTest(bed=bed):
                state = _water(bed)
                original = _isle(state)
                state = self.replay(state, original, _block(15, 18, 8, 8), lane=True)
                strip = _block(15, 18, 2, 7)
                state, _ = helper.apply(state, original, strip, offshore=True)
                state = _cut(self, state, original, strip)
                wider = _block(10, 18, 19, 10)
                state, _ = helper.apply(state, original, wider, offshore=True)
                (deck, _, _), = find_shapes(_isle(state))
                self.assertEqual(deck, wider)


if __name__ == "__main__":
    unittest.main()
