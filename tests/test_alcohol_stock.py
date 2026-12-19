"""Exercise the actual WARETYPE and city stock save loops in private memory.

The fixture supplies an in-memory stream for the city's eight-byte records.
No save file or Windows game process is opened.
"""
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import alcohol_data, alcohol_tavern, food_supply
from anno1503_overhaul.world_runtime_build import PE

try:
    import unicorn as U
    from unicorn import x86_const as X
except ImportError:
    U = None


def map_image(vm, image, base):
    preferred, = image.unpack("<Q", image.optional + 24)
    vm.mem_map(base, image.image_size)
    for section in image.sections:
        rva = section["rva"]
        vm.mem_write(base + rva, image.read(rva, section["raw_size"]))
    for rva in food_supply.relocation_entries(image):
        pointer, = struct.unpack("<Q", image.read(rva, 8))
        vm.mem_write(base + rva, struct.pack("<Q", pointer + base - preferred))


@unittest.skipUnless(U, "The native stock fixture requires Unicorn.")
class StockRoundTrip(unittest.TestCase):
    def test_native_drink_ids_and_whole_unit_stock_survive_city_reload(self):
        food = Path(os.environ.get("ANNO_ALCOHOL_FOOD", ROOT / ".local/game-copies/Food 0.6 Development"))
        source = ROOT / ".local/baselines/world_settings/native/AnnoWelt.source.dll"
        if not source.is_file() or not (food / "AnnoGame.dll").is_file() or not alcohol_tavern._COMPILER.is_file():
            self.skipTest("Local Food, World and offline compiler inputs are required.")
        housing, _ = food_supply.build_progression_welt(source.read_bytes())
        world = PE(alcohol_tavern.transform_welt(housing))
        game = PE(alcohol_data.transform("AnnoGame.dll", (food / "AnnoGame.dll").read_bytes()))
        for base in (0x180000000, 0x310000000):
            with self.subTest(base=hex(base)):
                self.round_trip(world, game, base)

    def round_trip(self, world, game, base):
        vm = U.Uc(U.UC_ARCH_X86, U.UC_MODE_64)
        game_base = base + 0x2000000
        map_image(vm, world, base)
        map_image(vm, game, game_base)
        vm.mem_map(0x41000000, 0x20000)
        stack, host, definition, table = 0x41002000, 0x41004000, 0x41005000, 0x41006000
        names, lookup, old, new = 0x41007000, 0x41009000, 0x4100A000, 0x4100D000
        stream, write, read = 0x4100F000, 0x4100F100, 0x4100F110

        def execute(start, end, **registers):
            for name, value in registers.items():
                vm.reg_write(getattr(X, "UC_X86_REG_" + name), value)
            vm.emu_start(base + start, base + end, count=1000000)
            self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), base + end)

        def call(start, **registers):
            vm.mem_write(stack - 8, struct.pack("<Q", base + 0x1000))
            execute(start, 0x1000, RSP=stack - 8, **registers)
            return vm.reg_read(X.UC_X86_REG_EAX)

        # WARETYPE uses AnnoGame property 0x20 for both encoding and matching.
        vm.mem_write(host + 0x200, struct.pack("<Q", definition))
        vm.mem_write(definition, struct.pack("<Q", table))
        vm.mem_write(table + 0x98, struct.pack("<Q", game_base + 0xE3D0))
        length = call(0xCE880, RCX=host, RDX=names)
        self.assertIn(b"\x36\0BEER\0\x37\0RUM\0", bytes(vm.mem_read(names, length)))
        execute(0xE0F90, 0xE1020, RSP=stack, R15=host, RSI=names, R13=0, R14=names + length, R12=lookup)

        # Include the last regular weapon as a neighbour and test native
        # warehouse admission before attempting to serialize the drinks.
        quantities = {29: 0x07FF, 53: 0x0100, 54: 0x27AB, 55: 0x5623}
        vm.mem_write(old + 0x768, struct.pack("<I", 65535))
        for good, amount in quantities.items():
            self.assertEqual(vm.mem_read(lookup + 2 * good, 2), struct.pack("<H", good))
            self.assertEqual(call(0xB4F30, RCX=old, RDX=good, R8=amount), amount)
        self.assertEqual(call(0xB4F30, RCX=old, RDX=56, R8=1), 0)

        records = bytearray()

        def transfer(machine, address, size, context):
            buffer = machine.reg_read(X.UC_X86_REG_RDX)
            count = machine.reg_read(X.UC_X86_REG_R8)
            self.assertEqual(count, 8)
            if address == write:
                records.extend(machine.mem_read(buffer, count))
            else:
                machine.mem_write(buffer, bytes(records[:count]))
                del records[:count]
            machine.mem_write(machine.reg_read(X.UC_X86_REG_R9), struct.pack("<I", count))
            machine.reg_write(X.UC_X86_REG_EAX, 1)

        vm.mem_write(stream, struct.pack("<QQQ", stream + 8, write, read))
        for address in (write, read):
            vm.mem_write(address, b"\xc3")
            vm.hook_add(U.UC_HOOK_CODE, transfer, begin=address, end=address)
        execute(0xB7095, 0xB7104, RSP=stack, RBX=stream, R15=old, R12=0)
        self.assertEqual(len(records), 56 * 8)
        # The city's save format stores whole units, discarding the low byte.
        for good, amount in quantities.items():
            self.assertEqual(struct.unpack_from("<HHI", records, 8 * good), (good, amount >> 8, 0))
        vm.mem_write(stack + 0x40, b"\0\0")
        execute(0xB6133, 0xB61C8, RSP=stack, RBX=stream, RSI=new, R15=lookup, R14=len(records), R13=0, R12=0)
        self.assertEqual(records, b"")
        for good in range(56):
            self.assertEqual(call(0xB4F20, RCX=new, RDX=good), quantities.get(good, 0) & ~255)


if __name__ == "__main__":
    unittest.main()
