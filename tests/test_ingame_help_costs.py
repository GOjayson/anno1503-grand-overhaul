"""Check localized building costs with synthetic History Edition articles."""
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul import ingame_help as help_mod, vanilla


def render(locale, stem, body, **features):
    pages, links, markets = help_mod._contents(locale, dict(features, ingame_help=True))
    stock = f"<table><tr><td>Key</td><td><p>Title</p>{body}</td></tr></table>"
    return help_mod._render(
        stem.lower(), stock.encode("cp1252"), pages[stem], links, markets,
        replace=bool(markets) and stem in help_mod.help_food.REPLACE,
        keep_costs=stem in help_mod.help_food.KEEP_COSTS,
    ).decode("cp1252")


class BuildingCostTests(unittest.TestCase):
    def test_correct_prices_only_in_matching_stock_rows(self):
        for locale in vanilla.LOCALES:
            for stem, old, price, wood in (("Fischerhuette", 80, 180, 6), ("Goldschmied", 400, 300, 7)):
                for amount in (old, price):
                    with self.subTest(locale=locale, stem=stem, amount=amount):
                        body = (f'<p>Cost <b id="{old}">{amount}</b></p>\r\n'
                                f'<p>Wood {wood}</p><p>Tools 2</p>')
                        result = render(locale, stem, body, food_overhaul=True)
                        self.assertIn(f'<p>Cost <b id="{old}">{price}</b></p>', result)
                        self.assertIn(f"<p>Wood {wood}</p>", result)

    def test_culture_only_fishery_keeps_stock_advice_and_links(self):
        advice = '<p>80 people</p><p><a href="Test80.doc">More</a></p>'
        result = render("Nl", "Fischerhuette", advice + "<p>Cost 80</p><p>Wood 6</p>",
                        culture_buildings=True)
        self.assertIn(advice, result)
        self.assertIn("<p>Cost 180</p>", result)
        self.assertIn("Inuit", result)
        self.assertNotIn("Voedselmarkt", result)

    def test_tavern_rows_replace_incomplete_tables_in_every_pack(self):
        bricks = {"Eng": "bricks", "Fra": "briques", "Ger": "Ziegel",
                  "Ita": "mattoni", "Nl": "bakstenen", "Spa": "ladrillos"}
        for locale in vanilla.LOCALES:
            for old_tools in (8, 10):
                with self.subTest(locale=locale, old_tools=old_tools):
                    stock = (f'<p><img width="80"></p><p>Cost 500/900</p><p>Wood 9/10</p>'
                             f'<p>Tools 5/{old_tools}</p><p>Running cost 20/50</p>')
                    page = render(locale, "Wirtshaus", stock, food_overhaul=True)
                    self.assertIn('<img width="80">', page)
                    self.assertNotIn("Tools 5/", page)
                    rows = [r for r in re.findall(r"<p>(.*?)</p>", page) if bricks[locale] in r]
                    self.assertEqual([[int(n) for n in re.findall(r"\d+", r)] for r in rows],
                                     [[500, 9, 0, 5, 20], [900, 10, 8, 8, 50]])

    def test_unrelated_selections_skip_building_articles(self):
        pages, _, _ = help_mod._contents("Nl", dict(ingame_help=True, world_settings=True))
        self.assertFalse({"Fischerhuette", "Goldschmied", "Wirtshaus"}.intersection(pages))
