"""Replay stock and live island navigation grids with synthetic ship obstacles."""

import os
from pathlib import Path
from struct import pack, pack_into
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from anno1503_overhaul.culture_buildings import live_build, quay_world, waterfront_set
from test_culture_quay_world import ISLAND, STACK, STUB, TABLE, WELT, mapped_world


HEIGHT, OBJECTS, QUERY, GRID = 0x33000000, 0x33001000, 0x33002000, 0x33003000
CATALOG, MODEL = 0x33004000, 0x33005000
WEST, NORTH, WIDTH = 536, 240, 16
LEFT, TOP, SIZE, PITCH = 3, 5, 8, 11
RAISED = waterfront_set.RAISED_BRIDGE
# World DD4E0 modes 10 and 11. The first is also used to build the
# 8×8 coarse sector mask on mixed terrain. The second uses 16-bit cells.
LAYERS = ((0x54D80, "B", 8, 9), (0x54AC0, "H", 0, 7))


class BridgeNavigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (os.environ.get("ANNO_QUAY_ZIG") and os.environ.get("ANNO_CULTURE_STOCK")):
            raise unittest.SkipTest("Set ANNO_QUAY_ZIG and ANNO_CULTURE_STOCK for ship grid replay.")
        stock = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoWelt.dll").read_bytes()
        live = quay_world._construct(stock, food_overhaul=False, live=live_build.compile_surface())
        cls.modules = ((False, stock), (True, live))
        cls.islands = quay_world._construct(stock, food_overhaul=False, islands=True,
                                           live=live_build.compile_surface(islands=True))

    def check_grid(self, layer, live, raw, rows, models, *, arches=False):
        vm, regs = mapped_world(raw)
        import unicorn

        entry, fmt, clear, blocked = layer
        vm.mem_map(HEIGHT, 0x6000)
        vm.mem_write(ISLAND, pack("<Q4HQ", WELT + 0xF37A0, WEST, NORTH, WIDTH, WIDTH, OBJECTS))
        vm.mem_write(ISLAND + 0x20, pack("<Q", HEIGHT))
        vm.mem_write(ISLAND + 0x30, pack("<Q", CATALOG))
        vm.mem_write(QUERY, pack("<4i", WEST+LEFT, NORTH+TOP, WEST+LEFT+SIZE, NORTH+TOP+SIZE))
        terrain = bytearray((WIDTH+1)**2)
        for y, level in enumerate(rows):
            start = (TOP+y)*(WIDTH+1) + LEFT
            terrain[start:start+SIZE+1] = bytes([level]) * (SIZE+1)
        vm.mem_write(HEIGHT, bytes(terrain))
        cells = bytearray(8*WIDTH*WIDTH)
        result = bytearray()
        for y in range(SIZE):
            for x, (ident, z, extra) in enumerate(models):
                offset = ((TOP+y)*WIDTH + LEFT+x)*8
                pack_into("<HBBB", cells, offset, ident, (y % 4) << 6, 0x80, z)
                deep = (rows[y]+rows[y+1])//2 <= 19
                elevated = (live and ident == RAISED) or (arches and 1423 <= ident <= 1426)
                passage = deep and (z+extra <= 19 or elevated)
                result.extend(pack("<"+fmt, clear if passage else blocked))
            result.extend(b"\xcc" * (PITCH-SIZE) * (1 if fmt == "B" else 2))
        vm.mem_write(OBJECTS, bytes(cells))
        vm.mem_write(GRID, b"\xcc" * len(result))

        # Mock only catalogue lookup and model height. All four-corner
        # terrain calculations, destination writes and row strides are native.
        extra_height = {ident: extra for ident, _, extra in models}
        vm.mem_write(CATALOG, pack("<Q", TABLE))
        vm.mem_write(MODEL, pack("<Q", TABLE))
        vm.mem_write(TABLE + 0xE8, pack("<Q", STUB))
        vm.mem_write(TABLE + 0x128, pack("<Q", STUB + 8))
        vm.mem_write(STUB, b"\xc3" * 9)

        def lookup(machine, address, *_):
            if address == STUB:
                self.assertEqual(machine.reg_read(regs.UC_X86_REG_RCX), CATALOG)
                ident = machine.reg_read(regs.UC_X86_REG_EDX)
                vm.mem_write(MODEL+8, bytes([extra_height[ident]]))
                value = MODEL if ident else 0
            else:
                self.assertEqual(machine.reg_read(regs.UC_X86_REG_RCX), MODEL)
                value = vm.mem_read(MODEL+8, 1)[0]
            machine.reg_write(regs.UC_X86_REG_RAX, value)

        vm.hook_add(unicorn.UC_HOOK_CODE, lookup, begin=STUB, end=STUB+8)
        end = STUB + 0x100
        vm.mem_write(STACK, pack("<Q", end) + bytes(0x20))
        for reg, value in ((regs.UC_X86_REG_RSP, STACK), (regs.UC_X86_REG_RCX, ISLAND),
                           (regs.UC_X86_REG_RDX, QUERY), (regs.UC_X86_REG_R8, GRID),
                           (regs.UC_X86_REG_R9, PITCH)):
            vm.reg_write(reg, value)
        vm.emu_start(WELT + entry, end, count=20000)
        self.assertEqual(vm.reg_read(regs.UC_X86_REG_RIP), end)
        self.assertEqual(vm.reg_read(regs.UC_X86_REG_RSP), STACK + 8)
        self.assertEqual(vm.mem_read(HEIGHT, len(terrain)), terrain)
        self.assertEqual(vm.mem_read(OBJECTS, len(cells)), cells)
        self.assertEqual(vm.mem_read(GRID, len(result)), result)
        return vm, regs

    def test_native_sector_connectivity_across_a_four_tile_canal(self):
        # Two blocked banks, four navigable rows, one crossing column.
        rows = [48, 32, 8, 8, 8, 8, 8, 32, 48]
        for live, raw in (*self.modules, (True, self.islands)):
            arches = raw is self.islands
            for spans in ((), (RAISED,), (waterfront_set.FOOTBRIDGE,), (waterfront_set.BRIDGE_END,),
                          (2509,), (1423, 1425), (1423, 1424, 1425), (1426,), (1423, 1421, 1425)):
                with self.subTest(live=live, arches=arches, crossing=spans):
                    models = [(0, 0, 0)] * SIZE
                    for lane, ident in enumerate(spans):
                        models[3+lane] = (ident, 48, 0)
                    vm, regs = self.check_grid(LAYERS[0], live, raw, rows, models, arches=arches)
                    # The stock sector flood fill expects tightly packed rows.
                    grid = b"".join(vm.mem_read(GRID + y*PITCH, SIZE) for y in range(SIZE))
                    vm.mem_write(GRID, grid)
                    end = STUB + 0x100
                    vm.mem_write(STACK, pack("<Q", end) + bytes(0x20))
                    vm.reg_write(regs.UC_X86_REG_RSP, STACK)
                    vm.reg_write(regs.UC_X86_REG_RDX, GRID)
                    vm.emu_start(WELT + 0xD2D70, end, count=100000)
                    self.assertEqual(vm.reg_read(regs.UC_X86_REG_RIP), end)
                    # The open canal carries east-west traffic in both directions.
                    opened = not spans or (live and spans == (RAISED,)) or (
                        arches and spans in ((1423, 1425), (1423, 1424, 1425), (1426,)))
                    self.assertEqual(vm.reg_read(regs.UC_X86_REG_EAX), 0x82 if opened else 0)

    def test_only_arch_middle_and_roof_pass_both_layers_without_opening_shoals(self):
        models = [(ident, 48, 6) for ident in range(1420, 1428)]
        for layer in LAYERS:
            for rows in ([8]*9, [0, 8, 16, 23, 17, 19, 20, 48, 48]):
                for live, raw in (*self.modules, (True, self.islands)):
                    arches = raw is self.islands
                    with self.subTest(entry=hex(layer[0]), rows=rows, live=live, arches=arches):
                        self.check_grid(layer, live, raw, rows, models, arches=arches)

    def test_only_raised_spans_keep_deep_water_open_in_every_rotation(self):
        models = [(0, 0, 0), (RAISED, 48, 0), (waterfront_set.FOOTBRIDGE, 48, 0),
                  (2509, 48, 0), (2529, 48, 0), (1477, 48, 0), (3991, 48, 0), (waterfront_set.BRIDGE_END, 48, 0)]
        for layer in LAYERS:
            for live, raw in self.modules:
                with self.subTest(entry=hex(layer[0]), live=live):
                    self.check_grid(layer, live, raw, [8]*9, models)

    def test_terrain_and_local_model_height_cutoffs(self):
        # 19 and 20 straddle the navigable threshold. Include mixed corners,
        # a fully dry tile and models whose local height changes the verdict.
        rows = [0, 8, 16, 23, 17, 19, 20, 48, 48]
        models = [(0, 0, 0), (RAISED, 48, 6), (1485, 16, 4), (2509, 16, 3),
                  (3974, 20, 0), (2529, 19, 0), (1484, 0, 20), (1620, 0, 19)]
        for layer in LAYERS:
            for live, raw in self.modules:
                with self.subTest(entry=hex(layer[0]), live=live):
                    self.check_grid(layer, live, raw, rows, models)


if __name__ == "__main__":
    unittest.main()
