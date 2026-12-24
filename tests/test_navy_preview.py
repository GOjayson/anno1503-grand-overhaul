"""Replay the HE ship/land material labels, gold and upkeep formatting."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parent))
import test_navy_save as replay
from test_navy_pioneer import PIONEER, TABLE, TON, WAREHOUSE
from test_navy_save import CAREER, SHIP, STACK, STOP
from anno1503_overhaul import navy_native, navy_preview
from anno1503_overhaul.world_runtime_build import PE, RuntimeBuildError


VIEW, PREVIEW = 0x350000000, 0x42000000
PARENT, CONTROLS, LABELS = PREVIEW + 0x1000, PREVIEW + 0x2000, PREVIEW + 0x3000


class NavyPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        replay.NavySaveTests.setUpClass()
        import pefile
        path = replay.ROOT / ".local/game-copies/World Settings/View.dll"
        if not path.is_file():
            raise unittest.SkipTest("Requires a clean HE View.dll.")
        cls.raw = path.read_bytes()
        mod = pefile.PE(data=navy_native.transform("View.dll", cls.raw))
        library = next(entry for entry in mod.DIRECTORY_ENTRY_IMPORT
                       if entry.dll.decode() == navy_native.LIBRARY)
        iat = next(sym.address for sym in library.imports if sym.name == b"navy_preview_material")
        cls.slot = VIEW + iat - mod.OPTIONAL_HEADER.ImageBase
        cls.image = mod.get_memory_mapped_image(ImageBase=VIEW)

    def test_native_labels_follow_the_selected_ship_and_exclude_land_construction(self):
        g = replay.NavySaveTests()
        g.machine()
        g.vm.mem_map(VIEW, (len(self.image) + 4095) & ~4095)
        g.vm.mem_write(VIEW, self.image)
        g.put(self.slot, "Q", g.exports["navy_preview_material"])
        g.vm.mem_map(PREVIEW, 0x4000)
        g.put(PREVIEW, "Q", VIEW + 0xa9120)
        g.put(PREVIEW + 0x750, "Q", CONTROLS)
        g.put(PARENT, "Q", VIEW + 0xaf328)
        g.put(PARENT + 0x7f8, "Q", SHIP)
        # Set the immediate parent through HE's actual property handler.
        g.put(STOP + 0x508, "Q", PARENT)
        g.call(g.get(VIEW + 0xa9120 + 0xa0, "Q"), PREVIEW, 0x387, STOP + 0x500)
        g.put(WAREHOUSE, "Q", TABLE)
        g.put(TABLE + 0x1a0, "Q", STOP + 0x420)
        amounts = {41: 5 * TON, 42: 12 * TON, 43: 0, 44: 0}
        queries, labels = [], []

        def cost(definition, selector, good, unused):
            self.assertEqual(definition, WAREHOUSE)
            queries.append((selector, good))
            return (350 if selector == 1 else 17) if selector else amounts[good]

        def decimal(price, buffer, radix, unused):
            self.assertEqual(radix, 10)
            g.put(buffer, "I", price)
            return buffer

        def label(obj, prop, data, unused):
            self.assertEqual(prop, 0x1c4)
            labels.append(((obj - LABELS) // 8, g.get(g.get(data + 8, "Q"), "I")))

        g.stub(STOP + 0x420, cost)
        g.put(VIEW + 0xa1288, "Q", STOP + 0x430)
        g.stub(STOP + 0x430, decimal)
        g.put(LABELS + 0x1a0, "Q", STOP + 0x440)
        g.stub(STOP + 0x440, label)
        for i in range(5, 11):
            g.put(CONTROLS + 8 * i, "Q", LABELS + 8 * i)
            g.put(LABELS + 8 * i, "Q", LABELS + 0x100)

        def display(wood, tools):
            x = g.x
            labels.clear()
            queries.clear()
            g.vm.reg_write(x.UC_X86_REG_RSP, STACK - 8)
            g.vm.reg_write(x.UC_X86_REG_RBP, 1)
            g.vm.reg_write(x.UC_X86_REG_RSI, WAREHOUSE)
            g.vm.reg_write(x.UC_X86_REG_RDI, PREVIEW)
            g.vm.emu_start(VIEW + 0x35ed5, VIEW + 0x36016, count=10000)
            self.assertEqual(g.vm.reg_read(x.UC_X86_REG_RIP), VIEW + 0x36016)
            self.assertEqual(queries, [(0, i) for i in amounts] + [(1, 0), (2, 1)])
            self.assertEqual(labels, list(enumerate((tools, wood, 0, 0, 350, 17), 5)))

        display(12, 5)
        g.vm.mem_write(CAREER, replay.captain_record(3, 1400, PIONEER))
        self.assertEqual(g.call(g.exports["assign_record"], SHIP, CAREER), 1)
        display(9, 4)
        self.assertEqual(g.call(g.exports["navy_material"], WAREHOUSE, SHIP, 41), 960)
        g.put(PARENT + 0x7f8, "Q", 0)
        display(12, 5)
        g.put(PARENT + 0x7f8, "Q", SHIP)
        g.put(PARENT, "Q", VIEW + 0xa8ea8)  # unrelated parent, same data
        display(12, 5)

    def test_refuse_changed_parent_or_cost_dispatch(self):
        for rva in (0x1fb84, 0x6d67c, 0x35f21, 0x35f85, 0xaf328 + 0xe0):
            with self.subTest(rva=hex(rva)):
                raw = bytearray(self.raw)
                raw[PE(self.raw).offset(rva, 1)] ^= 1
                with self.assertRaises(RuntimeBuildError):
                    navy_preview.apply("View.dll", PE(bytes(raw)), self.fail, self.fail)
