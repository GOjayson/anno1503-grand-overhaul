"""Replay the quay cursor renderer against a private, in-memory line buffer."""

from hashlib import sha256
from itertools import product
import os
from pathlib import Path
from struct import iter_unpack, pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import quay, quay_outline
from anno1503_overhaul.world_runtime_build import PE


FRAME, STACK, CURSOR = 0x181000000, 0x28001008, 0x28004000
DRAW, TABLE, SEGMENT, BUFFER = 0x28005000, 0x28006000, 0x28007000, 0x28008000
BEGIN, SUBMIT = 0x28009000, 0x28009010


class OutlineImage(unittest.TestCase):
    def test_refuse_unknown_frame(self):
        with self.assertRaises(ValueError):
            quay_outline.derive_frame(b"")

    @unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Requires the stock Frame.")
    def test_pinned_output_and_reject_repeat(self):
        stock = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoFrame.dll").read_bytes()
        patched = quay_outline.derive_frame(stock)
        self.assertEqual(sha256(patched).hexdigest(), quay_outline.OUTPUT)
        with self.assertRaises(ValueError):
            quay_outline.derive_frame(patched)


@unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Set ANNO_CULTURE_STOCK for the cursor replay.")
class QuayOutline(unittest.TestCase):
    trim = False

    def setUp(self):
        try:
            import unicorn
            from unicorn import x86_const as X
        except ImportError as error:
            self.skipTest(str(error))
        vm = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        self.vm, self.X = vm, X
        stock = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoFrame.dll").read_bytes()
        districts = getattr(self, "districts", False)
        pe = PE(quay_outline.derive_frame(stock, trim=self.trim, canals=districts, districts=districts))
        vm.mem_map(FRAME, pe.image_size)
        for section in pe.sections:
            if section["raw_size"]:
                rva = section["rva"]
                vm.mem_write(FRAME + rva, pe.read(rva, section["raw_size"]))
        vm.mem_map(0x28000000, 0xA000)
        vm.mem_write(DRAW, pack("<Q", TABLE))
        vm.mem_write(TABLE + 0x140, pack("<Q8xQ", BEGIN, SUBMIT))
        vm.mem_write(SEGMENT + 8, pack("<Q", BUFFER))
        vm.mem_write(BEGIN, b"\x48\xb8" + pack("<Q", SEGMENT) + b"\xc3")
        vm.mem_write(SUBMIT, b"\xc3")
        for method in (BEGIN, SUBMIT):
            vm.hook_add(unicorn.UC_HOOK_CODE, self.record, begin=method, end=method)

    def record(self, vm, address, *_):
        self.assertEqual(vm.reg_read(self.X.UC_X86_REG_RCX), DRAW)
        self.calls.append(address)
        if address == SUBMIT:
            self.assertEqual(vm.reg_read(self.X.UC_X86_REG_RDX), SEGMENT)
            self.assertEqual(vm.mem_read(SEGMENT + 0x18, 4), pack("<I", 5))
            self.vertices = list(iter_unpack("<fffI8x", vm.mem_read(BUFFER, 5*24)))
            self.strips.append(self.vertices)

    def draw(self, ident, flag, rect, target, *, state=1, obstacle=(65535, 65535), shift=0):
        vm, X = self.vm, self.X
        self.calls, self.vertices, self.strips = [], [], []
        vm.mem_write(FRAME + quay_outline.STATUS, pack("<8H", ident, rect[0]+shift, rect[1],
                                                       0, state, 0, *obstacle))
        vm.mem_write(CURSOR - 0x1C4C, pack("<H2x4i", ident, *rect))
        vm.mem_write(CURSOR - 0x824, bytes([flag]))
        vm.mem_write(SEGMENT + 0x18, b"\xff" * 4)
        vm.mem_write(BUFFER, b"\xcc" * (6*24))
        for register, value in ((X.UC_X86_REG_RSP, STACK), (X.UC_X86_REG_RCX, CURSOR),
                                (X.UC_X86_REG_RDX, 2), (X.UC_X86_REG_R8, DRAW)):
            vm.reg_write(register, value)
        vm.emu_start(FRAME + 0xD090, FRAME + target, count=320)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), FRAME + target)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RSP), STACK - 0x38)
        self.assertEqual(vm.mem_read(BUFFER + 5*24, 24), b"\xcc"*24)

    def test_closed_perimeter_for_each_rotated_cursor(self):
        # Frame receives the already rotated, half-open world rectangle.
        for ident, turn, flag in product(quay.PLAN_SIZES, range(4), (0, 1)):
            with self.subTest(turn=turn, flag=flag):
                w, h = quay.PLAN_SIZES[ident]
                if turn % 2:
                    w, h = h, w
                x, y = 610 + turn, 961 - turn
                self.draw(ident, flag, (x, y, x+w, y+h), 0xD15C)
                self.assertEqual(self.calls, [BEGIN, SUBMIT])
                ring = [(x, y), (x+w, y), (x+w, y+h), (x, y+h), (x, y)]
                self.assertEqual(self.vertices, [(i, 2.0, j, 0xFFFF00) for i, j in ring])

    def test_states_obstacle_and_stale_result(self):
        for state, shift, color in [(0, 0, quay_outline.REJECTED), (2, 0, quay_outline.PENDING),
                                    (1, 1, quay_outline.REJECTED)]:
            self.draw(quay.SURVEY, 1, (610, 961, 614, 965), 0xD15C, state=state,
                      obstacle=(612,964), shift=shift)
            self.assertEqual(len(self.strips), 2 if not state else 1)
            self.assertEqual({v[3] for v in self.strips[0]}, {color})
            if not state:
                self.assertEqual(self.strips[1], [(x, 2.0, y, quay_outline.BLOCKER) for x,y in
                                 [(612,964), (613,964), (613,965), (612,965), (612,964)]])

    def test_rgba_pixels_from_the_stock_line_rasterizer(self):
        from anno1503_overhaul.world_options_visibility_calls import DISPLAY_SHA256

        # The display takes only the low word of the first vertex colour.
        # A conventional red (0xff0000) is therefore black. Exercise the
        # actual mode-12 segment, clipping and raster routines in isolation.
        raw = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "AnnoDisplay.dll").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), DISPLAY_SHA256)
        display, base = PE(raw), 0x184000000
        vm, X = self.vm, self.X
        vm.mem_map(base + 0x4F000, 0x7000)
        for start, end in ((0x4F8F0, 0x4F940), (0x51AA0, 0x51CA1), (0x551B0, 0x55298)):
            self.assertTrue(display.executable(start, end-start))
            vm.mem_write(base+start, display.read(start, end-start))
        raster, pixels, stop = CURSOR+0x200, CURSOR+0x400, CURSOR+0x900
        vm.mem_write(raster+8, pack("<5i4xQ", 16, 0, 15, 0, 15, pixels))
        vm.mem_write(STACK, pack("<Q", stop))
        for color, rgba in ((quay_outline.READY, (0, 255, 0, 255)),
                            (quay_outline.REJECTED, (255, 0, 0, 255)),
                            (quay_outline.PENDING, (255, 165, 0, 255)),
                            (quay_outline.BLOCKER, (255, 255, 0, 255)),
                            (0xFF0000, (0, 0, 0, 255))):
            with self.subTest(color=hex(color)):
                # Projected screen coordinates, one short horizontal edge.
                vm.mem_write(BUFFER, pack("<fffI8xfffI8x", 2, 2, 0, color, 7, 2, 0, color))
                vm.mem_write(pixels, bytes(16*16*4))
                for reg, value in ((X.UC_X86_REG_RCX, raster), (X.UC_X86_REG_RDX, BUFFER),
                                   (X.UC_X86_REG_R8, BUFFER+24), (X.UC_X86_REG_RSP, STACK)):
                    vm.reg_write(reg, value)
                vm.emu_start(base+0x4F8F0, stop, count=500)
                self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), stop)
                self.assertEqual(vm.mem_read(pixels+4*(2*16+3), 5*4), bytes(rgba)*5)

    def test_original_branch_for_other_plans_and_empty_bounds(self):
        cases = [(ident, 4, 8) for ident in (quay.SMALL, quay.SURVEY, quay.QUAY, 1482, 2509)]
        cases.extend((quay.LARGE, w, h) for w, h in ((0, 8), (4, 0), (4, 4), (8, 8), (8, 5)))
        for (ident, w, h), flag in product(cases, (0, 1)):
            with self.subTest(ident=ident, size=(w, h), flag=flag):
                self.draw(ident, flag, (610, 961, 610+w, 961+h), 0xD0D8 if flag else 0xD0AF)
                self.assertEqual(self.calls, [])
                self.assertEqual(self.vm.reg_read(self.X.UC_X86_REG_RBX), CURSOR)


