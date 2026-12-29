"""Pass QF18 preview geometry through both the native city command and Frame renderer."""

from itertools import product
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import quay_outline
from anno1503_overhaul.culture_buildings.quay import (
    AUTO_RAISED, DISTRICT_TOOLS, DRAW, L_ALTERNATE, L_CLOCKWISE,
)
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes, openings
from anno1503_overhaul.culture_buildings.quay_join import elbow_selection, join
from anno1503_overhaul.culture_buildings.quay_shape import enclosed
import test_culture_canal_commit as canal
import test_culture_live_commit as host
import test_culture_quay_outline as outline
from test_culture_island_commit import ocean
from test_culture_live_plan import Snapshot
from test_culture_live_quay import WORLD
from test_culture_quay_berth import _toggle
from test_culture_quay_elbow import _apply
from test_culture_quay_join import _read
from test_culture_quay_shape import _block, _water


class DistrictCommit(canal.CanalCommit):
    sizes = {**canal.CanalCommit.sizes, **dict.fromkeys(DISTRICT_TOOLS, (1, 1))}

    def setUp(self):
        super().setUp()
        self.vm.mem_write(host.MARKER, b"QF18")

    def begin(self, tool, start, angle):
        self.assertTrue(self.hover(*start, tool, angle), self.events)
        self.assertEqual(self.vm.mem_read(host.FEEDBACK+32, 4), bytes(4))
        self.assertEqual(self.click(*start, tool, angle=angle), b"", self.events)
        self.assertEqual(self.respond.trim.start, start)
        self.assert_untouched()

    def test_wait_for_second_point_without_a_red_error_at_the_first_tile(self):
        self.state = ocean()
        for tool in (L_CLOCKWISE, L_ALTERNATE, AUTO_RAISED):
            with self.subTest(tool=tool):
                self.begin(tool, (10, 10), 0)
                self.assertTrue(self.hover(10, 10, tool, 0), self.events)
                self.assertIsNone(self.respond.trim.ready)
                self.assertTrue(self.respond.last[1].endswith("_next"))
                self.assertEqual(self.vm.mem_read(host.FEEDBACK+8, 2), pack("<H", 2))
                self.assert_untouched()

    def check_outline(self, tool, start, end, angle, paid, blocked=None):
        raw = bytes(self.vm.mem_read(host.FEEDBACK, 48))
        ident, x, y, rotation, status, count, bx, by, *rects = unpack("<8H8i", raw)
        self.assertEqual((ident, x, y, rotation), (tool, host.LEFT+end[0], host.TOP+end[1], angle))
        self.assertEqual(status, int(blocked is None))
        self.assertEqual((bx, by), ((host.LEFT+blocked[0], host.TOP+blocked[1])
                                    if blocked else (65535, 65535)))
        if not blocked:
            self.assertEqual(count, paid)
        if not hasattr(self, "renderer"):
            self.renderer = outline.DistrictOutline()
            self.renderer.setUp()
        renderer = self.renderer
        renderer.vm.mem_write(outline.FRAME + quay_outline.STATUS, raw)
        renderer.draw(tool, status, (x, y, x+1, y+1), 0xD15C, state=status, obstacle=(bx, by))
        self.assertEqual(len(renderer.strips), 3 if blocked else 2)
        covered = set()
        for i in range(2):
            l, t, r, b = rects[4*i:4*i+4]
            self.assertTrue(l < r and t < b)
            cells = _block(l-host.LEFT, t-host.TOP, r-l, b-t)
            self.assertTrue(covered.isdisjoint(cells))
            covered.update(cells)
            colour = quay_outline.REJECTED if blocked else quay_outline.READY
            ring = ((l, t), (r, t), (r, b), (l, b), (l, t))
            self.assertEqual(renderer.strips[i], [(u, 2.0, v, colour) for u, v in ring])
        self.assertEqual(covered, elbow_selection(start, end, tool == L_ALTERNATE, angle))
        if blocked:
            self.assertEqual(renderer.strips[2][0], (bx, 2.0, by, quay_outline.BLOCKER))

    def check_offshore(self, count):
        self.assertEqual(self.vm.mem_read(host.PLAYER+0x98, 4), pack("<I", 50000-300*count))
        for i in (1, 2, 3):
            quantity = (3*i*count+1)//2
            self.assertEqual(self.vm.mem_read(host.CITY+0x478+12*(40+i), 4), pack("<I", 256*(600-quantity)))
            self.assertEqual(self.vm.mem_read(host.CITY+0x71C+8*(i-1), 4), pack("<I", 256*quantity))

    def reload_surface(self, dimensions=None):
        # Replay the captured setter arguments, without asking the planner
        # to predict the result or relying on any selected-corner state.
        state = self.state
        for x, y in self.cleared:
            state.place(x, y, 0)
        for word, x, y, angle, level, _ in self.placed:
            state.place(x, y, word | angle << 14, level)
        for (x, y), z in self.planes["height"].items():
            state.terrain[y*(state.width+1)+x] = z[0]
        for (x, y), paint in self.planes["paint"].items():
            i = 2*(y*state.width+x)
            state.textures[i:i+2] = paint
        state.soil[:] = self.vm.mem_read(host.SOIL, len(state.soil))
        self.state = Snapshot(_read(state)[0])
        self.reopen()
        self.reset_accounts()
        (block, _, _), = find_shapes(_read(self.state)[0], dimensions)
        return block

    def fishing_boat(self, x, y):
        self.vm.mem_write(host.SHIP, pack("<Q", host.WELT+0xfd130))
        self.vm.mem_write(host.SHIP+0x28, pack("<Q", WORLD))
        self.vm.mem_write(host.SHIP+0x40, pack("<f4xf", host.LEFT+x, host.TOP+y))

    def harbour_preview(self, tool):
        self.sizes = {**self.sizes, 2769: (3, 4)}
        self.state = ocean()
        self.record_shore()
        self.respond.infrastructure = self.respond.trim.infrastructure = True
        self.state, _, _ = _apply(self.state, _read(self.state)[0], join, _block(6, 8, 11, 6),
                                  dimensions=self.sizes)
        self.state, _ = _toggle(self, self.state, (7, 14), (11, 14), True, self.sizes)
        self.state.place(8, 13, 2769)
        self.state, _ = _toggle(self, self.state, (7, 7), (9, 7), True, self.sizes)
        if tool == DRAW:
            self.select(DRAW, (12, 6), (13, 7), 4, angle=1)
            return (13, 7), 1
        self.assertTrue(self.hover(12, 5, tool, 2), self.events)
        self.assert_untouched()
        return (12, 5), 2

    def test_busy_berth_defers_only_unsafe_repairs_on_both_extension_tools(self):
        # A three-wide hut leaves one empty tile on each side. Both are
        # close to a fishing boat during preview. Recheck each at commit.
        for tool, (x, deferred) in product((DRAW, 1480), (
                (9.5, {(7, 14), (11, 14)}), (4.5, {(7, 14)}), (21.5, set()))):
            with self.subTest(tool=tool, x=x):
                self.fishing_boat(9.5, 16.5)
                end, angle = self.harbour_preview(tool)
                self.fishing_boat(x, 16.5)
                self.assertEqual(self.click(*end, tool, angle=angle), bytes(4), self.events)
                self.check_offshore(4)
                work = {(u, v) for _, u, v, *_ in self.placed}
                self.assertEqual(work & {(7, 14), (11, 14)}, {(7, 14), (11, 14)} - deferred)
                self.assertEqual(self.reload_surface(self.sizes), _block(6, 8, 11, 6) | _block(12, 6, 2, 2))
                (_, _, wall), = find_shapes(_read(self.state)[0], self.sizes)
                self.assertEqual(wall.occupied, _block(8, 14, 3, 1))
                self.assertEqual(openings(wall).keys(), deferred | wall.occupied | _block(7, 7, 3, 1))

    def test_boat_entering_the_extension_still_cancels_both_tools_without_payment(self):
        for tool in (DRAW, 1480):
            with self.subTest(tool=tool):
                self.fishing_boat(9.5, 16.5)
                end, angle = self.harbour_preview(tool)
                self.fishing_boat(12.5, 5.5)
                self.assertEqual(self.click(*end, tool, angle=angle), pack("<I", 21), self.events)
                self.assert_untouched()

    def test_merge_aligns_the_busy_openings_texture_without_placing_a_pier(self):
        self.sizes = {**self.sizes, 2769: (3, 4)}
        self.state = _water(south=31)
        self.record_shore()
        for x in (8, 22):
            self.state.apply(self, x, 16, sizes=self.sizes, islands=True, offshore=True)
        self.state, _ = _toggle(self, self.state, (8, 20), (11, 20), True, self.sizes)
        self.state.place(8, 19, 2769)
        i = 2*(20*self.state.width+11)
        before = self.state.textures[i:i+2]
        self.fishing_boat(10.5, 25.5)
        self.select(DRAW, (11, 17), (22, 18), 20)
        self.assertEqual(self.click(22, 18, DRAW, angle=0), bytes(4), self.events)
        self.check_offshore(20)
        self.assertNotIn((11, 20), {(x, y) for _, x, y, *_ in self.placed})
        self.assertNotEqual(self.planes["paint"][11, 20], before)
        self.reload_surface(self.sizes)
        (_, _, wall), = find_shapes(_read(self.state)[0], self.sizes)
        self.assertEqual(openings(wall).keys(), _block(8, 20, 4, 1))
        self.assertEqual(wall.occupied, _block(8, 20, 3, 1))

    def test_both_bends_render_and_commit_all_four_widths(self):
        for tool, angle in product((L_CLOCKWISE, L_ALTERNATE), range(4)):
            with self.subTest(tool=tool, angle=angle):
                self.state = ocean()
                start = (8 if angle & 1 else 15, 8 if angle & 2 else 15)
                end = 23-start[0], 23-start[1]
                area = elbow_selection(start, end, tool == L_ALTERNATE, angle)
                self.begin(tool, start, angle)
                self.assertTrue(self.hover(*end, tool, angle), self.events)
                self.check_outline(tool, start, end, angle, len(area))
                self.assert_untouched()
                self.assertEqual(self.click(*end, tool, angle=angle), bytes(4), self.events)
                self.check_offshore(len(area))
                self.assertEqual({(x, y) for word, x, y, *_ in self.placed if word == 2}, area)
                self.assertEqual(self.reload_surface(), area)

    def test_fish_in_each_bend_draws_two_red_arms_and_one_obstruction(self):
        for tool, blocked in ((L_CLOCKWISE, (11, 8)), (L_ALTERNATE, (8, 11))):
            with self.subTest(tool=tool):
                self.state = ocean()
                self.state.place(*blocked, 11)
                first, last = (8, 8), (15, 15)
                self.begin(tool, first, 1)
                self.assertFalse(self.hover(*last, tool, 1), self.events)
                self.check_outline(tool, first, last, 1, 0, blocked)
                self.assertIsNone(self.respond.trim.ready)
                self.assertEqual(self.click(*last, tool, angle=1), b"")
                self.assert_untouched()

    def test_offshore_snap_replaces_and_charges_the_exact_intervening_wall(self):
        self.commission(offshore=True)
        self.select(DRAW, (15, 10), (17, 13), 16)
        self.assertEqual(self.respond.trim.ready[1][16:20], pack("<HBB", 16, 1, 4))
        self.assertEqual(self.click(17, 13, DRAW, angle=0), bytes(4), self.events)
        self.check_payment(1, tiles=24)
        self.assertTrue(_block(14, 10, 1, 4) <= set(self.cleared))
        self.assertEqual({(x, y) for word, x, y, *_ in self.placed if word == 2}, _block(14, 10, 4, 4))
        self.assertEqual(self.reload_surface(), _block(10, 10, 8, 4))

    def test_coastal_elbow_extends_through_a_paid_wall_at_the_normal_price(self):
        self.commission()
        start, end = (15, 10), (18, 17)
        area = elbow_selection(start, end, True, 0)
        extra = _block(14, 10, 1, 4)
        self.begin(L_ALTERNATE, start, 0)
        self.assertTrue(self.hover(*end, L_ALTERNATE), self.events)
        self.check_outline(L_ALTERNATE, start, end, 0, 15)
        self.assertEqual(self.respond.trim.ready[1][16:20], pack("<HBB", 15, 0, 4))
        self.assertEqual(self.click(*end, L_ALTERNATE, angle=0), bytes(4), self.events)
        self.check_payment(1, tiles=15)
        self.assertTrue(extra <= set(self.cleared))
        self.assertEqual({(x, y) for word, x, y, *_ in self.placed if word == 2}, area | extra)
        self.assertEqual(self.reload_surface(), _block(10, 10, 4, 4) | area | extra)

    def test_single_tile_draw_never_auto_pays_for_an_adjacent_pier(self):
        self.commission(offshore=True)
        self.begin(DRAW, (15, 11), 0)
        self.assertFalse(self.hover(15, 11, DRAW))
        self.assertEqual(self.click(15, 11, DRAW, angle=0), b"")
        self.assert_untouched()

    def test_close_only_empty_decorative_pool_and_recover_its_wall(self):
        self.state = ocean()
        first, last = (8, 8), (16, 16)
        for tool, cost in ((L_CLOCKWISE, 17), (L_ALTERNATE, 15)):
            self.begin(tool, first, 0)
            self.assertTrue(self.hover(*last, tool, 0), self.events)
            self.check_outline(tool, first, last, 0, cost)
            if tool == L_ALTERNATE:
                # The ship is inside the pool and away from the newly
                # paved arm. The entire two-corner rectangle is guarded.
                self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+12.5, host.TOP+12.5))
                self.assertEqual(self.click(*last, tool, angle=0), pack("<I", 21), self.events)
                self.assert_untouched()
                self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", 634.5, 482.5))
                self.begin(tool, first, 0)
                self.assertTrue(self.hover(*last, tool, 0), self.events)
            self.assertEqual(self.click(*last, tool, angle=0), bytes(4), self.events)
            self.check_offshore(cost)
            deck = self.reload_surface()
        self.assertEqual(deck, _block(8, 8, 9, 9) - _block(9, 9, 7, 7))
        self.assertEqual(enclosed(deck), _block(10, 10, 5, 5))


if __name__ == "__main__":
    unittest.main()
