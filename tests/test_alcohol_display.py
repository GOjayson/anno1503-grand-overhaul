"""Alcohol display checks. Optional native tests run in an in-memory AMD64 VM."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import alcohol_display as display, alcohol_house
from anno1503_overhaul.food_supply import relocation_entries
from anno1503_overhaul.world_native import _pe, checksum
from anno1503_overhaul.world_runtime_build import PE


GOODS = (26, 24, 40, 25, 45, 27, 28, 29, 54, 55, *range(30, 40))
HOUSE_SLOTS = {0x128: "house_create", 0xF0: "house_layout", 0xE0: "house_set",
               0x140: "house_tick", 0x148: "house_update"}
HOOKS = (0xAD708, 0xAD6D0, 0xAD770, *(0xB1758 + slot for slot in HOUSE_SLOTS))


def original():
    path = Path(os.environ.get("ANNO_ALCOHOL_FOOD",
                               ROOT / ".local/game-copies/Food 0.6 Development")) / "View.dll"
    if not path.is_file():
        raise unittest.SkipTest("The local Food 0.6 View fixture is unavailable.")
    return path.read_bytes()


class ConsumerMenus(unittest.TestCase):
    def test_tables_keep_ordinary_goods_and_both_alternatives_once(self):
        self.assertEqual(display.CONSUMER_GOODS, GOODS)
        code = display._category_code()
        self.assertEqual(len(code), 160)
        lookup = code[96:128]
        self.assertEqual(tuple(lookup[good - 24] for good in GOODS), GOODS[1:] + (56,))
        self.assertEqual(len(set(GOODS)), 20)
        self.assertTrue(set(GOODS).isdisjoint(range(46, 54)))

    def test_unrecognized_inputs_are_refused(self):
        for raw in (None, b"", bytearray(b"MZ"), b"MZ" + bytes(400)):
            with self.assertRaises(ValueError):
                display.transform_view(raw)

    def test_only_reviewed_sites_and_panel_metadata_change(self):
        raw = original()
        output = display.transform_view(raw)
        self.assertEqual(hashlib.sha256(output).hexdigest(), display.VIEW_SHA256)
        old, new = PE(raw), PE(output)
        section = new.sections[-1]
        self.assertEqual(new.sections[:-1], old.sections)
        self.assertEqual(section["name"], ".drinks")
        self.assertEqual(section["flags"], 0x60000020)
        self.assertEqual(section["raw"], len(raw))
        self.assertEqual(section["rva"], old.image_size)
        self.assertEqual(len(output), len(raw) + section["raw_size"])
        self.assertEqual(new.image_size, (old.image_size + section["virtual"] + 4095) & ~4095)
        self.assertLess(old.function_table(), new.function_table())
        self.assertEqual(relocation_entries(old), relocation_entries(new))
        for i in range(16):
            if i != 3:
                self.assertEqual(old.directory(i), new.directory(i))
        entries = new.function_table() - old.function_table()
        symbols = alcohol_house.exports(new)
        image_base, = new.unpack("<Q", new.optional + 24)
        targets = {site: struct.unpack("<Q", new.read(site, 8))[0] - image_base
                   for site in HOOKS}
        self.assertEqual(len(set(targets.values())), len(HOOKS))
        self.assertLessEqual(set(targets.values()), {start for start, _, _ in entries})
        for slot, symbol in HOUSE_SLOTS.items():
            self.assertEqual(targets[0xB1758 + slot], symbols[symbol])
        self.assertNotIn(symbols["house_drinks"], targets.values())
        for start, end, unwind in entries:
            self.assertTrue(section["rva"] <= start < end <= new.directory(3)[0])
            self.assertTrue(section["rva"] <= unwind < new.directory(3)[0])
            self.assertEqual(new.read(unwind, 1), b"\x01")
        self.assertEqual(list(struct.iter_unpack("<III", new.read(*new.directory(3)))),
                         sorted(new.function_table()))
        self.assertEqual(new.unpack("<I", new.optional + 64), (checksum(output),))
        header = _pe(raw)["table"] + 40 * len(old.sections)
        allowed = set()
        for pos, size in ((new.pe + 6, 2), (new.optional + 4, 4), (new.optional + 56, 4),
                          (new.optional + 64, 4), (new.optional + 136, 8), (header, 40)):
            allowed.update(range(pos, pos + size))
        for rva, size in ((0xDEA60, 160), (0xDEB40, 80), (0x98E18, 21),
                          *((site, 8) for site in HOOKS), (0x62D42, 9),
                          (0x3A66B, 1), (0x67AD8, 1), (0x7B3A0, 1)):
            at = new.offset(rva, size)
            allowed.update(range(at, at + size))
        self.assertLessEqual({i for i, pair in enumerate(zip(raw, output))
                              if pair[0] != pair[1]}, allowed)
        for candidate in (output, raw[:-1] + bytes([raw[-1] ^ 1]), bytearray(raw)):
            with self.assertRaises(ValueError):
                display.transform_view(candidate)


class NativeConsumerMenus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import unicorn
            from unicorn import x86_const
        except ImportError as exc:
            raise unittest.SkipTest("Optional Unicorn instruction fixtures unavailable.") from exc
        cls.vm, cls.x = unicorn, x86_const
        cls.view = PE(display.transform_view(original()))

    def start(self, base):
        self.base = base
        self.cpu = self.vm.Uc(self.vm.UC_ARCH_X86, self.vm.UC_MODE_64)
        self.cpu.mem_map(base, self.view.image_size)
        for section in self.view.sections:
            rva = section["rva"]
            self.cpu.mem_write(base + rva, self.view.read(rva, section["raw_size"]))
        self.cpu.mem_map(0x41000000, 0x10000)
        self.write(RSP=0x41008000)

    def write(self, **values):
        for reg, value in values.items():
            self.cpu.reg_write(getattr(self.x, "UC_X86_REG_" + reg), value)

    def read(self, reg):
        return self.cpu.reg_read(getattr(self.x, "UC_X86_REG_" + reg))

    def execute(self, start, end):
        self.cpu.emu_start(self.base + start, self.base + end, count=2000)
        self.assertEqual(self.read("RIP"), self.base + end)
        self.assertEqual(self.read("RSP"), 0x41008000)

    def test_grid_city_and_ship_consumer_order_and_weapon_bounds(self):
        self.start(0x190000000)
        # Execute both real CALL/JLE pairs, including each final loop exit.
        for reg, start, again, end in (("RDI", 0x39677, 0x393E0, 0x39682),
                                       ("RSI", 0x78EDC, 0x78CD0, 0x78EE7)):
            self.write(**{reg: 26})
            for expected in GOODS[1:] + (56,):
                self.execute(start, again if expected < 56 else end)
                self.assertEqual(self.read(reg), expected)
        for reg, start, again, end in (("RDI", 0x3A667, 0x3A3D0, 0x3A672),
                                       ("R14", 0x67AD2, 0x678F0, 0x67ADF),
                                       ("RSI", 0x7B39C, 0x7B190, 0x7B3A7)):
            self.write(**{reg: 46})
            for expected in range(47, 55):
                self.execute(start, again if expected < 54 else end)
                self.assertEqual(self.read(reg), expected)
        # Search, selection and redraw have three independent native readers.
        for index, good in enumerate(GOODS):
            self.write(RDX=good)
            self.execute(0x659B9, 0x659ED)
            self.assertEqual(self.read("R9"), index)
        for offset in (0, 4, 8, 12):
            for start, end in ((0x65A82, 0x65A90), (0x65C98, 0x65CA3)):
                self.write(R14=offset, RSI=offset)
                self.execute(start, end)
                visible = struct.unpack("<8I", self.cpu.mem_read(self.read("R15"), 32))
                self.assertEqual(visible, GOODS[offset:offset + 8])

    def test_ship_automatic_tab_selection(self):
        self.start(0x190000000)
        for good in range(26, 57):
            self.write(R14=good)
            if good <= 40 or good in (54, 55):
                self.execute(0x62CDD, 0x62CE6)  # consumer tab and search
            elif good == 56:
                self.execute(0x62CDD, 0x62D78)  # outside warehouse range
            else:
                self.execute(0x62CDD, 0x62D53)
                self.assertEqual(struct.unpack("<I", self.cpu.mem_read(0x41008038, 4)),
                                 (1 if good <= 45 else 3,))

    def test_native_service_has_no_misleading_fourth_number(self):
        self.start(0x245000000)
        view, tavern, definition = 0x41000000, 0x41001000, 0x41002000
        prod_vt, def_vt, methods = 0x41003000, 0x41004000, 0x41005000

        def pointer(where, value):
            self.cpu.mem_write(where, struct.pack("<Q", value))

        pointer(view + 0x7F8, tavern)
        pointer(tavern, prod_vt)
        pointer(definition, def_vt)
        # Only the object boundaries are substitutes. The panel loads the
        # definition and formats whole tons of Vodka itself.
        pointer(def_vt + 0x168, methods)
        self.cpu.mem_write(methods, bytes.fromhex("b8 1d000000 c3"))  # input 29
        pointer(prod_vt + 0x180, methods + 16)
        self.cpu.mem_write(methods + 16, bytes.fromhex("0fb74128 c3"))  # physical buffer
        pointer(prod_vt + 0x168, methods + 32)
        self.cpu.mem_write(methods + 32, bytes.fromhex("33c0 c3"))  # no secondary stock
        pointer(prod_vt + 0x150, methods + 48)
        # Record the output ID seen by the generic World stock query.
        self.cpu.mem_write(methods + 48, bytes.fromhex("89510c 8b4108 c3"))
        for vodka, available in ((0, 0), (0, 512), (512, 512), (300, 1277), (0, 131070)):
            self.cpu.mem_write(tavern + 0x28, struct.pack("<H", vodka))
            self.cpu.mem_write(tavern + 8, struct.pack("<II", available, 0))
            self.write(RDI=definition, RSI=view, RAX=76)
            self.execute(0x56359, 0x56398)
            self.assertEqual(self.read("RCX"), vodka // 256)
            self.assertEqual(self.read("R14"), 76)
            self.execute(0x564DE, 0x5653A)
            self.assertEqual(self.read("RAX"), self.base + 0xA1E31)
            self.assertEqual(struct.unpack("<I", self.cpu.mem_read(tavern + 12, 4)), (0,))
            self.assertEqual(self.read("R13"), 0)
        for service in range(77, 91):
            self.write(R14=service)
            self.execute(0x564DE, 0x5653A)
            self.assertEqual(self.read("RAX"), self.base + 0xA1E31)
            self.assertEqual(self.read("R13"), service - 76)
        for good in (26, 29, 54, 55):
            self.write(R14=good)
            self.execute(0x564DE, 0x5652F)
            self.assertEqual(struct.unpack("<I", self.cpu.mem_read(tavern + 12, 4)), (good,))

    def test_service_76_selects_the_tavern_panel_by_output_good(self):
        # Both WIRT templates output WIRTSHAUS. The functional Pirate
        # Tavern also uses the small template. There is no building-ID test.
        self.start(0x245000000)
        parent, definition, table = 0x41000000, 0x41001000, 0x41002000
        self.cpu.mem_write(definition, struct.pack("<Q", table))
        self.cpu.mem_write(table + 0x160, struct.pack("<Q", table + 0x200))
        self.cpu.mem_write(table + 0x200, bytes.fromhex("b8 4c000000 c3"))
        self.write(RBX=parent, RDI=definition)
        self.execute(0x3D111, 0x3D53B)
        self.assertEqual(self.read("RDI"), 12)
        self.assertEqual(self.cpu.mem_read(parent + 0x7F0, 1), b"\x0c")
        # Check the corresponding panel type and registration slot, then
        # follow the factory switch to its WirtsHaus constructor.
        self.execute(0x3ECF3, 0x3ED0F)
        self.assertEqual(self.read("RDX"), 0xA25)
        self.execute(0x3ED1D, 0x3ED2E)
        self.assertEqual(self.read("R8"), 12)
        self.write(RDX=0xA25, R8=0x41004000)
        self.execute(0x1FC5D, 0x20A72)
        self.write(RBX=definition, RDI=0x41004000)
        self.execute(0x20AAE, 0x20ABB)
        self.assertEqual(self.cpu.mem_read(definition, 8), struct.pack("<Q", self.base + 0xAD5E0))

    def test_tavern_refreshes_local_stocks_capacities_and_selling_prices(self):
        for base in (0x180000000, 0x245000000):
            with self.subTest(base=hex(base)):
                self.start(base)
                self.replay_tavern()

    def replay_tavern(self):
        base, vm = self.base, self.cpu
        view, tavern, definition = 0x41000000, 0x41001000, 0x41002000
        prod_vt, def_vt, tile_vt = 0x41003000, 0x41004000, 0x41005000
        caption_vt, frame_vt = tile_vt + 0x200, tile_vt + 0x400
        controls, vector, callbacks = 0x41009000, 0x4100B000, 0x4100C000
        vm.mem_map(0x42000000, 0x10000)
        world, citymap, area, game, rules = (0x42000000 + 0x1000 * i for i in range(5))
        prices = 0x42006000
        sales_tooltip = 0x4100F000
        view_vt = base + 0xAD5E0
        created, sizes, positions, properties, reads = [], {}, {}, {}, []
        drinks = (29, 54, 55)

        def pointer(at, value):
            vm.mem_write(at, struct.pack("<Q", value))

        def load(at):
            return struct.unpack("<Q", vm.mem_read(at, 8))[0]

        def caption(index):
            at = controls + index * 0x100 + 0xA8
            start, end = load(at), load(at + 8)
            self.assertLessEqual(end - start, 64)
            self.assertEqual(vm.mem_read(end - 1, 1), b"\0")
            return bytes(vm.mem_read(start, end - start - 1))

        def invoke(target, *args):
            stack = 0x41008008
            pointer(stack, callbacks + 512)
            self.write(RCX=view, RDX=args[0] if args else 0, R8=args[1] if args else 0,
                       RSP=stack)
            vm.emu_start(target, callbacks + 512, count=20000)
            self.assertEqual(self.read("RIP"), callbacks + 512)
            self.assertEqual(self.read("RSP"), stack + 8)

        # Map actual panel methods at the preferred and a relocated base.
        preferred, = self.view.unpack("<Q", self.view.optional + 24)
        for offset in (0x50, 0x128, 0xF0, 0x190):
            pointer(view_vt + offset, load(view_vt + offset) + base - preferred)
        pointer(view, view_vt)
        pointer(view + 0x6C8, controls)
        pointer(view + 0x750, vector)
        pointer(view + 0x758, vector + 20 * 8)
        pointer(view + 0x7F8, tavern)
        pointer(view + 0x7E8, world)
        pointer(view + 0x7C8, game)
        pointer(tavern, prod_vt)
        pointer(definition, def_vt)
        for obj in (world, citymap, area, game, rules):
            pointer(obj, obj + 0x400)
        for i in range(26):
            control = controls + i * 0x100
            if i in (12, 21, 22):
                pointer(control, frame_vt)
            elif i == 11 or i >= 15:
                pointer(control, caption_vt)
                # Model B1C's allocated text vector with room for all captions.
                pointer(control + 0xA8, control + 0xC0)
                pointer(control + 0xB0, control + 0xCA)
                pointer(control + 0xB8, control + 0x100)
            else:
                pointer(control, tile_vt)
            if i < 13:
                pointer(vector + 8 * i, control)
        pointer(controls + 12 * 0x100 + 0xA0, 0x1234)
        pointer(controls + 11 * 0x100 + 0x90, sales_tooltip)
        vm.mem_write(sales_tooltip, b"Sales revenue\0")
        for i, good in enumerate(drinks):
            pointer(base + 0xCE010 + good * 8, 0x4100D000 + 32 * good)
            vm.mem_write(0x4100D000 + 32 * good, (b"Wodka", b"Bier", b"Rum")[i] + b"\0")
            vm.mem_write(base + 0xCE490 + 12 * (3 if i == 0 else 140 + i),
                         struct.pack("<III", good, 700 + i, 800 + i))

        # Substitute the renderer, Welt, the pre-existing 13-widget constructor
        # and the allocator. Keep View's registration, layout, service, price
        # lookup, and call from object selection into live update.
        vm.mem_write(base + 0x5E870, b"\x31\xc0\xc3")
        vm.mem_write(base + 0x1F3C0, b"\xc3")
        vm.mem_write(base + 0xDA20, b"\xc3")

        def grow(cpu, address, size, data):
            self.assertEqual(self.read("RCX"), view + 0x750)
            old, end = load(view + 0x750), load(view + 0x758)
            new = old + 512
            vm.mem_write(new, bytes(vm.mem_read(old, end - old)))
            vm.mem_write(old, bytes(end - old))
            pointer(view + 0x750, new)
            pointer(view + 0x758, new + self.read("RDX") * 8)

        vm.hook_add(self.vm.UC_HOOK_CODE, grow, begin=base + 0xDA20, end=base + 0xDA20)
        slots = (view_vt + 0x178, tile_vt + 0x30, tile_vt + 0x80, tile_vt + 0x58,
                 tile_vt + 0xA8, tile_vt + 0xC0, tile_vt + 0xA0, tile_vt + 0xB0,
                 tile_vt + 0xD0, prod_vt + 0xF0, prod_vt + 0x180, prod_vt + 0x190,
                 def_vt + 0x98, def_vt + 0x160, def_vt + 0x168, def_vt + 0x198,
                 base + 0xA1288, prod_vt + 0xB0, prod_vt + 0xB8, world + 0x520,
                 citymap + 0x520, area + 0x590, citymap + 0x4F0, game + 0x4E0,
                 rules + 0x410, base + 0xA13E0, base + 0xA1238)
        vm.mem_write(callbacks, b"\xc3" * len(slots))
        for i, slot in enumerate(slots):
            pointer(slot, callbacks + i)
        # Use the actual frame and caption property setters. In particular,
        # each stock and price must survive reuse of the formatting buffer.
        for vt, original in ((caption_vt, 0xA5360), (frame_vt, 0xA4C30)):
            vm.mem_write(vt, bytes(vm.mem_read(tile_vt, 0x100)))
            pointer(vt + 0xA0, load(base + original + 0xA0) + base - preferred)

        def dispatch(cpu, address, size, data):
            slot = slots[address - callbacks]
            obj, key, arg = self.read("RCX"), self.read("RDX"), self.read("R8")
            index = (obj - controls) // 0x100
            result = 0
            if slot == view_vt + 0x178:
                self.assertEqual(self.read("R9"), controls)
                pointer(arg, controls + (13 + len(created)) * 0x100)
                created.append(key)
            elif slot == tile_vt + 0x30:
                result = 0xB00
            elif slot == tile_vt + 0x80:
                self.assertEqual(index, key)
            elif slot == tile_vt + 0xA8:
                sizes[index] = (key, arg)
            elif slot == tile_vt + 0xC0:
                positions[index] = (key, arg)
            elif slot == tile_vt + 0xA0:
                value = load(arg + 8)
                if key == 0x1C4 and index in (4, 13, 14):
                    value = bytes(vm.mem_read(value, 16)).split(b"\0")[0]
                state = load(arg) & 0xFFFFFFFF if key == 0x1C9 else 0
                properties[index, key, state] = value
            elif slot == prod_vt + 0xF0:
                result = definition
            elif slot == prod_vt + 0x180:
                self.assertEqual(obj, tavern)
                reads.append(key)
                result = stock[drinks.index(key)]
            elif slot == def_vt + 0x98:
                pointer(arg + 8, 29 if key == 0x44D else 0)
            elif slot == def_vt + 0x160:
                result = 76
            elif slot == def_vt + 0x168:
                result = 29
            elif slot in (prod_vt + 0xB0, prod_vt + 0xB8):
                self.assertEqual(obj, tavern)
                result = 17 if slot == prod_vt + 0xB0 else 9
            elif slot == world + 0x520:
                result = citymap
            elif slot == citymap + 0x520:
                self.assertEqual((key, arg), (17, 9))
                result = area
            elif slot == area + 0x590:
                self.assertEqual(key, 7)
                result = climate
            elif slot == citymap + 0x4F0:
                self.assertEqual(key, 10)
                result = level
            elif slot == game + 0x4E0:
                result = rules
            elif slot == rules + 0x410:
                result = table
            elif slot == base + 0xA13E0:  # strcpy_s
                self.assertLessEqual(key, 64)
                vm.mem_write(obj, bytes(vm.mem_read(arg, key)))
            elif slot == base + 0xA1238:  # memset
                self.assertLessEqual(arg, 64)
                vm.mem_write(obj, bytes([key]) * arg)
                result = obj
            elif slot == base + 0xA1288:
                self.assertEqual(arg, 10)
                vm.mem_write(key, str(obj).encode() + b"\0")
                result = key
            self.write(RAX=result)

        vm.hook_add(self.vm.UC_HOOK_CODE, dispatch, begin=callbacks,
                    end=callbacks + len(slots) - 1)
        invoke(load(view_vt + 0x128))
        self.assertEqual(self.read("RAX"), 0)
        self.assertEqual(created, [0xB1A] * 2 + [0xB1C] * 6 + [0xB17] * 2 + [0xB1C] * 3)
        self.assertNotEqual(load(view + 0x750), vector)
        self.assertEqual(sizes, {13: (50, 50), 14: (50, 50), **dict.fromkeys(
            range(15, 21), (76, 15)), 21: (71, 34), 22: (71, 34),
            **dict.fromkeys(range(23, 26), (40, 15))})
        for i in (21, 22):
            self.assertEqual(load(controls + i * 0x100 + 0xA0), 0x1234)
        for i in range(21, 26):
            self.assertEqual(load(controls + i * 0x100 + 0x90), sales_tooltip)
        # B1C mode 1 right-aligns short strings like Rum at the edge.
        # Mode 2 is the native centered Tavern title and price alignment.
        for i in (*range(15, 21), *range(23, 26)):
            self.assertEqual(load(controls + i * 0x100 + 0xA0) & 0xFFFFFFFF, 2)
        for x, y in ((0, 0), (1440, 209)):
            vm.mem_write(vector + 256, struct.pack("<6f", x, y, 0, 250, 512, 0))
            invoke(load(view_vt + 0xF0), vector + 256, vector + 268)
            # The stone recess is part of the production backdrop and
            # cannot follow the portrait. Preserve the native offsets.
            self.assertEqual(positions[7], (x + 55, y + 143))
            self.assertEqual(positions[6], (x + 60, y + 153))
            self.assertEqual(positions[5], (x + 100, y + 54))
            self.assertEqual(positions[2], (x + 115, y + 105))
            self.assertEqual(positions[3], (x + 115, y + 283))
            for i, tile in enumerate((4, 13, 14)):
                center = x + 45 + i * 80
                self.assertEqual(positions[tile], (center - 25, y + 331))
                self.assertEqual(positions[15 + i], (center - 38, y + 382))
                self.assertEqual(positions[18 + i], (center - 38, y + 398))
                frame = (12, 21, 22)[i]
                self.assertEqual(positions[frame], (center - 35, y + 414))
                self.assertEqual(positions[23 + i], (center - 10, y + 424))
                for slot in (15 + i, 18 + i):
                    left, top = positions[slot]
                    width, height = sizes[slot]
                    self.assertEqual(left + width // 2, center)
                    self.assertGreaterEqual(left, x)
                    self.assertLessEqual(left + width, x + 245)
                    self.assertLessEqual(top + height, positions[frame][1])
                self.assertLess(positions[frame][1] + 34, y + 449)
            self.assertEqual(tuple(n & 0xFFFFFFFF for n in positions[11]), (0xFFFFD8F0,) * 2)

        # Old saves may have identical tariffs for all three goods. Refresh
        # between buildings without reconstructing the panel or writing rules.
        raw = struct.pack("<11H", 50, 50, 50, 55, 55, 55, 50, 0, 5, 10, 0)
        for good in drinks:
            vm.mem_write(prices + good * 26 + 4, raw)
        cases = (
            # definition, climate, world setting, table, stock, capacity, prices
            (1335, 0, 0, prices, (256, 511, 5120), 20, (50, 55, 60)),
            (1336, 0, 0, prices, (0, 7680, 1024), 30, (55, 60, 65)),
            (2957, 3, 2, prices, (5120, 0, 0), 20, (65, 70, 75)),
            (1336, 6, 1, prices, (7680, 511, 0), 30, (60, 65, 70)),
            (1335, 0, 0, 0, (0, 0, 0), 20, ("-", "-", "-")),
            (1335, 7, 0, prices, (0, 0, 0), 20, ("-", "-", "-")),
            (1335, 0, 4, prices, (0, 0, 0), 20, ("-", "-", "-")),
            (1335, 0, 3, prices, (0, 0, 0), 20, (50, 55, 60)),
        )
        for n, (ident, climate, level, table, stock, capacity, expected) in enumerate(cases):
            vm.mem_write(definition + 8, struct.pack("<H", ident))
            reads.clear()
            invoke(base + 0x56110 if not n else load(view_vt + 0x190))
            self.assertEqual(reads, [29, *drinks])  # shared producer reads Vodka first
            for i, tile in enumerate((4, 13, 14)):
                label = 0x4100D000 + drinks[i] * 32
                self.assertEqual(properties[tile, 0x198, 0] & 0xFFFFFFFF, 800 + i)
                self.assertEqual(properties[tile, 0x1C4, 0], b"")
                self.assertEqual(caption(15 + i), (b"Wodka", b"Bier", b"Rum")[i])
                self.assertEqual(caption(18 + i), f"{stock[i] >> 8}/{capacity} t".encode())
                self.assertEqual(caption(23 + i), str(expected[i]).encode())
                self.assertEqual(vm.mem_read(prices + drinks[i] * 26 + 4, len(raw)), raw)
                for state in (0, 1):
                    self.assertEqual(properties[tile, 0x1C9, state], label)
            self.assertEqual(properties[5, 0x1C4, 0], base + 0xA1E31)

        # A temporarily empty locale table must never pass null to a caption.
        for good in drinks:
            pointer(base + 0xCE010 + good * 8, 0)
        invoke(load(view_vt + 0x190))
        for i, fallback in enumerate((b"Vodka", b"Beer", b"Rum")):
            self.assertEqual(caption(15 + i), fallback)

    def test_native_labels_and_colour_and_grey_frames_follow_resource_bases(self):
        for base, colour, grey in ((0x180000000, 500, 517), (0x245000000, 8027, 8044)):
            self.start(base)
            labels, icons = base + 0xCE010, base + 0xCE490
            # The real initializer has already looked up both consumer sheet
            # offsets and 23 raw materials by the time the first label arrives.
            self.write(RBP=0x41001000, RBX=23, R13=colour - 23, R15=0)
            self.cpu.mem_write(0x41001080, struct.pack("<I", grey - 23))
            for good in range(26, 41):
                self.write(RAX=0x10000 + good, RSI=good, R14=labels + good * 8)
                self.execute(0x98B84, 0x98BAE)
            self.write(R13=0, R12=950, R15=900)
            # Check the two trailing name slots and all eight actual weapons.
            # A sentinel guards both the sprite map and later groups' indices.
            self.cpu.mem_write(icons + 143 * 12, b"sentinel")
            for good in range(46, 56):
                self.assertEqual(self.read("R13"), good - 46)
                self.write(RAX=0x10000 + good, RSI=good, R14=labels + good * 8)
                self.execute(0x98E07, 0x98E2D)
                self.assertEqual(struct.unpack("<Q", self.cpu.mem_read(labels + good * 8, 8)),
                                 (0x10000 + good,))
            self.assertEqual((self.read("RBX"), self.read("R12"), self.read("R15")), (46, 958, 908))
            self.assertEqual(self.cpu.mem_read(icons + 143 * 12, 8), b"sentinel")
            # Both original per-good sprite searches must resolve both drinks,
            # ordinary consumer goods and every real weapon.
            for good in (*range(26, 41), *range(46, 56)):
                if 46 <= good <= 53:
                    expected = 900 + good - 46, 950 + good - 46
                else:
                    delta = good - (39 if good >= 54 else 26)
                    expected = colour + delta, grey + delta
                for (start, end), frame in zip(((0x3C930, 0x3C964), (0x3C970, 0x3C9A4)), expected):
                    self.write(RCX=good)
                    self.execute(start, end)
                    self.assertEqual(self.read("RAX"), frame)


if __name__ == "__main__":
    unittest.main()
