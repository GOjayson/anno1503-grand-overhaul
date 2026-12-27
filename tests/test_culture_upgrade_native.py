"""Replay native trade upgrades against the licensed pre-Culture hosts."""

import os
from pathlib import Path
from struct import pack, pack_into
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import waterfront
from anno1503_overhaul.world_runtime_build import PE


# Real level I save IDs in level II/III pair order, independent of the emitter.
MARKETS = (2830, 2849, 2860, 2816, 2876, 2893, 2923, 2936, 2950, 2741)
POSTS = (2848, 2828, 2916, 2948, 2955, 2805)
GAME, WELT, FRAME = 0x181000000, 0x180000000, 0x182000000
TOWN, OCCUPIED, SELECTED, CURSOR, STACK = (0x28000000 + i * 0x1000 for i in range(5))
RSP = STACK + 0x808
VALIDATOR = WELT + 0xA9AA2
DISPATCH = 0x77126


def hosts():
    found = False
    for food, var in enumerate(("ANNO_CULTURE_STOCK", "ANNO_CULTURE_FOOD")):
        if os.environ.get(var):
            found = True
            yield bool(food), Path(os.environ[var])
    if not found:
        raise unittest.SkipTest("Set ANNO_CULTURE_STOCK or ANNO_CULTURE_FOOD to a licensed host.")


def mapped_host(root, food):
    try:
        import unicorn as U
        from unicorn import x86_const as X
    except ImportError as error:
        raise unittest.SkipTest(str(error)) from error
    vm = U.Uc(U.UC_ARCH_X86, U.UC_MODE_64)
    for base, name in ((GAME, "AnnoGame.dll"), (WELT, "AnnoWelt.dll"), (FRAME, "AnnoFrame.dll")):
        raw = (root / name).read_bytes()
        if base == GAME:
            raw = waterfront.derive_game(raw, food_overhaul=food)
        image = PE(raw)
        vm.mem_map(base, image.image_size)
        for section in image.sections:
            if section["raw_size"]:
                vm.mem_write(base + section["rva"], image.read(section["rva"], section["raw_size"]))
    vm.mem_map(TOWN, 0x5000)
    return vm, X


def definition(ident, kind, upgrade):
    data = bytearray(0x90)
    pack_into("<QHBB", data, 0, GAME + 0x1FAC8, ident, 4, 3 if kind == 0x22 else 4)
    pack_into("<HH", data, 0x18, kind, 0x84 if kind == 0x22 else 0x2087)
    pack_into("<H", data, 0x88, upgrade)
    return bytes(data)


