"""Owned islands and mixed coastlines, using only synthetic live snapshots."""

from itertools import product
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan
from anno1503_overhaul.culture_buildings.quay import PLAN_SIZES
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes
from anno1503_overhaul.culture_buildings.quay_shape import landing, surrounding
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_shape import _block, _isle, _water
from test_culture_reclamation import island


SIZES = {**SHAPES, **dict.fromkeys(live_plan._PATHS, (1, 1))}


def _reload(state):
    data = _isle(state)
    result = Snapshot(data)
    if find_shapes(data) != find_shapes(_isle(result)):
        raise AssertionError("Reconstructed deck changed after sector serialization")
    return result


class CoastalIslands(unittest.TestCase):
    def build(self, state, x, y, ident=1479, angle=0, *, offshore=False, dry=0):
        reply = live_plan.plan(*state.request(x, y, angle, ident, islands=True), SIZES)
        self.assertEqual(reply[12:16], bytes((1, offshore, dry, 0)))
        self.assertEqual(live_plan.actions(reply), state.apply(
            self, x, y, angle=angle, ident=ident, islands=True, sizes=SIZES, offshore=offshore, dry=dry))
        return _reload(state)

    def test_islands_on_all_rotations_have_four_complete_walls(self):
        for ident, angle in product(PLAN_SIZES, range(4)):
            with self.subTest(ident=ident, angle=angle):
                state = self.build(_water(south=31), 14, 17, ident, angle, offshore=True)
                w, h = PLAN_SIZES[ident]
                if angle % 2:
                    w, h = h, w
                (tiles, side, rim), = find_shapes(_isle(state))
                self.assertEqual(tiles, _block(14, 17, w, h))
                self.assertEqual(side, "O")
                self.assertFalse(landing(tiles, side))
                self.assertEqual(rim.keys(), surrounding(tiles))
                self.assertEqual({p: word >> 14 for p, word in rim.items() if word & 0x3fff == 3981}, {
                    (13, 16): 2, (14+w, 16): 1, (13, 17+h): 3, (14+w, 17+h): 0})

    def test_all_four_extensions_preserve_occupied_paving_and_charge_offshore(self):
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            with self.subTest(dx=dx, dy=dy):
                state = self.build(_water(south=31), 16, 19, offshore=True)
                state.place(16, 19, 1620)
                state.place(19, 19, 1482)
                state = self.build(state, 16+dx*5, 19+dy*5, offshore=True)
                data, _, _, _, _, objects, _ = live_plan._snapshot(*state.request(4, 4))
                (tiles, side, rim), = find_shapes(data)
                self.assertEqual((objects[16, 19], objects[19, 19]), (1620, 1482))
                self.assertEqual(side, "O")
                self.assertEqual(tiles, _block(16, 19, 4, 4) | _block(16+dx*4, 19+dy*4, 4, 4))
                self.assertEqual(rim.keys(), surrounding(tiles))
                self.assertTrue(tiles.isdisjoint(rim))

    def test_offshore_compound_deck_and_channel_clearance(self):
        state = self.build(_water(south=31), 10, 16, 1489, offshore=True)
        for x in (10, 16):
            state = self.build(state, x, 25, 1488, offshore=True)
        (tiles, side, rim), = find_shapes(_isle(state))
        self.assertEqual((len(tiles), side), (80, "O"))
        self.assertEqual(rim.keys(), surrounding(tiles))
        self.assertTrue((tiles | rim.keys()).isdisjoint(_block(13, 25, 2, 4)))
        with self.assertRaisesRegex(ValueError, "eight open"):
            live_plan.plan(*state.request(27, 16, islands=True), SIZES)
        second = self.build(state, 28, 16, offshore=True)
        self.assertEqual(len(find_shapes(_isle(second))), 2)

    def test_keep_flat_paths_soil_texture_and_dry_cells(self):
        for ident in sorted(live_plan._PATHS):
            with self.subTest(path=ident):
                state = Snapshot(island())
                state.place(11, 9, ident | 0x4000)
                before = bytes(state.cells)
                edits = state.apply(self, 10, 9, islands=True, sizes=SIZES, dry=4)
                (tiles, side, _), = find_shapes(_isle(_reload(state)))
                self.assertEqual((tiles, side), (_block(10, 10, 4, 3), "N"))
                for x in range(10, 14):
                    pos = 9*state.width+x
                    self.assertNotIn((x, 9), edits)
                    self.assertEqual(before[8*pos:8*pos+8], state.cells[8*pos:8*pos+8])
                    self.assertEqual((state.soil[pos], state.textures[2*pos:2*pos+2]), (0xf9, bytes(2)))

    def test_coastal_overlaps_and_one_wet_tile_on_each_shore(self):
        for side, angle in product("NESW", range(4)):
            with self.subTest(side=side, angle=angle):
                state = Snapshot(island(side))
                x = 9 if side == "W" else 11 if side == "E" else 10
                y = 9 if side == "N" else 11 if side == "S" else 10
                state = self.build(state, x, y, angle=angle, dry=4)
                (tiles, actual, _), = find_shapes(_isle(state))
                self.assertEqual((len(tiles), actual), (12, side))
        state = self.build(Snapshot(island()), 10, 9, 1487, dry=1)
        (tiles, side, _), = find_shapes(_isle(state))
        self.assertEqual((tiles, side), ({(10, 10)}, "N"))

    def test_single_land_contact_is_coastal_even_without_dry_overlap(self):
        change = {(x, y): 40 for x in range(12, 17) for y in (9, 10)}
        state = Snapshot(island(edits=change))
        state.place(10, 9, 2520)
        state = self.build(state, 10, 10)
        state = self.build(state, 10, 15, 1488)
        data, _, _, heights, _, objects, _ = live_plan._snapshot(*state.request(4, 4))
        (tiles, side, rim), = find_shapes(data)
        self.assertEqual(side, "C")
        self.assertEqual(landing(tiles, side, heights, state.width), {(10, 9)})
        self.assertEqual(objects[10, 9], 2520)
        self.assertIn((11, 9), rim)

    def test_stepped_shore_preserves_path_and_odd_wet_footprint(self):
        state = Snapshot(island(edits={(12, 11): 48, (13, 11): 48}))
        state.place(12, 10, 1482)
        state = self.build(state, 10, 10, dry=1)
        (tiles, side, rim), = find_shapes(_isle(state))
        self.assertEqual(tiles, _block(10, 10, 4, 4) - {(12, 10)})
        self.assertEqual(side, "C")
        self.assertNotIn((12, 10), rim)
        state = self.build(state, 10, 15, 1488)
        self.assertEqual(len(find_shapes(_isle(state))[0][0]), 23)

    def test_block_land_only_occupied_sites_unowned_work_and_damaged_walls(self):
        for point, ident, owner in (((11, 9), 1620, 6), ((11, 9), 2, 15),
                                    ((10, 10), 2500, 6), ((11, 9), 11, 6)):
            with self.subTest(point=point, ident=ident):
                state = Snapshot(island())
                state.place(*point, ident, owner=owner)
                with self.assertRaises(ValueError):
                    live_plan.plan(*state.request(10, 9, islands=True), SIZES)
        with self.assertRaisesRegex(ValueError, "level land only"):
            live_plan.plan(*Snapshot(island()).request(10, 6, islands=True), SIZES)
        state = _water(south=31)
        state.place(12, 20, 0, owner=15)
        with self.assertRaisesRegex(ValueError, "must own"):
            live_plan.plan(*state.request(15, 19, islands=True), SIZES)
        state = self.build(_water(south=31), 15, 19, offshore=True)
        state.place(14, 18, 0)
        self.assertFalse(find_shapes(_isle(state)))
        with self.assertRaises(ValueError):
            live_plan.plan(*state.request(15, 24, islands=True), SIZES)

    def test_guard_flags_and_legacy_rules(self):
        state = _water(south=31)
        for x, y in ((10, 9), (15, 19)):
            with self.assertRaises(ValueError):
                live_plan.plan(*state.request(x, y), SIZES)
        head, body = state.request(15, 19, islands=True)
        for flags in (2, 3, 0x100):
            with self.assertRaises(ValueError):
                live_plan.plan(head[:22]+flags.to_bytes(2, "little")+head[24:], body, SIZES)
        state.place(24, 10, 1479)
        with self.assertRaisesRegex(ValueError, "pending"):
            live_plan.plan(*state.request(10, 9, islands=True), SIZES)


if __name__ == "__main__":
    unittest.main()
