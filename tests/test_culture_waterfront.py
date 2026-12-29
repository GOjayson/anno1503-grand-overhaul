"""Validate the authored Culture waterfront height hook against native code."""

import os
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields
from anno1503_overhaul.culture_buildings.full_cultures import OBJECT_IDS, WORK_IDS, archive_entries
from anno1503_overhaul.culture_buildings.quay_pins import PRODUCER_WATER, WATER_OUTPUTS
from anno1503_overhaul.culture_buildings.waterfront import (GAME_INPUTS, GAME_OUTPUTS, HEIGHT_START, HEIGHT_END,
                                                          HOOK, RESUME, WATERFRONT_IDS, _identity, derive_game,
                                                          _construct)
from anno1503_overhaul.world_runtime_build import PE


# Keep the expected set independent from the source module's registry expression.
EXPECTED_SOURCES = (3701, 3706, 3955, 3956, 3959, 3961, 3974, 3975, 3976, 3977,
                    3981, 3982, 3983, 3984, 3988, 3990, 3991, 3992, 3993, 3994,
                    3995, 3996, 3997, 3998)
EXPECTED_IDS = (2289, 2290, 2293, 2295, 2310, 2311, 2312, 2313, 2317, 2318, 2319, 2322,
                2326, 2328, 2329, 2330, 2331, 2332, 2333, 2334, 2335, 2336, 2463, 2468)


class WaterfrontRegistryTests(unittest.TestCase):
    def test_exact_independent_decorative_ids(self):
        self.assertEqual(WATERFRONT_IDS, EXPECTED_IDS)
        self.assertEqual(tuple(sorted(OBJECT_IDS[source] for source in EXPECTED_SOURCES)), EXPECTED_IDS)
        self.assertTrue(set(WATERFRONT_IDS).isdisjoint(WORK_IDS.values()))

    def test_derivation_rejects_unreviewed_bytes(self):
        for food in (False, True):
            with self.assertRaises(ValueError):
                derive_game(bytes(GAME_INPUTS[food][0]), food_overhaul=food)


