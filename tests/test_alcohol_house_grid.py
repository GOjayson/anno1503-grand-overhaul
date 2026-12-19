"""Replay the native service grid, including its own hit testing, in a private VM."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_alcohol_house as house


BASE, VIEW, NEEDS, HOUSE = house.BASE, house.VIEW, house.NEEDS, house.HOUSE
GRID = house.CONTROLS + 6 * 256
CHILDREN, RENDERER, FRAME, FILL = (0x44000000 + i * 0x400 for i in range(4))
BARS = tuple(0x44001000 + i * 256 for i in range(8))
SERVICES = {76: "Kleine taveerne", 77: "Kapel", 78: "School", 79: "Kerk",
            80: "Badhuis", 81: "Universiteit", 82: "Theater", 83: "Park"}


@unittest.skipUnless(house.stock.U, "Native house grid checks require Unicorn.")
class ServiceGridTests(unittest.TestCase):
    panel_type = house.DrinkPanelTests

    @classmethod
    def setUpClass(cls):
        cls.panel_type.setUpClass()

    def virtual(self, obj, slot, *args):
        table, = self.get(obj, "Q")
        method, = self.get(table + slot, "Q")
        return house.farm.FarmTests.call(self.panel, method, obj, *args)

    def setUp(self):
        self.panel = self.panel_type()
        self.panel.setUp()
        self.panel.use_native_bars()
        self.put, self.get, self.vm = self.panel.put, self.panel.get, self.panel.vm
        self.assertEqual(self.get(house.VECTOR + 6 * 8, "Q"), (GRID,))
        self.vm.mem_map(CHILDREN, 0x2000)
        # B03 owns eight B18 widgets, including any inactive tail. Leave
        # position, active-count changes, child lookup and hovers native.
        self.put(GRID, "QQ", BASE + 0xA2018, FRAME)
        self.put(GRID + 0x60, "II", 1, 1)
        self.put(GRID + 0x98, "QQ", CHILDREN, CHILDREN + len(BARS) * 8)
        self.put(GRID + 0xBC, "III", 4, 4, 4)
        self.put(CHILDREN, "8Q", *BARS)
        # This native getter does no bounds checking. Observe the arguments
        # without replacing it, including on an empty or shrinking grid.
        self.lookups = []

        def lookup(vm, *_):
            self.lookups.append(tuple(vm.reg_read(register) for register in self.panel.args))

        getter, = self.get(BASE + 0xA2018 + 0x48, "Q")
        self.vm.hook_add(house.stock.U.UC_HOOK_CODE, lookup, begin=getter, end=getter)
        # No GPU surfaces. Position, size and visibility terminate at the
        # renderer, including the fill object's secondary interface.
        self.put(FRAME, "Q", RENDERER)
        self.put(FILL + 8, "Q", RENDERER)
        for offset in (0xB0, 0xD0, 0xF0):
            self.put(RENDERER + offset, "Q", RENDERER + 0x200)
        self.vm.mem_write(RENDERER + 0x200, b"\xc3")
        # Track the separate B03 draw layer. Its rectangle survives across
        # selections and is independent of the hit area at grid + 0x18.
        self.layer = {}
        for offset in (0xB0, 0xD0):
            address = RENDERER + 0x200 + offset
            self.put(RENDERER + offset, "Q", address)
            self.panel.stub(address, lambda obj, a, b, _, key=offset: self.layer.update({key: (a, b)}))
        for bar in BARS:
            self.put(bar, "QQ", BASE + 0xA4DA0, FRAME)
            self.put(bar + 0x20, "II", 50, 50)
            self.put(bar + 0x60, "II", 1, 1)
            self.put(bar + 0x90, "Q", house.NAMES + 0x1000)
            self.put(bar + 0xA8, "Q", FILL)
        for good, name in SERVICES.items():
            address = house.NAMES + 32 * good
            self.put(BASE + 0xCE010 + good * 8, "Q", address)
            self.put(BASE + 0xCE490 + 12 * (4 + good - 76), "III", good, 700 + good, 800 + good)
            self.vm.mem_write(address, name.encode("cp1252") + b"\0")
        # Give each native service a distinct score. The panel should
        # replace only the original Tavern's score and title.
        table, = self.get(HOUSE, "Q")
        score, = self.get(table + 0x130, "Q")
        self.panel.stub(score, lambda _, good, *_args: 64 + (good - 76) * 8)
        self.put(house.VT + 0x120, "Q", RENDERER + 0x200)  # invalidate panel rectangle
        self.relayout(0, 0)

    def relayout(self, x, y):
        self.origin = x, y
        self.put(VIEW + 0x6F8, "ff", x, y)
        # The shared fixture omits the native layout pass. Reproduce the
        # call that resets every slot, including the relocated Tavern.
        self.virtual(GRID, 0xC0, x + 15, y + 416)
        self.panel.invoke(0xF0)

    def populate(self, tier, services, locked=False):
        self.put(NEEDS, "BBB", tier, 0, 1 + len(services))
        self.vm.mem_write(NEEDS + 3, b"\xff" * 96)
        self.put(NEEDS + 0xCC, "BB", 1, 1 + len(services))
        for i, good in enumerate((26, *services)):
            self.put(NEEDS + 3 + good, "B", i)
            self.put(NEEDS + 0x64 + i * 4, "BxH", good, 20)
            self.put(HOUSE + 0x54 + i * 2, "H", 100)
        self.put(HOUSE + 0x14, "I", 0x80000000 | 200)
        self.put(house.RECORDS + 26 * 76 + 2, "B", 1 if locked else 0)
        self.panel.invoke(0xE0, HOUSE)
        # Resume the original View refresh (0x80570) at the service loop,
        # after goods have been counted. Its own code filters locked needs,
        # assigns names and scores, sets 1B4 and updates view+7F4.
        x, stack = house.stock.X, house.farm.STACK
        self.put(stack, "Q", house.farm.STOP)
        self.put(stack + 8, "QQQQ", VIEW, self.panel.mask, 1, GRID)
        self.put(stack - 0x1A8 + 0x40, "Q", house.CONTROLS + 5 * 256)
        for register, value in ((x.UC_X86_REG_RSP, stack - 0x1A8), (x.UC_X86_REG_RBP, stack - 0xA8),
                                (x.UC_X86_REG_R12, VIEW), (x.UC_X86_REG_R13, NEEDS),
                                (x.UC_X86_REG_RDI, GRID)):
            self.vm.reg_write(register, value)
        self.vm.emu_start(BASE + 0x808E5, house.farm.STOP, count=20000)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), house.farm.STOP)
        self.lookups.clear()
        self.panel.invoke(0x140, 1)
        count, = self.get(VIEW + 0x7F4, "I")
        self.assertEqual(self.lookups, [(GRID, 0xB00, i, 0) for i in range(count)])

    def check_grid(self, services):
        x, y = self.origin
        left, top = x + 15, y + 470
        if 76 in services:
            bounds = (left, y + 361, 212, 159)
        else:
            bounds = (left, top, 212, 50 if services else 0)
        self.assertEqual(self.get(GRID + 0x18, "4i"), bounds)
        if services:
            self.assertEqual(self.layer[0xB0] + self.layer[0xD0], bounds)
        self.assertEqual(self.get(VIEW + 0x7F4, "I"), (len(services),))
        self.assertEqual(self.get(GRID + 0xD8, "I"), (len(services),))
        self.assertEqual(self.get(GRID + 0x98, "QQ"), (CHILDREN, CHILDREN + len(BARS) * 8))
        self.assertEqual(self.get(CHILDREN, "8Q"), BARS)
        self.assertEqual(tuple(self.get(bar + 0xC0, "B")[0] for bar in BARS[:len(services)]), services)
        column = 0
        for bar, good in zip(BARS, services):
            if good == 76:
                at, row = x + 177, y + 361
                # Settlers need 80 Vodka, so a delivery of 20 fills 25%.
                expected = 25 if self.get(NEEDS, "B") == (1,) else 20
                title = "Taveerne"
                self.assertEqual(self.get(bar + 0xA0, "I"), (876,))
                self.assertEqual(self.panel.pos[13], (x + 173, y + 413))
                self.assertEqual(self.panel.label(13), f"{expected}%")
            else:
                at, row = left + 54 * column, top
                expected = (64 + (good - 76) * 8) * 100 // 128
                title = SERVICES[good]
                column += 1
            self.assertEqual(self.get(bar + 0x18, "ii"), (at, row))
            self.assertEqual(self.get(bar + 0xC4, "I"), (expected,))
            self.assertEqual(self.get(bar + 0xCC, "I"), (expected,))
            self.assertEqual(self.virtual(GRID, 0x120, at + 24, row + 24), 1)
            self.panel.tips.clear()
            self.virtual(GRID, 0x130, 0, at + 24, row + 24)
            self.assertEqual(set(self.panel.tips), {(house.FORMAT, title, expected)})
        # Empty cells in the building row must never hit a stale child
        # from the previously selected house, even inside the hit rectangle.
        for i in range(column, 4):
            self.panel.tips.clear()
            self.virtual(GRID, 0x130, 0, left + i * 54 + 24, top + 24)
            self.assertEqual(self.panel.tips, [])
        self.assertEqual(self.virtual(GRID, 0x120, left + 24, top + 54), 0)
        if 76 not in services:
            self.assertEqual(self.virtual(GRID, 0x120, x + 201, y + 385), 0)
            self.assertLess(self.panel.pos[13][0], -50)

    def test_first_selection_waits_for_the_service_grid(self):
        self.put(VIEW + 0x7F0, "II", 0, 0)
        self.put(GRID + 0xD8, "I", 0xFFFFFFFF)
        self.relayout(0, 0)
        self.lookups.clear()
        before = bytes(self.vm.mem_read(GRID, 0xe0))
        self.panel.invoke(0xE0, HOUSE)
        self.assertEqual(bytes(self.vm.mem_read(GRID, 0xe0)), before)
        self.assertEqual(self.lookups, [])
        self.assertEqual([self.panel.props[i, 0x198] for i in range(10, 13)], [720] * 3)
        self.assertLess(self.panel.pos[13][0], 0)
        self.populate(2, (76, 79, 78, 80, 81))
        self.check_grid((76, 79, 78, 80, 81))
        self.assertEqual(self.panel.label(13), "20%")

    def test_incomplete_child_list_never_uses_unchecked_native_index(self):
        self.put(VIEW + 0x7F4, "I", 5)
        self.put(GRID + 0xD8, "I", 5)
        self.put(GRID + 0xA0, "Q", CHILDREN + 4 * 8)
        self.lookups.clear()
        self.panel.invoke(0x148)
        self.assertEqual(self.lookups, [])
        self.assertLess(self.panel.pos[13][0], 0)

    def test_second_citizen_house_repaints_the_relocated_mug(self):
        services = (76, 83, 80, 77, 81)
        self.relayout(2315, 244)
        self.populate(2, services)
        self.check_grid(services)
        # A stock layout pass restores the original two-row service layer.
        self.virtual(GRID, 0xC0, 2330, 660)
        self.assertEqual(self.layer[0xB0], (2330, 660))
        self.populate(2, services)
        self.check_grid(services)
        self.assertEqual(self.layer[0xB0], (2330, 605))
        self.assertEqual(self.layer[0xD0], (212, 159))

    def test_native_service_hovers_survive_tier_changes_and_layout_resets(self):
        for tier, services in ((2, (76, 79, 78, 80, 81)), (4, (79, 80, 82, 83)),
                               (0, (76, 77)), (1, (76, 77, 78, 79)),
                               (3, (76, 79, 81, 80)), (4, (79, 80, 82, 83))):
            with self.subTest(tier=tier, services=services):
                self.populate(tier, services)
                self.check_grid(services)
                self.relayout(123, 34)
                self.check_grid(services)
                self.panel.invoke(0x148)
                self.check_grid(services)

    def test_locked_tavern_and_reordered_services_do_not_hide_another_building(self):
        # Synthetic order guards against assuming the first slot is a Tavern.
        services = (79, 76, 78, 80, 81)
        for locked in (True, False, True):
            with self.subTest(locked=locked):
                self.populate(2, services, locked)
                self.check_grid((79, 78, 80, 81) if locked else services)

    def test_tavern_only_or_empty_grid_has_no_stale_building_hovers(self):
        for locked in (True, False):
            with self.subTest(locked=locked):
                self.populate(0, (76,), locked)
                self.check_grid(() if locked else (76,))
                self.assertEqual(self.virtual(GRID, 0x120, 39, 494), int(not locked))


class CultureServiceGridTests(ServiceGridTests):
    panel_type = house.CultureDrinkPanelTests
