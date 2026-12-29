"""Cultural retail jobs, persistent IDs and customer access in all three archives."""

import os
from pathlib import Path
from struct import iter_unpack, pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import compose, culture_menu, full_cultures as catalogue
from anno1503_overhaul.culture_buildings.fountain import _chunks, _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.functional import FUNCTIONAL, functional_entry
from anno1503_overhaul.culture_buildings.specialists import SPECIALIST_JOBS, STALL_GOODS, stall_footprint


SOURCES = (3980, 3311, 3006, 3009, 3105, 3210, 3406, 3511, 3600, 3709, 3856)
RECIPES = (1314, 1313, 1315, 1317, 1318)
WARES = {
    1314: b"STOFFE\0LEDER\0", 1313: b"SCHMUCK\0UNUSED\0",
    1315: b"TABAKWAREN\0GEWUERZE\0", 1317: b"LAMPENOEL\0UNUSED\0",
    1318: b"SEIDESTOFFE\0KLEIDUNG\0",
}


def frames(fields):
    models = fields[b"HAEUSER"]
    _, start, end = next(_chunks(models, 0, len(models)))
    palettes = [p for p, in iter_unpack("<I", fields[b"COLORS"])]
    for tag, begin, stop in _chunks(models, start + 32, end):
        if tag == b"TEXTURES":
            for frame in range(begin + 24, stop, 36):
                palette, = unpack_from("<H", models, frame + 4)
                yield palettes[palette], unpack_from("<II", models, frame + 24)


