"""Cultural chapel placement and conversion in towns with a church."""

from hashlib import sha256
import os
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import compose, culture_menu, full_cultures as catalogue
from anno1503_overhaul.culture_buildings.fountain import _chunks, _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.functional import FUNCTIONAL, functional_entry, verify_functional_inputs
from anno1503_overhaul.food_supply import FOOD06_WELT_SHA256
from anno1503_overhaul.world_runtime_build import PE, STOCK_SHA256


CHAPELS = {3958: 2749, 3308: 2822, 3004: 2973, 3110: 2975,
           3202: 2862, 3516: 2919, 3603: 2924, 3705: 2941}


def licensed_hosts():
    hosts = [Path(os.environ[key]) for key in ("ANNO_CULTURE_STOCK", "ANNO_CULTURE_FOOD") if os.environ.get(key)]
    if not hosts:
        raise unittest.SkipTest("Provide a licensed Culture source root.")
    return hosts


def frames(entry):
    """Texture offset and size per zoom and rotation, independent of palette numbering."""
    model = entry[b"HAEUSER"]
    _, start, end = next(_chunks(model, 0, len(model)))
    return [unpack_from("<II", model, pos + 24)
            for tag, a, b in _chunks(model, start + 32, end) if tag == b"TEXTURES"
            for pos in range(a + 24, b, 36)]


class CultureChapelTests(unittest.TestCase):
    def test_only_the_lower_id_is_buildable_and_both_have_names(self):
        self.assertEqual({source for source, recipe in FUNCTIONAL.items() if recipe == 1320}, CHAPELS.keys())
        # The former Moorish and Bedouin chapel successors belong to a fort and a market.
        self.assertEqual((catalogue.WORK_IDS[3005], catalogue.WORK_IDS[3200]), (2835, 2860))
        pages = catalogue.categories()
        selector = culture_menu._selector(pages)
        visible = [cell.ident for grid in selector.grids for cell in grid.cells]
        buttons = {b.art_source: b for page in pages for b in page.functional if b.art_source in CHAPELS}
        saves = catalogue.save_targets()
        for source, base in CHAPELS.items():
            with self.subTest(source=source):
                self.assertEqual((buttons[source].ident, buttons[source].alternate_ids), (base, (base + 1,)))
                self.assertEqual(visible.count(base), 1)
                self.assertNotIn(base + 1, visible)
                self.assertEqual(selector.names[base + 1], selector.names[base])
                self.assertEqual(saves[base + 1][0], saves[base][0])
                self.assertFalse(saves[base + 1][2])

    def test_both_services_keep_the_native_recipe_and_cultural_facade(self):
        for host in licensed_hosts():
            for name in compose.ARCHIVES:
                entries = read_entries(host / name)
                added = {_entry_id(e): entry_fields(e) for e in catalogue.archive_entries(host / name)}
                for source, base in CHAPELS.items():
                    # Animated Inuit and Native American models use the first frame of each rotation.
                    art = frames(entry_fields(entries[source]))[::16 if source in (3516, 3603) else 1]
                    for level, ware in enumerate((b"KAPELLE", b"KIRCHE")):
                        with self.subTest(host=host.name, archive=name, source=source, level=level):
                            work = added[base + level]
                            stock = entry_fields(entries[1320 + level])
                            self.assertEqual(work[b"HEAD"][11], level)
                            self.assertEqual(work[b"PRODTYPE"], b"KAPELLE\0")
                            self.assertEqual(work[b"WARE"], ware + b"\0UNUSED\0")
                            self.assertEqual(work, {**stock, b"HAEUSER": work[b"HAEUSER"],
                                                    b"COLORS": work[b"COLORS"]})
                            self.assertEqual(len(art), 12)
                            self.assertEqual(frames(work), art)
                with self.assertRaises(ValueError):
                    verify_functional_inputs({**entries, 1321: entries[1321].replace(b"KIRCHE\0", b"BROKEN\0")})
                with self.assertRaises(ValueError):
                    functional_entry(entries, 3004, 2834)  # Its successor would be a fort.

    def test_native_ids_in_both_build_orders_and_after_removing_the_last_church(self):
        hosts = licensed_hosts()
        try:
            from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
            from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EDX, UC_X86_REG_R12, UC_X86_REG_RIP
        except ImportError:
            self.skipTest("Unicorn is required for the native chapel instructions.")
        for host in hosts:
            image = (host / "AnnoWelt.dll").read_bytes()
            self.assertIn(sha256(image).hexdigest(), (STOCK_SHA256["AnnoWelt.dll"], FOOD06_WELT_SHA256))
            pe = PE(image)
            cpu = Uc(UC_ARCH_X86, UC_MODE_64)
            order = 0x300000
            cpu.mem_map(order, 0x1000)
            cpu.reg_write(UC_X86_REG_R12, order)
            for start, end in ((0xA9C67, 0xA9C7F), (0xB2F5E, 0xB2F61), (0xAC737, 0xAC7F5)):
                cpu.mem_map(start & ~0xFFF, 0x1000)
                cpu.mem_write(start, pe.read(start, end - start))
            # A remaining church skips the reverse lookup. Only a predecessor
            # offering chapel service (0x52) is eligible for the downgrade.
            for start, value, target in ((0xAC737, 1, 0xAC908), (0xAC737, 0, 0xAC73F),
                                         (0xAC7F0, 0x53, 0xAC803), (0xAC7F0, 0x52, 0xAC7F5)):
                cpu.reg_write(UC_X86_REG_EAX, value)
                cpu.emu_start(start, target, count=2)
                self.assertEqual(cpu.reg_read(UC_X86_REG_RIP), target)
            for base in CHAPELS.values():
                with self.subTest(host=host.name, base=base):
                    # Enter after the town's church count call. Supply the selected
                    # definition's ID in EAX only if the game calls its ID getter.
                    for count in (0, 1):
                        cpu.mem_write(order, pack("<H", base))
                        cpu.reg_write(UC_X86_REG_EAX, count)
                        cpu.emu_start(0xA9C67, 0xA9C7F, count=2)
                        self.assertEqual(cpu.reg_read(UC_X86_REG_RIP), 0xA9C6B if count else 0xA9C7F)
                        if count:
                            cpu.reg_write(UC_X86_REG_EAX, base)
                            cpu.emu_start(0xA9C77, 0xA9C7F, count=2)
                        self.assertEqual(cpu.mem_read(order, 2), pack("<H", base + count))
                    # Constructing the church later passes the new ID in EDX to the lookup.
                    cpu.reg_write(UC_X86_REG_EAX, base)
                    cpu.emu_start(0xB2F5E, 0xB2F61, count=1)
                    self.assertEqual(cpu.reg_read(UC_X86_REG_EDX), base + 1)
                    cpu.reg_write(UC_X86_REG_EAX, base + 1)
                    cpu.emu_start(0xAC7CC, 0xAC7CF, count=1)
                    self.assertEqual(cpu.reg_read(UC_X86_REG_EDX), base)
