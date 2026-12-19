"""Replay house selection, native supply refresh and bar drawing in private memory."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_alcohol_house_grid as grid
import test_food_supply as supply

house = grid.house
BASE, VIEW, NEEDS, HOUSE = grid.BASE, grid.VIEW, grid.NEEDS, grid.HOUSE
GOODS = house.CONTROLS + 5 * 256
WORK = 0x44100000
GOOD_BARS = tuple(WORK + 0x1000 + i * 256 for i in range(12))
SLOTS = (7, 10, 11, 12)  # Food, Vodka, Beer, Rum


@unittest.skipUnless(house.stock.U, "Native house drawing checks require Unicorn.")
class HouseRenderTests(unittest.TestCase):
    grid_type = grid.ServiceGridTests

    @classmethod
    def setUpClass(cls):
        cls.grid_type.setUpClass()
        _, cls.groups = supply.reviewed_tier_groups()

    def setUp(self):
        # Keep the real guarded household score getter. The shared panel
        # and service tests normally supply predetermined scores here.
        class RenderPanel(self.grid_type.panel_type):
            def stub(self, address, callback):
                if address != house.farm.WORLD + 0x153000:
                    super().stub(address, callback)

        self.grid = self.grid_type()
        self.grid.panel_type = RenderPanel
        self.grid.setUp()
        self.panel = self.grid.panel
        self.vm, self.put, self.get = self.grid.vm, self.grid.put, self.grid.get
        self.vm.mem_map(WORK, 0x3000)
        # Restore the original selection and update methods. Leave the
        # game-independent callbacks at the city total, title and CRT.
        for rva in (0x804A0, 0x80490):
            self.vm.mem_write(BASE + rva, self.panel.view.read(rva, 3))
        self.put(house.CITY + 0x420, "Q", WORK)
        self.put(WORK, "Q", WORK + 0x100)
        self.panel.stub(WORK + 0x100, lambda *_: 42)
        self.put(BASE + 0xA1050, "Q", grid.RENDERER + 0x200)
        definition, = self.get(HOUSE + 0x20, "Q")
        table, = self.get(definition, "Q")
        self.put(table + 0x98, "Q", WORK + 0x110)
        self.panel.stub(WORK + 0x110, lambda _, key, out, unused: self.vm.mem_write(out + 8, b"House\0"))

        def decimal(n, buffer, *_):
            self.vm.mem_write(buffer, str(n).encode("ascii") + b"\0")
            return buffer

        self.put(BASE + 0xA1288, "Q", WORK + 0x120)
        self.panel.stub(WORK + 0x120, decimal)
        self.install_renderer()
        self.install_goods()

    def install_renderer(self):
        # Real B18 draw (+138) looks up an icon and two fills. Stop at
        # texture lookup and the display-layer interfaces, before GPU work.
        self.textures, self.hidden = [], {}
        self.put(house.TEX + 0x1A8, "Q", WORK + 0x140)
        self.panel.stub(WORK + 0x140, lambda _, frame, *_args: self.textures.append(frame))
        self.panel.stub(BASE + 0x9EFB1, lambda *_: grid.FRAME)  # draw-layer cast
        self.put(grid.FILL, "Q", grid.RENDERER)
        for slot in (0, 0x18, 0x100, 0x108):
            self.put(grid.RENDERER + slot, "Q", grid.RENDERER + 0x200)

        def layer_flag(layer, key, value, _):
            if key == 4:
                self.hidden[layer] = value

        self.put(grid.RENDERER + 0xF0, "Q", WORK + 0x150)
        self.panel.stub(WORK + 0x150, layer_flag)
        for slot in SLOTS:
            bar = house.CONTROLS + slot * 256
            layer = WORK + 0x400 + 32 * slot
            self.put(layer, "Q", grid.RENDERER)
            self.put(bar + 8, "Q", layer)
            self.hidden[layer] = int(self.get(bar + 0x64, "I") == (0,))
            self.attach_surfaces(bar, self.panel.props[slot, 0x198])

    def attach_surfaces(self, bar, frame):
        self.put(bar + 0x78, "Q", house.TEX)
        self.put(bar + 0xA0, "IIQQ", frame, 0, grid.FILL, grid.FILL)
        self.put(bar + 0xBC, "I", 100)
        self.put(bar + 0xC8, "I", 42)

    def install_goods(self):
        self.put(GOODS, "QQ", BASE + 0xA2018, grid.FRAME)
        self.put(GOODS + 0x60, "II", 1, 1)
        self.put(GOODS + 0x98, "QQ", WORK + 0x200, WORK + 0x200 + 12 * 8)
        self.put(GOODS + 0xBC, "III", 4, 4, 4)
        self.put(WORK + 0x200, "12Q", *GOOD_BARS)
        for bar in GOOD_BARS:
            self.put(bar, "QQ", BASE + 0xA4DA0, grid.FRAME)
            self.put(bar + 0x20, "II", 50, 50)
            self.put(bar + 0x60, "II", 1, 1)
        for bar in (*GOOD_BARS, *grid.BARS):
            self.attach_surfaces(bar, 720)
        for i, good in enumerate((24, 25, 40, 45, 27, 28, 30, 31, 32, 33, 34), 13):
            self.put(BASE + 0xCE490 + 12 * i, "III", good, 700 + good, 800 + good)
            self.put(BASE + 0xCE010 + good * 8, "Q", house.NAMES + 32 * good)
        # Match the native constructors on a new panel.
        self.put(VIEW + 0x7F0, "II", 0, 0)
        self.put(VIEW + 0x808, "Q", 0)
        for obj in (GOODS, grid.GRID):
            self.put(obj + 0xD8, "I", 0xFFFFFFFF)
        self.grid.virtual(GOODS, 0xC0, 15, 236)
        self.grid.relayout(0, 0)

    def invoke(self, slot, arg=0):
        # The original 80570 refresh leaves EAX unspecified on return.
        x, farm = house.stock.X, house.farm
        self.put(farm.STACK, "Q", farm.STOP)
        self.vm.reg_write(x.UC_X86_REG_RSP, farm.STACK)
        for reg, value in zip(self.panel.args, (VIEW, arg, 0, 0)):
            self.vm.reg_write(reg, value)
        method, = self.get(BASE + 0xB1758 + slot, "Q")
        self.vm.emu_start(method, farm.STOP, count=100000)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), farm.STOP)

    def draw(self, visible):
        for obj, bars in ((GOODS, GOOD_BARS), (grid.GRID, grid.BARS)):
            self.textures.clear()
            self.grid.virtual(obj, 0x138, 0)
            count, = self.get(obj + 0xD8, "I")
            self.assertLessEqual(count, len(bars))
            self.assertEqual(len(self.textures), count * 3)
            self.assertTrue(all(0 <= frame < 900 for frame in self.textures))
        for slot in SLOTS:
            bar = house.CONTROLS + slot * 256
            layer, = self.get(bar + 8, "Q")
            self.assertEqual(self.get(bar + 0x64, "I"), (int(slot in visible),))
            self.assertEqual(self.hidden[layer], int(slot not in visible))
            self.textures.clear()
            self.grid.virtual(bar, 0x138, 0)
            frame, = self.get(bar + 0xA0, "I")
            self.assertEqual(self.textures, [frame, 42, 43] if slot in visible else [])

    def select(self, tier, residents, locked=0):
        data = supply.Residence(self.groups, tier)
        self.vm.mem_write(NEEDS, bytes(data.needs)[:0x118])
        self.vm.mem_write(HOUSE + 0x50, bytes(0x34))
        self.put(HOUSE + 0x50, "HH", residents * 64, residents * 128)
        self.put(HOUSE + 0x14, "I", 0)
        if tier == 0 and residents:
            # Five Pioneers: 320 current, 640 smoothed, only the first
            # reserve supplied. The following seven needs start empty.
            self.put(HOUSE + 0x54, "H", 960)
        if tier == 2:
            self.put(HOUSE + 0x54 + 2 * data.maps[0][76], "H", 6185)
            self.put(HOUSE + 0x14, "I", 0x80000000 | 140 | (563 << 10))
        for i, good in enumerate((76, 77)):
            self.put(house.RECORDS + 26 * good + 2, "B", int(i < locked))
        before = bytes(self.vm.mem_read(HOUSE, 0x84))
        self.invoke(0xE0, HOUSE)
        # Selection precedes the first native update. A previous grid can
        # still be present, or a fresh one can have no assigned services.
        has_pub = self.get(VIEW + 0x7F4, "I") != (0,) and self.get(grid.BARS[0] + 0xC0, "B") == (76,)
        visible = SLOTS if tier == 2 else (7, 10) if residents and not locked else (7,)
        self.draw(visible if has_pub else (7,))
        self.invoke(0x148)
        self.assertEqual(self.get(VIEW + 0x7F0, "II"), (11, 5) if tier == 2 else (6, 2 - locked))
        self.draw(visible)
        if tier == 2:
            self.assertEqual(tuple(tip[2] for tip in self.panel.hover(10, 11, 12)), (72, 73, 0))
        elif residents:
            self.assertEqual(self.get(GOOD_BARS[0] + 0xC4, "I"), (100,))
            self.assertEqual(self.get(GOOD_BARS[1] + 0xC4, "I"), (0,))
        self.assertEqual(self.vm.mem_read(HOUSE, 0x84), before)

    def test_pioneer_first_selection_then_reselection(self):
        for _ in range(2):
            self.select(0, 5)

    def test_citizen_to_five_pioneers_and_back(self):
        for _ in range(2):
            self.select(2, 28)
            self.select(0, 5)
        self.select(2, 28)

    def test_empty_and_locked_pioneers_hide_bars_until_unlock(self):
        self.select(0, 0)
        self.select(0, 5, locked=1)
        self.select(0, 5, locked=2)
        self.select(0, 5)

    def test_clearing_selection_suppresses_food_and_all_drinks(self):
        self.select(2, 28)
        self.put(VIEW + 0x808, "Q", 0)
        self.grid.relayout(0, 0)
        self.draw(())
        self.select(0, 5)


class CultureHouseRenderTests(HouseRenderTests):
    grid_type = grid.CultureServiceGridTests
