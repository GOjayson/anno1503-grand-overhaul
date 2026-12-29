"""Verify the longitudinal walking lanes and the independent ship grids."""

import os
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from anno1503_overhaul.culture_buildings import bridge_models, live_build, quay_world, waterfront_set
from anno1503_overhaul.culture_buildings.compose import ARCHIVES
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields
from test_culture_bridge_navigation import LAYERS
from test_culture_quay_world import COMMAND, ISLAND, STACK, STUB, TABLE, WELT, mapped_world


LANE = pack("<3I", 7, 0, 7)
SPANS = {1423, 1424, 1425, 1426, 1486}
RAISED = SPANS | {1420, 1421, 1422, 1427, 1490}
RAILED = RAISED | {1485}
OBJECTS, QUERY, GRID, HEIGHT, CATALOG = (0x33000000 + i*0x1000 for i in range(5))


@unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Needs the licensed stock archives.")
class BridgeLanes(unittest.TestCase):
    def test_only_the_eleven_live_railed_pieces_inherit_the_walk_mask(self):
        for name in ARCHIVES:
            path = Path(os.environ["ANNO_CULTURE_STOCK"]) / name
            old = waterfront_set.waterfront_entries(path)
            live = waterfront_set.waterfront_entries(path, raised_lanes=True)
            self.assertEqual(old, waterfront_set.waterfront_entries(path, raised_lanes=False))
            old += bridge_models.arch_entries(path, old)
            live += bridge_models.arch_entries(path, live)
            self.assertEqual(set(map(_entry_id, live)), set(waterfront_set.IDS) | RAISED)
            for before, after in zip(old, live, strict=True):
                ident = _entry_id(before)
                with self.subTest(archive=name, ident=ident):
                    self.assertEqual(_entry_id(after), ident)
                    if ident not in RAILED:
                        self.assertEqual(before, after)
                        continue
                    fields = entry_fields(before)
                    self.assertEqual(fields[b"PRODTYPE"], b"PIER\0")
                    for field in (b"WALKMASK", b"OWNMASK", b"SHOTMASK"):
                        self.assertEqual(fields[field], bytes(12))
                    if ident == 1485:
                        self.assertNotEqual(fields[b"HAEUSER"], entry_fields(after)[b"HAEUSER"])
                        fields[b"HAEUSER"] = entry_fields(after)[b"HAEUSER"]
                    self.assertEqual(entry_fields(after), {**fields, b"WALKMASK": LANE})


@unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK") and os.environ.get("ANNO_QUAY_ZIG"),
                     "Set ANNO_CULTURE_STOCK and ANNO_QUAY_ZIG for the island collision replay.")
class NativeBridgeLanes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        world = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoWelt.dll").read_bytes()
        command = live_build.compile_surface(islands=True)
        cls.raw = quay_world._construct(world, food_overhaul=False, live=command, islands=True)

    def setUp(self):
        self.vm, self.X = mapped_world(self.raw)
        self.vm.mem_map(OBJECTS, 0x5000)
        self.vm.mem_write(ISLAND, pack("<Q4HQ", WELT+0xF37A0, 536, 240, 16, 16, OBJECTS))
        self.vm.mem_write(ISLAND+0x20, pack("<Q", HEIGHT))
        self.vm.mem_write(ISLAND+0x30, pack("<Q", CATALOG))
        self.vm.mem_write(QUERY, pack("<4i", 539, 245, 540, 246))
        self.tile = OBJECTS + 8*(5*16+3)

    def call(self, rva, *args):
        vm, X = self.vm, self.X
        vm.mem_write(STACK, pack("<Q", STUB)+bytes(32)+b"".join(pack("<Q", v) for v in args[4:]))
        vm.reg_write(X.UC_X86_REG_RSP, STACK)
        for reg, value in zip((X.UC_X86_REG_RCX, X.UC_X86_REG_RDX, X.UC_X86_REG_R8, X.UC_X86_REG_R9),
                              args[:4], strict=True):
            vm.reg_write(reg, value)
        vm.emu_start(WELT+rva, STUB, count=2000)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), STUB)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RSP), STACK+8)
        return vm.reg_read(X.UC_X86_REG_EAX)

    def place(self, ident, angle, rows):
        vm = self.vm
        vm.mem_write(COMMAND, rows)
        vm.mem_write(self.tile, pack("<HBBI", ident, angle << 6, 0x80, 48))
        # Both stock paths through the island's object installer rotate
        # the 3x3 rows into bits 16..24 of the tile's second 32-bit word.
        mask = self.call(0x3A490, self.tile, COMMAND, 1, 1)
        self.assertEqual(mask, self.call(0x3A760, COMMAND, 1, 1, angle, 0, 0))
        vm.mem_write(self.tile+4, pack("<I", 48 | (4 << 8) | (mask << 16) | (6 << 25)))
        return mask

    def test_rotation_opens_only_the_longitudinal_cells_on_both_pedestrian_grids(self):
        for angle in range(4):
            vertical = angle & 1
            for ident in sorted(RAILED | {1477, 1484}):
                with self.subTest(angle=angle, ident=ident):
                    railed = ident in RAILED
                    mask = self.place(ident, angle, LANE if railed else bytes(12))
                    self.assertEqual(mask, (0x16D if vertical else 0x1C7) if railed else 0)
                    self.call(0x54920, ISLAND, QUERY, GRID, 1)
                    edges = (0x410 if vertical else 0x082) if railed else 0xFFF
                    self.assertEqual(unpack("<I", self.vm.mem_read(GRID, 4))[0], (4 << 16) | edges)
                    self.call(0x55560, ISLAND, QUERY, GRID, 3)
                    # 7 is impassable. Every open cell keeps the input speed of 4.
                    expected = tuple(4 if not railed or (x if vertical else y) == 1 else 7
                                     for y in range(3) for x in range(3))
                    self.assertEqual(unpack("<9H", self.vm.mem_read(GRID, 18)), expected)

    def test_ship_route_and_collision_remain_open_only_under_deep_spans(self):
        vm = self.vm
        # Stub the catalogue and model height only. Both native depth and
        # collision passes still run on the packed tiles from the mask replay.
        vm.mem_write(CATALOG, pack("<Q", TABLE))
        vm.mem_write(TABLE+0xE8, pack("<Q", STUB+8))
        vm.mem_write(TABLE+0x128, pack("<Q", STUB+16))
        vm.mem_write(STUB+8, b"\xb8"+pack("<I", CATALOG)+b"\xc3")
        vm.mem_write(STUB+16, bytes.fromhex("b806000000c3"))
        for angle in range(4):
            for ident in sorted(RAILED):
                self.place(ident, angle, LANE)
                for depth in (8, 32):
                    vm.mem_write(HEIGHT, bytes([depth])*(17*17))
                    for rva, fmt, clear, blocked in LAYERS:
                        with self.subTest(angle=angle, ident=ident, depth=depth, layer=fmt):
                            vm.mem_write(GRID, b"\xcc\xcc")
                            self.call(rva, ISLAND, QUERY, GRID, 1)
                            expected = clear if depth == 8 and ident in SPANS else blocked
                            result = pack("<"+fmt, expected)
                            self.assertEqual(vm.mem_read(GRID, len(result)), result)


if __name__ == "__main__":
    unittest.main()
