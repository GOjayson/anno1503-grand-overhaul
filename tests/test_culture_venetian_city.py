"""Live Venice menu coverage, legacy saves and compact residential geometry."""

from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import (
    compact_houses, construction_labels, culture_menu as cm, quay, quay_pins,
    quay_prices, reviewed, venetian_city,
)


FLAGS = dict(live=True, blocks=True, islands=True, canals=True, districts=True)


class VenetianCity(unittest.TestCase):
    def test_exactly_one_location_per_action_across_both_modes(self):
        old = cm._selector(quay.water_categories(**FLAGS))
        catalog = quay.water_categories(**FLAGS, city=True)
        selector = cm._selector(catalog)
        self.assertEqual(selector.navigation_ids, old.navigation_ids)
        self.assertEqual(selector.names.keys() - old.names.keys(), set(compact_houses.IDS))
        for ident, labels in old.names.items():
            self.assertEqual(selector.names[ident], labels)
        offered = Counter(cell.ident for grid in selector.grids for cell in grid.cells
                          if cell.ident in selector.names)
        expected = {cell.ident for grid in old.grids for cell in grid.cells if cell.ident in old.names}
        self.assertEqual(offered, Counter((expected - venetian_city.LEGACY_ONLY) | compact_houses.CHOICES.keys()))
        self.assertFalse({1351, 1352, 1353} & offered.keys())
        self.assertIn(2769, offered)
        self.assertEqual(len([b for b in catalog[0].buildings if b.ident in offered]), 49)

    def test_six_pages_distinguish_functions_and_sizes(self):
        selector = cm._selector(quay.water_categories(**FLAGS, city=True))
        pages = {grid.key: n for n, grid in enumerate(selector.grids, 1)}
        root = pages["VENETIANF1"]
        links = selector.grids[root-1].cells[:-1]
        self.assertEqual([link.labels["nl"] for link in links],
                         ["Woningen", "Openbare gebouwen", "Productie en handel", "Havengebouwen",
                          "Kades en kanalen", "Wegen en bruggen"])
        self.assertEqual(len({link.marker for link in links}), 6)
        for link, suffix in zip(links, "HCTPWR", strict=True):
            target = pages["VENETIAN" + suffix]
            self.assertEqual(selector.routes[root, link.ident], target)
            self.assertEqual(selector.routes[target, cm.SELECTOR_ID], root)
            cells = selector.grids[target-1].cells
            self.assertLessEqual(len(cells), cm.GRID_SLOTS)
            self.assertTrue(all(c.ident in selector.names for c in cells[:-1]))
            self.assertEqual(cells[-1].ident, cm.SELECTOR_ID)
        houses = selector.grids[pages["VENETIANH"]-1].cells
        self.assertEqual(Counter(c.badge for c in houses[:-1]), {"random": 2, "2X2": 4, "3X3": 4, "A": 1, "B": 1})
        for item in compact_houses.choices():
            self.assertEqual(construction_labels.footprint(item), (2, 2))
            self.assertTrue(all(label.count("2x2") == 1 for label in construction_labels.describe(item).values()))
        self.assertEqual({i: selector.names[i] for i in compact_houses.labels()}, compact_houses.labels())

    def test_functional_buttons_have_distinct_badged_art_and_tooltips(self):
        catalog = quay.water_categories(**FLAGS, city=True)
        selector = cm._selector(catalog)
        venice = catalog[0]
        sources = {i: building.art_source for building in venice.functional for i in building.named_ids}
        sources.update({i: art for i, (art, _) in construction_labels.choice_sources(venice).items()})
        buttons = [cell for page in selector.grids if page.key.startswith("VENETIAN")
                   for cell in page.cells if cell.ident in sources]
        self.assertEqual(len(buttons), 57)
        self.assertEqual(len({(sources[cell.ident], cell.badge) for cell in buttons}), len(buttons))
        for language in cm.LABEL_LANGUAGES:
            self.assertEqual(len({cell.labels[language] for cell in buttons}), len(buttons), language)

    def test_profile_requires_food_off_live_canal_and_district_tools(self):
        with self.assertRaises(ValueError):
            quay.water_categories(city=True)
        with self.assertRaises(ValueError):
            reviewed.file_policy(False, city=True)
        flags = dict(live_quay=True, venetian_water=True, blocks=True, islands=True, canals=True,
                     districts=True, city=True)
        with self.assertRaises(ValueError):
            reviewed.file_policy(True, **flags)
        policy = reviewed.file_policy(False, **flags)
        self.assertEqual({name: (p["after_size"], p["after_sha256"]) for name, p in policy.items()},
                         quay_pins.CITY_SET)
        self.assertEqual(quay_prices.CITY_OUTPUT, quay_pins.CITY_SET["View.dll"][1])


if __name__ == "__main__":
    unittest.main()
