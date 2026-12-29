"""Replay a live city construction click through the compiled code and Python planner."""

from itertools import product
import os
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_build, live_plan, quay_world
from anno1503_overhaul.world_runtime_build import PE
from test_culture_district import save
from test_culture_live_plan import CITY as SLOT, SHAPES as SIZES, Snapshot
from test_culture_live_quay import CITY, FRAME, ISLAND, PLAYER, PROFILE, SHIP, STACK, STUB, WELT, prepare_guard
from test_culture_mooring import north_rim
from test_culture_quay_edges import _island
from test_culture_quay_world import mapped_world
from test_culture_reclamation import SITE, island


CMD = STUB + 0x400
CELLS, PAINT, HEIGHT, SOIL = 0x33000000, 0x33010000, 0x33020000, 0x33030000
CATALOG, REPLY = 0x33040000, 0x33050000
LEFT, TOP = 536, 240
MARKER, FEEDBACK = FRAME + 0x9D450, FRAME + 0xC7D00
INSTANT = (1480, 1481, 1487, 1488, 1489)


class CommandReplay:
    """Shared x64 host fixture for legacy and island-capable commands."""

    islands = False
    sizes = SIZES
    # QF12 keeps a per-world launcher review between clicks. Earlier host
    # fixtures have only the origin on hover and a fresh review each time.
    world_guid = None

    @classmethod
    def setUpClass(cls):
        if not (os.environ.get("ANNO_QUAY_ZIG") and os.environ.get("ANNO_CULTURE_STOCK")):
            raise unittest.SkipTest("Set ANNO_QUAY_ZIG and ANNO_CULTURE_STOCK for the live command.")
        world = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoWelt.dll").read_bytes()
        command = live_build.compile_surface(islands=cls.islands)
        cls.raw = quay_world._construct(world, food_overhaul=False, live=command, islands=cls.islands)

    def setUp(self):
        vm, self.X = mapped_world(self.raw)
        self.vm = vm
        prepare_guard(vm)
        vm.mem_map(CELLS, 0x60000)
        vm.mem_write(CITY + 8, bytes([SLOT]))
        vm.mem_write(ISLAND + 0x68, bytes(8))
        vm.mem_write(ISLAND + 0x68 + 8*SLOT, pack("<Q", CITY))
        vm.mem_write(ISLAND + 0x10, pack("<5Q", CELLS, PAINT, HEIGHT, SOIL, CATALOG))
        vm.mem_write(CATALOG, pack("<Q", CATALOG + 0x100))
        vm.mem_write(CATALOG + 0x218, pack("<Q", STUB + 0x200))
        self.state = Snapshot(island())
        self.events = []
        self.respond = live_plan.responder(self.sizes, self.events.append)
        self.preview_reply = None  # Ask for the full map unless replaying a cached response.
        # Emulate imports and engine side effects only. Relocate the actual
        # reviewed vtable entries as Windows would when loading this module.
        import unicorn
        pe = PE(self.raw)
        base, = pe.unpack("<Q", pe.optional + 24)
        methods = {0xF8: "place", 0x100: "clear", 0x160: "height", 0x170: "paint",
                   0x310: "unused", 0x330: "water", 0x338: "unused", 0x340: "unused"}
        hooks = {STUB+0x200: "ground"}
        for off, name in methods.items():
            entry = 0xF37A0 + off
            target = WELT + unpack("<Q", pe.read(entry, 8))[0] - base
            vm.mem_write(WELT + entry, pack("<Q", target))
            hooks[target] = name
        imports = {0xEA0B8: "frame", 0xEA0F8: "pid", 0xEA060: "open", 0xEA050: "close",
                   0xEA078: "write", 0xEA028: "read", 0xEA1B8: "alloc", 0xEA1C0: "free"}
        for i, (off, name) in enumerate(imports.items()):
            target = STUB + 0x100 + 8*i
            vm.mem_write(WELT + off, pack("<Q", target))
            hooks[target] = name
        for address, name in hooks.items():
            vm.mem_write(address, b"\xc3")
            vm.hook_add(unicorn.UC_HOOK_CODE, self.trap, name, address, address)

    def trap(self, vm, address, length, name):
        X = self.X
        a, b, c, d = (vm.reg_read(reg) for reg in
                      (X.UC_X86_REG_RCX, X.UC_X86_REG_RDX, X.UC_X86_REG_R8, X.UC_X86_REG_R9))
        result = 1
        if name == "frame":
            self.assertEqual(vm.mem_read(a, 28), "AnnoFrame.dll\0".encode("utf-16-le"))
            result = FRAME
        elif name == "pid":
            result = 0xABCD
        elif name == "open":
            self.assertEqual(vm.mem_read(a, 60).split(b"\0")[0], rb"\\.\pipe\GO_QuayNow_0000ABCD_Quay_Lab")
            result = 17
        elif name in ("write", "read"):
            self.assertEqual(a, 17)
            size = min(c, 512)  # Deliberately split both reads and writes.
            if name == "write":
                self.request.extend(vm.mem_read(b, size))
            else:
                if self.reply is None:
                    head, body = bytes(self.request[:32]), bytes(self.request[32:])
                    if head[:4] == b"QPH2" and not self.asked_for_map:
                        self.assertEqual(len(head), 32)
                        self.assertEqual(body, b"")
                        self.assertEqual(c, 8)
                        self.asked_for_map = self.preview_reply is None
                        self.reply = b"QMAP" + bytes(4) if self.asked_for_map else self.preview_reply
                    else:
                        if head[:4] == b"QPH2":
                            self.assertEqual(len(body), unpack("<I", head[4:8])[0])
                            head = b"QPV2" + head[4:28] + bytes(4)
                        self.reply = self.respond(head, body)
                self.assertGreaterEqual(len(self.reply), size)
                vm.mem_write(b, self.reply[:size])
                self.reply = self.reply[size:]
                if not self.reply and self.asked_for_map and len(self.request) == 32:
                    self.reply = None  # The map will be followed by the actual response.
            vm.mem_write(d, pack("<I", size))
        elif name == "alloc":
            self.assertLessEqual(a, 8+64*64*(7 if self.world_guid else 5))
            result = REPLY
        elif name == "free":
            self.assertEqual(a, REPLY)
        elif name == "close":
            self.assertEqual(a, 17)
        elif name == "ground":
            self.assertEqual((a, b), (CATALOG, 2))
            result = 9
        else:
            self.assertEqual(a, ISLAND)
            if name == "place":
                ident, x, y, angle, _, level = unpack("<HHHBBB", vm.mem_read(b, 9))
                self.placed.append((ident, x-LEFT, y-TOP, angle, level, c))
            elif name == "clear":
                self.cleared.append((b-LEFT, c-TOP))
            elif name in ("height", "paint", "water"):
                x, y, w, h = unpack("<HHBB", vm.mem_read(b, 6))
                self.writes.append((name, x-LEFT, y-TOP, w, h))
            else:
                self.fail(f"Unexpected surface method {name}")
        vm.reg_write(X.UC_X86_REG_RAX, result)

    def click(self, x=10, y=10, ident=1479, guard=0, angle=2):
        self.asked_for_map = False
        self.placed, self.cleared, self.writes = [], [], []
        self.request, self.reply = bytearray(), None
        vm, X, state = self.vm, self.X, self.state
        w, h = state.width, state.height
        vm.mem_write(ISLAND + 12, pack("<HH", w, h))
        vm.mem_write(ISLAND + 0x110, pack("<IIQ", w//8, h//8, CATALOG + 0x1000))
        for plane, data in zip((CELLS, PAINT, HEIGHT, SOIL),
                               (state.cells, state.textures, state.terrain, state.soil)):
            vm.mem_write(plane, bytes(data))
        vm.mem_write(CMD, pack("<HHH4B", ident, x+LEFT, y+TOP, angle, 0, 48, 0))
        vm.mem_write(STACK + 0x1C8, pack("<Q", FRAME + 0x77142))
        for reg, value in ((X.UC_X86_REG_RSP, STACK), (X.UC_X86_REG_RSI, CITY),
                           (X.UC_X86_REG_R15, CMD), (X.UC_X86_REG_R12, 0xFFFFFFFF)):
            vm.reg_write(reg, value)
        start = WELT + live_build.SITE
        end = start + len(live_build.ORIGINAL)
        vm.emu_start(start, end, count=500000)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), end)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RSP), STACK)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_R12), 0x40000000)
        if self.request:
            head, body = state.request(x, y, angle, ident, islands=self.islands)
            if guard:
                body = bytes([guard])
                head = head[:4] + pack("<I", 1) + head[8:20] + pack("<H", guard) + head[22:]
            elif self.world_guid:
                head = b"QPL3" + head[4:28] + pack("<HH", LEFT, TOP)
                body = self.world_guid + body
            self.assertEqual(self.request[:32], head)
            self.assertEqual(self.request[32:32+len(body)], body)
            self.assertEqual(self.reply, b"")
            return bytes(self.request[32+len(body):])

    def check_payment(self, count, *, tiles=16):
        self.assertEqual(self.vm.mem_read(PLAYER + 0x98, 4), pack("<I", 50000-200*tiles*count))
        for i in (1, 2, 3):
            expense = 256*i*tiles*count
            ware = CITY + 0x478 + 12*(40+i)
            self.assertEqual(self.vm.mem_read(ware, 4), pack("<I", 600*256-expense))
            self.assertEqual(self.vm.mem_read(ware+8, 2), pack("<H", expense & 0xFFFF))
            self.assertEqual(self.vm.mem_read(CITY + 0x71C + 8*(i-1), 4), pack("<I", expense))

    def hover(self, x=10, y=10, ident=1479, angle=0):
        """Replay the actual height caller and the dry branch through its return."""
        import unicorn
        from unittest.mock import Mock
        from anno1503_overhaul.culture_buildings import live_pipe, quay_placement
        from test_culture_block_placement import PREPARE, ACCEPT, DEFINITION
        from test_culture_quay_world import TABLE

        vm, X, state = self.vm, self.X, self.state
        self.request, self.reply = bytearray(), None
        self.asked_for_map = False
        self.placed, self.cleared, self.writes = [], [], []
        def balances():
            return (vm.mem_read(PLAYER + 0x98, 4), vm.mem_read(CITY + 0x478 + 12*41, 36),
                    vm.mem_read(CITY + 0x71C, 24))

        initial = balances()
        panel = Mock()
        if not self.world_guid:
            self.respond = live_pipe.PlacementReview(self.sizes, self.events.append, panel, "en", islands=self.islands)
        vm.mem_write(ISLAND + 12, pack("<HH", state.width, state.height))
        vm.mem_write(ISLAND + 0x110, pack("<IIQ", state.width//8, state.height//8, CATALOG+0x1000))
        for addr, data in zip((CELLS, PAINT, HEIGHT, SOIL),
                              (state.cells, state.textures, state.terrain, state.soil)):
            vm.mem_write(addr, bytes(data))
        vm.mem_write(DEFINITION, pack("<Q", TABLE))
        vm.mem_write(TABLE+0xd8, pack("<Q", STUB+0x300))
        vm.mem_write(STUB+0x300, bytes.fromhex("b830000000c3"))
        vm.mem_write(CMD, pack("<HHH4B", ident, x+LEFT, y+TOP, angle, 0, 255, 0))
        vm.mem_write(STACK+0x30, pack("<H", x+LEFT))
        for reg, value in ((X.UC_X86_REG_RSP, STACK), (X.UC_X86_REG_RBX, CMD),
                           (X.UC_X86_REG_RSI, ISLAND), (X.UC_X86_REG_R12, DEFINITION),
                           (X.UC_X86_REG_R11, TOP+y), (X.UC_X86_REG_R13, 0)):
            vm.reg_write(reg, value)
        hooks = [vm.hook_add(unicorn.UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(),
                             begin=WELT+rva, end=WELT+rva) for rva in (ACCEPT, quay_placement.REJECT)]
        try:
            vm.emu_start(WELT + PREPARE, 0, count=500000)
        finally:
            for hook in hooks:
                vm.hook_del(hook)
        stop = vm.reg_read(X.UC_X86_REG_RIP) - WELT
        self.assertIn(stop, (ACCEPT, quay_placement.REJECT))
        self.assertEqual(self.reply, b"")
        if self.request[20:22] != bytes(2):
            self.assertEqual(self.request[:8], b"QPV2" + pack("<I", 1))
            self.assertEqual(self.request[32:], self.request[20:21])
        else:
            head, body = state.request(x, y, angle, ident, islands=self.islands)
            protocol = b"QPH3" if self.world_guid else b"QPH2"
            self.assertEqual(self.request[:32], protocol + head[4:28] + pack("<HH", LEFT, TOP))
            if self.world_guid:
                body = self.world_guid + body
            self.assertEqual(self.asked_for_map, self.preview_reply is None)
            if self.asked_for_map:
                self.assertEqual(self.request[32:32+len(body)], body)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RSP), STACK)
        self.assertFalse(self.writes or self.cleared or self.placed)
        self.assertEqual(balances(), initial)
        return stop == ACCEPT

    def reset_accounts(self):
        self.vm.mem_write(PLAYER + 0x98, pack("<I", 50000))
        self.vm.mem_write(CITY + 0x71C, bytes(24))
        for i in (41, 42, 43):
            self.vm.mem_write(CITY + 0x478 + 12*i, pack("<I8x", 600*256))


