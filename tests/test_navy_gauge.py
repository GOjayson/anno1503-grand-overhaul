"""Deep Holds display against HE's own property setters and strip arithmetic."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_navy_save as replay
from test_navy_save import CAREER, COUNT, SHIP, STACK
from anno1503_overhaul import navy_gauge, navy_native
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


VIEW = 0x350000000
TILE = COUNT + 0x100
PANEL = COUNT + 0x400
HEIGHT = 54
DEEP = (1 << 2) | (1 << 22) | (1 << 41)


class GaugeSites(unittest.TestCase):
    def test_bad_preimages_and_out_of_range_dispatch_refuse_all_edits(self):
        pe, edit = Mock(), Mock()
        functions = {span for _, span in navy_gauge._SITES}
        pe.function_table.return_value = functions
        image = navy_gauge._LIMIT + navy_gauge._DISPATCH
        for rva, span in navy_gauge._SITES:
            pe.read.side_effect = lambda pos, n: bytes(n) if pos == rva else image
            with self.assertRaises(RuntimeBuildError):
                navy_gauge.apply(pe, edit, lambda _: 0x200000)
            pe.read.side_effect = lambda *_: image
            pe.function_table.return_value = functions - {span}
            with self.assertRaises(RuntimeBuildError):
                navy_gauge.apply(pe, edit, lambda _: 0x200000)
            pe.function_table.return_value = functions
        with self.assertRaises(RuntimeBuildError):
            navy_gauge.apply(pe, edit, lambda _: 1 << 35)
        edit.assert_not_called()


class NavyGaugeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        replay.NavySaveTests.setUpClass()

    def setUp(self):
        import pefile

        g = self.game = replay.NavySaveTests()
        g.machine()
        raw = (replay.ROOT / ".local/game-copies/World Settings/View.dll").read_bytes()
        mod = pefile.PE(data=navy_native.transform("View.dll", raw))
        library = next(entry for entry in mod.DIRECTORY_ENTRY_IMPORT
                       if entry.dll.decode() == navy_native.LIBRARY)
        slots = {VIEW + sym.address - mod.OPTIONAL_HEADER.ImageBase: sym.name.decode()
                 for sym in library.imports if sym.name.decode() in g.exports}
        image = mod.get_memory_mapped_image(ImageBase=VIEW)
        g.vm.mem_map(VIEW, (len(image) + 4095) & ~4095)
        g.vm.mem_write(VIEW, image)
        for addr, symbol in slots.items():
            g.put(addr, "Q", g.exports[symbol])

    def run_span(self, start, end, **registers):
        g = self.game
        for name, value in registers.items():
            g.vm.reg_write(getattr(g.x, "UC_X86_REG_" + name), value)
        g.vm.reg_write(g.x.UC_X86_REG_RSP, STACK - 8)
        g.vm.emu_start(VIEW + start, VIEW + end, count=5000)
        self.assertEqual(g.vm.reg_read(g.x.UC_X86_REG_RIP), VIEW + end)
        self.assertEqual(g.vm.reg_read(g.x.UC_X86_REG_RSP), STACK - 8)

    def strips(self):
        # Stop just before graphics dispatch. EBX and EBP are the pixel
        # heights of the first and overflow strips, respectively.
        g = self.game
        self.run_span(0x80C7, 0x813F, RDI=TILE)
        return g.vm.reg_read(g.x.UC_X86_REG_EBX), g.vm.reg_read(g.x.UC_X86_REG_EBP)

    def test_ship_panel_and_trade_use_actual_limits_without_changing_tooltips(self):
        g = self.game
        g.put(TILE + 0x24, "I", HEIGHT)
        # Reproduce the original split at 50 even on a 60-ton hold.
        g.put(TILE + 0xB8, "B3xI", 1, 60)
        g.put(TILE + 0xC8, "I", 50)
        self.assertEqual(self.strips(), (50, 0))
        g.put(TILE + 0xC8, "I", 60)
        self.assertEqual(self.strips(), (50, 50))

        other = SHIP + 0x500
        g.vm.mem_write(other, bytes(g.vm.mem_read(SHIP, 0x300)))
        g.vm.mem_write(CAREER, replay.captain_record(3, 1400, DEEP))
        self.assertEqual(g.call(g.exports["assign_record"], SHIP, CAREER), 1)
        for capacity, cargo in ((50, 50), (60, 50), (60, 60), (60, 0), (50, 50)):
            ship = SHIP if capacity == 60 else other
            g.put(PANEL + 0x7F8, "Q", ship)
            g.put(ship + 0x150, "BxH", 42, cargo * 256)
            for vtable in (0xA3450, 0xA35C0):
                g.put(TILE, "Q", VIEW + vtable)
                for start, end in ((0x6DB7B, 0x6DC9D), (0x6405B, 0x64090), (0x68395, 0x683CA)):
                    with self.subTest(panel=hex(start), tile=hex(vtable), cargo=cargo, limit=capacity):
                        # The main panel also updates the real amount and tooltip.
                        # Force each trade call to start with a fresh split flag.
                        g.put(TILE + 0xB8, "B3xI", 1, 1)
                        self.run_span(start, end, RCX=ship, RBX=TILE, RSI=ship + 0x148,
                                      RDI=42, R15=PANEL, RBP=STACK + 0x100, R12=VIEW + 0xCE010)
                        self.assertEqual(g.get(TILE + 0xBC, "I"), capacity)
                        self.assertEqual(g.get(TILE + 0xC8, "I"), cargo)
                        self.assertEqual(g.get(TILE + 0xD0, "I"), cargo)
                        self.assertEqual(self.strips(), ((HEIGHT - 2) * cargo // capacity, 0))


if __name__ == "__main__":
    unittest.main()