class NativeTradeUpgradeTests(unittest.TestCase):
    def test_public_upgrades_preserve_only_the_matching_cultural_model(self):
        for food, root in hosts():
            vm, X = mapped_host(root, food)
            for index, first in enumerate(MARKETS + POSTS):
                second, third = 1440 + index * 2, 1441 + index * 2
                post = first in POSTS
                kind = 0x23 if post else 0x22
                public = 1302 if post else 1301
                preview = 0xB542 if post else 0xB591

                def check(existing, selected, expected, *, caller=preview, flags=0x2000000,
                          current_kind=kind, clicked_kind=kind, clicked_id=None, town=0xFC678,
                          validator=VALIDATOR, command=None, blocked=False):
                    if command is None:
                        command = RSP + 0xA8 if caller == DISPATCH else CURSOR
                    with self.subTest(food=food, first=first, existing=existing, selected=selected,
                                      caller=hex(caller), flags=hex(flags), expected=expected,
                                      kind=current_kind, clicked_kind=clicked_kind, clicked_id=clicked_id,
                                      town=hex(town), validator=hex(validator), command=hex(command)):
                        next_id = {first: second, second: third}.get(existing, 0)
                        occupied = definition(existing, current_kind, next_id)
                        clicked = definition(selected if clicked_id is None else clicked_id, clicked_kind,
                                             public + 4 if selected == public + 2 else 0)
                        vm.mem_write(TOWN, pack("<Q", WELT + town))
                        vm.mem_write(OCCUPIED, occupied)
                        vm.mem_write(SELECTED, clicked)
                        vm.mem_write(RSP, pack("<Q", validator))
                        vm.mem_write(RSP + 0x60, pack("<Q", FRAME + caller))
                        # The eight remaining bytes include the anchor, rotation and height.
                        tail = pack("<HHBBBB", 123, 456, 2, 0, 50, 0)
                        vm.mem_write(command, pack("<H", selected) + tail)
                        regs = {X.UC_X86_REG_RBX: 0, X.UC_X86_REG_RBP: 0,
                                X.UC_X86_REG_RDI: clicked_kind, X.UC_X86_REG_RSI: TOWN,
                                X.UC_X86_REG_R12: command, X.UC_X86_REG_R13: 0x1234,
                                X.UC_X86_REG_R14: flags, X.UC_X86_REG_R15: SELECTED}
                        for reg, value in regs.items():
                            vm.reg_write(reg, value)
                        vm.reg_write(X.UC_X86_REG_RCX, OCCUPIED)
                        vm.reg_write(X.UC_X86_REG_RSP, RSP)
                        vm.reg_write(X.UC_X86_REG_RAX, GAME + 0x1FAC8)
                        vm.emu_start(GAME + 0x1090, validator, count=500)
                        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), validator)
                        self.assertEqual(vm.reg_read(X.UC_X86_REG_RSP), RSP + 8)
                        self.assertEqual(vm.reg_read(X.UC_X86_REG_RAX), 0 if blocked else current_kind)
                        for reg, value in regs.items():
                            self.assertEqual(vm.reg_read(reg), value)
                        self.assertEqual(vm.mem_read(command, 10), pack("<H", expected) + tail)
                        self.assertEqual(vm.mem_read(OCCUPIED, len(occupied)), occupied)
                        self.assertEqual(vm.mem_read(SELECTED, len(clicked)), clicked)

                for existing, selected, target in ((first, public + 2, second),
                                                    (first, public + 4, third),
                                                    (second, public + 4, third)):
                    check(existing, selected, target)
                    check(existing, selected, target, flags=0x8000000)
                    check(existing, selected, target, caller=DISPATCH, flags=0x1000000)
                    check(existing, target, target)
                    check(existing, target, target, flags=0x8000000)
                    check(existing, target, target, caller=DISPATCH, flags=0x1000000)
                # Deny another paid overlay, even if a stale remapped order
                # is replayed. Keep the underlying definition and order intact.
                tiers = (first, second, third)
                for level, existing in enumerate(tiers):
                    for lower in range(level + 1):
                        for clicked in (public + 2 * lower, tiers[lower]):
                            check(existing, clicked, clicked, blocked=True)
                            check(existing, clicked, clicked, flags=0x8000000, blocked=True)
                            check(existing, clicked, clicked, caller=DISPATCH, flags=0x1000000, blocked=True)
                other = next(i for i in (POSTS if post else MARKETS) if i != first)
                check(first, other, other, blocked=True)
                check(public + 2, public + 2, public + 2)
                check(public + 4, public + 2, public + 2)
                check(public, public + 2, public + 2)
                check(public + 2, public + 4, public + 4)
                for chosen in tiers:
                    check(public, chosen, chosen, blocked=True)
                    check(public + 2, chosen, chosen, flags=0x8000000, blocked=True)
                    check(public, chosen, chosen, caller=DISPATCH, flags=0x1000000, blocked=True)
                # Exercise signatures independently of each return address's low word.
                for invalid in (dict(current_kind=0x41), dict(clicked_kind=0x41),
                                dict(current_kind=0x41, clicked_kind=0x41),
                                dict(clicked_id=public + 4), dict(town=0xFC670),
                                dict(validator=VALIDATOR + 1), dict(caller=preview + 1),
                                dict(validator=VALIDATOR + 0x10000), dict(caller=preview + 0x10000),
                                dict(caller=DISPATCH + 0x10000, command=RSP + 0xA8),
                                dict(caller=0xB591 if post else 0xB542),
                                dict(flags=0), dict(caller=DISPATCH, command=CURSOR)):
                    check(first, public + 2, public + 2, **invalid)
