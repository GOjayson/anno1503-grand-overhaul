"""Replay HE's founding checks and withdrawal loops with a ship captain."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_navy_save as replay
from test_navy_save import CAREER, OWNER, SCENE, SHIP, STACK, STOP, WORLD


TON = 256
WAREHOUSE, TABLE, ORDER = STOP + 0x800, STOP + 0xa00, STOP + 0xe00
PIONEER = sum(1 << bit for bit in (26, 28, 29, 30))
MATERIALS = {41: TON, 42: 4 * TON, 43: 0, 44: 0, 45: 5 * TON}
GOLD = 500


class PioneerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        replay.NavySaveTests.setUpClass()

    def prepare(self, trained):
        g = self.game = replay.NavySaveTests()
        g.machine()
        if trained:
            g.vm.mem_write(CAREER, replay.captain_record(3, 1400, PIONEER))
            self.assertEqual(g.call(g.exports["assign_record"], SHIP, CAREER), 1)
        # Supply a warehouse through HE's catalog. Only its definition
        # queries are doubled. Native code selects, totals and debits holds.
        g.put(SCENE + 0x4e8, "Q", STOP + 0x400)
        g.stub(STOP + 0x400, lambda *_: WAREHOUSE)
        g.put(WAREHOUSE, "Q", TABLE)
        g.put(TABLE + 0xc0, "Q", STOP + 0x410)
        g.stub(STOP + 0x410, lambda *_: 0x21)
        g.put(TABLE + 0x1a0, "Q", STOP + 0x420)
        g.put(OWNER + 0x98, "I", GOLD)
        self.queries, self.dispatch = [], []

        def cost(definition, selector, good, _):
            self.queries.append((definition, selector, good))
            return GOLD if selector else MATERIALS[good]

        g.stub(STOP + 0x420, cost)

        def trace(vm, pc, length, user):
            x = g.x
            definition, ship = ((x.UC_X86_REG_R15, x.UC_X86_REG_R12) if pc == WORLD + 0x1a556
                                else (x.UC_X86_REG_R12, x.UC_X86_REG_R13))
            self.dispatch.append((pc - WORLD, vm.reg_read(definition), vm.reg_read(ship),
                                  vm.reg_read(x.UC_X86_REG_R8D)))

        for rva in (0x1a556, 0x1aa57):
            g.vm.hook_add(g.u.UC_HOOK_CODE, trace, begin=WORLD + rva, end=WORLD + rva)

    def supply(self, amounts):
        for i, (good, amount) in enumerate(zip((41, 42, 42, 45), amounts)):
            self.game.put(SHIP + 0x150 + 24 * i, "BxH", good, amount)

    def remaining(self):
        return tuple(self.game.get(SHIP + 0x152 + 24 * i, "H") for i in range(4))

    def execute(self, start, end):
        # Stop just before map-placement logic. A failed materials check
        # exits the real method with zero before reaching the map query.
        g, x = self.game, self.game.x
        g.put(STACK, "Q", STOP)
        g.vm.reg_write(x.UC_X86_REG_RSP, STACK)
        g.vm.reg_write(x.UC_X86_REG_RCX, SHIP)
        g.vm.reg_write(x.UC_X86_REG_RDX, ORDER)
        g.vm.reg_write(x.UC_X86_REG_R8D, 0)
        g.vm.emu_start(WORLD + start, end, count=30000)
        self.assertEqual(g.vm.reg_read(x.UC_X86_REG_RIP), end)
        if end == STOP:
            self.assertEqual(g.vm.reg_read(x.UC_X86_REG_EAX), 0)

    def test_exact_costs_and_gold_on_both_native_paths(self):
        for trained in (False, True):
            with self.subTest(pioneer=trained):
                self.prepare(trained)
                stock = (2 * TON, TON, 4 * TON, 6 * TON)
                self.supply(stock)
                self.execute(0x1a4d0, WORLD + 0x1a621)
                self.assertEqual(self.remaining(), stock)
                self.assertEqual(self.game.get(OWNER + 0x98, "I"), GOLD)
                self.execute(0x1a9b0, WORLD + 0x1aaee)
                # The second good spans two slots. Fractional costs for
                # the first and last goods must retain all 256 units/ton.
                unit = 192 if trained else TON
                self.assertEqual(self.remaining(), (2 * TON - unit, 0, 5 * TON - 4 * unit,
                                                    6 * TON - 5 * unit))
                self.assertEqual(self.game.get(OWNER + 0x98, "I"), 0)
                self.assertEqual(self.dispatch, [(site, WAREHOUSE, SHIP, good)
                                 for site in (0x1a556, 0x1aa57) for good in MATERIALS])
                materials = [(WAREHOUSE, 0, good) for good in MATERIALS]
                self.assertEqual(self.queries, materials + [(WAREHOUSE, 1, 0)] * 2 + materials)

    def test_eligibility_requires_the_discounted_amount_and_full_gold(self):
        for trained in (False, True):
            with self.subTest(pioneer=trained):
                self.prepare(trained)
                discounted = (192, TON, 2 * TON, 5 * 192)
                self.supply(discounted)
                self.execute(0x1a4d0, WORLD + 0x1a621 if trained else STOP)
                self.assertEqual(self.remaining(), discounted)
                if trained:
                    self.supply((*discounted[:3], discounted[3] - 1))
                    self.execute(0x1a4d0, STOP)
                    self.supply(discounted)
                    self.game.put(OWNER + 0x98, "I", GOLD - 1)
                    self.execute(0x1a4d0, STOP)
                    self.assertEqual(self.remaining(), discounted)