class NativeWaterfrontTests(unittest.TestCase):
    def test_patched_native_height_preserves_unrelated_paths(self):
        stock = os.environ.get("ANNO_CULTURE_STOCK")
        food = os.environ.get("ANNO_CULTURE_FOOD")
        if not stock or not food:
            self.skipTest("Provide both licensed Culture source roots.")
        try:
            from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
            from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                           UC_X86_REG_R9, UC_X86_REG_RSP, UC_X86_REG_RAX,
                                           UC_X86_REG_RIP, UC_X86_REG_RBX, UC_X86_REG_RBP,
                                           UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_R12,
                                           UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15)
        except ImportError:
            self.skipTest("Unicorn is required to exercise the exact native instructions.")
        base, definition, vertices, stack = 0x100000, 0x500000, 0x600000, 0x700000
        rsp, returned = stack + 0x800, base + 0x1000
        nonvolatile = (UC_X86_REG_RBX, UC_X86_REG_RBP, UC_X86_REG_RDI, UC_X86_REG_RSI,
                       UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15)

        def emulator(pe, ident, dimensions, flags, prodtype, grid):
            vm = Uc(UC_ARCH_X86, UC_MODE_64)
            vm.mem_map(base, pe.image_size)
            vm.mem_write(base + HEIGHT_START, pe.read(HEIGHT_START, HEIGHT_END - HEIGHT_START))
            for section in pe.sections:
                if section["name"] == ".cwater":
                    vm.mem_write(base + section["rva"], pe.read(section["rva"], section["virtual"]))
            for address in (definition, vertices, stack):
                vm.mem_map(address, 0x1000)
            obj = bytearray(0x90)
            pack_into("<HBB", obj, 8, ident, *dimensions)
            pack_into("<HH", obj, 0x18, prodtype, flags)
            vm.mem_write(definition, bytes(obj))
            vm.mem_write(vertices, grid)
            vm.reg_write(UC_X86_REG_RSP, rsp)
            return vm

        def native_height(pe, ident, dimensions, flags, prodtype, grid, rotation=0):
            vm = emulator(pe, ident, dimensions, flags, prodtype, grid)
            vm.mem_write(rsp, pack("<Q", returned))
            vm.mem_write(rsp + 0x28, bytes(8))
            for reg, value in ((UC_X86_REG_RCX, definition), (UC_X86_REG_RDX, vertices),
                               (UC_X86_REG_R8, 16), (UC_X86_REG_R9, rotation)):
                vm.reg_write(reg, value)
            for index, reg in enumerate(nonvolatile):
                vm.reg_write(reg, 0x1122334400000000 + index)
            vm.emu_start(base + HEIGHT_START, returned, count=100000)
            self.assertEqual(vm.reg_read(UC_X86_REG_RIP), returned)
            self.assertEqual(vm.reg_read(UC_X86_REG_RSP), rsp + 8)
            for index, reg in enumerate(nonvolatile):
                self.assertEqual(vm.reg_read(reg), 0x1122334400000000 + index)
            return vm.reg_read(UC_X86_REG_RAX) & 0xffffffff

        def direct_return(patched, ident, value, *, flags=0x4087, prodtype=0x123):
            # Native failures jump directly to the patched shared return path.
            # Provide an otherwise valid target to exercise the unsigned sentinel guard.
            vm = emulator(patched, ident, (1, 1), flags, prodtype, bytes(16 ** 2))
            vm.reg_write(UC_X86_REG_RAX, value)
            vm.mem_write(rsp + 0x80, pack("<Q", definition))
            vm.mem_write(rsp + 0x60, pack("<Q", 0x123456))
            vm.mem_write(rsp + 0x40, pack("<Q", 0x234567))
            vm.emu_start(base + HOOK, base + RESUME, count=1000)
            self.assertEqual(vm.reg_read(UC_X86_REG_RIP), base + RESUME)
            self.assertEqual(vm.reg_read(UC_X86_REG_RSP), rsp)
            self.assertEqual(vm.reg_read(UC_X86_REG_RBP), 0x123456)
            self.assertEqual(vm.reg_read(UC_X86_REG_R14), 0x234567)
            return vm.reg_read(UC_X86_REG_RAX) & 0xffffffff

        deep = bytes(16 ** 2)
        water = bytes([16]) * 16 ** 2
        waterline = bytes([32]) * 16 + bytes([16]) * (16 ** 2 - 16)
        slope = bytes([48]) * 16 + bytes([40]) * 16 + bytes([24]) * (16 ** 2 - 32)
        land = bytes([48]) * 16 ** 2
        high_land = bytes([80]) * 16 ** 2
        for profile, host in ((False, Path(stock)), (True, Path(food))):
            raw = (host / "AnnoGame.dll").read_bytes()
            self.assertEqual(_identity(raw), GAME_INPUTS[profile])
            derivative = derive_game(raw, food_overhaul=profile)
            self.assertEqual(_identity(derivative), GAME_OUTPUTS[profile])
            with self.assertRaises(ValueError):
                derive_game(raw, food_overhaul=not profile)
            original, patched = PE(raw), PE(derivative)
            prototype = _construct(raw, food_overhaul=profile, venetian_water=True)
            self.assertEqual(_identity(prototype), PRODUCER_WATER[profile, False])
            legacy = _construct(raw, food_overhaul=profile, venetian_water=True, restore_producers=False)
            self.assertEqual(_identity(legacy), WATER_OUTPUTS[profile]["AnnoGame.dll"])
            experimental = PE(prototype)
            for ident, size, kind in ((1477, (1, 1), 0xc5), (1478, (4, 4), 0x123), (1479, (4, 4), 0x123)):
                for angle in range(4):
                    for grid in (water, waterline, slope, land, high_land):
                        with self.subTest(food=profile, choice=ident, angle=angle, level=grid[0]):
                            args = (ident, size, 0x4087, kind, grid, angle)
                            initial = native_height(original, *args)
                            self.assertEqual(native_height(patched, *args), initial)
                            self.assertEqual(native_height(experimental, *args), max(initial, 48))
                self.assertEqual(direct_return(experimental, ident, 0xffffffff, prodtype=kind), 0xffffffff)
                self.assertEqual(direct_return(experimental, ident, 32, flags=0x2087, prodtype=kind), 32)
            for ident in (1476, 1480, 2509, 2529, *WATERFRONT_IDS):
                self.assertEqual(direct_return(experimental, ident, 32), direct_return(patched, ident, 32))
            for archive in ("Anlagen.dat", "Anlagen.classic", "Anlagen.addon"):
                entries = {_entry_id(entry): entry_fields(entry) for entry in archive_entries(host / archive)}
                for ident in WATERFRONT_IDS:
                    fields = entries[ident]
                    self.assertEqual(fields[b"PRODTYPE"], b"ZIERDE\0")
                    dimensions = tuple(fields[b"HEAD"][:2])
                    flags, = unpack_from("<H", fields[b"HEAD"], 28)
                    self.assertEqual(flags, 0x4087)
                    for label, grid, expected_native in (("deep", deep, 0), ("water", water, 16),
                                                         ("waterline", waterline, 32), ("shore", slope, 48),
                                                         ("land", land, 48), ("high land", high_land, 80)):
                        with self.subTest(food=profile, archive=archive, building=ident, terrain=label):
                            before = native_height(original, ident, dimensions, flags, 0x123, grid)
                            after = native_height(patched, ident, dimensions, flags, 0x123, grid)
                            self.assertEqual(before, expected_native)
                            self.assertEqual(after, max(expected_native, 48))
                # Normal ornaments, functional fisheries, and the stock piers retain their rules.
                controls = ((OBJECT_IDS[3971], (2, 2), 0x0084, 0x123, slope),
                            (OBJECT_IDS[3971], (1, 1), 0x4087, 0x123, water),
                            (WORK_IDS[3978], (3, 4), 0x2087, 6, slope),
                            (WORK_IDS[3978], (3, 4), 0x2087, 6, water),
                            (2509, (1, 1), 0x4087, 0xc5, water),
                            (WATERFRONT_IDS[0], (1, 1), 0x4087, 6, water),
                            (WATERFRONT_IDS[0], (1, 1), 0x2087, 0x123, water))
                for ident, dimensions, flags, prodtype, grid in controls:
                    with self.subTest(food=profile, control=ident, flags=flags, prodtype=prodtype):
                        self.assertEqual(native_height(patched, ident, dimensions, flags, prodtype, grid),
                                         native_height(original, ident, dimensions, flags, prodtype, grid))
            ident = WATERFRONT_IDS[0]
            self.assertEqual(direct_return(patched, ident, 0xffffffff), 0xffffffff)
            self.assertEqual(direct_return(patched, ident, 0x80000000), 0x80000000)
            self.assertEqual(direct_return(patched, ident, 32), 48)
            self.assertEqual(direct_return(patched, ident, 64), 64)
            self.assertEqual(direct_return(patched, ident, 32, flags=0x2087), 32)
            self.assertEqual(direct_return(patched, ident, 32, prodtype=6), 32)
            self.assertEqual(direct_return(patched, OBJECT_IDS[3971], 32), 32)


if __name__ == "__main__":
    unittest.main()
