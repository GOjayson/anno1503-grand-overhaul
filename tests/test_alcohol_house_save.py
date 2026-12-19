"""Replay native house construction and both stream paths entirely inside Unicorn."""
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from anno1503_overhaul import alcohol_tavern, food_supply
from anno1503_overhaul.world_runtime_build import PE
import test_alcohol_farm as farm
import test_alcohol_stock as stock


WORLD, STACK, STOP = farm.WORLD, farm.STACK, farm.STOP
HOUSE, NEEDS, CITY, POP, STREAM, COUNT = (STOP + i * 0x1000 for i in range(4, 10))
SPLIT = 0x80000000 | 200 | (800 << 10)


@unittest.skipUnless(stock.U, "Native house save checks require Unicorn.")
class HouseSaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = ROOT / ".local/baselines/world_settings/native/AnnoWelt.source.dll"
        if not source.is_file() or not alcohol_tavern._COMPILER.is_file():
            raise unittest.SkipTest("The private World baseline and offline compiler are required.")
        housing, _ = food_supply.build_progression_welt(source.read_bytes())
        cls.world = PE(alcohol_tavern.transform_welt(housing))

    put, get, stub, call = (farm.FarmTests.put, farm.FarmTests.get,
                           farm.FarmTests.stub, farm.FarmTests.call)

    def setUp(self):
        u, x = stock.U, stock.X
        self.vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        self.args = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)
        stock.map_image(self.vm, self.world, WORLD)
        self.vm.mem_map(STOP, 0x10000)
        self.put(HOUSE, "Q", WORLD + 0xF9EE8)
        self.put(HOUSE + 0x10, "IIQ", 0x13820001, SPLIT, CITY)
        self.put(HOUSE + 0x48, "QHHHH", NEEDS, 24 * 64, 24 * 128, 2304, 1000)
        self.put(NEEDS, "BBB", 2, 0, 2)
        self.vm.mem_write(NEEDS + 3, b"\xff" * 96)
        self.put(NEEDS + 3 + 26, "B", 0)
        self.put(NEEDS + 3 + 76, "B", 1)
        self.put(NEEDS + 0x64, "BxHBxH", 26, 12, 76, 20)
        self.put(CITY, "Q", CITY + 0x100)
        self.put(CITY + 0x1C0, "Q", CITY + 0x300)
        self.stub(CITY + 0x300, lambda *_: POP)
        self.put(POP, "Q", WORLD + 0xFC8C8)
        self.put(POP + 8 + 2 * 8, "I", 24)

    def test_house_factory_clears_the_split_and_original_fields(self):
        x = stock.X
        self.vm.mem_write(HOUSE, b"\xcc" * 0x78)
        self.vm.reg_write(x.UC_X86_REG_RSI, HOUSE)
        self.vm.reg_write(x.UC_X86_REG_RCX, 0)
        self.vm.reg_write(x.UC_X86_REG_RSP, STACK - 8)
        self.vm.emu_start(WORLD + 0xA69B7, WORLD + 0xA7451, count=100)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), WORLD + 0xA7451)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RSP), STACK - 8)
        self.assertEqual(self.get(HOUSE, "Q"), (WORLD + 0xF9EE8,))
        self.assertEqual(self.get(HOUSE + 0x10, "IIQ"), (0xCC82CCCC, 0, 0xCCCCCCCCCCCCCCCC))
        self.assertEqual(self.vm.mem_read(HOUSE + 0x28, 40), bytes(40))
        self.assertEqual(self.get(HOUSE + 0x50, "HH"), (320, 640))
        self.assertEqual(self.vm.mem_read(HOUSE + 0x54, 32), bytes(32))

    def stream(self, direct):
        # Native file streams bypass their virtual methods and call the
        # imported ReadFile/WriteFile. Mock only those external endpoints.
        self.records = []
        write, read = STREAM + 0x200, STREAM + 0x220
        handle = STREAM + 0x100 if direct else STREAM
        self.put(STREAM, "QQ", WORLD + 0xFFB58 if direct else STREAM + 0x80, handle)
        self.put(STREAM + 0x80, "QQ", write, read)
        self.put(WORLD + 0xEA078, "Q", write)
        self.put(WORLD + 0xEA028, "Q", read)

        def transfer(obj, buffer, length, result, *, saving):
            self.assertEqual(obj, handle)
            if saving:
                self.records.append(bytes(self.vm.mem_read(buffer, length)))
            else:
                data = self.records.pop(0)
                self.assertEqual(length, len(data))
                self.vm.mem_write(buffer, data)
            self.put(result, "I", length)
            return 1

        self.stub(write, lambda *args: transfer(*args, saving=True))
        self.stub(read, lambda *args: transfer(*args, saving=False))

    def read_record(self):
        length = sum(map(len, self.records))
        self.put(HOUSE + 0x14, "I", 0xDEADBEEF)
        self.put(HOUSE + 0x52, "HHH", 0, 0, 0)
        self.put(STACK + 0x28, "Q", COUNT)
        method, = self.get(WORLD + 0xF9EE8 + 0x100, "Q")
        self.assertEqual(self.call(method, HOUSE, STREAM, 0, length), 1)
        self.assertEqual(self.records, [])
        self.assertEqual(self.get(COUNT, "I"), (length,))

    def load(self, expected):
        self.read_record()
        self.assertEqual(self.get(HOUSE + 0x10, "IIQ"), (0x13820001, expected, CITY))
        self.assertEqual(self.get(HOUSE + 0x48, "QHHHH"), (NEEDS, 24 * 64, 24 * 128, 2304, 1000))
        self.assertEqual(self.get(POP + 8 + 2 * 8, "I"), (24,))

    def round_trip(self, direct):
        self.stream(direct)
        original = self.vm.mem_read(HOUSE, 0x78)
        method, = self.get(WORLD + 0xF9EE8 + 0x108, "Q")
        self.assertEqual(self.call(method, HOUSE, STREAM, 0, COUNT), 1)
        self.assertEqual(self.vm.mem_read(HOUSE, 0x78), original)
        self.assertEqual(self.get(COUNT, "I"), (10,))
        self.assertEqual(self.records, [struct.pack("<BBBBI", 0xD5, 24, 2, 2, SPLIT), bytes((96, 25))])
        self.load(SPLIT)
        # A legacy header must not revive prior state even with nonzero padding.
        self.records = [struct.pack("<BBBBI", 0, 24, 2, 2, SPLIT), bytes((96, 25))]
        self.load(0)
        self.records = [struct.pack("<BBBBI", 0xD5, 24, 2, 1, SPLIT), bytes((26, 96, 76, 25))]
        self.load(0)

    def test_file_round_trip(self):
        self.round_trip(True)

    def test_virtual_stream_round_trip(self):
        self.round_trip(False)
