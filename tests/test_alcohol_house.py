"""Replay a selected house using the authored View and actual city and Tavern getters."""
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from anno1503_overhaul import alcohol_culture_native, alcohol_display
from anno1503_overhaul.culture_buildings import compose
from anno1503_overhaul.world_runtime_build import PE
import test_alcohol_display as display
import test_alcohol_farm as farm
import test_alcohol_house_save as saved
import test_alcohol_nearby as near
import test_alcohol_stock as stock
import test_alcohol_tavern as tavern

HOUSE, CITY, INDEX, PUB, OTHER = near.HOUSE, near.CITY, near.INDEX, near.PUB, near.OTHER
VIEW, VECTOR, VT, CONTROLS, CALLBACKS, NAMES, NEEDS, RECORDS, OWNER, TEX = (
    0x43000000 + i * 0x2000 for i in range(10))
BASE = 0x245000000
BREWERY, DISTILLERY = 1 << 10, 1 << 12
FORMAT = "%s0: %d0%% van vraag vervuld"


@unittest.skipUnless(stock.U, "Native house display checks require Unicorn.")
class DrinkPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        farm.FarmTests.setUpClass.__func__(cls)
        cls.view = PE(alcohol_display.transform_view(display.original()))

    put, get, stub = farm.FarmTests.put, farm.FarmTests.get, farm.FarmTests.stub
    building, shops = near.NearbyTests.building, near.NearbyTests.shops

    def invoke(self, slot, a=0, b=0):
        x = stock.X
        self.put(farm.STACK, "Q", farm.STOP)
        self.vm.reg_write(x.UC_X86_REG_RSP, farm.STACK)
        for reg, value in zip(self.args, (VIEW, a, b, 0)):
            self.vm.reg_write(reg, value)
        pc, = self.get(BASE + 0xB1758 + slot, "Q")
        self.vm.emu_start(pc, farm.STOP, count=80000)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), farm.STOP)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_EAX), 0)

    def label(self, slot, prop=0x1C4):
        value = self.props[slot, prop]
        if prop != 0x1C4:  # the game retains tooltip pointers
            self.assertTrue(BASE < value < BASE + self.view.image_size or NAMES <= value < NAMES + 0x2000)
            value = bytes(self.vm.mem_read(value, 96)).split(b"\0")[0]
        return value.decode("cp1252")

    def language(self, fish="Vis", vodka="Wodka", beer="Bier", rum="Rum"):
        for i, (good, label) in enumerate(zip((26, 29, 54, 55), (fish, vodka, beer, rum))):
            self.put(BASE + 0xCE010 + good * 8, "Q", NAMES + good * 32)
            self.vm.mem_write(NAMES + good * 32, label.encode("cp1252") + b"\0")
            self.put(BASE + 0xCE490 + 12 * i, "III", good, 700 + i, 800 + i)

    def setUp(self):
        u, x = stock.U, stock.X
        self.vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        self.args = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)
        for image, base in ((self.view, BASE), (self.world, farm.WORLD), (self.game, farm.GAME)):
            stock.map_image(self.vm, image, base)
        self.vm.mem_map(farm.STOP, 0x10000)
        self.vm.mem_map(VIEW, 0x16000)
        self.put(CITY, "Q", farm.WORLD + 0xFC678)
        self.put(CITY + 0x28, "Q", OWNER)
        self.put(INDEX, "Q", farm.WORLD + 0xFC228)
        self.put(INDEX + 0x58, "Q", CITY)
        self.building(HOUSE, 0xF9EE8, 50, 51, 2, 3)
        self.put(HOUSE + 0x200 + 0x6D, "B", 4)
        self.building(PUB, 0xF9A28, 53, 51, 1, 3)
        self.building(OTHER, 0xF9A28, 49, 48, 2, 2)
        self.shops(PUB, OTHER)
        self.put(PUB + 0x28, "H", 5120)
        self.mask = 1 | BREWERY | DISTILLERY
        self.put(HOUSE + 0x48, "Q", NEEDS)
        self.put(HOUSE + 0x52, "H", 60)
        self.put(NEEDS, "BBB", 2, 0, 2)
        self.vm.mem_write(NEEDS + 3, b"\xff" * 96)
        self.put(NEEDS + 3 + 76, "B", 1)
        self.put(NEEDS + 3 + 26, "B", 0)
        self.put(NEEDS + 0x64, "BxHBxH", 26, 16, 76, 20)
        self.put(NEEDS + 0x118, "Q", RECORDS)
        self.put(OWNER, "Q", OWNER + 0x100)
        self.put(TEX, "Q", TEX + 0x100)
        self.put(VIEW, "Q", BASE + 0xB1758)
        self.put(VIEW + 0x6C8, "Q", CONTROLS)
        self.put(VIEW + 0x710, "Q", TEX)
        self.put(VIEW + 0x730, "QQ", TEX, TEX)
        self.put(VIEW + 0x750, "QQQ", VECTOR, VECTOR + 20 * 8, VECTOR + 20 * 8)
        self.put(VIEW + 0x7F0, "III", 11, 5, 720)
        grid = CONTROLS + 6 * 256
        self.put(grid + 0x98, "QQ", NAMES + 0x1200, NAMES + 0x1240)
        self.put(grid + 0xD8, "I", 5)
        self.put(VIEW + 0x808, "Q", HOUSE)
        self.put(VIEW + 0x708, "f", 900)
        self.props, self.pos, self.sizes, self.created = {}, {}, {}, []
        self.language()
        for i in range(26):
            self.put(CONTROLS + i * 256, "Q", VT)
            if i < 7:
                self.put(VECTOR + i * 8, "Q", CONTROLS + i * 256)
        for i, good in enumerate((76, 79, 78, 80, 81), 18):
            self.put(CONTROLS + i * 256 + 0xC0, "B", good)
        self.put(CONTROLS + 18 * 256 + 0xA0, "I", 788)
        self.put(CONTROLS + 18 * 256 + 0x90, "Q", NAMES + 0x1000)
        self.vm.mem_write(NAMES + 0x1000, FORMAT.encode("cp1252") + b"\0")
        # Keep Food creation, layout, refresh and measurement, the native
        # widget registration, name/icon lookup, and actual local stock query.
        for at in (0x80EE0, 0x80BE0, 0x804A0, 0x80460, 0x80490):
            self.vm.mem_write(BASE + at, b"\x31\xc0\xc3")
        self.stub(farm.WORLD + 0x153000, lambda *_: 112)  # 87.5% weighted food

        def create(_, kind, out, parent):
            self.assertEqual(parent, CONTROLS)
            self.put(out, "Q", CONTROLS + 256 * (7 + len(self.created)))
            self.created.append(kind)

        def get(obj, key, out, _):
            self.assertIn((obj, key), ((OWNER, 0x21), (TEX, 10)))
            self.put(out + 8, "Q", self.mask if obj == OWNER else 42)
            return 1

        def setter(obj, key, arg, unused):
            index = (obj - CONTROLS) // 256
            value, = self.get(arg + 8, "Q")
            if key == 0x1C4:
                value = bytes(self.vm.mem_read(value, 96)).split(b"\0")[0]
            if key == 0x1BF:
                self.put(obj + 0xC0, "B", value)
            if key == 0x194:
                self.put(obj + 0x64, "I", value)
            if key == 0x1C0:
                self.put(obj + 0xC4, "I", value)
                self.put(obj + 0xCC, "I", value)
            self.props[index, key] = value

        def position(obj, x, y, _):
            self.pos[(obj - CONTROLS) // 256] = struct.unpack("<ii", struct.pack("<II", x & 0xFFFFFFFF, y & 0xFFFFFFFF))

        for i, (slot, cb) in enumerate((
                (BASE + 0xB1758 + 0x178, create), (VT + 0x30, lambda *_: 0xB00),
                (VT + 0x48, lambda _, what, index, unused: CONTROLS + (18 + index) * 256), (VT + 0x58, lambda *_: 0),
                (VT + 0x80, lambda *_: 0), (VT + 0xA0, setter),
                (VT + 0xA8, lambda obj, w, h, _: self.sizes.update({(obj - CONTROLS) // 256: (w, h)})),
                (VT + 0xC0, position), (TEX + 0x198, get), (OWNER + 0x198, get))):
            self.put(slot, "Q", CALLBACKS + i)
            self.stub(CALLBACKS + i, cb)
        self.invoke(0x128)
        self.assertEqual(self.created, [0xB18, 0xB1C, 0xB1C] + [0xB18] * 3 + [0xB1C])

    def delivered(self, raw, vodka=0, beer=0, rum=0):
        # 60 residents at rate 20 give a full Tavern reserve of 100 raw units.
        self.put(HOUSE + 0x56, "H", raw)
        self.put(HOUSE + 0x14, "I", 0x80000000 | vodka | (beer << 10) | (rum << 20))

    def test_household_fulfillment_uses_actual_drinks_even_after_stock_changes(self):
        for i in (10, 11, 12):
            self.assertEqual(self.get(CONTROLS + i * 256 + 0xC8, "I"), (42,))
            self.assertEqual(self.props[i, 0x1BC], 100)
            self.assertEqual(self.props[i, 0x1C2], 0)
        for raw, split, expected, total in (
                (20, (1000, 0, 0), (100, 0, 0), 20), (80, (0, 1000, 0), (0, 100, 0), 80),
                (80, (0, 0, 1000), (0, 0, 100), 80), (100, (200, 800, 0), (100, 100, 0), 100),
                (100, (200, 0, 800), (100, 0, 100), 100), (100, (200, 200, 600), (100, 25, 75), 100),
                (100, (0, 500, 500), (0, 63, 63), 80), (70, (200, 200, 600), (70, 18, 53), 71),
                (50, (200, 400, 400), (50, 25, 25), 50), (0, (200, 800, 0), (0, 0, 0), 0)):
            with self.subTest(raw=raw, split=split):
                self.delivered(raw, *split)
                before = bytes(self.vm.mem_read(HOUSE, 0x100))
                for beer, rum in ((0, 0), (5120, 0), (0, 5120)):
                    self.put(PUB + 0x2C, "HH", beer, rum)
                    self.invoke(0x140, 1)
                    self.assertEqual(tuple(self.props[i, 0x1C0] for i in (10, 11, 12)), expected)
                    self.assertEqual(self.props[18, 0x1C0], total)
                    self.assertEqual(self.label(13), f"{total}%")
                    self.assertEqual(self.get(PUB + 0x2C, "HH"), (beer, rum))
                    self.assertEqual(self.vm.mem_read(HOUSE, 0x100), before)

    @unittest.skipUnless(os.name == "nt" and struct.calcsize("P") == 8,
                         "The household shopper runs on Windows AMD64.")
    def test_citizen_bars_follow_the_returning_shopper(self):
        # Feed the actual worker return into the panel, including a split
        # between Beer and Rum. A sale alone must leave every bar empty.
        self.put(HOUSE + 0x52, "H", 960)
        with tavern.fixtures.OriginalSupplyTests.mapped(self, self.world.data) as (image, _):
            for supply, expected in (((5120, 0, 0), (100, 0, 0, 20)),
                                     ((0, 5120, 0), (0, 100, 0, 80)),
                                     ((0, 0, 5120), (0, 0, 100, 80)),
                                     ((5120, 30, 50), (100, 38, 63, 100))):
                with self.subTest(supply=supply):
                    w = tavern.NativeWorld(image.base)
                    v, b, r = supply
                    _, _, _, reserve = w.visit(2, vodka=v, beer=b, rum=r, residents=8,
                                               population=960, capacity=100)
                    for raw, mix, bars in ((*w.before_return, (0, 0, 0, 0)), (reserve, w.mix, expected)):
                        self.put(HOUSE + 0x56, "H", raw)
                        self.put(HOUSE + 0x14, "I", mix)
                        self.invoke(0x140, 1)
                        self.assertEqual(tuple(self.props[i, 0x1C0] for i in (10, 11, 12, 18)), bars)

    def test_previous_service_without_a_known_split_shows_no_invented_breakdown(self):
        self.put(HOUSE + 0x56, "H", 80)
        self.invoke(0x148)
        for i in (10, 11, 12):
            self.assertIn("Geen leveringsgegevens", self.label(i, 0x1C9))
            self.assertEqual(self.props[i, 0x1C0], 0)
        self.put(HOUSE + 0x56, "H", 0)
        self.invoke(0x148)
        self.assertTrue(all(self.label(i, 0x1C9) == FORMAT for i in (10, 11, 12)))

    def test_optional_shares_have_their_own_denominators(self):
        for tier, split, expected, total in (
                (0, (1000, 0, 0), (100,), 100),
                (0, (600, 0, 0), (60,), 60),
                (1, (800, 0, 0), (100, 0), 100),
                (1, (800, 100, 0), (100, 50), 100),
                (1, (400, 200, 0), (50, 100), 50),
                (3, (200, 400, 0), (100, 100, 0), 100),
                (3, (200, 0, 400), (100, 0, 100), 100),
                (3, (200, 400, 400), (100, 100, 100), 100),
                (3, (200, 200, 200), (100, 50, 50), 60),
                (3, (100, 100, 300), (50, 25, 75), 70)):
            with self.subTest(tier=tier, split=split):
                self.put(NEEDS, "B", tier)
                self.delivered(100, *split)
                self.invoke(0x148)
                self.assertEqual(tuple(self.props[i, 0x1C0] for i in (10, 11, 12)
                                       if self.props[i, 0x194]), expected)
                self.assertEqual(self.props[18, 0x1C0], total)

    def use_native_bars(self):
        # Exercise the actual B18 property setters and hit test. Checking
        # property values alone misses a zero good ID disabling the tooltip.
        self.tips = []

        def capture(template, args, *_):
            def read(address):
                return bytes(self.vm.mem_read(address, 96)).split(b"\0")[0].decode("cp1252")
            self.tips.append((read(template), read(self.get(args, "Q")[0]), self.get(args + 32, "I")[0]))

        self.stub(BASE + 0x1D4F0, capture)  # boundary to the localized text renderer
        self.put(VIEW + 0x708, "f", 524)
        # Native B18 forwards visibility to the fill layer via its
        # secondary interface. Keep draw and hit-test state independent.
        layer = TEX + 0x1000
        self.layer_hidden = {}
        self.put(VT + 0xF0, "Q", CALLBACKS + 0x100)
        self.stub(CALLBACKS + 0x100, lambda obj, key, value, _:
                  self.layer_hidden.update({obj: value}) if key == 4 else None)
        for i in (7, 10, 11, 12, 18):
            bar = CONTROLS + i * 256
            self.put(bar, "Q", BASE + 0xA4DA0)
            self.put(bar + 0x20, "II", 50, 50)
            self.put(bar + 0x64, "I", self.props.get((i, 0x194), 1))
            frame = layer + i * 32
            self.put(bar + 8, "Q", frame)
            self.put(bar + 0xA8, "Q", frame + 8)
            self.put(frame, "QQQ", VT, 0, VT)
        # The native service grid has already filled the Tavern bar from
        # the raw reserve. The custom refresh must update both fields.
        bar = CONTROLS + 18 * 256
        self.put(bar + 0x18, "II", 15, 416)
        self.put(bar + 0xC4, "I", 100)
        self.put(bar + 0xCC, "I", 100)

    def hover(self, *indices):
        self.tips.clear()
        for i in indices:
            bar = CONTROLS + i * 256
            x, y = self.get(bar + 0x18, "II")
            hover, = self.get(BASE + 0xA4DA0 + 0x120, "Q")
            self.assertEqual(farm.FarmTests.call(self, hover, bar, x + 24, y + 24), 1)
            self.assertEqual(self.get(bar + 0xC4, "I")[0], self.tips[-1][2])
        return self.tips

    def test_native_bar_hover_passes_distinct_names_and_live_percentages_to_the_game(self):
        self.use_native_bars()
        # Observed Citizen house. The raw reserve exceeds full demand,
        # but part of the balance has no recorded drink behind it.
        self.put(HOUSE + 0x52, "H", 3584)
        self.delivered(6185, 140, 563, 0)
        self.invoke(0x140, 1)
        self.assertEqual(self.label(13), "73%")
        self.assertEqual(self.label(8), "88%")
        self.assertEqual(self.hover(7, 18, 10, 11, 12), [
            (FORMAT, "Voedsel", 88), (FORMAT, "Taveerne", 73),
            (FORMAT, "Wodka", 72), (FORMAT, "Bier (of Rum)", 73), (FORMAT, "Rum (of Bier)", 0)])
        # A later tick in an existing city must update the visible number
        # before the player hovers over any of the four icons.
        self.delivered(4292, 236, 554, 0)
        self.invoke(0x140, 1)
        self.assertEqual(self.label(13), "57%")
        self.assertEqual(tuple(t[2] for t in self.hover(10, 11, 12, 18)), (85, 50, 0, 57))

    def test_legacy_reserve_cannot_fill_native_tavern_hover(self):
        self.use_native_bars()
        self.put(HOUSE + 0x56, "H", 100)
        self.put(HOUSE + 0x14, "I", 0)
        self.invoke(0x140, 1)
        self.assertEqual(self.hover(18), [(FORMAT, "Taveerne", 0)])
        for tip, _, value in self.hover(10, 11, 12):
            self.assertIn("Geen leveringsgegevens", tip)
            self.assertEqual(value, 0)
        self.delivered(100, 200, 0, 0)
        self.invoke(0x148)
        self.assertEqual(self.hover(18, 10), [(FORMAT, "Taveerne", 20), (FORMAT, "Wodka", 100)])

    def test_existing_citizen_record_through_loader_and_native_hover(self):
        # Replay synthetic 16-need records through the original stream reader.
        # Use separate VMs so the panel cannot consult the loader's stream.
        _, groups = tavern.fixtures.reviewed_tier_groups()
        citizen = tavern.fixtures.Residence(groups, 2)
        needs = bytes(citizen.needs)[:0x118]  # leave each VM's record pointer intact
        self.assertEqual((needs[2], citizen.maps[0][76]), (16, 11))
        loader = saved.HouseSaveTests()
        loader.world = self.world
        loader.setUp()
        loader.stream(False)
        loader.vm.mem_write(saved.NEEDS, needs)
        self.vm.mem_write(NEEDS, needs)
        self.use_native_bars()
        # A full native reserve can include a balance from before dev.5.
        # Unknown quantities must never be redistributed to the named drinks.
        scores = bytes(11) + bytes([128]) + bytes(4)
        for tag, parts, expected in (
                (0xD5, (150, 600, 0), (75, 75, 0, 75)),
                (0, (200, 800, 0), (0, 0, 0, 0)),
                (0xD5, (200, 0, 0), (100, 0, 0, 20)),
                (0xD5, (200, 200, 600), (100, 25, 75, 100))):
            with self.subTest(tag=tag, parts=parts):
                packed = 0x80000000 | parts[0] | parts[1] << 10 | parts[2] << 20
                loader.records = [struct.pack("<BBBBI", tag, 28, 16, 2, packed), scores]
                loader.read_record()
                self.assertEqual(loader.get(saved.HOUSE + 0x52, "H"), (28 * 128,))
                self.assertEqual(loader.get(saved.HOUSE + 0x54 + 2 * 11, "H"), (5973,))
                for offset, size in ((0x14, 4), (0x50, 36)):
                    self.vm.mem_write(HOUSE + offset, bytes(loader.vm.mem_read(saved.HOUSE + offset, size)))
                before = bytes(self.vm.mem_read(HOUSE, 0x78))
                self.invoke(0xE0, HOUSE)
                self.assertEqual(self.label(13), f"{expected[3]}%")
                self.assertEqual(tuple(t[2] for t in self.hover(10, 11, 12, 18)), expected)
                self.assertEqual(self.vm.mem_read(HOUSE, 0x78), before)

    def test_selected_citizen_at_unlock_and_after_distillery_delivery(self):
        self.mask &= ~DISTILLERY
        self.delivered(100, 200, 0, 0)
        self.invoke(0xE0, HOUSE)
        self.assertEqual(self.props[18, 0x1C0], 100)
        self.assertIn("200", self.label(9))
        self.assertIn("Nog niet", self.label(12, 0x1C9))
        self.delivered(100, 100, 800, 0)
        self.invoke(0x148)
        self.assertEqual(tuple(self.props[i, 0x1C0] for i in (10, 11, 18)), (50, 100, 50))
        self.delivered(100, 200, 0, 0)
        self.mask |= DISTILLERY
        self.invoke(0x140, 1)
        self.assertEqual(self.props[18, 0x1C0], 20)
        self.assertEqual(self.label(9), "Lever Bier of Rum")
        self.assertEqual(self.label(8), "88%")
        self.assertEqual(self.label(18, 0x1CA), "Taveerne")
        self.assertEqual(self.label(13), "20%")
        self.assertNotIn((18, 0x198), self.props)
        self.assertEqual(self.label(13, 0x1C9), "Lever Bier of Rum")
        self.assertEqual([self.props[i, 0x198] for i in (10, 11, 12)], [801, 702, 703])
        self.assertEqual(self.props[11, 0x1C0], 0)
        self.put(OTHER + 0x2E, "H", 256)
        self.invoke(0x148)
        self.assertEqual(self.label(9), "Bier of Rum vereist")
        self.put(NEEDS, "B", 3)
        self.invoke(0x148)
        self.assertIn("één taveerne", self.label(9))
        self.put(NEEDS, "B", 2)
        self.put(PUB + 0x2E, "H", 256)
        self.invoke(0x148)
        self.assertEqual(self.props[12, 0x198], 803)
        self.assertEqual(self.props[12, 0x1C0], 0)  # in stock, not delivered
        self.assertEqual(self.label(9), "Bier of Rum vereist")

    def test_unused_drinks_disable_both_layers_and_cannot_answer_hover(self):
        self.use_native_bars()
        self.delivered(0)
        # Switch from a fully populated panel to a newly built Pioneer
        # house, through the empty case, then back to a Citizen. The
        # previous tile positions are still inside the visible panel.
        for tier, residents, active in ((2, 28, 3), (0, 5, 1), (0, 0, 0),
                                        (0, 5, 1), (1, 15, 2), (2, 28, 3)):
            self.put(NEEDS, "B", tier)
            self.put(HOUSE + 0x50, "HH", residents * 64, residents * 128)
            self.invoke(0xE0, HOUSE)
            self.invoke(0x140, 1)
            self.tips.clear()
            for i in range(3):
                bar = CONTROLS + (10 + i) * 256
                frame, = self.get(bar + 8, "Q")
                fill, = self.get(bar + 0xA8, "Q")
                visible = i < active
                self.assertEqual(self.get(bar + 0x64, "I"), (int(visible),))
                self.assertEqual(self.layer_hidden[frame], int(not visible))
                self.assertEqual(self.layer_hidden[fill + 8], int(not visible))
                hover, = self.get(BASE + 0xA4DA0 + 0x120, "Q")
                hit = farm.FarmTests.call(self, hover, bar, 39 + 54 * i, 422)
                self.assertEqual(hit, int(visible))
            self.assertEqual(len(self.tips), active)

    def test_tier_changes_leave_no_stale_drinks(self):
        for tier, ids, hint in ((3, [29, 54, 55], "Lever Bier of Rum"),
                                (1, [29, 54], "Bier optioneel"), (0, [29], "Wodka nodig")):
            self.put(NEEDS, "B", tier)
            self.invoke(0x148)
            self.assertEqual(self.label(9), hint)
            self.assertEqual([self.props[i, 0x1BF] for i in range(10, 13) if self.props[i, 0x194]], ids)
            if tier == 1:
                self.assertEqual(self.label(11, 0x1CA), "Bier (optioneel)")
        self.put(NEEDS, "B", 3)
        self.put(PUB + 0x2C, "H", 1)
        self.invoke(0x148)
        self.assertIn("volstaat", self.label(9))
        self.assertEqual([self.label(i, 0x1CA) for i in (10, 11, 12)], ["Wodka", "Bier", "Rum"])
        for tier, residents, mask in ((4, 15, 1), (2, 0, 1), (0, 1, 0)):
            self.mask = mask
            self.put(NEEDS, "B", tier)
            self.put(HOUSE + 0x52, "H", residents)
            self.invoke(0x148)
            self.assertTrue(all(self.pos[i][0] < 0 for i in (9, 13)))
            self.assertFalse(any(self.props[i, 0x194] for i in (10, 11, 12)))

    def test_localized_tavern_guidance_and_stock(self):
        for names, separator, prompt in (
                (("Fish", "Vodka", "Beer", "Rum"), "or", "Supply Beer or Rum"),
                (("Vis", "Wodka", "Bier", "Rum"), "of", "Lever Bier of Rum"),
                (("Fisch", "Wodka", "Bier", "Rum"), "oder", "Bier oder Rum liefern"),
                (("Poisson", "Vodka", "Bière", "Rhum"), "ou", "Livrer bière ou rhum"),
                (("Pesce", "Vodka", "Birra", "Rum"), "o", "Fornisci birra o rum"),
                (("Pescado", "Vodka", "Cerveza", "Ron"), "o", "Suministra cerveza o ron")):
            self.language(*names)
            self.invoke(0x148)
            self.assertEqual(self.label(9), prompt)
            self.assertEqual(self.label(13, 0x1C9), prompt)
            self.assertIn(f"({separator} ", self.label(11, 0x1CA))
            for i, good in enumerate(names[1:], 10):
                self.assertTrue(self.label(i, 0x1CA).startswith(good))

    def test_no_active_tavern_and_no_vodka_are_distinct(self):
        self.shops()
        self.invoke(0x148)
        self.assertIn("Taveerne", self.label(9))
        self.shops(PUB)
        self.put(PUB + 0x28, "HHHH", 0, 0, 400, 0)
        self.invoke(0x148)
        self.assertEqual(self.label(9), "Lever Wodka")

    def test_non_tavern_service_and_unsupported_location(self):
        self.put(CONTROLS + 18 * 256 + 0xC0, "B", 77)
        self.put(INDEX + 0x58, "Q", 0)
        self.invoke(0x148)
        self.assertNotIn((18, 0x1CA), self.props)
        self.assertNotIn((18, 0x1C0), self.props)
        self.assertTrue(all(self.pos[i][0] < 0 for i in (9, 13)))
        self.assertFalse(any(self.props[i, 0x194] for i in (10, 11, 12)))
        self.put(CONTROLS + 18 * 256 + 0xC0, "B", 76)
        self.invoke(0x148)
        self.assertEqual(self.label(9), "Bier of Rum vereist")
        # A failed nearby-stock lookup does not invalidate house deliveries.
        self.assertEqual(self.label(11, 0x1C9), FORMAT)
        self.put(NEEDS + 3 + 76, "B", 255)
        self.invoke(0x148)
        self.assertFalse(self.props[10, 0x194])

    def test_compact_and_full_height_layouts_clear_existing_need_icons(self):
        for height in (524, 580, 640, 900):
            for services in (4, 5):
                with self.subTest(height=height, services=services):
                    self.put(VIEW + 0x6F8, "ff", 123, 34)
                    self.put(VIEW + 0x708, "f", height)
                    self.put(VIEW + 0x7F4, "I", services)
                    self.put(CONTROLS + 6 * 256 + 0xD8, "I", services)
                    self.invoke(0xF0)
                    self.assertEqual([self.label(i, 0x1CA) for i in (10, 11, 12)],
                                     ["Wodka", "Bier (of Rum)", "Rum (of Bier)"])
                    for i in (10, 11, 12):
                        self.assertNotIn((i, 0x1C4), self.props)
                    boxes = [(4, 55, 171, 235), (175, 67, 231, 138)]
                    for count, top in ((11, 236), (services - 1, 470)):
                        for index in range(count):
                            x, y = 15 + index % 4 * 54, top + index // 4 * 54
                            boxes.append((x, y, x + 50, y + 50))
                    for i in (*range(7, 13), 18):
                        x, y = self.pos[i]
                        if x < 0:
                            continue
                        x, y = x - 123, y - 34
                        w, h = (50, 50) if i == 18 else self.sizes[i]
                        self.assertTrue(0 <= x < x + w <= 246 and 0 <= y < y + h <= height)
                        for a, b, c, d in boxes:
                            self.assertTrue(x >= c or y >= d or x + w <= a or y + h <= b, (i, x, y, a, b, c, d))
                        boxes.append((x, y, x + w, y + h))
                    self.assertEqual([self.pos[i] for i in (10, 11, 12)],
                                     [(123 + x, 34 + 398) for x in (15, 69, 123)])
                    self.assertEqual(self.pos[18], (123 + 177, 34 + 361))
                    self.assertEqual(self.pos[13], (123 + 173, 34 + 413))
                    self.assertEqual([self.pos[i] for i in range(19, 18 + services)],
                                     [(123 + 15 + i * 54, 34 + 470) for i in range(services - 1)])
                    self.assertEqual(self.sizes[6], (212, 159))


class CultureDrinkPanelTests(DrinkPanelTests):
    @classmethod
    def setUpClass(cls):
        farm.FarmTests.setUpClass.__func__(cls)
        culture = compose.derive_view(display.original(), food_overhaul=True)
        cls.view = PE(alcohol_culture_native.transform_view(culture))
