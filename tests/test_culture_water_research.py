"""Reproduce the Venetian construction study without modifying a host or a town."""

from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from anno1503_overhaul.culture_buildings.fountain import _chunk
from test_culture_housing_native import CURSOR, STACK, WELT, hosts, mapped_host

spec = spec_from_file_location("water_audit", ROOT / "tools/check_venetian_water.py")
water = module_from_spec(spec)
spec.loader.exec_module(water)


def town(records):
    # A two-tile plot anchored at (0,0) touches the low point at (1,2)
    # only if rotated. A pier on (0,1) overlaps only in that orientation.
    extent = pack("<HHBB", 0, 0, 3, 3)
    heights = extent + bytes([48] * 7 + [32, 48])
    contents = pack("<4HI", 0, 0, 3, 3, 0) + _chunk(b"INFO", bytes(12))
    contents += _chunk(b"HEIGHT", heights) + _chunk(b"PROD2", extent + records)
    return _chunk(b"ANNO", _chunk(b"INSEL5", contents))


def definition(ident, kind, size):
    fields = _chunk(b"HEAD", bytes(size) + bytes(54)) + _chunk(b"PRODTYPE", kind + b"\0")
    return _chunk(b"ENTRY", pack("<II", 0, ident) + fields)


class WaterfrontSurvey(unittest.TestCase):
    fixtures = {1: definition(1, b"PIONIER", (2, 1)), 2: definition(2, b"PIER", (1, 1))}

    def test_duplicates_rotation_overlap_and_far_edge(self):
        pier = pack("<HBBbb", 2, 0, 48, 0, 1)
        for angle in range(4):
            house = pack("<HBBbb", 1 | (angle << 14), 0, 48, 0, 0)
            result = water.town_layout(town(house * 2 + pier), self.fixtures)
            self.assertEqual((result["records"], result["unique_anchors"]), (3, 2))
            counts = result["kinds"]["PIONIER"]
            self.assertEqual(counts["tiles"], 2)
            self.assertEqual(counts["tiles_on_piers"], angle % 2)
            self.assertEqual(counts["any_below_48"], angle % 2)

    def test_malformed_anchors_rejected(self):
        for record in (b"x", pack("<HBBbb", 9, 0, 48, 0, 0), pack("<HBBbb", 1, 0, 48, 1, 1),
                       pack("<HBBbb", 1, 0, 48, 0, 0) + pack("<HBBbb", 2, 0, 48, 0, 0)):
            with self.subTest(record=record), self.assertRaises(ValueError):
                water.town_layout(town(record), self.fixtures)

    def test_licensed_mercoli_layout_and_candidates(self):
        stock = os.environ.get("ANNO_CULTURE_STOCK")
        food = os.environ.get("ANNO_CULTURE_FOOD")
        if not stock or not (Path(stock) / water.MERCOLI).is_file():
            self.skipTest("Requires ANNO_CULTURE_STOCK with the reviewed World Settings island set.")
        result = water.audit(Path(stock), Path(food) if food else None)
        self.assertEqual(len(result["archives"]), 6 if food else 3)
        layout = result["placement"]
        self.assertEqual((layout["records"], layout["unique_anchors"]), (600, 597))
        groups = layout["kinds"]
        for key, n in (("PIONIER", 46), ("STRASSE", 182), ("MARKTSTAND", 14)):
            self.assertEqual((groups[key]["plots"], groups[key]["all_48"]), (n, n))
        self.assertTrue(all(g.get("tiles_on_piers", 0) == 0 for g in groups.values()))
        self.assertEqual((layout["roads_beside_piers"], layout["road_pier_edges"]), (22, 28))
        self.assertEqual(groups["PIER"], dict(plots=251, tiles=251, all_48=50, any_below_48=201, all_below_48=1))
        defs = result["definitions"]
        for ident in (2509, 2529, 3974, 3996):
            candidate = defs[ident]
            self.assertEqual((candidate["size"], candidate["kind"]), ([1, 1], "PIER"))
            self.assertTrue(candidate["walk_mask_clear"] and candidate["own_mask_clear"])
            player = ident < 3000
            self.assertEqual(candidate["surface"], "0x4087" if player else "0x2087")
            self.assertEqual(candidate["model_offset"], -1.35 if player else 0)
        self.assertEqual({i for i in water.PIERS if not defs[i]["walk_mask_clear"]}, {3981, 3988})
        self.assertEqual((defs[2500]["model_type"], defs[3964]["model_type"]), (5, 2))
        self.assertEqual((defs[2516]["research"], defs[2518]["unlock"]), ("STEIN_BRUECKE", "INFRA_STUFE_4A"))

    def test_licensed_road_id_and_pier_height_decisions(self):
        for food, root in hosts():
            vm, X = mapped_host(root, food)
            import unicorn

            # Stop after the native road-family normalization, or after
            # choosing one of the three exits from the pier height check.
            stops = {WELT + x for x in (0x3E33A, 0x3E352, 0x3D22A, 0x3D3A1, 0x3D3AE)}

            def stop(machine, address, *_):
                if address in stops:
                    machine.emu_stop()

            vm.hook_add(unicorn.UC_HOOK_CODE, stop)
            command = CURSOR + 0x200

            def replay(start, ident, corners):
                vm.mem_write(command, pack("<H6xB", ident, 255))
                vm.mem_write(STACK + 0x30, bytes(corners))
                for reg, value in ((X.UC_X86_REG_RSP, STACK), (X.UC_X86_REG_RBP, STACK + 0x100),
                                   (X.UC_X86_REG_R14, command), (X.UC_X86_REG_R15, command),
                                   (X.UC_X86_REG_EAX, ident)):
                    vm.reg_write(reg, value)
                vm.emu_start(WELT + start, 0, count=80)
                end = vm.reg_read(X.UC_X86_REG_RIP)
                self.assertIn(end, stops)
                return end - WELT, unpack("<H6xB", vm.mem_read(command, 9))

            for ident, normalized in ((2500, 2500), (2501, 2500), (2520, 2500), (2521, 2500),
                                      (2509, 2509), (2529, 2509), (3964, 3964), (3996, 3996)):
                self.assertEqual(replay(0x3E2EC, ident, (48,) * 4)[1], (normalized, 255), (food, ident))
            for ident in (2509, 2529, 2500, 3974, 3996):
                for corners in ((48,) * 4, (48, 32, 48, 48), (0,) * 4, (48, 48, 48, 47)):
                    with self.subTest(food=food, ident=ident, heights=corners):
                        if ident not in (2509, 2529):
                            expected = (0x3D22A, (ident, 255))  # Other height logic.
                        elif min(corners) < 48:
                            expected = (0x3D3A1, (ident, 48))
                        else:
                            expected = (0x3D3AE, (ident, 255))
                        self.assertEqual(replay(0x3D208, ident, corners), expected)
