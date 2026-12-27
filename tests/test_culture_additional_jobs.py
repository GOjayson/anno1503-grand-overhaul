"""Additional working assets, including native fence and selection checks."""

from pathlib import Path
from struct import iter_unpack, pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import compose, cultural_jobs as jobs, full_cultures as styles
from anno1503_overhaul.culture_buildings.fountain import _chunks, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.functional import functional_entry
from test_culture_housing_native import CATALOGUE, CURSOR, FRAME, GAME, STACK, WELT, definition, hosts, mapped_host


EXPECTED = {
    # source, save ID, player template, final footprint
    3959: (1475, 2246, (1, 1)), 3503: (2896, 1310, (2, 2)),
    3607: (2928, 820, (3, 3)), 3507: (2910, 1341, (2, 2)),
    3708: (2944, 1341, (3, 3)), 3703: (2939, 2246, (2, 2)),
    3706: (1476, 1020, (5, 5)),
    **{i: (i - 900, 2558, (3, 1)) for i in (3859, 3860, 3861)},
    **{i: (i - 900, 2558, (2, 2)) for i in (3868, 3869, 3870)},
}


def frames(building):
    models = building[b"HAEUSER"]
    _, first, end = next(_chunks(models, 0, len(models)))
    return [unpack_from("<II", models, pos + 24)
            for kind, a, b in _chunks(models, first + 32, end) if kind == b"TEXTURES"
            for pos in range(a + 24, b, 36)]


