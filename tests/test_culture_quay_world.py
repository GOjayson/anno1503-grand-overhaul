"""Exercise the Venetian quay command on read-only, licensed game inputs."""

from hashlib import sha256
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from anno1503_overhaul import city_statistics
from anno1503_overhaul.culture_buildings import quay_world as quay
from anno1503_overhaul.world_runtime_build import PE
from test_culture_housing_native import CURSOR, STACK, WELT, hosts


def sources():
    for food, root in hosts():
        raw = (root / "AnnoWelt.dll").read_bytes()
        if food:
            raw = city_statistics.bound_supply_statistics(raw)
        yield food, raw


ISLAND = CURSOR
TABLE, CORNERS, STUB = ISLAND + 0x1000, ISLAND + 0x2000, ISLAND + 0x3000
COMMAND, NEIGHBOURS, STATUS = ISLAND + 0x100, ISLAND + 0x200, ISLAND + 0x300


def mapped_world(raw):
    try:
        import unicorn
        from unicorn import x86_const as X
    except ImportError as error:
        raise unittest.SkipTest(str(error)) from error
    vm = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
    pe = PE(raw)
    vm.mem_map(WELT, pe.image_size)
    for section in pe.sections:
        if section["raw_size"]:
            vm.mem_write(WELT + section["rva"], pe.read(section["rva"], section["raw_size"]))
    vm.mem_map(0x28000000, 0x10000)
    vm.mem_write(ISLAND, pack("<Q4H", TABLE, 0, 0, 4, 4))
    vm.mem_write(ISLAND + 0x20, pack("<Q", CORNERS))
    vm.mem_write(TABLE + 0x158, pack("<Q", WELT + 0x45360))  # Native vertex reader.
    vm.mem_write(STUB, bytes.fromhex("31c0c3"))             # No river/empty tile.
    for offset in (0xD0, 0x130):
        vm.mem_write(TABLE + offset, pack("<Q", STUB))
    return vm, X


def road(vm, X, ident, corners, angle=0, neighbour=0):
    # Execute the entire native road command, including both continuations.
    vm.mem_write(COMMAND, pack("<HHH4B", ident, 1, 1, angle, 0, 255, 0))
    vm.mem_write(NEIGHBOURS, pack("<HHH4B", neighbour, 1, 0, 0, 0, 48, 0) + bytes(30))
    vm.mem_write(STATUS, b"\0")
    vm.mem_write(CORNERS + 6, bytes(corners[:2]))
    vm.mem_write(CORNERS + 11, bytes(corners[2:]))
    end = STUB + 0x100
    vm.mem_write(STACK, pack("<Q", end) + bytes(0x40))
    for register, value in ((X.UC_X86_REG_RSP, STACK), (X.UC_X86_REG_RCX, ISLAND),
                            (X.UC_X86_REG_RDX, COMMAND), (X.UC_X86_REG_R8, NEIGHBOURS),
                            (X.UC_X86_REG_R9, STATUS)):
        vm.reg_write(register, value)
    vm.emu_start(WELT + quay.ROAD[0], end, count=2000)
    if vm.reg_read(X.UC_X86_REG_RIP) != end:
        raise AssertionError("Road command did not return")
    return vm.reg_read(X.UC_X86_REG_EAX), unpack("<H4xBxB", vm.mem_read(COMMAND, 9)), vm.mem_read(STATUS, 1)[0]


class QuayCommands(unittest.TestCase):
    def test_refuse_unknown_bytes(self):
        for food in (False, True, 0, 1, None):
            with self.assertRaises(ValueError):
                quay.derive_world(b"", food_overhaul=food)

    def test_reviewed_worlds_only(self):
        for food, raw in sources():
            patched = quay.derive_world(raw, food_overhaul=food)
            self.assertEqual((len(patched), sha256(patched).hexdigest()), quay.GAME_OUTPUTS[food])
            for bad, profile in ((raw, not food), (raw, int(food)), (patched, food),
                                 (raw[:-1] + bytes([raw[-1] ^ 1]), food)):
                with self.assertRaises(ValueError):
                    quay.derive_world(bad, food_overhaul=profile)
            before, after = PE(raw), PE(patched)
            self.assertEqual(len(after.function_table() - before.function_table()), 1)
            for section in before.sections:
                if not section["raw_size"]:
                    continue
                start, size = section["rva"], section["raw_size"]
                expected = bytearray(before.read(start, size))
                for hook, code in quay.ORIGINAL.items():
                    if start <= hook < start + size:
                        offset = hook - start
                        expected[offset:offset + len(code)] = after.read(hook, len(code))
                self.assertEqual(after.read(start, size), expected)

    def test_quay_uses_native_pier_result_only(self):
        for food, raw in sources():
            vm, X = mapped_world(quay.derive_world(raw, food_overhaul=food))
            for corners in ((0,) * 4, (15,) * 4, (16,) * 4, (32,) * 4, (47,) * 4, (48,) * 4,
                            (48, 48, 48, 47), (32, 48, 48, 48), (48, 15, 48, 48)):
                valid = any(16 <= h < 48 for h in corners)
                for angle in range(4):
                    for neighbour in (0, 1477, 2500, 2509, 2520, 2529, 3996):
                        with self.subTest(food=food, corners=corners, angle=angle, neighbour=neighbour):
                            expected = (int(valid), (1477, angle, 48 if valid else 255), 0)
                            self.assertEqual(road(vm, X, 1477, corners, angle, neighbour), expected)

    def test_other_ids_and_road_family_unchanged(self):
        for food, raw in sources():
            old = mapped_world(raw)
            new = mapped_world(quay.derive_world(raw, food_overhaul=food))
            for ident in (1476, 1478, *range(2499, 2553), 3974, 3996):
                for corners in ((0,) * 4, (48, 32, 48, 48), (48,) * 4):
                    with self.subTest(food=food, ident=ident, corners=corners):
                        args = (ident, corners, 2, 2500)
                        self.assertEqual(road(*new, *args), road(*old, *args))

    def test_final_pier_height_decision(self):
        for food, raw in sources():
            vm, X = mapped_world(quay.derive_world(raw, food_overhaul=food))
            import unicorn

            def stop(machine, address, *_):
                if address - WELT in (0x3D22A, 0x3D3A1, 0x3D3AE):
                    machine.emu_stop()

            vm.hook_add(unicorn.UC_HOOK_CODE, stop)
            for ident in (1476, 1477, 1478, 2500, 2509, 2529, 3996):
                for corners in ((48,) * 4, (48, 32, 48, 48), (47,) * 4):
                    with self.subTest(food=food, ident=ident, corners=corners):
                        vm.mem_write(COMMAND, pack("<H6xB", ident, 255))
                        vm.mem_write(STACK + 0x30, bytes(corners))
                        vm.reg_write(X.UC_X86_REG_RSP, STACK)
                        vm.reg_write(X.UC_X86_REG_R14, COMMAND)
                        vm.emu_start(WELT + quay.LEVEL, 0, count=80)
                        if ident not in (1477, 2509, 2529):
                            expected = (0x3D22A, 255)
                        elif min(corners) < 48:
                            expected = (0x3D3A1, 48)
                        else:
                            expected = (0x3D3AE, 255)
                        self.assertEqual((vm.reg_read(X.UC_X86_REG_RIP) - WELT,
                                          vm.mem_read(COMMAND + 8, 1)[0]), expected)
