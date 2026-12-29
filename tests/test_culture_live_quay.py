"""Exercise the live quay's single-player and shipping checks in a synthetic world."""

import os
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from anno1503_overhaul.food_household import _compiler
from anno1503_overhaul.world_runtime_build import PE
from test_culture_housing_native import FRAME, STACK, WELT
from test_culture_quay_world import ISLAND, STUB, mapped_world


WORLD, CITY, PLAYER = 0x32000000, 0x32010000, 0x32020000
PLAYERS, RESIDENTS = PLAYER + 0x4000, 0x32030000
SLOTS, SHIP, REGION = RESIDENTS + 0x1000, RESIDENTS + 0x2000, RESIDENTS + 0x3000
PROFILE = PLAYER + 0x3000


def prepare_guard(vm):
    """Populate just the objects and stock needed by the two command checks."""
    vm.mem_map(FRAME, 0xD0000)
    vm.mem_map(WORLD, 0x40000)
    vm.mem_write(WORLD + 0x6EF8, pack("<I", 2))
    vm.mem_write(FRAME + 0xC6C90, b"Quay_Lab\0")
    vm.mem_write(PROFILE, b"quay_lab\0")
    vm.mem_write(ISLAND, pack("<Q4H", WELT + 0xF37A0, 536, 240, 256, 256))
    vm.mem_write(ISLAND + 0x38, pack("<Q", WORLD))
    vm.mem_write(ISLAND + 0x68, pack("<Q", CITY))
    vm.mem_write(WORLD, pack("<Q", WELT + 0xFF650))
    vm.mem_write(WORLD + 0x6640 + 8*21, pack("<Q", ISLAND))
    vm.mem_write(WORLD + 0x208, pack("<QQ", RESIDENTS, PLAYERS))
    vm.mem_write(CITY, pack("<Q", WELT + 0xFC678))
    vm.mem_write(CITY + 0x20, pack("<QQ", ISLAND, PLAYER))
    for ware in (41, 42, 43):
        vm.mem_write(CITY + 0x478 + 12*ware, pack("<I", 600*256))
    vm.mem_write(PLAYERS, pack("<QQ", WELT + 0xFDBC0, PLAYER))
    vm.mem_write(PLAYER, pack("<QI4xQ", WELT + 0xFABE0, 0, WORLD))
    vm.mem_write(PLAYER + 0x40, pack("<Q", PROFILE))
    vm.mem_write(PLAYER + 0x98, pack("<i", 50000))
    vm.mem_write(RESIDENTS, pack("<Q", WELT + 0xFFA20))
    vm.mem_write(RESIDENTS + 0x18, pack("<QQQ", SLOTS, SLOTS + 64, SLOTS + 96))
    vm.mem_write(RESIDENTS + 0x48, pack("<Q", WORLD))
    vm.mem_write(SLOTS + 32 + 24, pack("<Q", SHIP))
    vm.mem_write(SHIP, pack("<Q", WELT + 0xEE000))
    vm.mem_write(SHIP + 0x20, pack("<Qf4xf", WORLD, 634.5, 482.5))
    vm.mem_write(SHIP + 0x270, pack("<Q", PLAYER))
    vm.mem_write(REGION, pack("<4i", 642, 473, 8, 4))
    return FRAME, CITY, ISLAND


_STUB = """
typedef unsigned char Byte;
typedef unsigned int U32;
typedef unsigned short U16;
#define AT(t, obj, off) (*(t *) ((Byte *)(obj) + (off)))
#define PTR(obj, off) AT(Byte *, obj, off)
#include "guard.h"
__declspec(dllexport) int check(Byte *welt, Byte *frame, Byte *city, Byte *island, int *rect) {
    return single_player(welt, frame, city, island) &&
           ships_clear(welt, island, rect[0], rect[1], rect[2], rect[3]);
}
int _DllMainCRTStartup(void *module, U32 reason, void *reserved) {
    (void)module; (void)reason; (void)reserved;
    return 1;
}
"""


