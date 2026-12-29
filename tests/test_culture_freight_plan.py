"""Player-selected cargo pairs, three-stop circuits and shipment checks."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation, freight
from anno1503_overhaul.culture_buildings.freight import _chunk, _field
from anno1503_overhaul.world_island_catalogue import _chunks
from test_culture_freight import _warehouse


HOME, EAST, SOUTH = (25, 30), (80, 31), (70, 91)
TWO = [(HOME, EAST, 41, 5), (HOME, EAST, 43, 4)]
THREE = [(HOME, EAST, 41, 5), (HOME, SOUTH, 43, 4)]


def town(centre, name, tools):
    head = bytes(4) + name.ljust(32, b"\0") + pack("<H26x", 90)
    stock = b"".join(pack("<HhI", item, n, 0) for item, n in [(41, tools), (42, 42), (43, 35)])
    port = _field(b"ENTRY", pack("<HH", 1, 1) + _field(b"KONTID", pack("<H", 1)))
    return _field(b"STADT2", pack("<3H", 0, *centre) + _field(b"HEAD2", head)
                  + _field(b"WARE", stock) + _field(b"PROD", port))


def boat(number, hull, end, common, cursor):
    steps = []

    def command(kind, data):
        steps.append(_field(b"ENTRY", bytes((kind, len(steps))) + data))

    for stop, flag in ((HOME, 0), (end, 0x108)):
        command(9, pack("<HH", *stop))
        command(10, _field(b"TRADE", pack("<7H", 0, 3, 41, flag, *stop, 0)))
        command(8, pack("<ff", *common))
    if cursor is not None:
        steps.append(_field(b"POS", pack("<H", cursor)))
    private = _field(b"NAME", b"Laguna\0") + _field(b"ROUTE", b"".join(steps))
    header = pack("<HHIff", number, hull, 0, 21.5, 29.5)
    return _field(b"SCHIFF", header + _field(b"HEAD", bytes(16)) + _field(b"WAREN", bytes(32))
                  + _field(b"PRIVAT", private) + _field(b"TASK", pack("<Q", 3)))


def fixture(*, cursor=None, donor_buoy=(40, 50), hull=1502, home=15, east=22):
    player = _field(b"ALIAS", b"HUMAN\0") + town(HOME, b"Delta", home)
    player += town(EAST, b"Fort", east) + town(SOUTH, b"Tide", 40)
    player += boat(2, hull, EAST, (40, 50), cursor) + boat(7, 1501, SOUTH, donor_buoy, None)
    return _chunk(b"ANNOADDON1", _chunk(b"GUID", bytes(range(16))) +
                  _chunk(b"ALIASNAME", bytes(128)) + _chunk(b"WARETYPE", b"stock") +
                  _warehouse(*HOME, 1306) + _warehouse(*EAST, 1471, 2) +
                  _warehouse(*SOUTH, 1302) + _chunk(b"SPIELER", bytes(8)+player))


def ship(raw):
    return freight.inspect(raw)["merchants"][0]


class FreightPlanTests(unittest.TestCase):
    def setUp(self):
        goods = patch.dict(foundation.GOODS, {False: sha256(b"stock").hexdigest()})
        goods.start()
        self.addCleanup(goods.stop)
        self.start = fixture()

    def test_native_editor_visit_flag_does_not_change_the_order(self):
        order = pack("<7H", 0, 3, 41, 0, *HOME, 0)
        new = self.start.replace(order, order[:-2] + bytes((1, 0)), 1)
        self.assertNotEqual(self.start, new)
        self.assertTrue(ship(new)["can_adapt"])
        self.assertEqual(ship(new)["route"], ship(self.start)["route"])
        self.assertEqual(freight.verify([new, self.start], ship=2)["distinct_saves"], 2)
        bad = self.start.replace(order, order[:-2] + bytes((7, 0)), 1)
        self.assertFalse(ship(bad)["can_plan"])

    def test_two_pairs_both_second_slots_and_selected_quantity_change(self):
        trial = freight.plan(self.start, ship=2, pairs=TWO)
        self.assertIn(boat(7, 1501, SOUTH, (40, 50), None), trial)
        self.assertTrue(ship(trial)["can_adapt"])
        self.assertEqual(ship(trial)["path"], ship(self.start)["path"])
        edited = freight.adapt(trial, ship=2, load=HOME, unload=EAST, good=43, tons=6)
        self.assertEqual([(j["slot"], j["tons"]) for j in ship(edited)["orders"]],
                         [(2, 6), (1, 5), (2, 6), (1, 5)])
        self.assertIn(town(HOME, b"Delta", 15) + town(EAST, b"Fort", 22), edited)
        self.assertEqual(freight.inspect(self.start)["ports"], freight.inspect(edited)["ports"])

    def test_three_ports_join_on_a_shared_buoy_and_keep_the_second_vessel(self):
        copy = freight.plan(self.start, ship=2, via=7, pairs=THREE)
        self.assertIn(boat(7, 1501, SOUTH, (40, 50), None), copy)
        self.assertEqual(ship(copy)["stops"], (HOME, EAST, SOUTH))
        self.assertEqual(len(freight.inspect(copy)["two_port_routes"]), 1)
        self.assertEqual(ship(copy)["problems"], [])
        self.assertIn(town(SOUTH, b"Tide", 40), copy)
        trial = freight.plan(copy, ship=2, pairs=[(HOME, EAST, 42, 9), (SOUTH, HOME, 41, 2)])
        self.assertEqual([o["good"] for o in ship(trial)["orders"]], [42, 41, 42, 41])

    def test_no_open_water_shortcut_and_no_moving_merge(self):
        with self.assertRaisesRegex(ValueError, "No matching sea waypoint"):
            freight.plan(fixture(donor_buoy=(41, 50)), ship=2, via=7, pairs=THREE)
        with self.assertRaisesRegex(ValueError, "first stop"):
            freight.plan(fixture(cursor=2), ship=2, via=7, pairs=THREE)

    def test_retains_current_buoy_when_extra_order_shifts_its_index(self):
        copy = freight.plan(fixture(cursor=2), ship=2, pairs=TWO)
        self.assertEqual(ship(copy)["cursor"], 3)
        with self.assertRaisesRegex(ValueError, "trade action"):
            freight.plan(fixture(cursor=1), ship=2, pairs=TWO)

    def test_source_and_destination_failures_are_reported_and_block_writes(self):
        for raw, reason in ((fixture(home=0), "stockout"), (fixture(home=1), "insufficient stock"),
                            (fixture(east=90), "warehouse full"),
                            (fixture(east=88), "insufficient storage")):
            with self.subTest(reason=reason):
                self.assertEqual(ship(raw)["problems"][0]["reason"], reason)
                with self.assertRaisesRegex(ValueError, reason):
                    freight.plan(raw, ship=2, pairs=TWO)
                with self.assertRaisesRegex(ValueError, reason):
                    freight.adapt(raw, ship=2, load=HOME, unload=EAST, good=41, tons=5)

    def test_removed_terminal_and_changed_route_are_distinct(self):
        removed = self.start.replace(_warehouse(*EAST, 1471, 2), _warehouse(*EAST, 1301, 2))
        self.assertEqual(ship(removed)["problems"][0]["reason"], "missing or unowned terminal")
        self.assertFalse(ship(removed)["can_plan"])
        with self.assertRaisesRegex(ValueError, "missing or no longer owned"):
            freight.verify([self.start, removed], ship=2)
        trial = freight.plan(self.start, ship=2, pairs=TWO)
        with self.assertRaisesRegex(ValueError, "changed"):
            freight.verify([self.start, trial], ship=2)
        with self.assertRaisesRegex(ValueError, "changed"):
            freight.plan(trial, ship=2, pairs=TWO, expected=ship(self.start)["route"])

    def test_houseboat_and_reloaded_ship_with_moving_buoy(self):
        trial = freight.plan(fixture(hull=1509), ship=2, pairs=TWO)
        moved = trial.replace(pack("<ff", 40, 50), pack("<ff", 40.5, 50.5), 1)
        report = freight.verify([trial, moved], ship=2)
        self.assertEqual((report["hull"], report["distinct_saves"]), (1509, 2))
        self.assertNotEqual(report["samples"][0]["path"], report["samples"][1]["path"])
        with self.assertRaisesRegex(ValueError, "changed"):
            freight.verify([trial, freight.plan(self.start, ship=2, pairs=TWO)], ship=2)

    def test_exact_map_cell_distinguishes_approach_from_under_the_span(self):
        arch = _warehouse(13, 14, 1424)
        base = _chunk(b"ANNOADDON1", self.start[16:] + arch)
        samples = [base.replace(pack("<ff", 21.5, 29.5), pack("<ff", 13.5, y), 1)
                   for y in (13.9999, 14.5, 15.0)]
        observed = freight.verify(samples, ship=2)["samples"]
        self.assertEqual([s["tile"] for s in observed], [(13, 13), (13, 14), (13, 15)])
        self.assertEqual([s["building_ids_at_ship"] for s in observed], [[], [1424], []])

    def test_reject_duplicate_goods_extra_slots_unknown_ports_and_oversize_orders(self):
        for pairs in (TWO + [(HOME, EAST, 42, 5)], TWO + [(EAST, HOME, 41, 6)],
                      [(HOME, SOUTH, 41, 5)], [(HOME, EAST, 41, 51)], [(HOME, HOME, 41, 5)]):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                freight.plan(self.start, ship=2, pairs=pairs)

    def test_cli_writes_both_actions_to_a_new_copy(self):
        with TemporaryDirectory() as work, patch.object(freight, "_CANAL", Path(work)):
            path = Path(work) / "before.sav"
            path.write_bytes(self.start)
            args = ["plan", str(path), "--ship", "2", "--via-ship", "7",
                    "--pair", "25,30", "80,31", "41", "5", "--pair", "25,30", "70,91",
                    "43", "4", "--output", "after.sav"]
            with redirect_stdout(StringIO()):
                freight.main(args)
            copy = (Path(work) / "after.sav").read_bytes()
            self.assertEqual(path.read_bytes(), self.start)
            self.assertEqual(len(ship(copy)["orders"]), 4)
            self.assertEqual(len(list(_chunks(copy, 0, len(copy)))), 1)


if __name__ == "____main__":
    unittest.main()
