"""Verify the separate 2x2 Venetian chain and the original saved plots."""

from pathlib import Path
from struct import iter_unpack, unpack, unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import (
    canal_houses, compact_houses as compact, compose, full_cultures as cultures,
)
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.residence import APPEARANCE_FIELDS, TIER_SOURCES
from anno1503_overhaul.culture_buildings.roles import PANEL_TITLE_BYTES
import test_culture_housing_native as native


class CompactHousesTests(unittest.TestCase):
    def test_four_fixed_choices_and_all_selection_labels(self):
        buttons = compact.choices()
        self.assertEqual({b.ident: b.art_source for b in buttons},
                         {601: 3951, 602: 3952, 603: 3954, 604: 3972})
        self.assertEqual(compact.IDS, (600, 601, 602, 603, 604, 620, 621, 640, 641, 660, 661))
        self.assertCountEqual([i for b in buttons for i in b.named_ids], compact.IDS)
        self.assertEqual(set(compact.labels()), set(compact.IDS) - set(compact.CHOICES))
        self.assertFalse(set(compact.IDS) & cultures.save_targets().keys())
        labels = {b.ident: b.labels for b in buttons} | compact.labels()
        for names in labels.values():
            self.assertEqual(set(names), set(cultures.LABEL_LANGUAGES))
            for title in names.values():
                self.assertTrue(0 < len(title.encode("cp1252")) <= PANEL_TITLE_BYTES)
        for lang in cultures.LABEL_LANGUAGES:
            self.assertEqual(len({compact.labels()[i][lang] for i in (600, 620, 640, 660)}), 4)
            for b in buttons:
                self.assertEqual(b.icon, "compact")
                self.assertIn(b.labels[lang] + " · 2x2 · ", b.tooltips[lang])
                self.assertLessEqual(len(b.tooltips[lang].encode("cp1252")), 72)

    def test_rejects_partly_occupied_groups_before_reading_templates(self):
        for ident in (600, 619, 637, 659, 679):
            with patch.object(compact, "read_entries", return_value={ident: b""}):
                with self.assertRaisesRegex(ValueError, "already occupied"):
                    tuple(compact.entries(None))

    def check_access(self, fields):
        # A street on any of eight outer tiles must reach all four doors
        # without requiring the adjacent quay wall or any neighbouring plot.
        self.assertEqual(fields[b"HEAD"][32:36], bytes((3,) * 4))
        self.assertEqual(fields[b"SHOTMASK"], fields[b"WALKMASK"])
        self.assertEqual(fields[b"OWNMASK"], bytes(24))
        rows = unpack("<6I", fields[b"WALKMASK"])
        walkable = {(x, y) for y, row in enumerate(rows) for x in range(6) if not row & (1 << x)}
        self.assertEqual(len(walkable), 20)
        doors = {(int(x * 3), int(y * 3)) for x, y in iter_unpack("<ff", fields[b"ENTRANCE"])}
        self.assertEqual(doors, {(0, 4), (1, 0), (5, 1), (4, 5)})
        data = fields[b"OBJECTPOS"].split(b"CONPO2")[1]
        self.assertEqual(unpack_from("<H", data)[0], len(data) - 2)
        access = tuple(iter_unpack("<BBB", data[2:]))
        for n in (1, 4):
            for port in ((0, n, 0), (n, 5, 1), (5, n, 2), (n, 0, 3)):
                self.assertIn(port, access)
        self.assertEqual(len(access), 8)
        edge = {(x, y) for x, y, _ in access}
        self.assertTrue(doors <= edge)
        self.assertEqual(edge, {(5-y, x) for x, y in edge})
        queue = [(0, 0)]
        reached = set()
        while queue:
            x, y = queue.pop()
            if (x, y) in reached or (x, y) not in walkable:
                continue
            reached.add((x, y))
            queue.extend(((x-1, y), (x+1, y), (x, y-1), (x, y+1)))
        self.assertEqual(reached, walkable)
        self.assertTrue(edge <= reached)

    def test_native_player_economy_four_entrances_and_unchanged_old_saves(self):
        for food, root in native.hosts():
            cultures.require_endpoint_rules(root / compose.RESIDENTS)
            for name in compose.ARCHIVES:
                path = root / name
                stock = read_entries(path)
                legacy = cultures.archive_entries(path)
                original = (*legacy, *canal_houses.house_entries(path, legacy, districts=True))
                old = {_entry_id(e): entry_fields(e) for e in original}
                self.assertFalse(set(compact.IDS) & old.keys())
                for ident in range(1620, 1629):
                    self.assertEqual(old[ident][b"HEAD"][:2], bytes((3, 3)))
                additions = {_entry_id(e): entry_fields(e) for e in compact.entries(path)}
                self.assertEqual(tuple(additions), compact.IDS)
                self.assertEqual(len({additions[i][b"HAEUSER"] for i in compact.CHOICES}), 4)
                for base in (600, 620, 640, 660):
                    self.assertNotEqual(additions[base][b"HAEUSER"], additions[base+1][b"HAEUSER"])
                for ident, fields in additions.items():
                    with self.subTest(food=food, archive=name, ident=ident):
                        tier, template, _ = TIER_SOURCES[(ident - 600) // 20]
                        player = entry_fields(stock[template])
                        self.assertEqual(fields[b"PRODTYPE"], tier + bytes(1))
                        for tag in (b"PROD3", b"INFRAMIN", b"WARE", b"ROHSTOFF", b"BAUSAMPLE"):
                            self.assertEqual(fields[tag], player[tag])
                        head = fields[b"HEAD"]
                        self.assertEqual(head[:2], bytes((2, 2)))
                        self.assertEqual(head[2:8], player[b"HEAD"][2:8])
                        self.assertEqual(unpack_from("<H", head, 8)[0], 25 if ident < 620 else 0)
                        self.assertEqual(head[11], 0 if ident % 20 else 0x42)
                        art_id, = (i for i in compact.CHOICES.values()
                                   if entry_fields(stock[i])[b"HAEUSER"] == fields[b"HAEUSER"])
                        art = entry_fields(stock[art_id])
                        self.assertEqual(compact.CHOICES.get(ident, art_id), art_id)
                        self.assertEqual(art[b"HEAD"][:2], head[:2])
                        for tag in APPEARANCE_FIELDS:
                            self.assertEqual(fields[tag], art[tag])
                        self.assertEqual(fields[b"OBJECTPOS"].partition(b"CONPO2")[0],
                                         art[b"OBJECTPOS"].partition(b"CONPO2")[0])
                        self.check_access(fields)

    def test_native_cursor_resources_promotions_and_demotions(self):
        replay = native.NativeHousingTests()
        for food, root in native.hosts():
            replay.vm, replay.X = native.mapped_host(root, food)
            for name in compose.ARCHIVES:
                with self.subTest(food=food, archive=name):
                    added = {_entry_id(e): entry_fields(e) for e in compact.entries(root / name)}
                    replay.check_style(added, (600, 620, 640, 660), extra=(602, 603, 604))


if __name__ == "__main__":
    unittest.main()
