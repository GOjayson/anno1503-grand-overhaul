"""Verify the live Venetian street set independently of game execution."""

import os
from pathlib import Path
from struct import unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import construction_labels, culture_menu, quay, waterfront_set
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields, read_entries


SOURCES = {1482: 3965, 1483: 3977, 1484: 3982, 1485: 3998, 1486: 3991, 1490: 3990}
COSTS = {
    1482: (40, 1, 0, 0), 1483: (200, 3, 2, 1), 1484: (200, 3, 2, 1),
    1485: (250, 4, 2, 1), 1486: (400, 6, 4, 2), 1490: (250, 4, 2, 1),
}


class WaterfrontSet(unittest.TestCase):
    def test_selectable_tiles_have_compact_titles_and_explain_research(self):
        choices = waterfront_set.waterfront_choices()
        self.assertEqual(tuple(item.ident for item in choices), tuple(SOURCES))
        for item in choices:
            with self.subTest(ident=item.ident):
                self.assertEqual(item.art_source, SOURCES[item.ident])
                self.assertEqual(item.named_ids, (item.ident,))
                self.assertEqual(construction_labels.footprint(item), (1, 1))
                culture_menu._labelset(item.labels, 31)
                descriptions = construction_labels.describe(item)
                culture_menu._labelset(descriptions)
                for lang, tip in descriptions.items():
                    self.assertIn(item.labels[lang], tip)
                    self.assertIn("1x1", tip)
                    self.assertIn(quay.BRIDGE[lang], tip)
                    if item.ident == 1486:
                        self.assertIn(waterfront_set._PASSAGE[lang], tip)
                        self.assertNotIn(waterfront_set._SPAN[lang], tip)
                    if item.ident in (1485, 1490):
                        self.assertIn(waterfront_set._SPAN[lang], tip)
                        self.assertNotIn(waterfront_set._PASSAGE[lang], tip)

    def test_bridge_end_is_a_distinct_walkable_ramp_using_the_matching_native_art(self):
        end = next(item for item in waterfront_set.waterfront_choices() if item.ident == 1490)
        self.assertIn(end.ident, waterfront_set.PIERS)
        self.assertEqual(end.labels["nl"], "Kanaalbrugeinde")
        self.assertEqual(end.art_source, 3990)
        self.assertNotIn(end.ident, waterfront_set.OLD_IDS)

    def test_fail_closed_on_conflict_missing_source_or_unreviewed_donor(self):
        source = {i: b"unsupported" for i in (*SOURCES.values(), 2500, 2509, 2516)}
        for definitions in ({}, source, {**source, 1482: b"occupied"}):
            with patch.object(waterfront_set, "read_entries", return_value=definitions):
                with self.assertRaises(ValueError):
                    waterfront_set.waterfront_entries(Path("Anlagen.addon"))

    @unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Set ANNO_CULTURE_STOCK to a licensed stock host.")
    def test_licensed_art_and_player_pathing_across_archives(self):
        root = Path(os.environ["ANNO_CULTURE_STOCK"])
        for name in ("Anlagen.addon", "Anlagen.dat", "Anlagen.classic"):
            path = root / name
            entries = read_entries(path)
            additions = waterfront_set.waterfront_entries(path)
            self.assertEqual(tuple(map(_entry_id, additions)), tuple(SOURCES))
            self.assertFalse(entries.keys() & SOURCES.keys())
            for ident, entry in zip(SOURCES, additions):
                with self.subTest(archive=name, ident=ident):
                    data = entry_fields(entry)
                    player = entry_fields(entries[2500 if ident == 1482 else 2509])
                    art = entry_fields(entries[SOURCES[ident]])
                    for tag in (b"PRODTYPE", b"PROD3", b"OWNMASK", b"WALKMASK", b"SHOTMASK"):
                        self.assertEqual(data[tag], player[tag])
                    self.assertEqual(data[b"COLORS"], art[b"COLORS"])
                    model = art[b"HAEUSER"]
                    if ident == 1486:
                        self.assertAlmostEqual(unpack_from("<f", model, 24)[0], 0.65)
                        model = model[:24] + bytes(4) + model[28:]
                    self.assertEqual(data[b"HAEUSER"], model)
                    self.assertEqual(data[b"WALKMASK"], bytes(12))
                    self.assertEqual(data[b"INFRAMIN"], b"INFRA_STUFE_FORSCH\0")
                    self.assertEqual(data[b"FORSCHTYPE"], b"STEIN_BRUECKE\0")
                    head = data[b"HEAD"]
                    self.assertEqual(head[:2], b"\1\1")
                    self.assertEqual(head[11], 0)  # No automatic selection of adjacent IDs.
                    self.assertEqual(head[19], 0xff)
                    self.assertEqual(head[28:30], player[b"HEAD"][28:30])
                    coins, bricks, wood, tools = COSTS[ident]
                    self.assertEqual(unpack_from("<6BHBB", head, 2),
                                     (0, bricks, wood, tools, 0, 0, coins, 0, 0))


if __name__ == "__main__":
    unittest.main()
