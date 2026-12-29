"""Replay live waterfront roads through the reviewed History Edition instructions."""

from hashlib import sha256
from itertools import product
import os
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_build, quay_world
from anno1503_overhaul.culture_buildings.quay import QUAY
from anno1503_overhaul.culture_buildings.waterfront_set import BRIDGE_END, PIERS, PROMENADE, RAISED_BRIDGE
from test_culture_quay_world import COMMAND, NEIGHBOURS, STACK, WELT, mapped_world, road


LAND = (48,) * 4
WATER = (32,) * 4
SHORE = (48, 48, 40, 40)
CUSTOM_PIERS = (QUAY, *PIERS)


class WaterfrontRoads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (os.environ.get("ANNO_QUAY_ZIG") and os.environ.get("ANNO_CULTURE_STOCK")):
            raise unittest.SkipTest("Set ANNO_QUAY_ZIG and ANNO_CULTURE_STOCK to replay live roads.")
        cls.stock = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoWelt.dll").read_bytes()
        cls.live = quay_world._construct(cls.stock, food_overhaul=False, live=live_build.compile_surface())
        if sha256(cls.live).hexdigest() != live_build.OUTPUT:
            raise AssertionError("Unexpected live world output")

    def setUp(self):
        self.vm, self.X = mapped_world(self.live)

    def test_only_raised_spans_extend_from_shallows_to_deep_water(self):
        corners = ((0,) * 4, (0, 8, 8, 0), (15,) * 4, (16,) * 4, WATER, (47,) * 4,
                   SHORE, LAND, (48, 15, 48, 48), (48, 48, 0, 0))
        for ident, angle, heights in product(CUSTOM_PIERS, range(4), corners):
            with self.subTest(ident=ident, angle=angle, heights=heights):
                valid = any(16 <= h < 48 for h in heights) or (ident == RAISED_BRIDGE and max(heights) < 16)
                actual = road(self.vm, self.X, ident, heights, angle, PROMENADE)
                self.assertEqual(actual, (int(valid), (ident, angle, 48 if valid else 255), 0))

    def test_raised_span_and_shallow_approaches_join_in_both_directions(self):
        self.assertIn(BRIDGE_END, PIERS)
        for angle in range(4):
            for ident, neighbour, terrain in ((BRIDGE_END, RAISED_BRIDGE, SHORE),
                                              (RAISED_BRIDGE, BRIDGE_END, (8,) * 4),
                                              (BRIDGE_END, QUAY, WATER)):
                with self.subTest(ident=ident, neighbour=neighbour, angle=angle):
                    self.assertEqual(road(self.vm, self.X, ident, terrain, angle, neighbour),
                                     (1, (ident, angle, 48), 0))

    def test_promenade_requires_prechecked_height_and_flat_ground(self):
        # The existing helper requests 255 for pier validation. A street
        # gets a player road height from the earlier definition check.
        self.assertEqual(road(*mapped_world(self.live), PROMENADE, LAND)[0], 0)
        self._use_road_inputs(self.vm)
        for angle, heights in product(range(4), (LAND, SHORE, WATER, (0,) * 4)):
            with self.subTest(angle=angle, heights=heights):
                actual = road(self.vm, self.X, PROMENADE, heights, angle)
                self.assertEqual(actual, (int(heights == LAND), (PROMENADE, angle, 48), 0))

    def _use_road_inputs(self, vm):
        import unicorn

        # Set the command's starting height and all four neighbour records
        # before the first instruction. No road or tag decision is stubbed.
        self.neighbours = bytes(40)

        def prepare(machine, *_):
            machine.mem_write(COMMAND + 8, b"\x30")
            machine.mem_write(NEIGHBOURS, self.neighbours)

        start = WELT + quay_world.ROAD[0]
        vm.hook_add(unicorn.UC_HOOK_CODE, prepare, begin=start, end=start)

    def test_all_neighbour_patterns_match_stock_without_rewriting_caller_tiles(self):
        old = mapped_world(self.stock)
        self._use_road_inputs(old[0])
        self._use_road_inputs(self.vm)

        def records(ids, mask):
            positions = ((1, 0), (2, 1), (1, 2), (0, 1))
            return b"".join(pack("<HHH4B", ids[i] if mask & (1 << i) else 0, x, y, i, 0, 48, 0)
                            for i, (x, y) in enumerate(positions))

        for mask, family in product(range(16), ((PROMENADE, PIERS[0], PIERS[1], QUAY),
                                                (PIERS[2], PIERS[3], PROMENADE, 2520),
                                                (BRIDGE_END, RAISED_BRIDGE, BRIDGE_END, QUAY))):
            canonical = tuple(2509 if n in CUSTOM_PIERS else 2500 if n == PROMENADE else n for n in family)
            with self.subTest(mask=mask, neighbours=family):
                self.neighbours = records(canonical, mask)
                expected = road(*old, 2500, LAND, 2)
                self.neighbours = records(family, mask)
                self.assertEqual(road(self.vm, self.X, 2500, LAND, 2), expected)
                self.assertEqual(road(self.vm, self.X, PROMENADE, LAND, 3), (1, (PROMENADE, 3, 48), 0))
                self.assertEqual(self.vm.mem_read(NEIGHBOURS, 40), self.neighbours)

    def test_unrelated_ids_and_native_roads_unchanged(self):
        old = mapped_world(self.stock)
        for ident, corners in product((1476, 1478, 1479, 1480, 1481, 1487, 1488, 1489, *range(2499, 2553), 3998),
                                      (LAND, SHORE, WATER)):
            with self.subTest(ident=ident, corners=corners):
                args = ident, corners, 1, 2500
                self.assertEqual(road(self.vm, self.X, *args), road(*old, *args))

    def test_level_dispatch_distinguishes_piers_from_streets(self):
        import unicorn
        vm, X = self.vm, self.X

        def stop(machine, *_):
            machine.emu_stop()

        for rva in (0x3D22A, 0x3D3A1, 0x3D3AE):
            vm.hook_add(unicorn.UC_HOOK_CODE, stop, begin=WELT+rva, end=WELT+rva)
        piers = (2509, 2529, *CUSTOM_PIERS)
        # A slope could trigger automatic conversion to an unrelated
        # definition at 3D2BB. Exercise each corner independently.
        heights = (LAND, WATER, SHORE, (64,) * 4, *((48,) * i + (47,) + (48,) * (3-i) for i in range(4)))
        for ident, corners in product((*piers, PROMENADE, 2500, 1481, 1487, 1488, 1489, 3998), heights):
            with self.subTest(ident=ident, corners=corners):
                vm.mem_write(COMMAND, pack("<H6xB", ident, 255))
                vm.mem_write(STACK + 0x30, bytes(corners))
                vm.reg_write(X.UC_X86_REG_RSP, STACK)
                vm.reg_write(X.UC_X86_REG_R14, COMMAND)
                vm.emu_start(WELT + quay_world.LEVEL, 0, count=100)
                expected = (0x3D22A, 255)
                if ident in piers:
                    expected = (0x3D3A1, 48) if min(corners) < 48 else (0x3D3AE, 255)
                elif ident == PROMENADE and corners != LAND:
                    expected = (0x3D3AE, 255)
                self.assertEqual((vm.reg_read(X.UC_X86_REG_RIP) - WELT,
                                  vm.mem_read(COMMAND + 8, 1)[0]), expected)
                self.assertEqual(vm.mem_read(COMMAND, 2), pack("<H", ident))


if __name__ == "__main__":
    unittest.main()
