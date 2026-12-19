"""Exercise the household UI query with native building, city and Tavern getters."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from anno1503_overhaul import alcohol_tavern
from anno1503_overhaul.world_runtime_build import PE
import test_alcohol_farm as farm
import test_alcohol_stock as stock


WORLD, GAME, QUERY = farm.WORLD, farm.GAME, 0x330000000
HOUSE, CITY, SLOTS, PUB, OTHER = (farm.STOP + i * 0x1000 for i in range(4, 9))
INDEX = CITY + 0x1B0
INVALID = 0x80000000
HEADER = ROOT / "src/anno1503_overhaul/native/alcohol_nearby.h"

WRAPPER = """
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef __UINTPTR_TYPE__ uptr;
typedef __INTPTR_TYPE__ iptr;
typedef iptr (*Method)(void *, uptr, uptr, uptr);
static void *ptr(const void *p, u32 at) { return *(void *const *)((const u8 *)p + at); }
static iptr call(void *p, u32 slot, uptr a, uptr b, uptr c) {
    return ((Method)ptr(ptr(p, 0), slot))(p, a, b, c);
}
int _DllMainCRTStartup(void *module, u32 reason, void *reserved) {
    (void)module; (void)reason; (void)reserved; return 1;
}
"""


@unittest.skipUnless(stock.U, "Native Tavern range checks require Unicorn.")
class NearbyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        farm.FarmTests.setUpClass.__func__(cls)
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "nearby.c"
            path.write_text(WRAPPER + HEADER.read_text(encoding="utf-8") +
                            "\n__declspec(dllexport) u32 read_house(void *p) { return nearby_drinks(p); }\n",
                            encoding="utf-8")
            cls.query = PE(alcohol_tavern._compile(alcohol_tavern._COMPILER, path))
        directory, _ = cls.query.directory(0)
        count, _, functions = struct.unpack("<III", cls.query.read(directory + 20, 12))
        if count != 1 or cls.query.directory(5) != (0, 0):
            raise AssertionError("Expected one position-independent query.")
        cls.entry = QUERY + struct.unpack("<I", cls.query.read(functions, 4))[0]

    put, call = farm.FarmTests.put, farm.FarmTests.call

    def setUp(self):
        u, x = stock.U, stock.X
        self.vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        self.args = (x.UC_X86_REG_RCX,)
        stock.map_image(self.vm, self.world, WORLD)
        stock.map_image(self.vm, self.game, GAME)
        self.vm.mem_map(QUERY, self.query.image_size)
        for section in self.query.sections:
            rva = section["rva"]
            self.vm.mem_write(QUERY + rva, self.query.read(rva, section["raw_size"]))
        self.vm.mem_map(farm.STOP, 0x10000)
        self.put(CITY, "Q", WORLD + 0xFC678)
        self.put(INDEX, "Q", WORLD + 0xFC228)
        self.put(INDEX + 0x58, "Q", CITY)
        self.building(HOUSE, 0xF9EE8, 50, 51, 2, 3)
        self.put(HOUSE + 0x200 + 0x6D, "B", 4)
        self.building(PUB, 0xF9A28, 53, 51, 1, 3)
        self.building(OTHER, 0xF9A28, 49, 48, 2, 2)

    def building(self, obj, table, x, y, width, height):
        definition = obj + 0x200
        self.put(obj, "Q2xHH", WORLD + table, x, y)
        self.put(obj + 0x18, "QQ", CITY, definition)
        self.put(definition, "Q2xBB", GAME + 0x1F888, width, height)
        self.put(definition + 0x20E, "B", 76)

    def shops(self, *addresses):
        end = SLOTS + 8 * len(addresses)
        self.put(INDEX + 0xA0, "QQQ", SLOTS, end, end)
        self.put(SLOTS, "Q" * len(addresses), *addresses)

    def read(self, house=HOUSE):
        # All fixture objects, vectors and stock are read-only even when the
        # city's spatial index has yet to be sorted. Only the stack is writable.
        self.vm.mem_protect(HOUSE, 0xC000, stock.U.UC_PROT_READ)
        try:
            return self.call(self.entry, house)
        finally:
            self.vm.mem_protect(HOUSE, 0xC000, stock.U.UC_PROT_ALL)

    def test_only_local_drinks_count_and_a_mixed_order_needs_one_shop(self):
        self.put(CITY + 0x478 + 54 * 12, "I", 20 * 256)
        self.assertEqual(self.read(), 0)
        self.shops(0, PUB, 0, OTHER)
        self.assertEqual(self.read(), 8)
        self.put(PUB + 0x28, "HHHH", 1, 65535, 0, 0)
        self.assertEqual(self.read(), 9)
        self.put(OTHER + 0x2C, "HH", 256, 5120)
        self.assertEqual(self.read(), 15)
        self.put(PUB + 0x2E, "H", 1)
        self.assertEqual(self.read(), 31)
        self.put(OTHER + 0x2C, "HH", 0, 0)
        self.assertEqual(self.read(), 29)
        self.put(PUB + 0x2C, "HH", 1, 0)
        self.assertEqual(self.read(), 27)

    def test_rotation_and_half_open_native_shopping_area(self):
        # A 2 by 3 house at (50,51) with radius 4 scans [46,56) by [48,57).
        self.shops(PUB)
        for x, y, rotation, expected in (
            (44, 52, 0, 0), (44, 52, 1, 8), (43, 52, 1, 0),
            (55, 56, 2, 8), (56, 56, 2, 0), (55, 57, 2, 0),
            (46, 46, 0, 8), (46, 45, 0, 0), (46, 46, 3, 0),
        ):
            with self.subTest(x=x, y=y, rotation=rotation):
                self.put(PUB + 0xA, "HH2xB", x, y, rotation)
                self.assertEqual(self.read(), expected)

    def test_inactive_foreign_and_unrelated_producers_are_skipped(self):
        # A different producer exposes only its vtable pointer before the
        # unmapped guard page. Accessing a Tavern field would fail this test.
        short = farm.STOP + 0xFFF8
        self.put(short, "Q", WORLD + 0xF8B60)
        self.shops(short, OTHER, PUB)
        self.put(OTHER + 0x18, "Q", 0)
        for flags in (0x10, 0x20, 0x30):
            self.put(PUB + 0x10, "B", flags)
            self.assertEqual(self.read(), 0)
        self.put(PUB + 0x10, "B", 0)
        self.put(PUB + 0x200 + 0x20E, "B", 0)
        self.assertEqual(self.read(), 0)

    def test_unsupported_layouts_and_missing_physical_getter_fail_closed(self):
        self.assertEqual(self.read(0), INVALID)
        self.assertEqual(self.read(PUB), INVALID)
        self.shops(PUB)
        for where, value in ((INDEX + 0x58, 0), (INDEX + 0xA8, SLOTS - 8),
                             (INDEX + 0xB0, SLOTS), (SLOTS, 1), (PUB + 0x20, 0),
                             (WORLD + 0xF9A28 + 0x180, WORLD + 0x878A0)):
            with self.subTest(address=hex(where)):
                original = bytes(self.vm.mem_read(where, 8))
                self.put(where, "Q", value)
                self.assertEqual(self.read(), INVALID)
                self.vm.mem_write(where, original)
