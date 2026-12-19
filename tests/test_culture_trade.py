"""Verify cultural trade upgrades and player carrier endpoints on real game inputs."""
import os
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul.culture_buildings import compose, full_cultures as catalogue
from anno1503_overhaul.culture_buildings.functional import FUNCTIONAL, TRADE_UPGRADES
from anno1503_overhaul.culture_buildings.fountain import _chunks, _entry_id, entry_fields, read_entries


MARKETS = {3000, 3100, 3200, 3302, 3400, 3500, 3602, 3700, 3850, 3950}
POSTS = {3018, 3314, 3513, 3712, 3855, 3989}


class CultureTradeTests(unittest.TestCase):
    def test_trade_levels_are_hidden_and_disjoint(self):
        self.assertEqual(TRADE_UPGRADES.keys(), MARKETS | POSTS)
        self.assertEqual({i for i, t in FUNCTIONAL.items() if t == 1301}, MARKETS)
        self.assertEqual({i for i, t in FUNCTIONAL.items() if t == 1302}, POSTS)
        tiers = {i for chain in TRADE_UPGRADES.values() for i in chain}
        self.assertEqual(tiers, set(range(1440, 1472)))
        self.assertTrue(tiers.isdisjoint(catalogue.WORK_IDS.values()))
        self.assertTrue(tiers.isdisjoint(catalogue.OBJECT_IDS.values()))
        targets = catalogue.save_targets()
        for category in catalogue.categories():
            for item in category.functional[2:]:
                if FUNCTIONAL[item.art_source] != 1320:
                    self.assertEqual(item.alternate_ids, TRADE_UPGRADES.get(item.art_source, ()))
                for ident in item.alternate_ids:
                    self.assertEqual(targets[ident][0], targets[item.ident][0])
                    self.assertFalse(targets[ident][2])

    def test_all_trade_tiers_keep_their_own_model_and_the_player_economy(self):
        hosts = [Path(os.environ[k]) for k in ('ANNO_CULTURE_STOCK', 'ANNO_CULTURE_FOOD') if os.environ.get(k)]
        if not hosts:
            self.skipTest("Provide a licensed Culture source root.")
        for root in hosts:
            for archive in compose.ARCHIVES:
                entries = read_entries(root / archive)
                additions = {_entry_id(e): entry_fields(e) for e in catalogue.archive_entries(root / archive)}
                for source in MARKETS | POSTS:
                    chain = (catalogue.WORK_IDS[source], *TRADE_UPGRADES[source])
                    for level, ident in enumerate(chain):
                        with self.subTest(root=root.name, archive=archive, source=source, level=level):
                            stock = entry_fields(entries[(1301 if source in MARKETS else 1302) + 2 * level])
                            art = entry_fields(entries[source])
                            model, colors = art[b'HAEUSER'], art[b'COLORS']
                            # The player model's one or two banners are tied
                            # to its roof. All original cultural attachments
                            # and their coordinates must survive every tier.
                            roof = stock[b'HAEUSER']
                            overlays = [roof[s:e] for _, s, e in _chunks(roof, 0, len(roof)) if s]
                            self.assertEqual(len(overlays), 1 if level == 0 else 2)
                            for overlay in overlays:
                                self.assertIn(b'Flaggen01', overlay)
                            self.assertNotIn(b'Flaggen01', additions[ident][b'HAEUSER'])
                            expected = (chain + (0,))[level + 1]
                            head = bytearray(stock[b'HEAD'])
                            head[42:44] = expected.to_bytes(2, 'little')
                            self.assertEqual(additions[ident], {**stock, b'HEAD': bytes(head),
                                                               b'HAEUSER': model, b'COLORS': colors})
                            self.assertEqual(unpack_from('<H', head, 28)[0], 0x2087 if source in POSTS else 0x84)
                            self.assertEqual(additions[ident][b'WARE'], b'ALL\0UNUSED\0')
