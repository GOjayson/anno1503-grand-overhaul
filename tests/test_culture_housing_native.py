"""Replay house selection and tier changes on read-only History Edition hosts."""

import os
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import compose, full_cultures, menu
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields
from anno1503_overhaul.culture_buildings.home_choice import FIXED_IDS
from anno1503_overhaul.food_supply import FOOD06_WELT_SHA256
from anno1503_overhaul.food_world_policy import FOOD_FILES
from anno1503_overhaul.world_runtime_build import PE


GAME, FRAME, WELT = 0x180000000, 0x181000000, 0x182000000
STACK, CURSOR, RNG, CATALOGUE = 0x28001000, 0x28002000, 0x28003000, 0x28004000
TABLE = GAME + 0x20300


def definition(ident):
    return 0x28010000 + ident * 0x100


def appearance_ids(base):
    pair = base, base + 1
    return (*pair, FIXED_IDS[base]) if base in FIXED_IDS else pair


def hosts():
    found = False
    for food, variable in enumerate(("ANNO_CULTURE_STOCK", "ANNO_CULTURE_FOOD")):
        if os.environ.get(variable):
            found = True
            yield bool(food), Path(os.environ[variable])
    if not found:
        raise unittest.SkipTest("Set ANNO_CULTURE_STOCK or ANNO_CULTURE_FOOD to a licensed host.")


def mapped_host(root, food):
    try:
        import unicorn as U
        from unicorn import x86_const as X
    except ImportError as error:
        raise unittest.SkipTest(str(error)) from error
    vm = U.Uc(U.UC_ARCH_X86, U.UC_MODE_64)
    for base, name in ((GAME, "AnnoGame.dll"), (FRAME, "AnnoFrame.dll"), (WELT, "AnnoWelt.dll")):
        pins = {FOOD_FILES[name]["after_sha256" if food else "before_sha256"]}
        if food and base == WELT:
            pins.add(FOOD06_WELT_SHA256)  # Original Food 0.6 prototype donor.
        image = PE(menu._verified_source(root / name, pins))
        vm.mem_map(base, image.image_size)
        for section in image.sections:
            if section["raw_size"]:
                vm.mem_write(base + section["rva"], image.read(section["rva"], section["raw_size"]))
    vm.mem_map(0x28000000, 0x110000)
    vm.mem_write(CURSOR + 0x18, pack("<Q", CATALOGUE))
    vm.mem_write(CATALOGUE, pack("<Q", TABLE))
    vm.mem_write(RNG, pack("<Q", WELT + 0xFF650))
    return vm, X


class NativeHousingTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Requires the stock host.")
    def test_waterfront_choices_keep_venetian_promotions(self):
        from anno1503_overhaul.culture_buildings.canal_houses import HOUSES, house_entries
        root = Path(os.environ["ANNO_CULTURE_STOCK"])
        self.vm, self.X = mapped_host(root, False)
        path = root / "Anlagen.addon"
        original = full_cultures.archive_entries(path)
        added = {_entry_id(e): entry_fields(e) for e in (*original, *house_entries(path, original))}
        self.check_style(added, full_cultures.STYLES[0].houses, extra=tuple(HOUSES))

    def test_select_and_reselect_within_the_same_culture(self):
        for food, root in hosts():
            self.vm, self.X = mapped_host(root, food)
            full_cultures.require_endpoint_rules(root / compose.RESIDENTS)
            for name in compose.ARCHIVES:
                added = {_entry_id(e): entry_fields(e) for e in full_cultures.archive_entries(root / name)}
                for style in full_cultures.STYLES:
                    with self.subTest(food=food, archive=name, style=style.key):
                        self.check_style(added, style.houses)

    def run_span(self, start, end):
        self.vm.reg_write(self.X.UC_X86_REG_RSP, STACK)
        self.vm.emu_start(start, end, count=200)
        self.assertEqual(self.vm.reg_read(self.X.UC_X86_REG_RIP), end)

    def check_style(self, added, tiers, *, extra=()):
        vm, X = self.vm, self.X
        def choices(base):
            return appearance_ids(base) + (extra if base == tiers[0] else ())

        for base in tiers:
            for ident in choices(base):
                # Decode the real HEAD into the native property 0x32 fields.
                vm.mem_write(CATALOGUE + 0x218 + ident * 8, pack("<Q", definition(ident)))
                vm.mem_write(definition(ident), pack("<QH", GAME + 0x1F888, ident))
                vm.mem_write(STACK + 0x40, added[ident][b"HEAD"])
                vm.reg_write(X.UC_X86_REG_RSI, definition(ident))
                self.run_span(GAME + 0x2BB1, GAME + 0x2BCA)
                # Full cursor selector, including definition and property lookups.
                for seed in range(256):
                    vm.mem_write(STACK, pack("<Q", CURSOR))
                    vm.reg_write(X.UC_X86_REG_RCX, CURSOR)
                    vm.reg_write(X.UC_X86_REG_EDX, ident)
                    vm.reg_write(X.UC_X86_REG_R8, seed)
                    self.run_span(FRAME + 0x8120, CURSOR)
                    expected = base + seed % 2 if ident == base else ident
                    self.assertEqual(vm.reg_read(X.UC_X86_REG_EAX), expected, (ident, seed))

        # Pioneers through Merchants upgrade in place. The Aristocrat button
        # is independent. Replay both promotion paths and the resource lookup.
        for lower, upper in zip(tiers[:3], tiers[1:4], strict=True):
            for ident in choices(lower):
                self.transition(ident, upper, 0xB55BE, 0xB55E6)
                self.transition(ident, upper, 0xB311D, 0xB3140, 0xB329B, 0xB332A)
                self.transition(ident, upper, 0xB3D70, 0xB3D93, 0xB3ED0, 0xB3F5F)
            for ident in appearance_ids(upper):
                self.transition(ident, lower, 0xB3497, 0xB34C2, 0xB34E5, 0xB3577)

    def transition(self, ident, target, start, stop, select=None, end=None):
        vm, X = self.vm, self.X
        vm.reg_write(X.UC_X86_REG_EBX, ident)
        vm.mem_write(STACK + 0x88, pack("<I", ident))
        for reg in (X.UC_X86_REG_R9, X.UC_X86_REG_RDI, X.UC_X86_REG_RSI):
            vm.reg_write(reg, CATALOGUE)
        vm.reg_write(X.UC_X86_REG_R8, TABLE)
        self.run_span(WELT + start, WELT + stop)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RAX), definition(target), (ident, hex(start)))
        if select is None:
            return

        # Resume after eligibility and costs. Native random table entries 1
        # and 2 have opposite parity, exercising both outcomes for each tier.
        results = set()
        for index in (0, 1):
            vm.mem_write(RNG + 0x1E8, pack("<HH", index, 3))
            vm.mem_write(STACK + 0x198, pack("<Q", CATALOGUE))
            vm.mem_write(STACK + 0x1A8, pack("<Q", CATALOGUE))
            vm.reg_write(X.UC_X86_REG_R12, RNG)
            vm.reg_write(X.UC_X86_REG_RDI, RNG)
            vm.reg_write(X.UC_X86_REG_RSI, CATALOGUE)
            vm.reg_write(X.UC_X86_REG_R14, definition(target))
            vm.reg_write(X.UC_X86_REG_R15, definition(target))
            vm.reg_write(X.UC_X86_REG_EDX, 0x32)
            vm.reg_write(X.UC_X86_REG_R8, STACK + 0x40)
            self.run_span(WELT + select, WELT + end)
            results.add(vm.reg_read(X.UC_X86_REG_RAX))
        self.assertEqual(results, {definition(target), definition(target + 1)}, (ident, hex(select)))
