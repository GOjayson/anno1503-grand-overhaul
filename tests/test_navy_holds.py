"""Deep Holds against isolated HE resident, route and display call sites."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_navy_save as replay
from test_navy_save import CAREER, COUNT, DEFINITION, MAPPING, SHIP, STACK, STREAM, WORLD
from anno1503_overhaul import navy_holds, navy_native
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


DEEP = (1 << 2) | (1 << 22) | (1 << 41)
TON = 256


class HoldsSites(unittest.TestCase):
    def test_bad_preimage_does_not_apply_partial_changes(self):
        for name, (sites, functions) in navy_holds._PLANS.items():
            pe, edit = Mock(), Mock()
            pe.function_table.return_value = set(functions)
            spans = {rva: bytes.fromhex(old) for rva, old, *_ in sites}
            pe.read.side_effect = lambda rva, n: spans[rva][:n]
            for rva, original in spans.items():
                spans[rva] = bytes(len(original))
                with self.assertRaises(RuntimeBuildError):
                    navy_holds.apply(name, pe, edit, lambda _: 0x200000)
                spans[rva] = original
            with self.assertRaises(RuntimeBuildError):
                navy_holds.apply(name, pe, edit, lambda _: 1 << 35)
            edit.assert_not_called()


class NavyHoldsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        replay.NavySaveTests.setUpClass()

    def setUp(self):
        self.game = replay.NavySaveTests()

    def train(self):
        g = self.game
        g.vm.mem_write(CAREER, replay.captain_record(3, 1400, DEEP))
        self.assertEqual(g.call(g.exports["assign_record"], SHIP, CAREER), 1)

    def test_limits_are_ship_local_and_every_fraction_counts(self):
        g = self.game
        g.machine()
        # A second resident of the same class, sharing its actual figure.
        other = SHIP + 0x500
        g.vm.mem_write(other, bytes(g.vm.mem_read(SHIP, 0x300)))
        limit = g.exports["navy_ship_limit"]
        fit = g.exports["holds_fit"]
        self.assertEqual(g.call(limit, SHIP), 50 * TON)
        self.train()
        self.assertEqual(g.call(limit, SHIP), 60 * TON)
        self.assertEqual(g.call(limit, other), 50 * TON)
        self.assertEqual(g.get(DEFINITION + 0xfa, "H"), 50 * TON)
        self.assertEqual(g.call(fit, SHIP, 0), 1)
        for i in range(4):
            slot = SHIP + 0x152 + 24 * i
            for amount in (50 * TON + 1, 60 * TON, 60 * TON + 1):
                g.put(slot, "H", amount)
                self.assertEqual(g.call(fit, SHIP, 0), 0)
                self.assertEqual(g.call(fit, SHIP, DEEP), int(amount <= 60 * TON))
                self.assertEqual(g.get(slot, "H"), amount)
            g.put(slot, "H", 50 * TON)
        g.put(DEFINITION + 0xfe, "B", 9)
        self.assertEqual(g.call(fit, SHIP, 0), 0)

    def test_route_can_top_up_a_matching_50_t_hold(self):
        g = self.game
        g.machine()
        for trained, tons, available in ((False, 50, 0), (True, 50, 1),
                                         (True, 59, 1), (True, 60, 0)):
            if trained and tons == 50:
                self.train()
            # Native matching-hold search, with empty slots excluded.
            g.put(SHIP + 0x16a, "H", tons * TON)
            g.put(STACK + 0x30, "QQQ", COUNT + 0x80, 0, 0)
            self.assertEqual(g.call(WORLD + 0x8ad10, 0, SHIP, 41, COUNT, COUNT + 8), available)
            self.assertEqual(g.get(COUNT, "I"), tons * TON)
            if available:
                self.assertEqual(g.get(COUNT + 8, "Q"), SHIP + 0x160)
                self.assertEqual(g.get(COUNT + 0x80, "B"), 1)

    def test_patched_manual_route_view_and_scenario_dispatch(self):
        import pefile

        g = self.game
        g.machine()
        # The replay already maps AnnoWelt. Use the actual transformed
        # imports for the other modules, binding only the capacity queries.
        view, scene = 0x350000000, 0x360000000
        for base, name in ((view, "View.dll"), (scene, "AnnoScene.dll")):
            raw = (replay.ROOT / ".local/game-copies/World Settings" / name).read_bytes()
            pe = pefile.PE(data=navy_native.transform(name, raw))
            entry = next(i for i in pe.DIRECTORY_ENTRY_IMPORT if i.dll.decode() == navy_native.LIBRARY)
            slots = {base + s.address - pe.OPTIONAL_HEADER.ImageBase: s.name.decode()
                     for s in entry.imports if s.name.decode() in g.exports}
            image = pe.get_memory_mapped_image(ImageBase=base)
            g.vm.mem_map(base, (len(image) + 4095) & ~4095)
            g.vm.mem_write(base, image)
            for slot, symbol in slots.items():
                g.put(slot, "Q", g.exports[symbol])

        def verify(base, start, end, ship_reg, figure_reg):
            with self.subTest(module=base, rva=hex(start), tons=tons):
                g.vm.reg_write(g.x.UC_X86_REG_RSP, STACK - 8)
                g.vm.reg_write(getattr(g.x, "UC_X86_REG_" + ship_reg), SHIP)
                if figure_reg:
                    g.vm.reg_write(getattr(g.x, "UC_X86_REG_" + figure_reg), DEFINITION)
                g.vm.emu_start(base + start, base + end, count=5000)
                self.assertEqual(g.vm.reg_read(g.x.UC_X86_REG_RIP), base + end)
                self.assertEqual(g.vm.reg_read(g.x.UC_X86_REG_EAX), tons * TON)

        for tons in (50, 60):
            if tons == 60:
                self.train()
            for rva, image, _, _ in navy_holds._VIEW:
                verify(view, rva, rva + len(bytes.fromhex(image)), "RCX", None)
            verify(scene, 0x19ef6, 0x19f02, "R14", "R15")
            verify(scene, 0x1a4d8, 0x1a4e4, "RBX", "R15")
            # Native free-space scan counts 2 empty slots plus room in
            # the matching 17 t slot, excluding a different kind of cargo.
            self.assertEqual(g.call(scene + 0x300e0, 0, SHIP, 42), (3 * tons - 17) * TON)
            verify(WORLD, 0x14586, 0x1458f, "R13", "RCX")
            verify(WORLD, 0x1c471, 0x1c47f, "R14", "RCX")
            verify(WORLD, 0x8a5c1, 0x8a5cd, "RSI", "RAX")
            verify(WORLD, 0x8b1ed, 0x8b1f9, "R12", "R15")
            verify(WORLD, 0x8b36f, 0x8b37b, "R12", "R15")
            verify(WORLD, 0x8bcec, 0x8bcf6, "R14", "RCX")
            verify(WORLD, 0x8bdc8, 0x8bdd2, "R14", "RCX")
            g.vm.reg_write(g.x.UC_X86_REG_RSI, SHIP + 0x148)
            verify(WORLD, 0x92437, 0x92447, "RDI", "R14")
            self.assertEqual(g.vm.reg_read(g.x.UC_X86_REG_EDI), 17 * TON)
            for rva in (0xddf88, 0xde024, 0xde089):
                verify(WORLD, rva, rva + 13, "RDI", "R12")
            verify(WORLD, 0xdf07a, 0xdf086, "R12", "R14")
            verify(WORLD, 0xdf218, 0xdf224, "R12", "R14")
            verify(WORLD, 0xdf263, 0xdf26f, "R12", "RAX")

    def test_route_and_all_holds_survive_native_save_and_load(self):
        g = self.game
        for direct in (True, False):
            for count in (2, 3, 4, 6, 8):
                with self.subTest(direct=direct, count=count):
                    g.machine(direct)
                    g.put(DEFINITION + 0xfe, "B", count)
                    self.train()
                    for i in range(count):
                        g.put(SHIP + 0x150 + 24 * i, "BxH", 42, 60 * TON)
                    g.call(WORLD + 0x93150, SHIP + 0x100, COUNT, 10, 0)
                    job = g.get(g.get(COUNT, "Q") + 0x10, "Q")
                    g.put(job + 8, "HH2xHBBBB", 55, 72, 60, 42, 0, 1, 1)
                    data = g.save()
                    self.assertIn(b"TRADE\0", data)
                    g.machine(direct)
                    g.put(DEFINITION + 0xfe, "B", count)
                    for i in range(count):
                        g.put(SHIP + 0x150 + 24 * i, "I", 0)
                    g.data = BytesIO(data)
                    self.assertEqual(g.call(WORLD + 0x7af0, SHIP, STREAM, MAPPING, len(data), COUNT), 1)
                    self.assertEqual(g.get(COUNT, "I"), len(data))
                    self.assertEqual(g.captain(), replay.captain_record(3, 1400, DEEP))
                    for i in range(count):
                        self.assertEqual(g.get(SHIP + 0x152 + 24 * i, "H"), 60 * TON)
                    self.assertEqual(g.save(), data)

    def test_provisional_limit_expires_on_ordinary_load(self):
        g = self.game
        for officer in (False, True):
            g.machine()
            if officer:
                g.assign()
            g.put(SHIP + 0x16a, "H", 60 * TON)
            data = g.save()
            g.machine()
            g.load(data)  # checks the second slot is back at 50 t
            self.assertEqual(g.call(g.exports["navy_ship_limit"], SHIP), 50 * TON)