def _build_guard():
    """Compile the two checks for emulation only. Never load a system DLL."""
    zig = Path(os.environ.get("ANNO_QUAY_ZIG", ROOT / ".local/toolchain/ziglang/zig.exe"))
    if not zig.is_file():
        raise unittest.SkipTest("The local Zig compiler is unavailable.")
    compiler, options = _compiler(zig)
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        (folder / "guard.c").write_text(_STUB, encoding="ascii")
        subprocess.run([compiler, "cc", "-target", "x86_64-windows-gnu", "-O2", "-g0",
                        "-fno-builtin", "-fno-stack-protector", "-ffreestanding", "-Wall",
                        "-Wextra", "-Werror", "-I", ROOT / "src/anno1503_overhaul/native/quay",
                        "-shared", "-nostdlib", "guard.c", "-o", "guard.dll"],
                       cwd=folder, check=True, timeout=90, **options)
        raw = (folder / "guard.dll").read_bytes()
    pe = PE(raw)
    if pe.directory(1) != (0, 0):
        raise AssertionError("The live guard must not import any libraries")
    exports = pe.directory(0)[0]
    count, _, functions = unpack("<III", pe.read(exports + 20, 12))
    if count != 1:
        raise AssertionError("Expected only the guard fixture entry point")
    return raw, unpack("<I", pe.read(functions, 4))[0]


class QuayGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.entry = _build_guard()

    def setUp(self):
        self.vm, self.X = mapped_world(self.raw)
        prepare_guard(self.vm)

    def accepted(self):
        vm, X = self.vm, self.X
        end = STUB + 0x100
        stack = STACK - 8
        vm.mem_write(stack, pack("<Q32xQ", end, REGION))
        for reg, value in ((X.UC_X86_REG_RSP, stack), (X.UC_X86_REG_RCX, WELT),
                           (X.UC_X86_REG_RDX, FRAME), (X.UC_X86_REG_R8, CITY),
                           (X.UC_X86_REG_R9, ISLAND)):
            vm.reg_write(reg, value)
        vm.emu_start(WELT + self.entry, end, count=20000)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), end)
        return bool(vm.reg_read(X.UC_X86_REG_EAX))

    def test_require_addon_local_human_and_one_settlement(self):
        self.assertTrue(self.accepted())
        for address, invalid in (
                (WORLD + 0x6EF8, 1), (FRAME + 0xC6C10, WORLD), (FRAME + 0xC6C18, WORLD),
                (WORLD + 0x1E4, 1), (WORLD + 0x6640 + 8*21, 0),
                (PLAYER + 8, 1), (PLAYER + 0x10, 0), (PLAYER + 0x40, 0),
                (ISLAND + 0x70, CITY), (ISLAND + 0x68, 0), (CITY + 0x20, 0),
                (PLAYERS + 8, 0), (RESIDENTS + 0x20, SLOTS + 33),
                (RESIDENTS + 0x20, SLOTS + 128), (RESIDENTS + 0x48, 0)):
            with self.subTest(address=hex(address)):
                old = bytes(self.vm.mem_read(address, 8))
                self.vm.mem_write(address, pack("<Q", invalid))
                self.assertFalse(self.accepted())
                self.vm.mem_write(address, old)
        self.assertTrue(self.accepted())

    def test_profiles_are_bounded_and_case_insensitive(self):
        for name, profile, expected in (
                (b"A", b"a", True), (b"Quay - 2", b"quay - 2", True),
                (b"Q"*31, b"q"*31, True), (b"x"*32, b"x"*32, False),
                (b"", b"", False), (b"Quay", b"Quay2", False),
                (b" X", b" X", False), (b"A ", b"A ", False), (b"A.", b"A.", False)):
            with self.subTest(name=name):
                self.vm.mem_write(FRAME + 0xC6C90, name + b"\0")
                self.vm.mem_write(PROFILE, profile + b"\0")
                self.assertEqual(self.accepted(), expected)

    def test_ships_on_both_axes_and_independent_water_actors(self):
        for vt in (0xEDBB0, 0xEE000, 0xEE388, 0xEE6A8, 0xEE9C8, 0xFD130):
            self.vm.mem_write(SHIP, pack("<Q", WELT + vt))
            for x, y, expected in (
                    (635.75, 470, True), (636, 470, False), (655.5, 470, False),
                    (656, 470, True), (650, 466.75, True), (650, 467, False),
                    (650, 482.75, False), (650, 483, True), (float("nan"), 470, False)):
                with self.subTest(vt=hex(vt), x=x, y=y):
                    self.vm.mem_write(SHIP + (0x28 if vt == 0xFD130 else 0x20), pack("<Q", WORLD))
                    self.vm.mem_write(SHIP + (0x40 if vt == 0xFD130 else 0x28), pack("<f4xf", x, y))
                    self.assertEqual(self.accepted(), expected)


if __name__ == "__main__":
    unittest.main()
