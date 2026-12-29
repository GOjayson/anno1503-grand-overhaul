"""Exercise the QF12 removal cursor, launcher exchange and x64 city command."""

from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from queue import Queue
from struct import pack, unpack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_pipe
from anno1503_overhaul.culture_buildings.quay import TRIM
from anno1503_overhaul.culture_buildings.quay_edges import _PIERS
import test_culture_live_commit as host
from test_culture_live_plan import SHAPES
from test_culture_live_quay import SLOTS, WORLD
from test_culture_island_commit import ocean


class TrimCommit(host.CommandReplay, unittest.TestCase):
    islands = True
    sizes = {**SHAPES, TRIM: (1, 1), 2500: (1, 1)}
    world_guid = bytes(range(16))

    def setUp(self):
        super().setUp()
        self.vm.mem_write(host.MARKER, b"QF12")
        self.vm.mem_write(WORLD + 0x6E4C, self.world_guid)
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        clock = patch("anno1503_overhaul.culture_buildings.live_trim.monotonic", return_value=10.0)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.workers = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(self.workers.shutdown)
        self.planes = {}
        self.reopen()

    def reopen(self):
        journal = Mock(directory=self.directory)
        self.respond = live_pipe.PlacementReview(
            self.sizes, self.events.append, Mock(), "en", islands=True, journal=journal)

    def trap(self, vm, address, length, name):
        # Run the production exchange, including the two-way QMAP handshake
        # and final native status. Only the transport and engine calls are
        # mocked. A test failure cannot leave a pipe worker waiting forever.
        if name == "open":
            incoming, outgoing = Queue(), Queue()
            self.incoming, self.outgoing = incoming, outgoing
            stream = bytearray()

            def read(n):
                if not stream:
                    stream.extend(incoming.get(timeout=3))
                data = bytes(stream[:n])
                del stream[:n]
                return data

            self.exchange = self.workers.submit(live_pipe._exchange, read, outgoing.put, self.respond,
                                                self.events.append, feedback=self.respond)
        elif name == "close":
            self.exchange.result(timeout=4)
            self.assertTrue(self.outgoing.empty())
        elif name in ("height", "paint"):
            rect = vm.reg_read(self.X.UC_X86_REG_RDX)
            data = vm.reg_read(self.X.UC_X86_REG_R8)
            x, y, w, h = unpack("<HHBB", vm.mem_read(rect, 6))
            stride = 1 if name == "height" else 2
            plane = bytes(vm.mem_read(data, w*h*stride))
            self.planes[name] = {(x-host.LEFT+i%w, y-host.TOP+i//w): plane[i*stride:(i+1)*stride]
                                 for i in range(w*h)}
        elif name in ("write", "read"):
            X = self.X
            handle, pointer, count, done = (vm.reg_read(reg) for reg in
                (X.UC_X86_REG_RCX, X.UC_X86_REG_RDX, X.UC_X86_REG_R8, X.UC_X86_REG_R9))
            self.assertEqual(handle, 17)
            size = min(count, 512)
            if name == "write":
                part = bytes(vm.mem_read(pointer, size))
                self.request.extend(part)
                self.incoming.put(part)
            else:
                if not self.reply:
                    self.reply = self.outgoing.get(timeout=4)
                    self.asked_for_map |= self.reply.startswith(b"QMAP")
                self.assertGreaterEqual(len(self.reply), size)
                vm.mem_write(pointer, self.reply[:size])
                self.reply = self.reply[size:]
            vm.mem_write(done, pack("<I", size))
            vm.reg_write(X.UC_X86_REG_RAX, 1)
            return
        super().trap(vm, address, length, name)

    def commission(self, offshore=False):
        if offshore:
            self.state = ocean()
        self.assertTrue(self.hover(), self.events)
        self.assertFalse(list(self.directory.iterdir()))
        self.assertEqual(self.click(angle=0), bytes(4), self.events)
        self.check_payment(1, tiles=24 if offshore else 16)
        self.assertEqual(len(list(self.directory.glob("*.qshore"))), 1)
        # Materialise the initial build in the synthetic world. The native
        # setters above are recorders, so a second pass needs live paving.
        self.state.apply(self, 10, 10, sizes=self.sizes, islands=True, offshore=offshore)
        self.reset_accounts()
        self.reopen()  # A fresh launcher must recover the same seabed.

    def assert_untouched(self):
        self.assertFalse(self.writes or self.cleared or self.placed)
        self.check_payment(0)

    def first(self, x, y):
        self.assertTrue(self.hover(x, y, TRIM), self.events)
        self.assertEqual(unpack("<8H4i", self.vm.mem_read(host.FEEDBACK, 32)),
                         (TRIM, host.LEFT+x, host.TOP+y, 0, 2, 1, 65535, 65535,
                          host.LEFT+x, host.TOP+y, host.LEFT+x+1, host.TOP+y+1))
        self.assertEqual(self.click(x, y, TRIM, angle=0), b"")
        self.assertEqual(self.respond.trim.start, (x, y))
        self.assert_untouched()

    def test_extension_requires_history_from_before_that_deck(self):
        self.state = ocean()
        self.state.apply(self, 10, 10, sizes=self.sizes, islands=True, offshore=True)
        self.assertFalse(self.hover(15, 11, 1487), self.events)
        self.assertEqual(self.click(15, 11, 1487, angle=0), b"")
        self.assert_untouched()
        self.assertFalse(list(self.directory.iterdir()))
        # A later snapshot containing this deck cannot restore its shore.
        _, body = self.state.request(15, 11, 0, 1487, islands=True)
        self.respond.seabed.get(self.respond.identity, capture=body)
        self.reopen()
        self.assertFalse(self.hover(15, 11, 1487), self.events)
        self.assertEqual(self.click(15, 11, 1487, angle=0), b"")
        self.assert_untouched()

    def test_extension_with_matching_history_keeps_normal_price(self):
        self.commission(offshore=True)
        self.assertTrue(self.hover(15, 11, 1487), self.events)
        self.assertEqual(self.click(15, 11, 1487, angle=0), bytes(4))
        self.check_payment(1, tiles=3)

    def test_partial_cut_replaces_wall_and_reopens_water(self):
        self.commission()
        self.state.place(10, 10, 2500)
        self.first(13, 13)
        self.assertTrue(self.hover(10, 12, TRIM), self.events)
        self.assertEqual(unpack("<8H4i", self.vm.mem_read(host.FEEDBACK, 32)),
                         (TRIM, host.LEFT+10, host.TOP+12, 0, 1, 8, 65535, 65535,
                          host.LEFT+10, host.TOP+12, host.LEFT+14, host.TOP+14))
        self.assertEqual(self.click(10, 12, TRIM, angle=0), bytes(4), self.events)
        self.assertIsNone(self.respond.trim.start)
        self.check_payment(0)
        self.assertEqual([e[0] for e in self.writes[:2]], ["height", "paint"])
        self.assertTrue(self.cleared)
        self.assertTrue(all(word in _PIERS for word, *_ in self.placed))
        new_wall = {(x, y) for _, x, y, *_ in self.placed}
        self.assertTrue(set(product(range(10, 14), (12,))) <= new_wall)
        water = {(x+i, y) for method, x, y, w, h in self.writes if method == "water" for i in range(w)}
        self.assertTrue(set(product(range(10, 14), (13,))) <= water)
        self.assertTrue(set(product(range(10, 14), (10, 11))).isdisjoint(
            water | new_wall | set(self.cleared)))

    def test_single_offshore_corner(self):
        self.commission(offshore=True)
        self.first(10, 10)
        self.assertTrue(self.hover(10, 10, TRIM), self.events)
        self.assertEqual(self.click(10, 10, TRIM, angle=0), bytes(4), self.events)
        self.assertTrue(self.writes and self.cleared)
        self.check_payment(0)

    def test_removing_last_offshore_deck_restores_original_planes_and_soil(self):
        self.commission(offshore=True)
        self.first(10, 10)
        self.assertTrue(self.hover(13, 13, TRIM), self.events)
        self.planes.clear()
        self.assertEqual(self.click(13, 13, TRIM, angle=0), bytes(4), self.events)
        self.assertFalse(self.placed)
        self.assertEqual(len(self.cleared), 20)
        for x, y in product(range(10, 14), repeat=2):
            self.assertEqual(self.planes["height"][x, y], bytes(1))
            self.assertEqual(self.planes["paint"][x, y], bytes(2))
            index = self.state.width*y+x
            self.assertEqual(self.vm.mem_read(host.SOIL+index, 1), b"\x09")
            self.assertEqual(self.vm.mem_read(host.CELLS+8*index, 8), pack("<II", 0, host.SLOT << 25))
        self.check_payment(0)

    def test_changed_world_cannot_confirm_a_preview(self):
        self.commission()
        self.first(10, 12)
        self.assertTrue(self.hover(13, 13, TRIM), self.events)
        self.world_guid = self.world_guid[::-1]
        self.vm.mem_write(WORLD + 0x6E4C, self.world_guid)
        self.assertEqual(self.click(13, 13, TRIM, angle=0), b"")
        self.assertIsNone(self.respond.trim.start)
        self.assert_untouched()

    def test_occupied_tiles_and_changed_click_declined(self):
        self.commission()
        self.first(10, 12)
        self.assertTrue(self.hover(13, 13, TRIM), self.events)
        self.state.place(11, 12, 2500)
        self.assertEqual(self.click(13, 13, TRIM, angle=0), b"")
        self.assert_untouched()
        self.assertFalse(self.hover(13, 13, TRIM))
        self.assertEqual(unpack("<4i", self.vm.mem_read(host.FEEDBACK+16, 16)),
                         (host.LEFT+10, host.TOP+12, host.LEFT+14, host.TOP+14))
        self.assert_untouched()

    def test_guard_does_not_leave_real_ornament(self):
        self.vm.mem_write(host.MARKER, b"QF78")
        self.assertIsNone(self.click(13, 13, TRIM, angle=0))
        self.assert_untouched()
        self.vm.mem_write(host.MARKER, b"QF12")
        for slot in (0xC6C10, 0xC6C18):
            self.vm.mem_write(host.FRAME + slot, pack("<Q", 1))
            self.assertIsNone(self.click(13, 13, TRIM, angle=0))
            self.assert_untouched()
            self.vm.mem_write(host.FRAME + slot, bytes(8))

    def test_rejected_cached_preview_cannot_confirm_even_after_ship_leaves(self):
        clock = patch("anno1503_overhaul.culture_buildings.live_pipe.monotonic", return_value=10.0)
        clock.start()
        self.addCleanup(clock.stop)
        self.commission()
        self.first(10, 12)
        self.assertTrue(self.hover(13, 13, TRIM))
        self.assertIsNotNone(self.respond.trim.ready)
        self.preview_reply = self.respond.trim.ready[1]
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+11.5, host.TOP+15.5))
        self.assertFalse(self.hover(13, 13, TRIM))
        self.preview_reply = None
        self.assertIsNone(self.respond.trim.ready)
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", 634.5, 482.5))
        self.assertEqual(self.click(13, 13, TRIM, angle=0), b"")
        self.assert_untouched()
        self.assertTrue(self.hover(13, 13, TRIM))
        self.assertEqual(self.click(13, 13, TRIM, angle=0), bytes(4))

    def test_moving_unit_after_preview_blocks_native_commit(self):
        self.commission()
        for walker, status in ((False, 21), (True, 26)):
            with self.subTest(walker=walker):
                self.first(10, 12)
                self.assertTrue(self.hover(13, 13, TRIM), self.events)
                if walker:
                    actor = host.SHIP + 0x400
                    self.vm.mem_write(SLOTS+24, pack("<Q", actor))
                    self.vm.mem_write(actor, pack("<Q", host.WELT+0xFD470))
                    self.vm.mem_write(actor+0x28, pack("<Q", WORLD))
                    self.vm.mem_write(actor+0x40, pack("<f4xf", host.LEFT+11.5, host.TOP+12.5))
                else:
                    self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+11.5, host.TOP+15.5))
                self.assertEqual(self.click(13, 13, TRIM, angle=0), pack("<I", status), self.events)
                self.assert_untouched()
                self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", 634.5, 482.5))
                self.vm.mem_write(SLOTS+24, bytes(8))
