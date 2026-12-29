"""Prove the houseboat refit changes only one hull and the save's display title."""

from hashlib import sha256
import os
from pathlib import Path
from struct import pack, unpack_from
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation, venetian_vessel as boat
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.culture_buildings.freight_routes import _field
from anno1503_overhaul.world_island_catalogue import _chunks
from anno1503_overhaul.world_runtime_build import PE, STOCK_SHA256
from test_culture_freight import _town, _warehouse


def _ship(number=180, hull=1502, position=(56.5, 335.5), cannon=0, cargo=bytes(32),
          order=b"", extra=b""):
    private = _field(b"NAME", b"Voyager\0") + _field(b"VERK", b"\xff\xff") + order
    header = pack("<HHIff", number, hull, 512, *position)
    head = bytes(8) + bytes([cannon]) + bytes(7)
    return _field(b"SCHIFF", header + _field(b"HEAD", head) + _field(b"WAREN", cargo)
                  + _field(b"PRIVAT", private) + extra)


def _save(warehouse=1471, ship=None, title=b"Original", other=b"", player=b"HUMAN\0"):
    header = (pack("<II", 8, 29137) + b"Tester\0").ljust(108, b"\0")
    person = (_field(b"HEAD", header) + _field(b"VOLK", b"SPIELER\0") +
              _field(b"PROFIL", b"Tester\0") + _field(b"ALIAS", player))
    fleet = _ship(181) + (_ship() if ship is None else ship)
    return _chunk(b"ANNOADDON1", _chunk(b"GUID", bytes(range(16))) +
                  _chunk(b"ALIASNAME", title.ljust(128, b"\0")) + _chunk(b"WARETYPE", b"stock") +
                  _warehouse(62, 347, warehouse, 2) + _chunk(b"SPIELER", bytes(8) + person) +
                  _chunk(b"SPIELER", bytes(8) + _town(b"Hypatia", 20) + fleet) + other)