class LiveCommit(CommandReplay, unittest.TestCase):
    def test_frame_record_is_opt_in_and_preview_only(self):
        initial = b"!" * 16
        self.vm.mem_write(FEEDBACK, initial)
        self.assertTrue(self.hover())
        self.assertEqual(self.vm.mem_read(FEEDBACK, 16), initial)
        self.vm.mem_write(MARKER, b"QF78")
        self.assertEqual(self.click(ident=1480), bytes(4))
        self.assertEqual(self.vm.mem_read(FEEDBACK, 16), initial)

    def test_frame_record_tracks_preview_identity_count_and_first_obstruction(self):
        self.vm.mem_write(MARKER, b"QF78")

        def check(accepted, status, ident, tiles, x=10, y=10, angle=0, blocked=(65535, 65535)):
            self.assertEqual(self.hover(x, y, ident, angle), accepted)
            self.assertEqual(unpack("<8H", self.vm.mem_read(FEEDBACK, 16)),
                             (ident, LEFT+x, TOP+y, angle, status, tiles, *blocked))

        check(True, 1, 1481, 32, angle=1)
        check(False, 0, 1480, 4, y=9, blocked=(LEFT+10, TOP+9))
        check(False, 0, 1480, 4, x=3)
        self.preview_reply = b"QNO2" + pack("<2H", LEFT+11, TOP+12)
        check(False, 0, 1481, 32, blocked=(LEFT+11, TOP+12))
        self.preview_reply = b"QWT2" + bytes(4)
        check(True, 2, 1479, 16)
        check(False, 0, 1487, 2)
        self.preview_reply = None
        self.state = Snapshot(_island(save(sites=())))
        self.state.place(26, 10, 1479 | 0x4000)
        check(True, 1, 1479, 32, x=30)
        self.preview_reply = live_plan.plan(*self.state.request(x=30), SIZES)
        self.state.place(32, 13, 11)
        check(False, 0, 1479, 32, x=30, blocked=(LEFT+32, TOP+13))

    def test_header_only_preview_rechecks_live_blockers_without_charging(self):
        ident = 1481
        self.assertTrue(self.hover(ident=ident))
        self.preview_reply = live_plan.plan(*self.state.request(ident=ident), SIZES)

        def check(status):
            self.assertEqual(self.hover(ident=ident), status == 0)
            self.assertEqual(self.request[32:], pack("<I", status))

        check(0)
        self.vm.mem_write(SHIP + 0x28, pack("<f4xf", LEFT+11, TOP+11))
        check(21)
        self.vm.mem_write(SHIP + 0x28, pack("<f4xf", LEFT+40, TOP+40))
        bricks = CITY + 0x478 + 12*43
        self.vm.mem_write(bricks, pack("<I", 96*256-1))
        check(25)
        self.vm.mem_write(bricks, pack("<I", 96*256))
        check(0)
        self.state.place(10, 10, 11)
        check(13)
        # A click must still submit the full snapshot, which now contains fish.
        self.assertEqual(self.click(ident=ident, angle=0), b"")
        self.assertFalse(self.placed or self.cleared or self.writes)

    def test_header_only_preview_refusal_and_pending_plan(self):
        for reply, ident, accepted in ((b"QNO2", 1479, False), (b"QWT2", 1479, True),
                                       (b"QWT2", 1481, False), (b"QWT2", 1480, False)):
            with self.subTest(reply=reply, ident=ident):
                self.preview_reply = reply + bytes(4)
                self.assertEqual(self.hover(ident=ident), accepted)
                self.assertEqual(len(self.request), 32)

    def test_hover_all_sizes_checks_fish_in_wall_and_does_not_spend(self):
        for ident, angle in product((1479, *INSTANT), range(4)):
            with self.subTest(ident=ident, angle=angle):
                depth = SIZES[ident][1 - angle % 2]
                self.state = Snapshot(island())
                self.assertTrue(self.hover(ident=ident, angle=angle))
                self.state.place(10, 10+depth, 11)
                self.assertFalse(self.hover(ident=ident, angle=angle))
                self.assertIn("fish", self.events[-1])

    def test_hover_dynamic_ship_and_geometry(self):
        self.assertFalse(self.hover(y=9))
        self.assertIn("land", self.events[-1])
        self.assertFalse(self.hover(x=3))
        self.assertIn("boundary", self.events[-1])
        self.vm.mem_write(SHIP + 0x28, pack("<f4xf", LEFT+11, TOP+11))
        self.assertFalse(self.hover())
        self.assertEqual(self.request[-4:], pack("<I", 21))
        self.vm.mem_write(SHIP + 0x28, pack("<f4xf", LEFT+40, TOP+40))
        self.assertTrue(self.hover())
        self.assertEqual(self.request[-4:], bytes(4))

    def test_hover_detects_shortage_and_delivery_at_same_site(self):
        for i, address in enumerate((PLAYER+0x98, *(CITY+0x478+12*k for k in (41, 42, 43)))):
            with self.subTest(short=i):
                initial = bytes(self.vm.mem_read(address, 4))
                needed = 16 * (256*i if i else 200)
                self.vm.mem_write(address, pack("<I", needed - 1))
                self.assertFalse(self.hover())
                self.assertEqual(self.request[-4:], pack("<I", 22+i))
                self.vm.mem_write(address, pack("<I", needed))
                self.assertTrue(self.hover())
                self.assertEqual(self.request[-4:], bytes(4))
                self.vm.mem_write(address, initial)

    def test_apply_once_before_marker(self):
        self.assertEqual(self.click(), pack("<I", 0), self.events)
        self.check_payment(1)
        self.assertFalse(self.cleared)
        self.assertEqual([r[0] for r in self.writes[:2]], ["height", "paint"])
        self.assertIn("water", [r[0] for r in self.writes])
        deck = [(2, x, y, 0, 48, 0x04000000) for x, y in SITE]
        walls = [(i, x, y, r, 48, 0x04000000) for x, y, i, r, *_ in north_rim()]
        self.assertCountEqual(self.placed, deck + walls)

    def test_instant_clicks_charge_by_tile_at_all_angles(self):
        for ident, angle in product(INSTANT, range(4)):
            with self.subTest(ident=ident, angle=angle):
                self.reset_accounts()
                w, h = SIZES[ident]
                if angle & 1:
                    w, h = h, w
                self.assertEqual(self.click(ident=ident, angle=angle), pack("<I", 0), self.events)
                self.check_payment(1, tiles=w*h)
                self.assertFalse(self.cleared)
                self.assertCountEqual([(x, y) for i, x, y, *_ in self.placed if i == 2],
                                      product(range(10, 10+w), range(10, 10+h)))
                self.assertEqual(len(self.placed), w*h+w+2*h+2)
                self.assertTrue(all(i not in (1479, *INSTANT) for i, *_ in self.placed))

    def test_variable_width_extensions_pay_only_for_new_ground_and_keep_the_old_road(self):
        tiles = 0
        for ident, angle, w, h in ((1480, 0, 2, 2), (1481, 2, 4, 8), (1481, 3, 8, 4),
                                   (1487, 0, 1, 2), (1487, 1, 2, 1), (1488, 0, 2, 4),
                                   (1488, 1, 4, 2), (1489, 0, 8, 8)):
            with self.subTest(ident=ident, angle=angle):
                self.state = Snapshot(_island(save(sites=(), south=30)))
                self.state.apply(self, 10, 10, ident=ident, angle=angle, sizes=SIZES)
                self.state.place(10, 10, 1482)
                old = set(product(range(10, 10+w), range(10, 10+h)))
                self.assertEqual(self.click(11+w, 10, ident, angle=angle), pack("<I", 0), self.events)
                tiles += w*h
                self.check_payment(1, tiles=tiles)
                self.assertTrue(old.isdisjoint(self.cleared))
                self.assertTrue(old.isdisjoint((x, y) for _, x, y, *_ in self.placed))
                self.assertTrue({(10+w, y) for y in range(10, 10+h)} <= set(self.cleared))
                self.assertCountEqual([(x, y) for i, x, y, *_ in self.placed if i == 2],
                                      {(x+w, y) for x, y in old})

    def test_click_on_part_of_a_wall_preserves_old_paving(self):
        for base, ident, x in ((1489, 1487, 13), (1489, 1488, 13), (1489, 1479, 12),
                               (1479, 1489, 11)):
            with self.subTest(base=base, ident=ident):
                self.reset_accounts()
                self.state = Snapshot(_island(save(sites=(), south=30)))
                self.state.apply(self, 10, 10, ident=base, sizes=SIZES)
                w, h = SIZES[ident]
                y = 10 + SIZES[base][1]
                self.assertTrue(self.hover(x, y+1, ident, angle=0), self.events)
                self.respond = live_plan.responder(self.sizes, self.events.append)
                self.assertEqual(self.click(x, y+1, ident, angle=0), bytes(4), self.events)
                self.check_payment(1, tiles=w*h)
                self.assertCountEqual([(u, v) for i, u, v, *_ in self.placed if i == 2],
                                      product(range(x, x+w), range(y, y+h)))
                old = set(product(range(10, y), repeat=2))
                self.assertTrue(old.isdisjoint(self.cleared))
                self.assertTrue(old.isdisjoint((u, v) for _, u, v, *_ in self.placed))

    def test_one_tile_shift_requires_a_live_wall_under_the_new_deck(self):
        self.state = Snapshot(_island(save(sites=(), south=30)))
        self.state.apply(self, 10, 10, ident=1489, sizes=SIZES)
        self.preview_reply = live_plan.plan(*self.state.request(13, 19, 1, 1487), SIZES)
        self.assertTrue(self.hover(13, 19, 1487, 1))
        for x in (13, 14):
            self.state.place(x, 18, 0)
        self.assertFalse(self.hover(13, 19, 1487, 1))
        self.assertEqual(self.request[32:], b"\x04")  # no adjacent wall in the preview
        self.respond = lambda *_: self.preview_reply  # stale proposal at click time
        self.assertEqual(self.click(13, 19, 1487, angle=1), pack("<I", 20))
        self.assertFalse(self.writes or self.placed or self.cleared)
        self.check_payment(0)

    def test_live_only_declines_keep_no_marker(self):
        for ident in INSTANT:
            with self.subTest(ident=ident):
                self.state = Snapshot(island())
                self.state.place(10, 10, 11)
                self.assertEqual(self.click(ident=ident), b"")
                self.assertFalse(self.placed or self.cleared or self.writes)
                self.state = Snapshot(island())
                # The last column still needs six cells of ship clearance.
                width = SIZES[ident][1]
                self.vm.mem_write(SHIP + 0x28, pack("<f4xf", LEFT+10+width+5.5, TOP+11))
                self.assertEqual(self.click(ident=ident, angle=1), pack("<I", 21))
                self.assertFalse(self.placed or self.cleared or self.writes)
                self.assertEqual(self.click(x=2, ident=ident, guard=3), b"")
                self.assertFalse(self.placed or self.cleared or self.writes)
                self.check_payment(0)

    def test_long_plan_uses_rotated_dimensions_for_the_terrain_boundary(self):
        # A width of four leaves exactly the required vertex and four
        # tiles for the slope. A rotated width of eight exceeds this.
        self.assertEqual(self.click(x=15, ident=1481, guard=3, angle=1), b"")
        self.assertFalse(self.placed or self.cleared or self.writes)
        self.check_payment(0)
        self.assertEqual(self.click(x=15, ident=1481, angle=0), pack("<I", 0), self.events)
        self.check_payment(1, tiles=32)

    def test_unanchored_water_under_deck_and_wall(self):
        for y in (13, 14):
            for x in range(9, 15):
                offset = 8 * (y * self.state.width + x)
                self.state.cells[offset:offset+8] = pack("<HBBI", 11, 0, 0, SLOT << 25 | 0x1ff000c)
        self.assertEqual(self.click(), pack("<I", 0), self.events)
        self.check_payment(1)
        self.assertEqual(sum(p[0] == 2 for p in self.placed), 16)
        self.assertEqual(len(self.placed), 30)

    def test_ship_preserves_stock_and_places_free_marker(self):
        self.vm.mem_write(SHIP + 0x28, pack("<f4xf", LEFT+11, TOP+11))
        self.assertEqual(self.click(), pack("<I", 21))
        self.check_payment(0)
        self.assertFalse(self.writes or self.cleared)
        self.assertEqual(self.placed, [(1479, 10, 10, 2, 48, 0x40000000)])

    def test_existing_plan_consumed_once_across_sector_boundary(self):
        self.state = Snapshot(_island(save(sites=())))
        self.state.place(26, 10, 1479 | 0x4000)
        self.assertEqual(self.click(30, 10), pack("<I", 0), self.events)
        self.check_payment(2)
        self.assertEqual(self.cleared, [(26, 10)])
        self.assertEqual(sum(p[0] == 2 for p in self.placed), 32)
        self.assertNotIn(1479, [p[0] for p in self.placed])

    def test_extension_preserves_existing_deck(self):
        self.state = Snapshot(_island(save(sites=())))
        self.state.apply(self, 10, 10)
        self.state.place(10, 11, 1620 | 0x4000)
        self.assertEqual(self.click(15, 10), pack("<I", 0), self.events)
        self.check_payment(1)
        self.assertTrue(SITE.isdisjoint(self.cleared))
        self.assertTrue(SITE.isdisjoint((p[1], p[2]) for p in self.placed))
        self.assertEqual(sum(p[0] == 2 for p in self.placed), 16)

    def test_insufficient_cash_or_materials_preserves_every_account(self):
        for ident in (1479, *INSTANT):
            tiles = SIZES[ident][0]*SIZES[ident][1]
            for i, address in enumerate((PLAYER+0x98, *(CITY+0x478+12*k for k in (41, 42, 43)))):
                with self.subTest(ident=ident, short=i):
                    self.reset_accounts()
                    initial = bytes(self.vm.mem_read(address, 4))
                    low = pack("<I", tiles*(256*i if i else 200) - 1)
                    self.vm.mem_write(address, low)
                    self.assertEqual(self.click(ident=ident), pack("<I", 22+i))
                    self.assertEqual(self.vm.mem_read(address, 4), low)
                    self.vm.mem_write(address, initial)
                    self.check_payment(0)
                    self.assertFalse(self.writes or self.cleared)
                    marker = [(1479, 10, 10, 2, 48, 0x40000000)] if ident == 1479 else []
                    self.assertEqual(self.placed, marker)

    def test_ordinary_command_never_connects(self):
        for ident in (1477, 1478, *range(1482, 1487), 1490, 1491):
            with self.subTest(ident=ident):
                self.assertIsNone(self.click(ident=ident))
                self.check_payment(0)
                self.assertEqual(self.placed, [(ident, 10, 10, 2, 48, 0x40000000)])

    def test_network_command_never_connects(self):
        self.vm.mem_write(FRAME + 0xC6C10, pack("<Q", PLAYER))
        for ident in (1479, *INSTANT):
            with self.subTest(ident=ident):
                self.assertIsNone(self.click(ident=ident))
                self.check_payment(0)
                marker = [(1479, 10, 10, 2, 48, 0x40000000)] if ident == 1479 else []
                self.assertEqual(self.placed, marker)

    def test_foreign_profile_never_transmits_island(self):
        self.vm.mem_write(PROFILE, b"Another\0")
        self.assertEqual(self.click(guard=1), b"")
        self.assertEqual(len(self.request), 33)
        self.check_payment(0)
        self.assertEqual(self.placed, [(1479, 10, 10, 2, 48, 0x40000000)])

    def test_unmatched_reply_plan_count_cannot_increase_debit(self):
        def extra_plan(head, body):
            reply = live_plan.plan(head, body, SIZES)
            return reply[:12] + bytes([2]) + reply[13:]
        self.respond = extra_plan
        for ident in (1479, *INSTANT):
            expected = 20 if ident == 1479 else 11
            with self.subTest(ident=ident):
                self.assertEqual(self.click(ident=ident), pack("<I", expected))
                self.check_payment(0)
                self.assertFalse(self.writes or self.cleared)
                marker = [(1479, 10, 10, 2, 48, 0x40000000)] if ident == 1479 else []
                self.assertEqual(self.placed, marker)


if __name__ == "__main__":
    unittest.main()