class AdditionalRoles(unittest.TestCase):
    def test_new_roles_have_distinct_ids_and_all_six_languages(self):
        options = {item.ident: item for category in styles.categories() for item in category.functional}
        self.assertEqual(set(jobs.CULTURAL_JOBS), set(EXPECTED))
        for source, (ident, recipe, _) in EXPECTED.items():
            with self.subTest(source=source):
                self.assertEqual(styles.WORK_IDS[source], ident)
                self.assertNotEqual(styles.OBJECT_IDS[source], ident)
                self.assertEqual(options[ident].art_source, source)
                self.assertEqual(jobs.CULTURAL_JOBS[source], recipe)
                self.assertEqual(set(options[ident].labels), set(styles.LABEL_LANGUAGES))
                if recipe == 2558:
                    self.assertIn("barricade", options[ident].labels["en"].lower())

    def test_licensed_buildings_keep_jobs_and_selected_frames(self):
        for food, root in hosts():
            for name in compose.ARCHIVES:
                entries = read_entries(root / name)
                for source, (ident, recipe, size) in EXPECTED.items():
                    with self.subTest(food=food, archive=name, source=source):
                        work = entry_fields(functional_entry(entries, source, ident))
                        art, base = entry_fields(entries[source]), entry_fields(entries[recipe])
                        self.assertEqual(tuple(work[b"HEAD"][:2]), size)
                        self.assertEqual(work[b"HEAD"][11], 0)
                        self.assertEqual(frames(work), frames(art)[::12 if source in (3507, 3708) else 1])
                        for tag in (b"PRODTYPE", b"PROD3", b"WARE", b"ROHSTOFF", b"FORSCHTYPE"):
                            self.assertEqual(work.get(tag), base.get(tag))
                        for tag in (b"WALKMASK", b"SHOTMASK", b"OWNMASK"):
                            self.assertEqual(len(work[tag]), 12 * size[1])
                            for row, in iter_unpack("<I", work[tag]):
                                self.assertLess(row, 1 << (3 * size[0]))
                        if recipe == 2558:
                            wall = entry_fields(entries[2240])
                            self.assertEqual(work[b"INFRAMIN"], wall[b"INFRAMIN"])
                            self.assertEqual(work[b"HEAD"][44:46], wall[b"HEAD"][44:46])
                            self.assertEqual(work[b"HEAD"][2:11], pack("<6BHB", 0, 3, 0, 0, 0, 0, 150, 0))
                            self.assertEqual(work[b"WALKMASK"], art[b"WALKMASK"])
                            self.assertEqual(work[b"SHOTMASK"], art[b"SHOTMASK"])
                            self.assertFalse(any(work[b"OWNMASK"]))
                            continue
                        self.assertEqual(work[b"INFRAMIN"], base[b"INFRAMIN"])
                        self.assertEqual(work[b"HEAD"][2:11], base[b"HEAD"][2:11])
                        if source == 3607:
                            self.assertFalse(work[b"HEAD"][12] & 2)  # No sixth meat producer.
                        if source == 3706:
                            for tag in (b"HEAD", b"ENTRANCE", b"OBJECTPOS", b"WALKMASK", b"OWNMASK"):
                                self.assertEqual(work[tag], base[tag])  # Native shipyard and launch area.
                        if source == 3703:
                            self.assertTrue(work[b"OBJECTPOS"].endswith(b"CONPO2" + pack("<H6B", 6, 0, 0, 3, 0, 5, 1)))
                            entries_xy = [(int(3*x), int(3*y)) for x, y in iter_unpack("<ff", work[b"ENTRANCE"])]
                            self.assertCountEqual(entries_xy, [(1, 0), (0, 1), (1, 5), (5, 1)])

    def test_native_fence_substitutions_bypass_pirate_barricades(self):
        for food, root in hosts():
            vm, X = mapped_host(root, food)
            import unicorn

            # Native autojoin accepts 2556–2563 and 2779, or 2672/2673 on
            # the alternative path. Stop before any neighbours are changed.
            join, skip = WELT + 0x3FF03, WELT + 0x3FEED
            vm.hook_add(unicorn.UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(), begin=join, end=join)
            for alt in (0, 1):
                control = 2672 if alt else 2558
                for ident in (control, *(styles.WORK_IDS[source] for source in jobs.PIRATE_BARRIERS)):
                    with self.subTest(food=food, alternate=alt, ident=ident):
                        vm.mem_write(CURSOR, pack("<H", ident))
                        vm.mem_write(STACK + 0xA0, bytes((alt,)))
                        vm.reg_write(X.UC_X86_REG_RSP, STACK)
                        vm.reg_write(X.UC_X86_REG_R15, CURSOR)
                        vm.reg_write(X.UC_X86_REG_EBX, 0)
                        vm.emu_start(WELT + 0x3FEC4, skip, count=20)
                        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), join if ident == control else skip)

    def test_native_clicks_keep_the_selected_job(self):
        for food, root in hosts():
            vm, X = mapped_host(root, food)
            entries = read_entries(root / "Anlagen.dat")
            for source, (ident, _, _) in EXPECTED.items():
                work = entry_fields(functional_entry(entries, source, ident))
                vm.mem_write(CATALOGUE + 0x218 + ident * 8, pack("<Q", definition(ident)))
                vm.mem_write(definition(ident), pack("<QH", GAME + 0x1F888, ident))
                vm.mem_write(STACK + 0x40, work[b"HEAD"])
                vm.reg_write(X.UC_X86_REG_RSP, STACK)
                vm.reg_write(X.UC_X86_REG_RSI, definition(ident))
                vm.emu_start(GAME + 0x2BB1, GAME + 0x2BCA, count=200)
                for seed in range(256):
                    vm.mem_write(STACK, pack("<Q", CURSOR))
                    vm.reg_write(X.UC_X86_REG_RSP, STACK)
                    vm.reg_write(X.UC_X86_REG_RCX, CURSOR)
                    vm.reg_write(X.UC_X86_REG_EDX, ident)
                    vm.reg_write(X.UC_X86_REG_R8, seed)
                    vm.emu_start(FRAME + 0x8120, CURSOR, count=200)
                    self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), CURSOR)
                    self.assertEqual(vm.reg_read(X.UC_X86_REG_EAX), ident, (food, ident, seed))
