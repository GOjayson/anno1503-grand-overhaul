"""Synthetic fixtures for the isolated Venetian freight trial."""

from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import foundation, freight
from anno1503_overhaul.culture_buildings.freight import _chunk, _field


def _town(name, tools):
    head = bytes(4) + name.ljust(32, b"\0") + pack("<H26x", 90)
    items = _field(b"WARE", pack("<HHI", 41, tools, 0))
    centre = (62, 347) if name == b"Hypatia" else (228, 669)
    port = _field(b"ENTRY", pack("<HH", 1, 1) + _field(b"KONTID", pack("<H", 1)))
    return _field(b"STADT2", pack("<3H", 0, *centre) + _field(b"HEAD2", head)
                  + items + _field(b"PROD", port))


def _warehouse(x, y, ident, repetitions=1):
    record = pack("<HBBbb", 0x8000 | ident, 0, 48, 1, 1)
    sector = pack("<HHBB", 0, 0, 8, 8) + record * repetitions
    island = pack("<4HI", x-1, y-1, 8, 8, 0) + _chunk(b"PROD2", sector)
    return _chunk(b"INSEL5", island)


def _leg(port, job, flags, endpoint, bearing):
    stop = _field(b"ENTRY", pack("<BBHH", 9, endpoint, *port))
    instruction = pack("<HHHHHHH", 0, 50, 30, flags, *port, 0)
    trade = _field(b"ENTRY", bytes((10, job)) + _field(b"TRADE", instruction))
    start = 3 if endpoint == 0 else 23
    points = b"".join(_field(b"ENTRY", pack("<BBff", 8, start + i, 53., 366.+i*bearing))
                     for i in range(20))
    return stop + trade + points


def _fixture(cursor=None):
    route = _leg((62, 347), 1, 0x108, 0, 1) + _leg((228, 669), 43, 0, 2, -1)
    if cursor is not None:
        route += _field(b"POS", pack("<H", cursor))
    ship = pack("<HHIff", 180, 1501, 0, 56.5, 335.5)
    ship += _field(b"HEAD", bytes(8) + b"\x0c" + bytes(7)) + _field(b"WAREN", bytes(32))
    private = _field(b"NAME", b"Original\0") + _field(b"ROUTE", route)
    ship += _field(b"PRIVAT", private) + _field(b"TASK", pack("<Q", 3))
    player = _field(b"PROFIL", b"venlaboff\0") + _field(b"ALIAS", b"HUMAN\0")
    towns = _town(b"Hypatia", 70) + _town(b"Feria", 40)
    return _chunk(b"ANNOADDON1", _chunk(b"GUID", bytes(range(16))) +
                  _chunk(b"ALIASNAME", bytes(128)) + _chunk(b"WARETYPE", b"stock") +
                  _warehouse(62, 347, 1306) + _warehouse(228, 669, 1306, 2) +
                  _chunk(b"SPIELER", bytes(8) + player) +
                  _chunk(b"SPIELER", bytes(8) + towns + _field(b"SCHIFF", ship)))


