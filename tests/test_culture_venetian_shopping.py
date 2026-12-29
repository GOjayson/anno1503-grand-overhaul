"""Replay the household's native scoring and route choice, without a running game."""

import os
from pathlib import Path
from struct import pack, unpack
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from anno1503_overhaul.culture_buildings import canal_houses, compact_houses, quay_world
from anno1503_overhaul.culture_buildings import venetian_shopping as shopping
from anno1503_overhaul.world_native import _pe
from anno1503_overhaul.world_runtime_build import PE
from test_culture_live_quay import CITY, PLAYER, WORLD, prepare_guard
from test_culture_quay_world import STACK, STUB, WELT, mapped_world


HOME, DEFINITION, NEEDS, GOODS = (0x33000000 + i*0x1000 for i in range(4))
SELLER, METHODS, ROUTE, CONTEXT = (0x33004000 + i*0x1000 for i in range(4))
TARGET = CONTEXT+0x100
FOOD, LEATHER, SALT, CLOTH = 26, 27, 28, 33


class Coverage(unittest.TestCase):
    def test_exact_venetian_homes_only(self):
        actual = {i for first, last in shopping._HOMES for i in range(first, last+1)}
        self.assertEqual(actual, {*compact_houses.IDS, *canal_houses.HOUSES, *canal_houses.DISTRICT_HOUSES,
                                  1620, 1621, 1622, 1640, 1641, 1660, 1661, 1680, 1681, 1700, 1701, 1702})


