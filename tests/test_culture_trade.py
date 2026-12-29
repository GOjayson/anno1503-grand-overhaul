"""Verify cultural trade upgrades and player carrier endpoints on real game inputs."""
import os
from pathlib import Path
from struct import iter_unpack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul.culture_buildings import compose, full_cultures as catalogue
from anno1503_overhaul.culture_buildings.functional import FUNCTIONAL, TRADE_UPGRADES
from anno1503_overhaul.culture_buildings.fountain import _chunks, _entry_id, entry_fields, read_entries


MARKETS = {3000, 3100, 3200, 3302, 3400, 3500, 3602, 3700, 3850, 3950}
POSTS = {3018, 3314, 3513, 3712, 3855, 3989}


class CultureTradeTests(unittest.TestCase):
    def test_trade_levels_are_disjoint_and_available_in_trade(self):
        from anno1503_overhaul.culture_buildings import culture_menu
        self.assertEqual(TRADE_UPGRADES.keys(), MARKETS | POSTS)
        self.assertEqual({i for i, t in FUNCTIONAL.items() if t == 1301}, MARKETS)
        self.assertEqual({i for i, t in FUNCTIONAL.items() if t == 1302}, POSTS)
        tiers = {i for chain in TRADE_UPGRADES.values() for i in chain}
        self.assertEqual(tiers, set(range(1440, 1472)))
        self.assertTrue(tiers.isdisjoint(catalogue.WORK_IDS.values()))
        self.assertTrue(tiers.isdisjoint(catalogue.OBJECT_IDS.values()))
        pages = culture_menu._selector(catalogue.categories())
        visible = [cell.ident for grid in pages.grids for cell in grid.cells if cell.ident in tiers]
        self.assertCountEqual(visible, tiers)
        self.assertTrue(all(grid.key.endswith("T") for grid in pages.grids
                            if any(cell.ident in tiers for cell in grid.cells)))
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
                            expected_fields = {**stock, b'HAEUSER': model, b'COLORS': colors}
                            if source in (3000, 3950):
                                w, h = ((4, 4) if source == 3000 else (5, 4))
                                head[:2] = bytes((w, h))
                                head[20:24] = art[b'HEAD'][20:24]
                                head[32:36] = bytes(((1 << w) - 1, (1 << h) - 1)) * 2
                                self.check_plot(additions[ident], stock, art, expected_fields, w, h)
                            self.assertEqual(additions[ident], {**expected_fields, b'HEAD': bytes(head)})
                            self.assertEqual(unpack_from('<H', head, 28)[0], 0x2087 if source in POSTS else 0x84)
                            self.assertEqual(additions[ident][b'WARE'], b'ALL\0UNUSED\0')

    def check_plot(self, actual, stock, art, expected_fields, w, h):
        for key in (b'WALKMASK', b'OWNMASK', b'SHOTMASK'):
            self.assertEqual(len(actual[key]), h * 12)
            self.assertTrue(all(bits < 1 << (3 * w) for bits, in iter_unpack('<I', actual[key])))
            expected_fields[key] = actual[key]
        fire, exits = actual[b'OBJECTPOS'].split(b'CONPO2')
        self.assertEqual(fire, art[b'OBJECTPOS'].partition(b'CONPO2')[0])
        self.assertEqual(len(exits), len(stock[b'OBJECTPOS'].split(b'CONPO2')[1]))
        directions = set()
        for x, y, side in iter_unpack('<BBB', exits[2:]):
            self.assertEqual((x, y, x, y)[side], (0, h * 3 - 1, w * 3 - 1, 0)[side])
            self.assertFalse(unpack_from('<I', actual[b'WALKMASK'], 4 * y)[0] & (1 << x))
            directions.add(side)
        self.assertEqual(directions, set(range(4)))
        self.assertEqual(len(actual[b'ENTRANCE']), len(stock[b'ENTRANCE']))
        for x, y in iter_unpack('<ff', actual[b'ENTRANCE']):
            self.assertTrue(0 < x < w and 0 < y < h)
            self.assertLess(min(x, w - x, y, h - y), 1)
        expected_fields.update({key: actual[key] for key in (b'ENTRANCE', b'OBJECTPOS')})

    def test_both_mongolian_armorer_jobs_match_the_four_tile_art(self):
        hosts = [Path(os.environ[k]) for k in ('ANNO_CULTURE_STOCK', 'ANNO_CULTURE_FOOD') if os.environ.get(k)]
        if not hosts:
            self.skipTest("Provide a licensed Culture source root.")
        for root in hosts:
            for archive in compose.ARCHIVES:
                entries = read_entries(root / archive)
                additions = {_entry_id(e): entry_fields(e) for e in catalogue.archive_entries(root / archive)}
                for ident, template in ((catalogue.WORK_IDS[3214], 1037), (1472, 1006)):
                    actual = additions[ident]
                    stock = entry_fields(entries[template])
                    self.assertEqual(actual[b'HEAD'][:2], bytes((4, 4)))
                    for field in (b'WARE', b'ROHSTOFF', b'INFRAMIN', b'PRODTYPE'):
                        self.assertEqual(actual.get(field), stock.get(field))
                    for x, y, side in iter_unpack('<BBB', actual[b'OBJECTPOS'].split(b'CONPO2')[1][2:]):
                        self.assertEqual((x, y, x, y)[side], (0, 11, 11, 0)[side])
                        self.assertFalse(unpack_from('<I', actual[b'WALKMASK'], 4 * y)[0] & (1 << x))
