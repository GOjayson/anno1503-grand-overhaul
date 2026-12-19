"""Verify the Tavern and Culture native changes together, entirely in memory."""

from hashlib import sha256
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from anno1503_overhaul import alcohol_culture_native as merged, alcohol_data, alcohol_display
from anno1503_overhaul.culture_buildings import compose, waterfront
from anno1503_overhaul.food_supply import relocation_entries
from anno1503_overhaul.world_native import _pe, checksum
from anno1503_overhaul.world_runtime_build import PE
import test_alcohol_display as inventory
import test_alcohol_stock as stock
import test_culture_ornaments_native as ornaments


FOOD = Path(os.environ.get("ANNO_ALCOHOL_FOOD", ROOT / ".local/game-copies/Food 0.6 Development"))


def source(name):
    path = FOOD / name
    if not path.is_file():
        raise unittest.SkipTest(f"The local Food 0.6 {name} fixture is unavailable.")
    return path.read_bytes()


class GuardTests(unittest.TestCase):
    def test_refuse_unknown_inputs(self):
        for name, transform in (("AnnoGame.dll", merged.transform_game),
                                ("View.dll", merged.transform_view)):
            for bad in (None, b"", bytearray(b"MZ"), bytes(merged.OUTPUT_SIZES[name])):
                with self.assertRaises(ValueError):
                    transform(bad)


class NativeCompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_game = source("AnnoGame.dll")
        cls.base_view = source("View.dll")
        cls.culture_game = waterfront.derive_game(cls.base_game, food_overhaul=True)
        cls.culture_view = compose.derive_view(cls.base_view, food_overhaul=True)
        cls.game = merged.transform_game(cls.culture_game)
        cls.view = merged.transform_view(cls.culture_view)

    def test_changes_are_disjoint_after_rebasing_the_new_section(self):
        # Independently overlay the exact standalone Tavern delta on Culture.
        for name, base, culture, combined, standalone, transform, extra in (
            ("AnnoGame.dll", self.base_game, self.culture_game, self.game,
             lambda raw: alcohol_data.transform("AnnoGame.dll", raw),
             merged.transform_game, {0x22490, 0x22498}),
            ("View.dll", self.base_view, self.culture_view, self.view,
             alcohol_display.transform_view, merged.transform_view, set()),
        ):
            with self.subTest(name=name):
                tavern = standalone(base)
                with self.assertRaises(ValueError):
                    standalone(culture)
                for bad in (base, tavern, combined, bytearray(culture),
                            culture[:-1] + bytes([culture[-1] ^ 1])):
                    with self.assertRaises(ValueError):
                        transform(bad)

                before, after = PE(culture), PE(combined)
                self.assertEqual(len(combined), merged.OUTPUT_SIZES[name])
                self.assertEqual(sha256(combined).hexdigest(), merged.OUTPUT_SHA256[name])
                self.assertEqual(relocation_entries(after) - relocation_entries(before), extra)
                self.assertLessEqual(relocation_entries(before), relocation_entries(after))

                expected = bytearray(culture)
                at = before.optional + 64
                metadata = set(range(at, at + 4))
                if name == "View.dll":
                    self.rebase_display(expected, base, tavern, metadata)
                else:
                    self.assertEqual(len(base), len(tavern))
                    self.assertEqual(before.function_table(), after.function_table())
                for i, (old, new) in enumerate(zip(base, tavern)):
                    if old != new and i not in metadata:
                        self.assertEqual(culture[i], old, f"Overlapping change at {name}+{i:#x}")
                        expected[i] = new
                struct.pack_into("<I", expected, at, checksum(bytes(expected)))
                self.assertTrue(expected == combined, f"Unexpected changes to {name}")

    def rebase_display(self, expected, base, standalone, metadata):
        # The standalone .drinks helpers are position-independent. Copy them
        # verbatim after the Culture sections, adjusting only the eight vtable
        # addresses and the new unwind entries by the section displacement.
        original, source, target = PE(base), PE(standalone), PE(bytes(expected))
        section = source.sections[-1]
        start = target.image_size
        delta = start - section["rva"]
        for site in inventory.HOOKS:
            pos = source.offset(site, 8)
            self.assertEqual(expected[pos:pos + 8], base[pos:pos + 8])
            value, = struct.unpack_from("<Q", standalone, pos)
            struct.pack_into("<Q", expected, pos, value + delta)
            metadata.update(range(pos, pos + 8))
        functions = target.function_table()
        for row in source.function_table() - original.function_table():
            functions.add(tuple(rva + delta for rva in row))
        table = b"".join(struct.pack("<III", *item) for item in sorted(functions))
        code = source.read(section["rva"], source.directory(3)[0] - section["rva"])
        length = len(code) + len(table)
        size = (length + 511) & ~511
        header = _pe(bytes(expected))["table"]
        metadata.update(range(header + len(original.sections) * 40,
                              header + (len(original.sections) + 1) * 40))
        struct.pack_into("<8sIIIIIIHHI", expected, header + len(target.sections) * 40,
                         b".drinks", length, start, size, len(expected), 0, 0, 0, 0, 0x60000020)
        for pos, fmt, values in (
            (target.pe + 6, "<H", (len(target.sections) + 1,)),
            (target.optional + 4, "<I", (target.unpack("<I", target.optional + 4)[0] + size,)),
            (target.optional + 56, "<I", ((start + length + 4095) & ~4095,)),
            (target.optional + 136, "<II", (start + len(code), len(table))),
        ):
            struct.pack_into(fmt, expected, pos, *values)
            metadata.update(range(pos, pos + struct.calcsize(fmt)))
        expected.extend(code + table + bytes(size - length))

    @unittest.skipUnless(stock.U, "Native dictionary execution requires Unicorn.")
    def test_drink_lookup_at_preferred_and_relocated_addresses(self):
        for base in (0x180000000, 0x310000000):
            vm = stock.U.Uc(stock.U.UC_ARCH_X86, stock.U.UC_MODE_64)
            stock.map_image(vm, PE(self.game), base)
            stack = 0x41000000
            vm.mem_map(stack, 0x1000)
            for ident, key in ((29, b"ALKOHOL"), (40, b"KART2"), (53, b"KANONESHIP"),
                               (54, b"BEER"), (55, b"RUM"), (76, b"WIRTSHAUS")):
                with self.subTest(base=base, ident=ident):
                    vm.reg_write(stock.X.UC_X86_REG_RSP, stack + 0x808)
                    vm.mem_write(stack + 0x808, struct.pack("<Q", base + 0x1000))
                    vm.reg_write(stock.X.UC_X86_REG_EDX, ident)
                    vm.emu_start(base + 0x199E0, base + 0x1000, count=200)
                    self.assertEqual(vm.reg_read(stock.X.UC_X86_REG_RIP), base + 0x1000)
                    address = vm.reg_read(stock.X.UC_X86_REG_RAX)
                    self.assertEqual(vm.mem_read(address, len(key) + 1), key + b"\0")

    def test_culture_construction_menu_navigation(self):
        case = ornaments.NativeOrnamentsTests()
        case.replay_menu(True, self.base_view, PE(self.view), case.selector)


@unittest.skipUnless(stock.U, "Native inventory execution requires Unicorn.")
class CombinedInventoryTests(inventory.NativeConsumerMenus):
    """Run the same city, ship, Tavern and icon tests on the combined module."""

    @classmethod
    def setUpClass(cls):
        cls.vm, cls.x = stock.U, stock.X
        culture = compose.derive_view(source("View.dll"), food_overhaul=True)
        cls.view = PE(merged.transform_view(culture))


if __name__ == "__main__":
    unittest.main()
