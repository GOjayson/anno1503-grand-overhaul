"""Exercise the construction panel, including native fixed-point rounding."""

from hashlib import sha256
import os
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import culture_menu, quay, quay_prices
from anno1503_overhaul.food_world_policy import FOOD_FILES
from anno1503_overhaul.world_runtime_build import PE
from test_culture_housing_native import CURSOR, GAME, STACK, definition, mapped_host


VIEW = 0x183000000
WIDGETS, LABEL, FORMAT, SET = (CURSOR + offset for offset in (0x3000, 0x3100, 0x3200, 0x3210))


class ConstructionPrices(unittest.TestCase):
    def test_round_each_offshore_total_after_scaling_the_full_plan(self):
        for tiles, due in ((1, (300, 5, 3, 2)), (2, (600, 9, 6, 3)), (3, (900, 14, 9, 5)),
                           (16, (4800, 72, 48, 24)), (64, (19200, 288, 192, 96))):
            self.assertEqual(quay_prices.price(tiles, offshore=True), due)
            self.assertEqual(quay_prices.price(tiles), tuple(n * tiles for n in quay.PRICE))
        for value in (0, -1, 0.5, True):
            with self.assertRaises(ValueError):
                quay_prices.price(value)

    def test_offshore_menu_quotes_both_prices_only_in_the_new_profile(self):
        def menu(islands):
            selector = culture_menu._selector(quay.water_categories(
                live=True, blocks=True, islands=islands, trim=False))
            return next(g for g in selector.grids if g.key == "VENETIANW").cells

        for legacy, current in zip(menu(False), menu(True), strict=True):
            if current.ident not in quay.PLAN_SIZES:
                self.assertEqual(legacy, current)
                continue
            width, height = quay.PLAN_SIZES[current.ident]
            self.assertEqual((legacy.badge, legacy.icon), (current.badge, current.icon))
            for language, text in current.labels.items():
                self.assertIn(str(width * height * 200), text.split())
                self.assertIn(str(width * height * 300), text.split())
                self.assertIn("x1.5" if language == "en" else "x1,5", text)
                self.assertIn(f"{width}x{height}", text)
                self.assertLessEqual(len(text.encode("cp1252")), 72)
        with self.assertRaises(ValueError):
            quay.water_categories(live=True, blocks=True, islands=True, legacy_blocks=True)

    def test_require_the_exact_six_plan_menu(self):
        for image in (b"", None, bytes(935936)):
            with self.assertRaises(ValueError):
                quay_prices.derive_view(image)


@unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Needs a licensed stock host.")
class PanelPrices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["ANNO_CULTURE_STOCK"])
        original = (cls.root / "View.dll").read_bytes()
        if sha256(original).hexdigest() != FOOD_FILES["View.dll"]["before_sha256"]:
            raise AssertionError("Unexpected View input")
        selector = culture_menu._selector(quay.water_categories(live=True, blocks=True))
        cls.menu = culture_menu._build_view(original, selector.grids, selector=selector,
                                            venetian_water=True)
        cls.panel = quay_prices.derive_view(cls.menu)

    def test_only_the_two_readouts_change_in_stock_code(self):
        previous, current = PE(self.menu), PE(self.panel)
        old = previous.sections[0]
        self.assertEqual(old["name"], ".text")
        start, length = old["rva"], old["virtual"]
        expected = bytearray(previous.read(start, length))
        for site in (0x35F21, 0x35F85):
            expected[site-start:site-start+6] = current.read(site, 6)
        self.assertEqual(expected, current.read(start, length))
        self.assertEqual(previous.function_table(), current.function_table())
        with self.assertRaises(ValueError):
            quay_prices.derive_view(self.panel)

    def test_removal_page_retains_prices_and_is_pinned_separately(self):
        selector = culture_menu._selector(quay.water_categories(live=True, blocks=True, islands=True))
        menu = culture_menu._build_view((self.root / "View.dll").read_bytes(), selector.grids,
                                       selector=selector, venetian_water=True)
        with self.assertRaises(ValueError):
            quay_prices.derive_view(menu)
        with self.assertRaises(ValueError):
            quay_prices.derive_view(self.menu, trim=True)
        trim = PE(quay_prices.derive_view(menu, trim=True))
        new = culture_menu._selector(quay.water_categories(live=True, blocks=True, islands=True, canals=True))
        canal_menu = culture_menu._build_view((self.root / "View.dll").read_bytes(), new.grids,
                                              selector=new, venetian_water=True)
        with self.assertRaises(ValueError):
            quay_prices.derive_view(canal_menu, trim=True)
        with self.assertRaises(ValueError):
            quay_prices.derive_view(menu, canals=True)
        canals = PE(quay_prices.derive_view(canal_menu, trim=True, canals=True))
        previous = PE(self.panel)
        for section in previous.sections:
            if not section["flags"] & 0x20000000:
                continue
            start, size = section["rva"], section["virtual"]
            self.assertEqual(trim.read(start, size), previous.read(start, size))
            self.assertEqual(canals.read(start, size), previous.read(start, size))

    def test_panel_reads_materials_cash_and_maintenance_without_changing_definition(self):
        vm, regs = mapped_host(self.root, False)
        import unicorn

        pe = PE(self.panel)
        vm.mem_map(VIEW, pe.image_size)
        for part in pe.sections:
            if part["raw_size"]:
                vm.mem_write(VIEW + part["rva"], pe.read(part["rva"], part["raw_size"]))

        # Let the original tViewBauInfo loop read each value, shift ware
        # quantities and choose the label. Substitute only itoa and the UI.
        vm.mem_write(VIEW + 0xA1288, pack("<Q", FORMAT))
        vm.mem_write(FORMAT, b"\xc3")
        vm.mem_write(SET, b"\xc3")
        vm.mem_write(CURSOR + 0x750, pack("<Q", WIDGETS))
        vm.mem_write(WIDGETS + 0x28, pack("<6Q", *[LABEL + i*8 for i in range(6)]))
        vm.mem_write(LABEL, pack("<6Q", *([LABEL+0x40]*6)))
        vm.mem_write(LABEL + 0xE0, pack("<Q", SET))
        self.assertEqual(unpack("<Q", vm.mem_read(GAME+0x1FA28, 8))[0], GAME+0x4320)

        def collect(machine, address, *_):
            if address == FORMAT:
                self.assertEqual(machine.reg_read(regs.UC_X86_REG_R8D), 10)
                prices.append(machine.reg_read(regs.UC_X86_REG_ECX))
            else:
                self.assertEqual(machine.reg_read(regs.UC_X86_REG_EDX), 0x1C4)
                labels.append(machine.reg_read(regs.UC_X86_REG_RCX))

        for address in (FORMAT, SET):
            vm.hook_add(unicorn.UC_HOOK_CODE, collect, begin=address, end=address)
        for ident in (*range(1477, 1494), 2509, 3990):
            with self.subTest(ident=ident):
                prices, labels = [], []
                selected = definition(ident)
                raw = bytearray(0x240)
                raw[:10] = pack("<QH", GAME+0x1F888, ident)
                raw[0x24:0x2a] = pack("<H4B", 511, 7, 8, 9, 10)
                raw[0x226:0x228] = pack("<H", 17)
                vm.mem_write(selected, bytes(raw))
                for reg, value in ((regs.UC_X86_REG_RSI, selected), (regs.UC_X86_REG_RSP, STACK),
                                   (regs.UC_X86_REG_RBP, 1), (regs.UC_X86_REG_RDI, CURSOR)):
                    vm.reg_write(reg, value)
                vm.emu_start(VIEW+0x35ED5, VIEW+0x36016, count=1000)
                self.assertEqual(vm.reg_read(regs.UC_X86_REG_RIP), VIEW+0x36016)
                self.assertEqual(vm.reg_read(regs.UC_X86_REG_RSP), STACK)
                self.assertEqual(vm.mem_read(selected, len(raw)), raw)
                self.assertEqual(labels, [LABEL + i*8 for i in range(6)])
                areas = {1479: 16, 1480: 4, 1481: 32, 1487: 2, 1488: 8, 1489: 64}
                n = areas.get(ident)
                self.assertEqual(prices, [n, n*2, n*3, 0, n*200, 17] if n else [7, 8, 9, 10, 511, 17])


if __name__ == "__main__":
    unittest.main()
