"""Replay the actual actor-height query on the live single-player island host."""

from itertools import product
import os
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from anno1503_overhaul.culture_buildings import bridge_elevation as elevation
from anno1503_overhaul.culture_buildings import live_build, quay_world
from anno1503_overhaul.world_runtime_build import PE
from test_culture_live_quay import WORLD, prepare_guard
from test_culture_quay_world import ISLAND, STACK, TABLE, WELT, mapped_world


HEIGHT_QUERY, HEIGHT_TABLE = 0x459C0, 0x130540
ACTOR_CALLS = (0x9D72, 0x9F56, 0x12091, 0x12358, 0x124E3, 0x1269B)
RAMPS = (1420, 1421, 1422, 1427, 1490)
SPANS = (1423, 1424, 1425, 1426, 1486)
OBJECTS, CATALOG = 0x33000000, 0x33080000


def _bits(value):
    return unpack("<I", pack("<f", value))[0]


class BridgeElevation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (os.environ.get("ANNO_QUAY_ZIG") and os.environ.get("ANNO_CULTURE_STOCK")):
            raise unittest.SkipTest("Set ANNO_QUAY_ZIG and ANNO_CULTURE_STOCK for bridge height replay.")
        stock = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoWelt.dll").read_bytes()
        cls.original = PE(stock)
        command = live_build.compile_surface(islands=True)
        cls.raw = quay_world._construct(stock, food_overhaul=False, live=command, islands=True)

    def setUp(self):
        self.vm, self.X = mapped_world(self.raw)
        import unicorn

        prepare_guard(self.vm)
        self.vm.mem_map(OBJECTS, 0x81000)
        self.vm.mem_write(ISLAND + 0x10, pack("<Q", OBJECTS))
        self.vm.mem_write(ISLAND + 0x30, pack("<Q", CATALOG))
        self.vm.mem_write(CATALOG, pack("<Q", TABLE))

        def stop(machine, address, *_):
            machine.emu_stop()

        for rva in (elevation.SITE + len(elevation.BEFORE), elevation.RESUME):
            self.vm.hook_add(unicorn.UC_HOOK_CODE, stop, begin=WELT+rva, end=WELT+rva)

    def replay(self, ident, *, caller=ACTOR_CALLS[0]+6, angle=0, fx=.25, fy=.625,
               level=48, origin=1.92, expected=None, point=(110, 235)):
        """Use the original prologue, tile indexing and saved return address."""
        vm, X = self.vm, self.X
        x, y = point
        index = y*256+x
        tile = pack("<HBBI", ident, angle << 6, 0x80, level | (6 << 25))
        vm.mem_write(OBJECTS + 8*index, tile)
        # The game initializes the table at startup, outside this query.
        vm.mem_write(WELT + HEIGHT_TABLE + 48*4, pack("<f", origin))
        vm.mem_write(STACK, pack("<Q", WELT+caller) + bytes(32))
        for register, value in ((X.UC_X86_REG_RSP, STACK), (X.UC_X86_REG_RCX, ISLAND),
                                (X.UC_X86_REG_XMM1, _bits(536+x+fx)), (X.UC_X86_REG_XMM2, _bits(240+y+fy))):
            vm.reg_write(register, value)
        vm.emu_start(WELT+HEIGHT_QUERY, 0, count=256)
        resume = vm.reg_read(X.UC_X86_REG_RIP)-WELT
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RSP), STACK-0xA8)
        self.assertEqual(vm.mem_read(OBJECTS + 8*index, 8), tile)
        if expected is None:
            self.assertEqual(resume, elevation.SITE + len(elevation.BEFORE))
            self.assertEqual(vm.reg_read(X.UC_X86_REG_RAX), TABLE)
            self.assertEqual(vm.reg_read(X.UC_X86_REG_RCX), CATALOG)
            self.assertEqual(vm.reg_read(X.UC_X86_REG_RDX), ident)
        else:
            self.assertEqual(resume, elevation.RESUME)
            scalar = vm.reg_read(X.UC_X86_REG_XMM0) & 0xFFFFFFFF
            actual, = unpack("<f", pack("<I", scalar))
            lift = elevation.CLASSIC_LIFT if ident in (1486, 1490) else elevation.LIFT
            self.assertAlmostEqual(actual, origin + expected*lift, places=5)
            return (actual-origin)/lift

    def test_six_actor_returns_receive_the_raised_height_only_at_the_exact_call(self):
        self.assertEqual(self.original.read(elevation.SITE, 6), bytes.fromhex("430fb754f500"))
        self.assertEqual(elevation.BEFORE, self.original.read(elevation.SITE, 6))
        self.assertGreater(elevation.LIFT, 0)
        self.assertGreater(elevation.CLASSIC_LIFT, 0)
        for site in ACTOR_CALLS:
            with self.subTest(site=hex(site)):
                self.assertIn(self.original.read(site, 6), (bytes.fromhex("ff90d8000000"),
                                                          bytes.fromhex("ff92d8000000")))
                self.replay(1424, caller=site+6, expected=1)
                for delta in (0, 5, 7, 6+(1 << 32)):
                    self.replay(1424, caller=site+delta)
                    self.replay(1485, caller=site+delta)

    def test_every_ramp_uses_the_walkers_fraction_in_its_own_direction(self):
        for ident, angle, (fx, fy) in product(RAMPS, range(4), ((0, 0), (.25, .625), (.875, .125))):
            with self.subTest(ident=ident, angle=angle, fx=fx, fy=fy):
                fraction = (1-fx, fy, fx, 1-fy)[angle]
                if ident == 1490:
                    fraction += min(7*fraction, 1-fraction)*2/(elevation.CLASSIC_LIFT*elevation._PIXELS)
                self.replay(ident, angle=angle, fx=fx, fy=fy, expected=fraction)

    def test_all_six_draws_track_each_tread_without_dropping_at_a_riser(self):
        for site in ACTOR_CALLS:
            previous = -1
            for step, tick in product(range(8), range(8)):
                t = (step+tick/8)/8
                f = tick/8
                z = self.replay(1427, caller=site+6, angle=2, fx=t,
                                expected=t+f*(1-f)*(.5-f)/4)
                self.assertGreater(z, previous)
                previous = z
                if tick not in (0, 4):
                    centre = (step+.5)/8
                    self.assertLess(abs(z-centre), abs(t-centre))

    def test_footbridge_and_aprons_always_use_the_native_level_pier_lookup(self):
        for angle, site, t in product(range(4), ACTOR_CALLS, (0, .125, .5, .875)):
            self.replay(1485, caller=site+6, angle=angle, fx=t, fy=t)
        for ident in (1477, 1484, 3974, 3998):
            self.replay(ident)

    def test_span_height_uses_the_runtime_table_and_ignores_facing(self):
        for ident, angle in product(SPANS, range(4)):
            with self.subTest(ident=ident, angle=angle):
                self.replay(ident, angle=angle, expected=1)
                self.replay(ident, angle=angle, fx=.75, fy=0, origin=2.25, expected=1)

    def test_other_tiles_levels_and_queries_retain_the_stock_lookup(self):
        for ident in (0, 2, 1419, 1428, 1477, 1482, 1484, 1487, 1489, 1491, 2509, 2516, 3990, 3991, 3998):
            with self.subTest(ident=ident):
                self.replay(ident)
        for ident in (1427, 1424, 1485, 1486, 1490):
            self.replay(ident, caller=0x45A41)
            for level in (0, 47, 49, 255):
                self.replay(ident, level=level)

    def test_missing_world_classic_and_nonzero_session_state_fall_back(self):
        for flags, mode in ((0, 0), (1, 0), (2, 1), (2, 0x100), (2, 0x80000000)):
            with self.subTest(flags=flags, mode=mode):
                self.vm.mem_write(WORLD+0x6EF8, pack("<I", flags))
                self.vm.mem_write(WORLD+0x1E4, pack("<I", mode))
                self.replay(1425)
        self.vm.mem_write(WORLD+0x6EF8, pack("<I", 3))
        self.vm.mem_write(WORLD+0x1E4, bytes(4))
        self.replay(1425, expected=1)
        self.vm.mem_write(ISLAND+0x38, bytes(8))
        self.replay(1425)


if __name__ == "__main__":
    unittest.main()