class SpecialistTests(unittest.TestCase):
    def test_every_stall_has_five_independent_recipes_with_names_and_exact_goods(self):
        expected = {1221 + 5 * i + j: (source, recipe) for i, source in enumerate(SOURCES)
                    for j, recipe in enumerate(RECIPES)}
        self.assertEqual(SPECIALIST_JOBS, expected)
        groups = catalogue.categories()
        selector = culture_menu._selector(groups)
        buttons = {item.ident: item for group in groups for item in group.functional}
        targets = catalogue.save_targets()
        pages = [cell for grid in selector.grids for cell in grid.cells if cell.ident in expected]
        self.assertCountEqual([cell.ident for cell in pages], list(expected))
        for source in SOURCES:
            self.assertEqual(FUNCTIONAL[source], 1310)
            primary = catalogue.WORK_IDS[source]
            row = [cell for cell in pages if expected[cell.ident][0] == source]
            self.assertEqual([expected[cell.ident][1] for cell in row], list(RECIPES))
            self.assertEqual(len({cell.badge for cell in row}), 5)
            for lang in catalogue.LABEL_LANGUAGES:
                self.assertEqual(len({selector.names[cell.ident][lang] for cell in row}), 5)
                for cell in row:
                    with self.subTest(lang=lang, ident=cell.ident):
                        ident, recipe = cell.ident, expected[cell.ident][1]
                        self.assertEqual(buttons[ident].art_source, source)
                        self.assertEqual(targets[ident], (targets[primary][0], buttons[ident].labels["en"], False))
                        self.assertIn(catalogue._labels(STALL_GOODS[recipe])[lang], cell.labels[lang])
                        self.assertIn(catalogue._labels(catalogue.ASSETS[source])[lang], cell.labels[lang])
                        self.assertNotEqual(selector.names[ident][lang], selector.names[primary][lang])
        for lang in catalogue.LABEL_LANGUAGES:
            moorish = [selector.names[ident][lang] for ident in range(1231, 1241)]
            self.assertEqual(len(set(moorish)), 10)

    def test_malformed_stall_or_unmatched_road_access_is_rejected(self):
        head = b"\x01\x01" + bytes(30) + bytes((1, 0, 1, 0)) + bytes(20)
        art = {b"HEAD": b"\x03\x03" + bytes(54)}
        stock = {b"PRODTYPE": b"MARKTSTAND\0", b"ENTRANCE": pack("<ffff", .5, 1 / 6, .5, 5 / 6),
                 b"OBJECTPOS": b"CONPO2" + pack("<H6B", 6, 1, 0, 3, 1, 2, 1)}
        placed = stall_footprint(bytearray(head), stock, art)
        self.assertEqual(placed[b"OBJECTPOS"], b"CONPO2" + pack("<H6B", 6, 4, 0, 3, 4, 8, 1))
        blocked = bytearray(head)
        blocked[32] = 0
        with self.assertRaisesRegex(ValueError, "stall"):
            stall_footprint(blocked, stock, art)
        for change in ({b"PRODTYPE": b"ZIERDE\0"}, {b"ENTRANCE": bytes(16)},
                       {b"OBJECTPOS": stock[b"OBJECTPOS"][:-1]},
                       {b"OBJECTPOS": stock[b"OBJECTPOS"][:-1] + b"\x03"}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "stall"):
                stall_footprint(bytearray(head), {**stock, **change}, art)

    def test_licensed_retail_recipes_keep_their_economy_and_reach_every_customer(self):
        roots = [Path(os.environ[key]) for key in ("ANNO_CULTURE_STOCK", "ANNO_CULTURE_FOOD")
                 if os.environ.get(key)]
        if not roots:
            self.skipTest("Provide a licensed Culture Buildings fixture.")
        for root in roots:
            for name in compose.ARCHIVES:
                entries = read_entries(root / name)
                with self.assertRaisesRegex(ValueError, "alternative job"):
                    functional_entry(entries, 3311, 1221)
                additions = {_entry_id(record): entry_fields(record) for record in catalogue.archive_entries(root / name)}
                for ident, (source, recipe) in SPECIALIST_JOBS.items():
                    with self.subTest(root=root.name, archive=name, ident=ident):
                        work = additions[ident]
                        base = entry_fields(entries[recipe])
                        art = entry_fields(entries[source])
                        self.assertEqual(work[b"WARE"], WARES[recipe])
                        self.assertEqual(work[b"PRODTYPE"], b"MARKTSTAND\0")
                        self.assertEqual(work.keys(), base.keys())
                        self.assertEqual(list(frames(work)), list(frames(art)))
                        self.assertEqual(work[b"HEAD"][:2], art[b"HEAD"][:2])
                        self.assertEqual(work[b"HEAD"][2:11], base[b"HEAD"][2:11])
                        self.assertEqual(work[b"HEAD"][11], 0)
                        for start, end in ((12, 20), (24, 32), (36, 56)):
                            self.assertEqual(work[b"HEAD"][start:end], base[b"HEAD"][start:end])
                        exclude = {b"HEAD", b"HAEUSER", b"COLORS"}
                        if work[b"HEAD"][0] > 1:
                            exclude.update((b"ENTRANCE", b"OBJECTPOS", b"WALKMASK", b"SHOTMASK", b"OWNMASK"))
                        for key in base.keys() - exclude:
                            self.assertEqual(work[key], base[key], key)
                        self.assert_access(work, base)

    def assert_access(self, work, base):
        side = work[b"HEAD"][0]
        self.assertEqual(work[b"HEAD"][1], side)
        self.assertEqual(work[b"HEAD"][32:36], bytes(x << ((side - 1) // 2) for x in base[b"HEAD"][32:36]))
        last = side * 3 - 1
        rows = [bits for bits, in iter_unpack("<I", work[b"WALKMASK"])]
        self.assertEqual(len(rows), side * 3)
        self.assertEqual(work[b"SHOTMASK"], work[b"WALKMASK"])
        self.assertEqual(work[b"OWNMASK"], bytes(12 * side))
        exits = list(iter_unpack("<BBB", work[b"OBJECTPOS"].split(b"CONPO2")[1][2:]))
        stock = list(iter_unpack("<BBB", base[b"OBJECTPOS"].split(b"CONPO2")[1][2:]))
        self.assertEqual([d for _, _, d in exits], [d for _, _, d in stock])
        for x, y, d in exits:
            self.assertEqual((x, y, x, y)[d], (0, last, last, 0)[d])
            tile = (y if d in (0, 2) else x) // 3
            self.assertTrue(work[b"HEAD"][35 - d] & (1 << tile))
            self.assertFalse(rows[y] & (1 << x))
        points = list(iter_unpack("<ff", work[b"ENTRANCE"]))
        self.assertEqual(len(points), len(base[b"ENTRANCE"]) // 8)
        self.assertCountEqual([(round(x * 3 - .5), round(y * 3 - .5)) for x, y in points],
                              [(x, y) for x, y, _ in exits])