class NativeChoice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("ANNO_CULTURE_STOCK"):
            raise unittest.SkipTest("Set ANNO_CULTURE_STOCK for the household visitor replay.")
        stock = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoWelt.dll").read_bytes()
        if quay_world._identity(stock) != quay_world.GAME_INPUTS[False]:
            raise ValueError("The shopping replay requires the stock world.")
        cls.pe = PE(stock)

    def setUp(self):
        self.vm, self.X = mapped_world(self.pe.data)
        prepare_guard(self.vm)
        self.vm.mem_map(HOME, 0x8000)
        payload, original, patches = bytearray(), {}, {}
        start = self.pe.image_size
        shopping.add_food_priority(self.pe, _pe(self.pe.data), start, payload,
                                   list(self.pe.function_table()), original, patches)
        self.vm.mem_map(WELT+start, 0x1000)
        self.vm.mem_write(WELT+start, bytes(payload))
        self.redirect = patches[shopping.SITE]
        self.assertEqual(original, {shopping.SITE: self.pe.read(shopping.SITE, 8)})
        self.put(HOME, "Q", WELT+0xF9EE8)
        self.put(HOME+0x18, "QQ", CITY, DEFINITION)
        self.put(HOME+0x48, "QHH", NEEDS, 5*64, 8)
        self.put(NEEDS+2, "B", 4)
        for index, good in enumerate((FOOD, LEATHER, CLOTH, SALT)):
            self.put(NEEDS+3+good, "B", index)
            self.put(NEEDS+0x64+index*4, "BxH", good, 256)
        self.put(NEEDS+0x118, "Q", GOODS)
        # Relocate the native scorer and the three tLabyRM methods used here.
        for table, offsets in ((0xF9EE8, (0x1B0,)), (0xF4B60, (0x118, 0x120, 0x128))):
            for offset in offsets:
                address, = unpack("<Q", self.pe.read(table+offset, 8))
                self.put(WELT+table+offset, "Q", WELT+address-self.pe.unpack("<Q", self.pe.optional+24)[0])
        self.put(ROUTE, "Q", WELT+0xF4B60)
        self.put(CONTEXT+0x10, "QQ", CITY, HOME)
        # Only the seller's definition, stock and availability are doubles.
        self.put(SELLER, "Q", METHODS)
        self.put(SELLER+0x20, "Q", SELLER+0x100)
        self.put(SELLER+0x100, "Q", METHODS)
        for offset, target in ((0xF0, WELT+0xAE30), (0x160, STUB+16),
                               (0x150, STUB+32), (0x190, STUB+48)):
            self.put(METHODS+offset, "Q", target)
        self.vm.mem_write(STUB+16, bytes.fromhex("0fb6441108 c3"))  # seller's goods
        self.vm.mem_write(STUB+32, bytes.fromhex("8b4108 c3"))      # supply
        self.vm.mem_write(STUB+48, bytes.fromhex("8b410c c3"))      # open
        self.vm.mem_write(TARGET, bytes(range(24)))

    def put(self, addr, fmt, *values):
        self.vm.mem_write(addr, pack("<"+fmt, *values))

    def visit(self, ident=1623, *, best=128, previous=CLOTH, candidate=FOOD, second=0, stock=4096,
              active=1, patched=True, food_at_home=0):
        vm, x = self.vm, self.X
        vm.mem_write(WELT+shopping.SITE, self.redirect if patched else shopping.BEFORE)
        vm.ctl_remove_cache(WELT+0x907AE, WELT+shopping.KEEP)
        self.put(DEFINITION+8, "H", ident)
        self.put(HOME+0x54, "H", food_at_home)
        self.put(SELLER+8, "II", stock, active)
        self.put(SELLER+0x108, "BB", candidate, second)
        self.put(CONTEXT, "I", previous)
        self.put(CONTEXT+0x20, "Q", SELLER+1)
        self.put(ROUTE+0x878, "i", best)
        vm.mem_write(ROUTE+0x880, bytes(24))
        vm.mem_write(STACK, bytes(0x70))
        self.put(STACK+0x50, "I", 0)
        before = bytes(vm.mem_read(HOME, 0x5000))
        for reg, value in ((x.UC_X86_REG_RSP, STACK), (x.UC_X86_REG_RSI, CONTEXT),
                           (x.UC_X86_REG_RDI, ROUTE), (x.UC_X86_REG_R14, TARGET),
                           (x.UC_X86_REG_RCX, HOME), (x.UC_X86_REG_RDX, SELLER),
                           (x.UC_X86_REG_RBX, SELLER), (x.UC_X86_REG_R8, STACK+0x50)):
            vm.reg_write(reg, value)
        vm.emu_start(WELT+0x907AE, WELT+shopping.KEEP, count=1200)
        self.assertEqual(vm.reg_read(x.UC_X86_REG_RIP), WELT+shopping.KEEP)
        self.assertEqual(vm.reg_read(x.UC_X86_REG_RSP), STACK)
        self.assertEqual(before, vm.mem_read(HOME, 0x5000))
        chosen = vm.mem_read(CONTEXT+0x20, 8) == pack("<Q", SELLER)
        self.assertEqual(vm.mem_read(CONTEXT, 4), pack("<I", candidate if chosen else previous))
        self.assertEqual(vm.mem_read(ROUTE+0x880, 24), bytes(range(24)) if chosen else bytes(24))
        return chosen, unpack("<i", vm.mem_read(ROUTE+0x878, 4))[0]

    def test_full_tie_first_then_normal_shopping(self):
        self.assertEqual(self.visit(candidate=CLOTH, second=LEATHER, best=0), (True, 128))
        self.assertEqual(self.visit(second=SALT, patched=False), (False, 128))
        self.assertEqual(self.visit(second=SALT), (True, 128))
        self.assertEqual(self.visit(previous=FOOD), (False, 128))
        self.assertEqual(self.visit(candidate=CLOTH, second=LEATHER, previous=FOOD), (False, 128))
        self.assertEqual(self.visit(candidate=CLOTH, second=LEATHER, previous=FOOD, best=64), (True, 128))
        self.assertEqual(self.visit(food_at_home=16), (False, 128))
        self.assertEqual(self.visit(food_at_home=16, best=116), (False, 116))
        self.assertEqual(self.visit(food_at_home=16, best=115), (True, 116))

    def test_no_seller_no_priority_and_only_for_venice(self):
        for ident in (600, 604, 620, 641, 661, 1620, 1628, 1641, 1680, 1702):
            self.assertEqual(self.visit(ident), (True, 128))
        for ident in (501, 599, 605, 619, 622, 662, 1619, 1629, 1642, 1703, 1760, 3951):
            self.assertEqual(self.visit(ident), (False, 128))
            self.assertEqual(self.visit(ident, best=127), (True, 128))
        self.assertEqual(self.visit(active=0), (False, 128))
        self.assertEqual(self.visit(stock=0), (False, 128))
        for addr, value in ((PLAYER+8, 1), (WORLD+0x1E4, 1), (WORLD+0x6EF8, 0), (PLAYER+0x10, 0)):
            old = bytes(self.vm.mem_read(addr, 8))
            self.put(addr, "Q", value)
            self.assertEqual(self.visit(), (False, 128))
            self.vm.mem_write(addr, old)

    def test_refuse_changed_visitor_score_or_registration(self):
        for address in (shopping.SITE, 0x88133, 0x88B58, 0x90A79, 0xF9EE8+0x1B0):
            image = bytearray(self.pe.data)
            image[self.pe.offset(address, 1)] ^= 1
            pe = PE(bytes(image))
            payload = bytearray()
            with self.assertRaises(ValueError):
                shopping.add_food_priority(pe, _pe(pe.data), pe.image_size, payload,
                                           list(pe.function_table()), {}, {})
            self.assertFalse(payload)


if __name__ == "__main__":
    unittest.main()
