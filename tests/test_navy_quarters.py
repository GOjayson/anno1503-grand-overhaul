"""Exercise HE's actual passenger calls, command paths and crew stream offline."""
from io import BytesIO
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parent))
import test_navy_save as save
from test_navy_save import (
    CAREER, COUNT, DEFINITION, MAPPING, OWNER, SCENE, SHIP, STACK, STOP, STREAM, WORLD,
)
from anno1503_overhaul import navy_native, navy_quarters
from anno1503_overhaul.world_runtime_build import PE, RuntimeBuildError


UNIT = STOP + 0x1000
TRAINED = save.captain_record(3, 600, (1 << 11) | (1 << 42))  # Shore, Troop Quarters
STOCK = save.ROOT / ".local/game-copies/World Settings"


class NavyQuartersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        save.NavySaveTests.setUpClass()

    def prepare(self, trained=True):
        self.o = o = save.NavySaveTests()
        o.machine()
        o.put(DEFINITION + 8, "I", 1506)
        o.put(DEFINITION + 0xff, "B", 8)
        if trained:
            o.vm.mem_write(CAREER, TRAINED)
            self.assertEqual(o.call(o.exports["assign_record"], SHIP, CAREER), 1)
        return o

    def test_capacity_is_per_carrier_and_never_extends_storage(self):
        o = self.prepare()
        for hull, base, expected in ((1501, 12, 12), (1502, 2, 2), (1503, 3, 4),
                                     (1504, 6, 8), (1505, 2, 2), (1506, 8, 10),
                                     (1507, 8, 8), (1508, 4, 4), (1506, 11, 12)):
            with self.subTest(hull=hull, base=base):
                o.put(DEFINITION + 8, "I", hull)
                o.put(DEFINITION + 0xff, "B", base)
                self.assertEqual(o.call(o.exports["navy_berths"], DEFINITION, SHIP), expected)
                self.assertEqual(o.call(o.exports["navy_berths"], DEFINITION, UNIT), base)
                self.assertEqual(o.get(DEFINITION + 0xff, "B"), base)

    def test_both_boarding_orders_find_extra_berths_and_stop_at_ten(self):
        o = self.prepare()
        self.passenger(234)
        board = o.get(o.get(SHIP, "Q") + 0x168, "Q")
        x = o.x
        o.put(SHIP + 0x208, "8Q", *([UNIT] * 8))
        for index in (8, 9):
            self.assertEqual(o.call(WORLD + 0xd51c0, 0, SHIP), 1)
            for start, found, result in ((0xd6c40, 0xd6cb7, x.UC_X86_REG_EBP),
                                         (0xd7230, 0xd72b2, x.UC_X86_REG_EDI)):
                o.vm.reg_write(x.UC_X86_REG_RSP, STACK)
                o.vm.reg_write(x.UC_X86_REG_RDX, UNIT)
                o.vm.reg_write(x.UC_X86_REG_R8, SHIP)
                o.vm.emu_start(WORLD + start, WORLD + found, count=5000)
                self.assertEqual(o.vm.reg_read(x.UC_X86_REG_RIP), WORLD + found)
                self.assertEqual(o.vm.reg_read(result), index)
            self.assertEqual(o.call(board, SHIP, UNIT, index), index)
            self.assertEqual(o.get(SHIP + 0x208 + 8 * index, "Q"), UNIT)
            self.assertEqual(o.get(SHIP + 0x268, "I"), index)
            self.assertEqual(o.get(SHIP + 0x270, "Q"), OWNER)
        self.assertEqual(o.call(WORLD + 0xd51c0, 0, SHIP), 0)
        o.vm.mem_write(SHIP + 0x208, bytes(9 * 8))
        self.assertEqual(o.call(WORLD + 0xd5250, 0, SHIP), 0)  # 10th occupied
        o.put(SHIP + 0x250, "Q", 0)
        self.assertEqual(o.call(WORLD + 0xd5250, 0, SHIP), 1)

    def passenger(self, ident):
        """Stand in for an individual soldier and its factory. The real ship
        methods write and load CREW, both unit header formats and the slot."""
        o = self.o
        x = o.x
        o.put(UNIT, "Q", UNIT + 0x100)

        def serialize(obj, stream, mode, count):
            o.put(count, "I", 0)
            return 1

        def allocate(factory, ignored, figure, resident_id):
            self.assertEqual((figure, resident_id), (DEFINITION, ident))
            o.put(o.get(o.vm.reg_read(x.UC_X86_REG_RSP) + 0x30, "Q"), "Q", UNIT)
            return 0

        def read(obj, stream, context, length):
            o.put(o.get(o.vm.reg_read(x.UC_X86_REG_RSP) + 0x28, "Q"), "I", 0)
            return 1

        methods = {0x88: lambda *_: ident, 0xf8: lambda *_: DEFINITION,
                   0xe8: serialize, 0xe0: read}
        for slot in (8, 0x118, 0x120, 0xa8):
            methods[slot] = lambda *_: 0
        for slot, callback in methods.items():
            o.put(UNIT + 0x100 + slot, "Q", UNIT + 0x400 + slot)
            o.stub(UNIT + 0x400 + slot, callback)
        o.put(SCENE + 0x208, "Q", UNIT + 0x800)
        o.put(UNIT + 0x800, "QQ", UNIT + 0x808, UNIT + 0x900)
        o.stub(UNIT + 0x900, allocate)
        o.stub(WORLD + 0xd1910, lambda *_: 0)

    def test_crew_roundtrip_with_empty_earlier_slots_and_bad_indices(self):
        for ident in (234, 70000):
            with self.subTest(ident=ident):
                o = self.prepare()
                self.passenger(ident)
                o.put(SHIP + 0x250, "Q", UNIT)
                blob = o.save()
                self.assertEqual(blob[-2], 9)
                self.assertIn(b"CREW", blob)
                o = self.prepare(False)
                self.passenger(ident)
                o.load(blob)
                self.assertEqual(o.get(SHIP + 0x250, "Q"), UNIT)
                self.assertEqual(o.captain(), TRAINED)
                self.assertEqual(o.save(), blob)
                for index in (9, 10, 11, 12, 13, 255):
                    o = self.prepare(False)
                    self.passenger(ident)
                    if index == 9:  # Duplicate must not replace the first unit.
                        o.put(SHIP + 0x250, "Q", UNIT + 32)
                    o.data = BytesIO(blob[:-2] + bytes([index]) + blob[-1:])
                    self.assertEqual(o.call(WORLD + 0x7af0, SHIP, STREAM, MAPPING, len(blob), COUNT), 0)
                    self.assertEqual(o.get(SHIP + 0x270, "Q"), OWNER)
                    if index == 9:
                        self.assertEqual(o.get(SHIP + 0x250, "Q"), UNIT + 32)
                    if index >= 12:
                        self.assertEqual(o.get(SHIP + 0x268, "I"), 0xffffffff)

    def test_reset_capacity_checks_occupied_indices_even_when_count_is_one(self):
        # Use the actual post-load fit check with the same zero future mask
        # supplied by captain reset. Only the highest occupied index matters.
        untrained = save.captain_record(3, 600, 0)
        o = self.prepare()
        self.passenger(234)
        o.put(SHIP + 0x250, "Q", UNIT)
        blob = o.save().replace(TRAINED, untrained)
        self.assertIn(untrained, blob)
        for index in (7, 8, 9):
            with self.subTest(berth=index + 1):
                o = self.prepare(False)
                self.passenger(234)
                data = blob[:-2] + bytes([index]) + blob[-1:]
                if index == 7:
                    o.load(data)
                    self.assertEqual(o.get(SHIP + 0x240, "Q"), UNIT)
                else:
                    o.data = BytesIO(data)
                    self.assertEqual(o.call(WORLD + 0x7af0, SHIP, STREAM, MAPPING, len(data), COUNT), 0)
                self.assertEqual(o.get(SHIP + 0x270, "Q"), OWNER)

    def test_view_and_scene_pass_the_selected_carrier(self):
        import pefile
        o = self.prepare()
        x = o.x
        # Independently specify the caller's live definition/carrier registers.
        for name, base, cases in (
            ("View.dll", 0x350000000,
             ((0x6d697, 0x6d6a9, "RAX", "RDI"), (0x6d89f, 0x6d8b0, "RSI", "*RDI"),
              (0x6dcb1, 0x6dcc3, "R12", "*R15"), (0x7575c, 0x7576e, "RAX", "RDI"))),
            ("AnnoScene.dll", 0x360000000,
             ((0x19f25, 0x19f30, "R15", "R14"), (0x1a4f5, 0x1a4fe, "RCX", "RBX"),
              (0x1a55c, 0x1a56a, "R15", "RBX"), (0x1a6a4, 0x1a6b2, "R12", "RSI"),
              (0x1a882, 0x1a890, "R15", "RSI"), (0x1ace3, 0x1acf1, "R13", "R14"),
              (0x1ea3f, 0x1ea4d, "R15", "R13"), (0x2f835, 0x2f845, "RAX", "RSI"))),
        ):
            if not (STOCK / name).is_file():
                self.skipTest("Requires stock HE UI and scene modules.")
            raw = (STOCK / name).read_bytes()
            pe = pefile.PE(data=navy_native.transform(name, raw))
            image = pe.get_memory_mapped_image(ImageBase=base)
            o.vm.mem_map(base, (len(image) + 4095) & ~4095)
            o.vm.mem_write(base, image)
            lib = next(entry for entry in pe.DIRECTORY_ENTRY_IMPORT
                       if entry.dll.decode() == navy_native.LIBRARY)
            slot = next(sym.address for sym in lib.imports if sym.name == b"navy_berths")
            o.put(base + slot - pe.OPTIONAL_HEADER.ImageBase, "Q", o.exports["navy_berths"])
            for start, end, definition, carrier in cases:
                with self.subTest(name=name, site=hex(start)):
                    o.vm.reg_write(x.UC_X86_REG_RSP, STACK - 8)
                    o.vm.reg_write(getattr(x, "UC_X86_REG_" + definition), DEFINITION)
                    if carrier.startswith("*"):
                        o.put(UNIT + 0x7f8, "Q", SHIP)
                        o.vm.reg_write(getattr(x, "UC_X86_REG_" + carrier[1:]), UNIT)
                    else:
                        o.vm.reg_write(getattr(x, "UC_X86_REG_" + carrier), SHIP)
                    o.vm.emu_start(base + start, base + end, count=5000)
                    self.assertEqual(o.vm.reg_read(x.UC_X86_REG_RIP), base + end)
                    self.assertEqual(o.vm.reg_read(x.UC_X86_REG_EAX), 10)

    def test_wrong_crew_store_refused_before_any_edit(self):
        raw = bytearray((STOCK / "AnnoWelt.dll").read_bytes())
        raw[PE(raw).offset(0x1d131, 1)] ^= 1
        edits = []
        with self.assertRaises(RuntimeBuildError):
            navy_quarters.apply("AnnoWelt.dll", PE(raw), lambda *args: edits.append(args), lambda _: 0x200000)
        self.assertEqual(edits, [])


if __name__ == "__main__":
    unittest.main()