class Commission(unittest.TestCase):
    def setUp(self):
        goods = patch.dict(foundation.GOODS, {False: sha256(b"stock").hexdigest()})
        goods.start()
        self.addCleanup(goods.stop)

    def test_one_for_one_at_all_three_venetian_warehouse_tiers(self):
        for terminal in (2805, 1470, 1471):
            original = _save(terminal)
            result = boat.commission(original, 180)
            self.assertEqual(result, _save(terminal, _ship(hull=1509), b"Venetian cargo boat 180"))
            self.assertEqual(len(result), len(original))
            with self.assertRaisesRegex(ValueError, "small merchant"):
                boat.commission(result, 180)

    def test_empty_idle_unarmed_player_owned_merchant_required(self):
        for ship in (b"", _ship(179), _ship()*2, _ship(hull=1503), _ship(cannon=1),
                     _ship(cargo=bytes(64)), _ship(cargo=pack("<HH", 41, 5)+bytes(28)),
                     _ship(order=_field(b"ROUTE", bytes(70))),
                     _ship(extra=_field(b"TASK", pack("<Q", 3))),
                     _ship(extra=_field(b"SOLDAT", bytes(12))), _field(b"SCHIFF", b"\xb4")):
            with self.assertRaises(ValueError):
                boat.commission(_save(ship=ship), 180)
        for number in (-1, 65535, "180", False):
            with self.assertRaises(ValueError):
                boat.commission(_save(), number)
        enemy = _chunk(b"SPIELER", pack("<II", 0, 3) + _ship())
        with self.assertRaises(ValueError):
            boat.commission(_save(ship=b"", other=enemy), 180)

    def test_owned_harbour_world_and_profile_checks(self):
        outsider = _chunk(b"SPIELER", pack("<II", 0, 1) + _field(b"ALIAS", b"HUMAN2\0"))
        for raw in (_save(1306), _save(player=b"AI\0"), _save(other=outsider),
                    _save().replace(b"Tester", b"Stray!", 1),
                    _save().replace(b"stock", b"other"), _save().replace(b"ANNOADDON1", b"ANNOCLASS1"),
                    _save().replace(b"KONTID", b"NODOCK"), _save()[:-1],
                    _save(ship=_ship(position=(float("nan"), 347))),
                    _save(ship=_ship(position=(78.01, 347)))):
            with self.assertRaises(ValueError):
                boat.commission(raw, 180)
        self.assertIn(_ship(hull=1509, position=(78, 347)),
                      boat.commission(_save(ship=_ship(position=(78, 347))), 180))

    def test_exclusive_output_and_no_source_or_profile_edits(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            source = folder / "source.sav"
            source.write_bytes(_save())
            with patch.object(boat, "_TRIAL", folder / "test"):
                target = boat.create(source, 180, "result.sav")
                self.assertEqual(target.read_bytes(), boat.commission(source.read_bytes(), 180))
                with self.assertRaises(FileExistsError):
                    boat.create(source, 180, "result.sav")
                for bad in ("../source.sav", "other/sub.sav", "bad.txt", "CON.sav"):
                    with self.assertRaises((ValueError, RuntimeError)):
                        boat.create(source, 180, bad)
                self.assertEqual(source.read_bytes(), _save())


@unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Needs a licensed stock fixture")
class LicensedFigures(unittest.TestCase):
    def image(self, name):
        image = (Path(os.environ["ANNO_CULTURE_STOCK"]) / name).read_bytes()
        self.assertEqual(sha256(image).hexdigest(), STOCK_SHA256[name])
        return image

    def ships(self, name):
        from anno1503_overhaul.filesystem import file_sha
        from anno1503_overhaul.navy import ASSETS
        path = Path(os.environ["ANNO_CULTURE_STOCK"]) / name
        self.assertEqual(file_sha(path), ASSETS[name])
        with path.open("rb") as stream:
            start = stream.read(32)
            self.assertEqual(start[16:28], b"FIGUREN" + bytes(5))
            data = stream.read(unpack_from("<I", start, 28)[0])
        return {unpack_from("<I", body, 4)[0]: dict(_chunks(body, 8, len(body)))
                for tag, body in _chunks(data, 0, len(data))
                if tag == b"ENTRY" and unpack_from("<I", body, 4)[0] in (1502, 1509)}

    def test_addon_refit_balances_hold_structure_speed_and_ordinary_shipyard_cost(self):
        for name in ("FigurenHeader.dat", "Figuren.dat", "Figuren.addon"):
            entries = self.ships(name)
            for ident, speed in ((1502, .036), (1509, .030)):
                ship = entries[ident]
                self.assertEqual(ship[b"BEWOHNTYPE"], b"SHIP\0")
                self.assertEqual(ship[b"BAUWARE"], b"HOLZ\0STOFFE\0SEILE\0")
                self.assertAlmostEqual(unpack_from("<f", ship[b"HEAD"], 4)[0], speed)
                logic = ship[b"LOGIC"]
                self.assertEqual((logic[19], logic[17], logic[20]), (4, 50, 2))
                self.assertEqual(unpack_from("<H8x3B", logic, 22), (1500, 15, 8, 5))
            self.assertEqual(entries[1509][b"PATH"], b"Schiffe\\Hausboot\\\0")
            self.assertEqual(entries[1509][b"WARE"], b"HANDELSCHIFF2\0")

    def test_stock_order_and_preview_tables_use_all_six_yard_slots(self):
        view = PE(self.image("View.dll"))
        for compare, table in ((0x7d99b, 0x7da4c), (0x7f072, 0x7fb5c)):
            self.assertEqual(view.read(compare+2, 3), b"\x05\x0f\x87")
            options = []
            for target in unpack_from("<6I", view.read(table, 24)):
                offset = 8 if target == 0x7f16c else 3
                self.assertEqual(view.read(target+offset, 1), b"\xba")
                options.append(unpack_from("<I", view.read(target+offset+1, 4))[0])
            self.assertEqual(options, [1502, 1505, 1503, 1504, 1506, 1501])
        world = PE(self.image("AnnoWelt.dll"))
        self.assertEqual(list(unpack_from("<12H", world.read(0xf97a0, 24))[::2]), options)
        # The yard checks GetCost(1, 0) against the treasury before GetCost(0, i)
        # against each of the three materials. Both use vtable entry +0x130.
        self.assertEqual(world.read(0x87403, 11), bytes.fromhex("418d500141ff9130010000"))
        self.assertEqual(world.read(0x87427, 8), bytes.fromhex("8b87980000003bd8"))
        self.assertEqual(world.read(0x8744b, 6), bytes.fromhex("ff9030010000"))

    def test_native_loader_and_shipyard_queries(self):
        try:
            import pefile
            import unicorn
            from unicorn import x86_const as x
        except ImportError:
            self.skipTest("Requires optional PE and Unicorn tools")
        # Use the same post-read instructions as test_navy_combat. No hooks
        # or world state are needed for the unmodified stock figure methods.
        pe = pefile.PE(data=self.image("AnnoGame.dll"))
        base = pe.OPTIONAL_HEADER.ImageBase
        image = pe.get_memory_mapped_image()
        vm = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        vm.mem_map(base, (len(image)+4095) & ~4095)
        vm.mem_write(base, image)
        stop, stack, figure = 0x41000000, 0x41001000, 0x41002000
        vm.mem_map(stop, 0x3000)
        vm.mem_write(stack, pack("<Q", stop))

        def read(slot, selector=0, item=0):
            target, = unpack_from("<Q", image, 0x21038+slot)
            vm.reg_write(x.UC_X86_REG_RSP, stack)
            vm.reg_write(x.UC_X86_REG_RCX, figure)
            vm.reg_write(x.UC_X86_REG_RDX, selector)
            vm.reg_write(x.UC_X86_REG_R8, item)
            vm.emu_start(target, stop, count=36)
            self.assertEqual(vm.reg_read(x.UC_X86_REG_RIP), stop)
            return vm.reg_read(x.UC_X86_REG_EAX)

        for ident, fields in self.ships("FigurenHeader.dat").items():
            vm.mem_write(figure, pack("<QII", base+0x21038, ident, 0x71) + bytes(512))
            for key, offset, start, end in ((b"HEAD", 0x40, 0x14d3b, 0x14d7a),
                                            (b"LOGIC", 0x60, 0x14f9e, 0x15140)):
                vm.mem_write(stack+offset, fields[key])
                vm.reg_write(x.UC_X86_REG_RSP, stack)
                vm.reg_write(x.UC_X86_REG_RBP, stack+0x100)
                vm.reg_write(x.UC_X86_REG_RSI, figure)
                vm.emu_start(base+start, base+end, count=200)
                self.assertEqual(vm.reg_read(x.UC_X86_REG_RIP), base+end)
            self.assertEqual((read(0x118, 0), read(0x110), read(0x118, 1)), (4, 50*256, 2))
            self.assertEqual(read(0x130, 1), 1500)
            self.assertEqual([read(0x130, 0, i) for i in range(3)], [15*256, 8*256, 5*256])


if __name__ == "__main__":
    unittest.main()
