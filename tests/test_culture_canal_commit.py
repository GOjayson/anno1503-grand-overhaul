"""Replay custom paving and dredging through the QF14 city and pipe protocol."""

from itertools import product
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings.quay import CANAL, DRAW
from anno1503_overhaul.culture_buildings.quay_edges import _PIERS
import test_culture_live_commit as host
import test_culture_trim_commit as removal
from test_culture_island_commit import ocean
from test_culture_live_plan import Snapshot
from test_culture_quay_shape import _block, _water
from test_culture_reclamation import island, N


def _shoal():
    return Snapshot(island(edits=dict.fromkeys(product(range(N), repeat=2), 32)))


class CanalCommit(removal.TrimCommit):
    """The inherited removal cases must also pass with the new Frame marker."""

    sizes = {**removal.TrimCommit.sizes, DRAW: (1, 1), CANAL: (1, 1)}

    def setUp(self):
        super().setUp()
        self.vm.mem_write(host.MARKER, b"QF14")

    def record_shore(self):
        key = self.world_guid + pack("<4H", host.LEFT, host.TOP, self.state.width, self.state.height)
        self.respond.seabed.get(key, capture=self.state.request()[1])
        self.reopen()

    def select(self, tool, start, end, paid, angle=0):
        self.assertTrue(self.hover(*start, tool, angle), self.events)
        self.assertEqual(self.click(*start, tool, angle=angle), b"", self.events)
        self.assertEqual(self.respond.trim.start, start)
        self.assert_untouched()
        self.assertTrue(self.hover(*end, tool, angle), self.events)
        self.assertIsNotNone(self.respond.trim.ready)
        magic = b"QDRW" if tool == DRAW else b"QCAN"
        self.assertEqual(self.respond.trim.ready[1][:4], magic)
        feedback = unpack("<8H4i", self.vm.mem_read(host.FEEDBACK, 32))
        self.assertEqual(feedback[:6], (tool, host.LEFT+end[0], host.TOP+end[1], angle, 1, paid))
        self.assertEqual(feedback[8:], (
            host.LEFT+min(start[0], end[0]), host.TOP+min(start[1], end[1]),
            host.LEFT+max(start[0], end[0])+1, host.TOP+max(start[1], end[1])+1))
        self.assert_untouched()

    def test_draw_coastal_overlap_keeps_paths_and_charges_only_wet_tiles(self):
        self.state.place(11, 9, 2500)
        self.select(DRAW, (12, 12), (10, 9), 9)
        self.assertEqual(self.click(10, 9, DRAW, angle=0), bytes(4), self.events)
        self.assertIsNone(self.respond.trim.start)
        self.check_payment(1, tiles=9)
        self.assertEqual({(x, y) for word, x, y, *_ in self.placed if word == 2}, _block(10, 10, 3, 3))
        self.assertTrue(all(y >= 10 for _, _, y, *_ in self.placed))
        self.assertFalse(self.cleared)

    def test_draw_single_offshore_tile_rounds_each_material_once_at_all_angles(self):
        self.state = ocean()
        for angle, point in enumerate(product((3, N-5), repeat=2)):
            with self.subTest(angle=angle, point=point):
                self.reset_accounts()
                self.select(DRAW, point, point, 1, angle)
                self.assertEqual(self.click(*point, DRAW, angle=angle), bytes(4), self.events)
                self.assertEqual(len(self.placed), 9)
                self.assertEqual([(x, y) for word, x, y, *_ in self.placed if word == 2], [point])
                self.assertEqual(self.vm.mem_read(host.PLAYER+0x98, 4), pack("<I", 49700))
                for i, units in enumerate((2, 3, 5)):
                    address = host.CITY+0x478+12*(41+i)
                    self.assertEqual(self.vm.mem_read(address, 4), pack("<I", 256*(600-units)))
                    self.assertEqual(self.vm.mem_read(address+8, 2), pack("<H", 256*units))
                    self.assertEqual(self.vm.mem_read(host.CITY+0x71C+8*i, 4), pack("<I", 256*units))

    def test_draw_meets_two_existing_walls_and_repaints_under_occupied_deck(self):
        self.state = _water(south=31)
        self.record_shore()
        for x in (8, 22):
            self.state.apply(self, x, 16, sizes=self.sizes, islands=True, offshore=True)
        occupants = {(8, 16): 1620, (23, 16): 1620, (11, 18): 2500, (22, 17): 1482}
        for point, word in occupants.items():
            self.state.place(*point, word)
        self.select(DRAW, (11, 17), (22, 18), 20)
        self.assertEqual(self.click(22, 18, DRAW, angle=0), bytes(4), self.events)
        self.check_payment(1, tiles=30)
        self.assertEqual({(x, y) for word, x, y, *_ in self.placed if word == 2}, _block(12, 17, 10, 2))
        self.assertTrue(set(product((12, 21), (17, 18))) <= set(self.cleared))
        touched = set(self.cleared) | {(x, y) for _, x, y, *_ in self.placed}
        self.assertTrue(occupants.keys().isdisjoint(touched))
        repainted = []
        for x, y in occupants:
            i = y*self.state.width+x
            self.assertEqual(self.vm.mem_read(host.CELLS+8*i, 8), self.state.cells[8*i:8*i+8])
            self.assertEqual(self.vm.mem_read(host.SOIL+i, 1)[0], self.state.soil[i])
            new = self.planes["paint"].get((x, y))
            if new and new != self.state.textures[2*i:2*i+2]:
                repainted.append((x, y))
        self.assertTrue(repainted)

    def test_canal_lowers_shoal_and_charges_selection_only(self):
        self.state = _shoal()
        self.select(CANAL, (9, 10), (16, 13), 32)
        self.assertEqual(self.click(16, 13, CANAL, angle=0), bytes(4), self.events)
        self.check_payment(1, tiles=64)
        self.assertFalse(self.cleared or self.placed)
        self.assertEqual(self.planes["height"][12, 12], b"\x08")
        self.assertEqual(self.planes["paint"][12, 12][1], 23)
        self.assertTrue(any(op == "water" for op, *_ in self.writes))

    def test_blind_cut_is_charged_once_and_sets_side_posts_and_a_centre_stair(self):
        from anno1503_overhaul.culture_buildings.quay import BERTH
        self.sizes = {**self.sizes, BERTH: (1, 1), 1355: (2, 2)}
        self.state = ocean()
        self.record_shore()
        self.respond.infrastructure = self.respond.trim.infrastructure = True
        self.state.apply(self, 8, 8, ident=1489, sizes=self.sizes, islands=True, offshore=True)
        self.select(CANAL, (10, 8), (14, 11), 20)
        self.assertTrue(self.respond.trim.channel.landing)
        self.assertEqual(self.click(14, 11, CANAL, angle=0), bytes(4), self.events)
        self.check_payment(1, tiles=40)
        face = {(x, y): word for word, x, y, *_ in self.placed}
        self.assertEqual(face[12, 11], 3977)
        self.assertEqual((face[10, 8], face[14, 8]), (3982, 3982))
        self.assertTrue(set(face).isdisjoint(_block(11, 8, 3, 3)))

    def test_canal_splits_a_deck_into_two_banks_without_clearing_a_road(self):
        self.state = ocean()
        self.record_shore()
        self.state.apply(self, 8, 8, ident=1489, sizes=self.sizes, islands=True, offshore=True)
        self.state.place(14, 11, 2500)
        self.select(CANAL, (10, 8), (12, 15), 24)
        self.assertEqual(self.click(12, 15, CANAL, angle=0), bytes(4), self.events)
        self.check_payment(1, tiles=48)
        self.assertTrue(self.cleared)
        self.assertTrue(all(word in _PIERS for word, *_ in self.placed))
        walls = {(x, y) for _, x, y, *_ in self.placed}
        self.assertTrue(set(product((10, 12), range(8, 16))) <= walls)
        self.assertTrue(set(product((11, 14), range(8, 16))).isdisjoint(walls))
        self.assertNotIn((14, 11), self.cleared)
        self.assertLess(self.planes["height"][11, 11][0], 48)

    def test_ship_after_green_preview_prevents_both_mutations_and_debits(self):
        self.state = _shoal()
        for tool in (DRAW, CANAL):
            with self.subTest(tool=tool):
                self.select(tool, (9, 9), (15, 13), 35)
                self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+10.5, host.TOP+12.5))
                self.assertEqual(self.click(15, 13, tool, angle=0), pack("<I", 21), self.events)
                self.assert_untouched()
                self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", 634.5, 482.5))

    def test_insufficient_money_or_materials_after_preview_preserve_every_account(self):
        self.state = _shoal()
        for tool, rate in ((DRAW, 3), (CANAL, 4)):
            for i, address in enumerate((host.PLAYER+0x98, *(host.CITY+0x478+12*k for k in (41, 42, 43)))):
                with self.subTest(tool=tool, counter=i):
                    self.select(tool, (10, 10), (12, 12), 9)
                    original = bytes(self.vm.mem_read(address, 4))
                    required = 9*100*rate if not i else 256*((9*rate*i+1)//2)
                    low = pack("<I", required-1)
                    self.vm.mem_write(address, low)
                    self.assertEqual(self.click(12, 12, tool, angle=0), pack("<I", 22+i), self.events)
                    self.assertEqual(self.vm.mem_read(address, 4), low)
                    self.vm.mem_write(address, original)
                    self.assert_untouched()

    def test_new_tools_keep_the_frame_and_network_guards(self):
        for tool in (DRAW, CANAL):
            self.vm.mem_write(host.MARKER, b"QF12")
            self.assertIsNone(self.click(13, 13, tool, angle=0))
            self.assert_untouched()
            self.vm.mem_write(host.MARKER, b"QF14")
            for slot in (0xC6C10, 0xC6C18):
                self.vm.mem_write(host.FRAME+slot, pack("<Q", 1))
                self.assertIsNone(self.click(13, 13, tool, angle=0))
                self.assert_untouched()
                self.vm.mem_write(host.FRAME+slot, bytes(8))


if __name__ == "__main__":
    unittest.main()