class FreightTest(unittest.TestCase):
    def setUp(self):
        self.donor = _fixture()
        goods = patch.dict(foundation.GOODS, {False: sha256(b"stock").hexdigest()})
        pin = patch.object(freight, "_DONOR", sha256(self.donor).hexdigest())
        for context in (goods, pin):
            context.start()
            self.addCleanup(context.stop)
        self.start = freight.build(self.donor)

    def test_native_task_and_two_independent_towns(self):
        self.assertIn(_town(b"Hypatia", 70) + _town(b"Feria", 40), self.start)
        self.assertIn(_warehouse(228, 669, 1471, 2), self.start)
        self.assertIn(_warehouse(62, 347, 1306), self.start)
        self.assertIn(pack("<HHIff", 180, 1502, 0, 56.5, 335.5), self.start)
        self.assertIn(_field(b"HEAD", bytes(16)), self.start)
        self.assertIn(_field(b"NAME", b"Voyager\0"), self.start)
        self.assertIn(_field(b"TASK", pack("<Q", 3)), self.start)
        self.assertIn(_field(b"TRADE", pack("<7H", 0, 5, 41, 0, 62, 347, 0)), self.start)
        self.assertIn(_field(b"TRADE", pack("<7H", 0, 5, 41, 0x108, 228, 669, 0)), self.start)
        self.assertEqual(freight.report(self.start)["aboard_t"], 0)

    def test_independent_inventory_and_native_waypoint_centring(self):
        donor = _fixture(cursor=2)
        with patch.object(freight, "_DONOR", sha256(donor).hexdigest()):
            at_sea = freight.build(donor)
        at_sea = at_sea.replace(pack("<ff", 53, 366), pack("<ff", 50.5, 367.5), 1)
        at_sea = at_sea.replace(_town(b"Hypatia", 70), _town(b"Hypatia", 65))
        at_sea = at_sea.replace(_field(b"WAREN", bytes(32)),
                                _field(b"WAREN", pack("<HH", 41, 5) + bytes(28)))
        loaded = freight.compare([self.start, at_sea])
        self.assertNotEqual(loaded["samples"][0]["path"], loaded["samples"][1]["path"])
        self.assertEqual(loaded["samples"][1]["cursor"], 2)
        self.assertEqual(loaded["change"], {"hypatia_t": -5, "feria_t": 0, "aboard_t": 5})
        arrived = self.start.replace(_town(b"Feria", 40), _town(b"Feria", 45))
        self.assertEqual(freight.compare([at_sea, arrived])["change"],
                         {"hypatia_t": 5, "feria_t": 5, "aboard_t": -5})

    def test_changed_warehouse_world_or_route_cannot_be_compared(self):
        control = freight.build(self.donor, control=True)
        self.assertEqual(freight.report(control)["feria_warehouse"], 1306)
        for sample in (control, self.start.replace(bytes(range(16)), bytes(16), 1),
                       self.start.replace(pack("<BBff", 8, 3, 53., 366.),
                                          pack("<BBff", 8, 7, 53., 366.), 1)):
            with self.assertRaisesRegex(ValueError, "Compare only"):
                freight.compare([self.start, sample])

    def test_changed_donor_profile_order_cargo_or_actor_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "fixture"):
            freight.build(self.start)
        for old, new in ((b"stock", b"other"), (b"venlaboff", b"venlabON!"),
                         (b"Voyager", b"Another"), (pack("<Q", 3), pack("<Q", 2)),
                         (pack("<7H", 0, 5, 41, 0, 62, 347, 0),
                          pack("<7H", 0, 5, 42, 0, 62, 347, 0)),
                         (_field(b"WAREN", bytes(32)),
                          _field(b"WAREN", pack("<HH", 42, 5) + bytes(28)))):
            with self.subTest(old=old), self.assertRaises(ValueError):
                freight.report(self.start.replace(old, new))

    def test_never_overwrite_an_existing_sample(self):
        with TemporaryDirectory() as work, patch.object(freight, "_TRIAL", Path(work)):
            source = Path(work) / "donor.sav"
            source.write_bytes(self.donor)
            path = freight.create(source)
            self.assertEqual(path.read_bytes(), self.start)
            with self.assertRaises(FileExistsError):
                freight.create(source)
            self.assertEqual(source.read_bytes(), self.donor)
            self.assertEqual(path.read_bytes(), self.start)

    def test_existing_game_without_trial_profile_or_fixed_port_positions(self):
        trial = self.start.replace(b"venlaboff", b"elsewhere")
        for before, after in (((228, 669), (201, 650)), ((227, 668), (200, 649))):
            trial = trial.replace(pack("<HH", *before), pack("<HH", *after))
        info = freight.inspect(trial)
        self.assertEqual([port["point"] for port in info["ports"]], [(62, 347), (201, 650)])
        self.assertTrue(info["merchants"][0]["can_adapt"])
        copy = freight.adapt(trial, ship=180, good=41, tons=7, load=(62, 347), unload=(201, 650))
        self.assertEqual([j["tons"] for j in freight.inspect(copy)["merchants"][0]["orders"]],
                         [7, 7])
        expected = trial.replace(_chunk(b"ALIASNAME", b"Venice Freight 23".ljust(128, b"\0")),
                                 _chunk(b"ALIASNAME", b"Freight 180 - 7 t".ljust(128, b"\0")))
        for flags, port in ((0, (62, 347)), (0x108, (201, 650))):
            expected = expected.replace(pack("<7H", 0, 5, 41, flags, *port, 0),
                                        pack("<7H", 0, 7, 41, flags, *port, 0))
        self.assertEqual(copy, expected)

    def test_reject_occupied_stopped_unowned_or_mismatched_ship(self):
        args = dict(ship=180, good=41, tons=12, load=(62, 347), unload=(228, 669))
        for override in (dict(ship=181), dict(good=30), dict(load=(62, 348)),
                         dict(unload=(228, 660)), dict(tons=51), dict(tons=0), dict(tons=5)):
            with self.subTest(override=override), self.assertRaises(ValueError):
                freight.adapt(self.start, **(args | override))
        for old, new in ((b"KONTID", b"OTHER\0"),
                         (_field(b"TASK", pack("<Q", 3)), _field(b"TASK", bytes(8))),
                         (_field(b"WAREN", bytes(32)),
                          _field(b"WAREN", pack("<HH", 41, 5) + bytes(28)))):
            sample = self.start.replace(old, new, 1)
            self.assertFalse(freight.inspect(sample)["merchants"][0]["can_adapt"])
            with self.assertRaises(ValueError):
                freight.adapt(sample, **args)

    def test_quantity_trials_remain_separate_and_require_a_valid_cursor(self):
        trial = freight.adapt(self.start, ship=180, good=41, tons=8,
                              load=(62, 347), unload=(228, 669))
        self.assertEqual(freight.report(trial)["order_t"], 8)
        with self.assertRaises(ValueError):
            freight.compare([self.start, trial])
        broken = _fixture(cursor=44)
        with patch.object(freight, "_DONOR", sha256(broken).hexdigest()):
            with self.assertRaisesRegex(ValueError, "route cursor"):
                freight.build(broken)

    def test_duplicate_checkpoints_cannot_count_as_distinct_and_extra_humans_are_refused(self):
        copies = freight.compare([self.start, self.start])
        self.assertEqual(copies["distinct_saves"], 1)
        guest = _chunk(b"SPIELER", pack("<II", 0, 1) + _field(b"ALIAS", b"HUMAN2\0"))
        network = _chunk(b"ANNOADDON1", self.start[16:] + guest)
        with self.assertRaisesRegex(ValueError, "single-player"):
            freight.inspect(network)

    def test_output_is_always_a_new_local_save(self):
        with TemporaryDirectory() as work, patch.object(freight, "_TRIAL", Path(work)):
            for name in ("../escape.sav", "deeper/name.sav", "x:esc.sav", "x.txt", "NUL.sav"):
                with self.subTest(name=name), self.assertRaises((ValueError, RuntimeError)):
                    freight._write(name, self.start)
            self.assertEqual(list(Path(work).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
