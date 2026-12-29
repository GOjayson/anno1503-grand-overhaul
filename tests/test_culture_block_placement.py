"""Replay the live rectangular quay preview in the reviewed stock world module."""

from hashlib import sha256
from itertools import product
import os
from pathlib import Path
from struct import pack
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from anno1503_overhaul.culture_buildings import live_build, quay, quay_placement, quay_world
from test_culture_quay_world import COMMAND, ISLAND, STACK, STATUS, STUB, TABLE, WELT, mapped_world


ORIGIN = (504, 728)
WIDTH, HEIGHT = 256, 248
VERTICES, OBJECTS = 0x30001000, 0x30021000
DEFINITION = ISLAND + 0x500
# The original caller reads the angle and computes the vertex pointer
# before the hook. It tests EAX and writes the level after returning.
PREPARE, ACCEPT = 0x3B653, 0x3B69D


def rectangles():
    for angle in range(4):
        yield quay.SMALL, angle, 2, 2
        yield quay.SQUARE, angle, 8, 8
        for ident, width in ((quay.NARROW, 1), (quay.MEDIUM, 2), (quay.LARGE, 4)):
            w, h = (2*width, width) if angle & 1 else (width, 2*width)
            yield ident, angle, w, h


class BlockPlacement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (os.environ.get("ANNO_QUAY_ZIG") and os.environ.get("ANNO_CULTURE_STOCK")):
            raise unittest.SkipTest("Set ANNO_QUAY_ZIG and ANNO_CULTURE_STOCK for live placement.")
        stock = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoWelt.dll").read_bytes()
        cls.raw = quay_world._construct(stock, food_overhaul=False, live=live_build.compile_surface())

    def setUp(self):
        self.vm, self.X = mapped_world(self.raw)
        import unicorn

        self.vm.mem_map(0x30000000, 0xA1000)
        self.vm.mem_write(DEFINITION, pack("<Q", TABLE))
        self.vm.mem_write(TABLE + 0xD8, pack("<Q", STUB))
        # A fixed MOV EAX,[RIP+disp32] / RET reads the requested height
        # without modifying already translated Unicorn instructions.
        self.vm.mem_write(STUB, b"\x8b\x05" + pack("<i", STATUS - STUB - 6) + b"\xc3")
        self.vm.mem_write(ISLAND + 0x20, pack("<Q", VERTICES))
        self.vm.hook_add(unicorn.UC_HOOK_CODE, self.record, begin=STUB, end=STUB)
        for rva in (ACCEPT, quay_placement.REJECT):
            self.vm.hook_add(unicorn.UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(),
                             begin=WELT+rva, end=WELT+rva)

    def record(self, machine, *_):
        regs = self.X
        self.calls.append(tuple(machine.reg_read(r) for r in (
            regs.UC_X86_REG_RCX, regs.UC_X86_REG_RDX, regs.UC_X86_REG_R8, regs.UC_X86_REG_R9)))

    def preview(self, ident, angle, w, h, *, x=106, y=233, shore=None, edits=None,
                pier=None, objects=True, native=48):
        vm, regs = self.vm, self.X
        west, north = ORIGIN
        vm.mem_write(ISLAND, pack("<Q4HQ", TABLE, west, north, WIDTH, HEIGHT,
                                  OBJECTS if objects else 0))
        command = pack("<HHH4B", ident, west+x, north+y, angle, 0, 255, 0)
        vm.mem_write(COMMAND, command)
        origin = VERTICES + y*(WIDTH+1) + x
        for j in range(-1, h+2):
            row = bytearray(w+3)
            for i in range(-1, w+2):
                distance = {"N": j, "S": h-j, "W": i, "E": w-i}.get(shore, 6)
                level = (48, 40, 32, 16, 8, 0)[max(0, min(distance, 5))]
                row[i+1] = (edits or {}).get((i, j), level)
            vm.mem_write(origin + j*(WIDTH+1)-1, bytes(row))
            vm.mem_write(OBJECTS + 8*((y+j)*WIDTH+x-1), bytes((w+3)*8))
        if pier:
            i, j, word = pier
            vm.mem_write(OBJECTS + 8*((y+j)*WIDTH+x+i), pack("<H", word))

        # Only the definition's virtual height calculation is substituted.
        self.calls = []
        vm.mem_write(STATUS, pack("<i", native))
        vm.mem_write(STACK + 0x30, pack("<H", west+x))
        for reg, value in ((regs.UC_X86_REG_RSP, STACK), (regs.UC_X86_REG_RBX, COMMAND),
                           (regs.UC_X86_REG_RSI, ISLAND), (regs.UC_X86_REG_R12, DEFINITION),
                           (regs.UC_X86_REG_R11, north+y), (regs.UC_X86_REG_R13, 0)):
            vm.reg_write(reg, value)
        vm.emu_start(WELT + PREPARE, 0, count=2000)
        stop = vm.reg_read(regs.UC_X86_REG_RIP) - WELT
        self.assertIn(stop, (ACCEPT, quay_placement.REJECT))
        self.assertEqual(vm.reg_read(regs.UC_X86_REG_RSP), STACK)
        if self.calls:
            self.assertEqual(self.calls, [(DEFINITION, origin, WIDTH+1, angle)])
            self.assertEqual(stop == ACCEPT, native >= 0)
        result = command[:8] + bytes((native, 0)) if stop == ACCEPT else command
        self.assertEqual(vm.mem_read(COMMAND, len(command)), result)
        return stop == ACCEPT

    def test_verified_world_output(self):
        self.assertEqual(sha256(self.raw).hexdigest(), live_build.OUTPUT)

    def test_require_the_whole_rotated_coast(self):
        for block, side in product(rectangles(), "NESW"):
            _, _, w, h = block
            tip = {"N": (w, -1), "E": (w+1, h), "S": (w, h+1), "W": (-1, h)}[side]
            with self.subTest(block=block, shore=side):
                self.assertTrue(self.preview(*block, shore=side))
                self.assertFalse(self.preview(*block, shore=side, edits={tip: 47}))
                self.assertFalse(self.calls)
                self.assertFalse(self.preview(*block, shore=side, native=-1))
                self.assertTrue(self.calls)

    def test_margin_tracks_each_rotated_dimension(self):
        for block in rectangles():
            _, _, w, h = block
            for axis, last in (("x", WIDTH-w-5), ("y", HEIGHT-h-5)):
                for pos in (-1, 3, 4, last, last+1, last+4):
                    with self.subTest(block=block, axis=axis, position=pos):
                        self.assertEqual(self.preview(*block, shore="N", **{axis: pos}), 4 <= pos <= last)

    def test_adjacent_rim_required_away_from_shore(self):
        for block in rectangles():
            _, angle, w, h = block
            self.assertFalse(self.preview(*block, objects=False))
            for i, j in ((0, -1), (w, 0), (0, h), (-1, 0)):
                for ident in (3974, 3975, 3977, 3982, 3983, 3988):
                    with self.subTest(block=block, side=(i, j), pier=ident):
                        self.assertTrue(self.preview(*block, pier=(i, j, ident | angle << 14)))
                for ident in (0, 1477, *range(1478, 1491), 2509, 3981, 3996):
                    with self.subTest(block=block, side=(i, j), unrelated=ident):
                        self.assertFalse(self.preview(*block, pier=(i, j, ident)))

    def test_rim_contact_anywhere_on_an_edge_but_never_only_diagonally(self):
        for block in (*rectangles(), (quay.SURVEY, 1, 4, 4)):
            _, _, w, h = block
            for i, j in (*product(range(w), (-1, h)), *product((-1, w), range(h))):
                with self.subTest(block=block, edge=(i, j)):
                    self.assertTrue(self.preview(*block, pier=(i, j, 3974)))
            for i, j in product((-1, w), (-1, h)):
                with self.subTest(block=block, diagonal=(i, j)):
                    self.assertFalse(self.preview(*block, pier=(i, j, 3974)))

    def test_dry_tiles_and_high_vertices_rejected_even_beside_a_wall(self):
        for block in rectangles():
            _, _, w, h = block
            for x, y in product(range(w+1), range(h+1)):
                with self.subTest(block=block, point=(x, y)):
                    self.assertFalse(self.preview(*block, pier=(0, -1, 3974), edits={(x, y): 49}))
                    if x < w and y < h:
                        dry = {(x+i, y+j): 48 for i, j in product(range(2), repeat=2)}
                        self.assertFalse(self.preview(*block, pier=(0, -1, 3974), edits=dry))

    def test_standard_survey_and_native_fallthrough(self):
        for angle in range(4):
            standard = (quay.SURVEY, angle, 4, 4)
            self.assertFalse(self.preview(*standard))
            self.assertTrue(self.preview(*standard, pier=(4, 1, quay.SURVEY)))
            for ident in (1477, 1478, *range(1482, 1487), 1490, 2509, 3974, 3996):
                with self.subTest(ident=ident, angle=angle):
                    self.assertTrue(self.preview(ident, angle, 1, 1, x=3, objects=False, native=37))
                    self.assertFalse(self.preview(ident, angle, 1, 1, x=3, objects=False, native=-1))
                    self.assertTrue(self.calls)


if __name__ == "__main__":
    unittest.main()
