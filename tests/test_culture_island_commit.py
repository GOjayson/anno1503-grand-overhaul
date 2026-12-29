"""Exercise the islands command with the real x64 guard, planner and payer."""

from hashlib import sha256
from itertools import product
import os
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import block_placement, live_build, live_plan, quay_placement
from anno1503_overhaul.culture_buildings.quay import PLAN_SIZES, REMOVE_BRIDGE, RESTYLE
import test_culture_live_commit as host
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_reclamation import island


def ocean():
    return Snapshot(island(edits=dict.fromkeys(product(range(24), repeat=2), 0)))


class IslandCommit(host.CommandReplay, unittest.TestCase):
    # Reuse the stock-host emulator without re-running legacy mode cases.
    islands = True
    roads = (1482, *range(2500, 2504), *range(2505, 2509), *range(2520, 2529))
    sizes = {**SHAPES, **dict.fromkeys(roads, (1, 1))}

    def test_island_image(self):
        self.assertEqual(sha256(self.raw).hexdigest(), live_build.ISLAND_OUTPUT)

    def test_offshore_preview_and_click_include_premium_at_every_rotation(self):
        self.state = ocean()
        for ident, angle in product(PLAN_SIZES, range(4)):
            with self.subTest(ident=ident, angle=angle):
                self.reset_accounts()
                w, h = PLAN_SIZES[ident]
                self.assertTrue(self.hover(9, 9, ident, angle), self.events)
                self.check_payment(0)
                self.assertEqual(self.click(9, 9, ident, angle=angle), bytes(4), self.events)
                self.check_payment(1, tiles=w*h*3//2)
                self.assertFalse(self.cleared)
                self.assertEqual(sum(p[0] == 2 for p in self.placed), w*h)
                self.assertEqual(len(self.placed), (w+2)*(h+2))

    def test_extend_offshore_from_any_side_with_the_same_premium(self):
        self.state = ocean()
        self.state.apply(self, 10, 10, sizes=SHAPES, islands=True, offshore=True)
        for x, y in ((10, 5), (10, 15), (5, 10), (15, 10)):
            with self.subTest(x=x, y=y):
                self.reset_accounts()
                self.assertTrue(self.hover(x, y), self.events)
                self.assertEqual(self.click(x, y), bytes(4), self.events)
                self.check_payment(1, tiles=24)
                self.assertEqual(sum(p[0] == 2 for p in self.placed), 16)
                self.assertTrue(self.cleared)

    def test_extension_shift_can_replace_just_two_old_wall_tiles(self):
        self.state = ocean()
        self.state.apply(self, 10, 10, sizes=SHAPES, islands=True, offshore=True)
        for x, y, angle in ((11, 8, 1), (11, 15, 1), (8, 11, 0), (15, 11, 0)):
            with self.subTest(x=x, y=y):
                self.reset_accounts()
                self.assertTrue(self.hover(x, y, 1487, angle), self.events)
                self.assertEqual(self.click(x, y, 1487, angle=angle), bytes(4), self.events)
                self.check_payment(1, tiles=3)
                added = {(u, v) for ident, u, v, *_ in self.placed if ident == 2}
                self.assertEqual(len(added), 2)
                self.assertTrue(added <= set(self.cleared))

    def test_level_paths_preserved_for_partial_shore_contacts(self):
        for road in self.roads:
            with self.subTest(road=road):
                self.reset_accounts()
                self.state = Snapshot(island(edits={(10, 11): 48, (11, 11): 48}))
                self.state.place(10, 10, road | 0x4000)
                self.assertTrue(self.hover(), self.events)
                self.assertEqual(self.click(), bytes(4), self.events)
                self.check_payment(1)
                self.assertEqual(sum(p[0] == 2 for p in self.placed), 15)
                self.assertNotIn((10, 10), {(x, y) for _, x, y, *_ in self.placed})
                self.assertFalse(self.cleared)
                for name, x, y, w, h in self.writes:
                    if name == "water":
                        self.assertFalse(x <= 10 < x+w and y <= 10 < y+h)

    def test_single_dry_tile_on_smallest_plan_and_irregular_shore(self):
        self.state.place(10, 9, 2500)
        self.assertTrue(self.hover(10, 9, 1487), self.events)
        self.assertEqual(self.click(10, 9, 1487), bytes(4), self.events)
        self.check_payment(1, tiles=2)
        self.assertEqual(sum(p[0] == 2 for p in self.placed), 1)
        self.reset_accounts()
        self.state = Snapshot(island(edits={(10, 10): 40, (10, 9): 40}))
        self.assertTrue(self.hover(), self.events)
        self.assertEqual(self.click(), bytes(4), self.events)
        self.check_payment(1)
        self.assertEqual(sum(p[0] == 2 for p in self.placed), 16)

    def test_flat_land_reports_origin_for_removal(self):
        self.assertFalse(self.hover(10, 7, 1487))
        self.assertEqual(self.request[20:], pack("<HHIHHB", 5, 1, 1487, host.LEFT, host.TOP, 5))
        self.assertFalse(self.asked_for_map)

    def test_complete_historical_pending_row(self):
        from test_culture_quay_shape import _water
        self.state = _water()
        for x in (10, 19):
            self.state.apply(self, x, 10, ident=1481, angle=1, sizes=self.sizes)
        self.state.place(10, 15, 1479)
        for x in (14, 18):
            self.assertTrue(self.hover(x, 15), self.events)
            self.assertEqual(self.click(x, 15), b"")
            self.assertEqual(self.placed, [(1479, x, 15, 2, 48, 0x40000000)])
            self.check_payment(0)
            self.state.place(x, 15, 1479)
        self.assertTrue(self.hover(22, 15), self.events)
        self.assertEqual(self.click(22, 15), bytes(4), self.events)
        self.check_payment(4)
        self.assertEqual(sum(p[0] == 2 for p in self.placed), 64)
        self.assertTrue({(10, 15), (14, 15), (18, 15)} <= set(self.cleared))

    def test_never_place_an_unpaid_or_unsafe_marker(self):
        self.state = ocean()
        for i, address in enumerate((host.PLAYER+0x98, *(host.CITY+0x478+12*k for k in (41, 42, 43)))):
            with self.subTest(short=i):
                self.reset_accounts()
                self.vm.mem_write(address, pack("<I", 24*(256*i if i else 200) - 1))
                self.assertFalse(self.hover())
                self.assertEqual(self.click(), pack("<I", 22+i))
                self.assertFalse(self.cleared or self.placed or self.writes)
        self.reset_accounts()
        self.respond = lambda *_: b"QWT2" + bytes(4)
        self.state = Snapshot(island())
        self.state.place(10, 9, 1482)
        self.assertEqual(self.click(10, 9), b"")
        self.assertFalse(self.cleared or self.placed or self.writes)
        self.assertEqual(self.click(10, 10), b"")
        self.assertEqual(self.placed, [(1479, 10, 10, 2, 48, 0x40000000)])
        self.check_payment(0)

    def test_stale_price_or_obstructed_road_cannot_charge(self):
        for offshore in (False, True):
            with self.subTest(offshore=offshore):
                self.state = ocean() if offshore else Snapshot(island())
                job = live_plan.plan(*self.state.request(islands=True), SHAPES)
                self.respond = lambda *_: job[:13] + bytes([1-job[13]]) + job[14:]
                self.assertEqual(self.click(), pack("<I", 20))
                self.assertFalse(self.cleared or self.placed or self.writes)
        self.state = Snapshot(island())
        self.state.place(10, 9, 2500)
        job = live_plan.plan(*self.state.request(10, 9, islands=True), SHAPES)
        self.respond = lambda *_: job
        for ident, owner in ((2500, 7), (2504, 6), (11, 6), (1490, 6), (1620, 6)):
            self.state.place(10, 9, ident, owner=owner)
            self.assertEqual(self.click(10, 9), pack("<I", 13))
            self.assertFalse(self.cleared or self.placed or self.writes)
        self.check_payment(0)

    def test_native_occupancy_defers_only_street_checks_on_reviewed_plans(self):
        import unicorn
        from test_culture_block_placement import DEFINITION
        vm, regs = self.vm, self.X
        proceed = block_placement.PATH_SITE + len(block_placement.PATH_BEFORE)
        for rva in (proceed, quay_placement.REJECT):
            vm.hook_add(unicorn.UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(),
                        begin=host.WELT+rva, end=host.WELT+rva)

        def allowed(candidate, existing, *, flags=0, stock=0, caller=0):
            vm.mem_write(host.STACK+0x188, pack("<Q", caller))
            vm.mem_write(host.STACK+0x34, b"\x05")
            vm.mem_write(host.STACK+0x50, pack("<H", existing))
            vm.mem_write(DEFINITION+8, pack("<H", candidate))
            for reg, value in ((regs.UC_X86_REG_RSP, host.STACK), (regs.UC_X86_REG_RBX, host.STACK+0x50),
                               (regs.UC_X86_REG_RSI, host.ISLAND), (regs.UC_X86_REG_R12, DEFINITION),
                               (regs.UC_X86_REG_RAX, stock), (regs.UC_X86_REG_R13, flags)):
                vm.reg_write(reg, value)
            vm.emu_start(host.WELT+block_placement.PATH_SITE, 0, count=100)
            result = vm.reg_read(regs.UC_X86_REG_RIP)-host.WELT
            self.assertIn(result, (proceed, quay_placement.REJECT))
            if result == proceed:
                self.assertEqual(vm.reg_read(regs.UC_X86_REG_R8), 5)
            return result == proceed

        click = dict(flags=1 << 24, caller=host.WELT+block_placement.PATH_REVIEW_RETURN)
        for ident in (3974, 3975, 3977, 3982, 3983, 3988):
            self.assertTrue(allowed(RESTYLE, ident))
            self.assertTrue(allowed(RESTYLE, ident, **click))
            self.assertFalse(allowed(RESTYLE, ident, flags=1 << 28))
        for ident in (1477, 1490, 1620, 3976):
            self.assertFalse(allowed(RESTYLE, ident, **click))
        for ident in range(1419, 1429):
            with self.subTest(candidate=REMOVE_BRIDGE, existing=ident):
                self.assertEqual(allowed(REMOVE_BRIDGE, ident), 1420 <= ident <= 1427)
                self.assertEqual(allowed(REMOVE_BRIDGE, ident, **click), 1420 <= ident <= 1427)
                self.assertFalse(allowed(1479, ident, **click))
                self.assertFalse(allowed(REMOVE_BRIDGE, ident, flags=1 << 28))
        for plan, road in product(PLAN_SIZES, self.roads):
            self.assertTrue(allowed(plan, road))
            self.assertTrue(allowed(plan, road, **click))
        for plan in (1477, 1478, 1482, 1486, 1490, 1620):
            self.assertFalse(allowed(plan, 2500))
            self.assertFalse(allowed(plan, 2500, **click))
            self.assertTrue(allowed(plan, 2500, stock=1))
        for ident in (1477, 1478, 1479, 2504, 2509, 2516, 2529, 1620):
            self.assertFalse(allowed(1479, ident))
            self.assertFalse(allowed(1479, ident, **click))
            self.assertTrue(allowed(1479, ident, stock=1))
        for skip in (1 << 24, 1 << 28):
            self.assertFalse(allowed(1479, 2500, flags=skip))
        self.assertFalse(allowed(1479, 2500, flags=0x11000000, caller=click["caller"]))
        self.assertFalse(allowed(1479, 2500, flags=1 << 24, caller=click["caller"]+1))
        self.assertTrue(allowed(1479, 2509, stock=1, **click))
        vm.mem_write(host.ISLAND, bytes(8))
        self.assertFalse(allowed(1479, 2500, **click))
        self.assertFalse(allowed(1479, 2500))

    def test_frame_click_rechecks_roads_before_the_city_command(self):
        """Replay the actual Frame bit-24 path into the whole island validator."""
        import unicorn
        from test_culture_block_placement import DEFINITION
        from test_culture_quay_world import TABLE

        frame = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoFrame.dll").read_bytes()
        self.assertEqual(sha256(frame).hexdigest(), live_build.FRAME)
        vm, regs = self.vm, self.X
        start, stop = 0x770fa, 0x77142
        vm.mem_write(host.FRAME+start, host.PE(frame).read(start, stop-start))
        entry = host.WELT+0xa9e70
        vm.hook_add(unicorn.UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(), begin=entry, end=entry)

        # The real city check invokes the real island overlap and ownership
        # loops. Supply the catalog and free plan definition. All nonempty
        # cells fail the stub definition's ordinary overlap check.
        def method(table, offset, target):
            vm.mem_write(table+offset, pack("<Q", target))

        for offset, target in ((0x148, host.WELT+0xa99d0), (0x160, entry)):
            method(host.WELT+0xfc678, offset, target)
        for offset, target in ((0xe0, 0x3b290), (0x118, 0x44440), (0x1e0, 0x47260)):
            method(host.WELT+0xf37a0, offset, host.WELT+target)
        stub = host.STUB+0x500
        vm.mem_write(stub, b"\xb8"+pack("<I", host.CATALOG)+b"\xc3")
        method(host.WELT+0xf37a0, 0x38, stub)
        method(host.CATALOG+0x100, 0x38, stub)
        vm.mem_write(stub+8, b"\xb8"+pack("<I", DEFINITION)+b"\xc3")
        method(host.CATALOG+0x100, 0xe8, stub+8)
        vm.mem_write(stub+16, bytes.fromhex("b801000000 c3"))
        method(host.WELT+0xfabe0, 0x140, stub+16)
        for i, (offset, code) in enumerate(((0xa8, "0fb6410a"), (0xb0, "0fb6410b"),
                                            (0xc0, "b823010000"), (0xc8, "b887400000"),
                                            (0xe0, "31c0"))):
            addr = stub+24+8*i
            vm.mem_write(addr, bytes.fromhex(code+" c3"))
            method(TABLE, offset, addr)

        def dispatch():
            for reg, value in ((regs.UC_X86_REG_RSP, host.STACK), (regs.UC_X86_REG_RBX, host.CMD),
                               (regs.UC_X86_REG_RSI, host.CATALOG), (regs.UC_X86_REG_RDI, host.CITY),
                               (regs.UC_X86_REG_RBP, 0)):
                vm.reg_write(reg, value)
            vm.emu_start(host.FRAME+start, host.FRAME+stop, count=20000)
            result = vm.reg_read(regs.UC_X86_REG_RIP)
            self.assertIn(result, (entry, host.FRAME+stop))
            return result == entry

        for plan, angle in product(PLAN_SIZES, range(4)):
            with self.subTest(plan=plan, angle=angle):
                self.reset_accounts()
                w, h = PLAN_SIZES[plan]
                width, height = (h, w) if angle & 1 else (w, h)
                self.state = Snapshot(island("W" if height == 1 else "N"))
                x, y = (9, 10) if height == 1 else (10, 9)
                paths = {(x+i, y) for i in range(min(3, width if height > 1 else 1))}
                for pos in paths:
                    self.state.place(*pos, 2500)
                vm.mem_write(DEFINITION+8, pack("<HBB", plan, w, h))
                self.assertTrue(self.hover(x, y, plan, angle), self.events)
                self.assertTrue(dispatch())
                self.assertEqual(self.click(x, y, plan, angle=angle), bytes(4), self.events)
                self.check_payment(1, tiles=w*h)
                self.assertTrue(paths.isdisjoint((u, v) for _, u, v, *_ in self.placed))
                # A non-street appearing after a good preview blocks the click.
                vm.mem_write(host.CELLS+8*(x+y*self.state.width), pack("<H", 1490))
                self.assertFalse(dispatch())

    def test_stale_path_height_and_subtile_block_payment(self):
        self.state.place(10, 9, 2500)
        job = live_plan.plan(*self.state.request(10, 9, islands=True), self.sizes)
        self.respond = lambda *_: job
        for offset, level in ((0, 47), (1, 48)):
            self.state.place(10, 9, 2500, level=level)
            self.state.cells[(9*self.state.width+10)*8+2] = offset
            self.assertEqual(self.click(10, 9), pack("<I", 13))
            self.assertFalse(self.cleared or self.placed or self.writes)
            self.check_payment(0)


if __name__ == "__main__":
    unittest.main()