class TrimOutline(QuayOutline):
    """The new Frame must also pass the ordinary cursor and rasterizer checks."""

    trim = True

    def test_removal_draws_the_selected_area_without_changing_click_coordinates(self):
        area = (601, 959, 611, 962)
        self.vm.mem_write(FRAME + quay_outline.STATUS + 16, pack("<4i", *area))
        perimeter = [(601, 959), (611, 959), (611, 962), (601, 962), (601, 959)]
        for x, y in (area[:2], (610, 961), (601, 961), (610, 959)):
            cursor = (x, y, x + 1, y + 1)
            for flag, state in product((0, 1), (0, 1, 2)):
                with self.subTest(cursor=cursor, flag=flag, state=state):
                    self.draw(quay.TRIM, flag, cursor, 0xD15C, state=state, obstacle=(606, 960))
                    color = (quay_outline.REJECTED, quay_outline.READY, quay_outline.PENDING)[state]
                    expected = [[(i, 2.0, j, color) for i, j in perimeter]]
                    if not state:
                        obstacle = [(606, 960), (607, 960), (607, 961), (606, 961), (606, 960)]
                        expected.append([(i, 2.0, j, quay_outline.BLOCKER) for i, j in obstacle])
                    self.assertEqual(self.strips, expected)
                    self.assertEqual(self.vm.mem_read(CURSOR - 0x1C48, 16), pack("<4i", *cursor))

    def test_stale_removal_and_other_tools_ignore_previous_area(self):
        self.vm.mem_write(FRAME + quay_outline.STATUS + 16, pack("<4i", 601, 959, 611, 962))
        self.draw(quay.TRIM, 1, (610, 961, 611, 962), 0xD15C, shift=1, obstacle=(606, 960))
        self.assertEqual(self.strips, [[(x, 2.0, y, quay_outline.REJECTED) for x, y in
                                      [(610, 961), (611, 961), (611, 962), (610, 962), (610, 961)]]])
        # A map Y numerically equal to the demolition ID must not redirect
        # an ordinary plan to the last selected demolition rectangle.
        y = quay.TRIM
        self.draw(quay.SMALL, 1, (610, y, 612, y+2), 0xD15C)
        self.assertEqual(self.strips, [[(i, 2.0, j, quay_outline.READY) for i, j in
                                      [(610, y), (612, y), (612, y+2), (610, y+2), (610, y)]]])
        self.draw(1490, 1, (610, 961, 611, 962), 0xD0D8)
        self.assertFalse(self.calls)


class DistrictOutline(TrimOutline):
    districts = True

    def test_both_arms_and_blocker_and_no_stale_ghost(self):
        area = (601, 959, 611, 961, 609, 961, 611, 966)
        self.vm.mem_write(FRAME + quay_outline.STATUS + 16, pack("<8i", *area))
        cursor = (610, 965, 611, 966)
        self.draw(quay.L_CLOCKWISE, 1, cursor, 0xD15C, state=0, obstacle=(609, 964))
        self.assertEqual(len(self.strips), 3)
        self.assertEqual([(s[0][0], s[0][2], s[2][0], s[2][2]) for s in self.strips],
                         [area[:4], area[4:], (609, 964, 610, 965)])
        self.draw(quay.L_ALTERNATE, 1, cursor, 0xD15C, state=1, shift=1)
        self.assertEqual(len(self.strips), 1)
        self.assertEqual(self.vertices[0], (610, 2.0, 965, quay_outline.REJECTED))
