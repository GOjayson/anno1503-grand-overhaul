"""Verify the relationship between menu choices and the installed definitions."""

from importlib.util import find_spec
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import compose, construction_labels, culture_menu as cm
from anno1503_overhaul.culture_buildings import full_cultures as culture
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields
from anno1503_overhaul.culture_buildings.functional import TRADE_UPGRADES
from anno1503_overhaul.culture_buildings.home_choice import FIXED_IDS
from anno1503_overhaul.culture_buildings.specialists import SPECIALIST_JOBS


class MenuDetails(unittest.TestCase):
    def setUp(self):
        self.categories = culture.categories()
        self.selector = cm._selector(self.categories)
        self.cells = [cell for page in self.selector.grids for cell in page.cells
                      if cell.ident not in self.selector.navigation_ids]

    def test_manual_home_and_trade_routes_return_to_the_same_parent(self):
        selectors = self.selector
        self.assertEqual(len(selectors.grids), 44)
        self.assertEqual(len(set(cell.ident for cell in self.cells)), len(self.cells))
        for item, link, style in zip(self.categories, selectors.grids[2].cells[:-1], culture.STYLES, strict=True):
            page = selectors.routes[3, link.ident]
            grid = selectors.grids[page - 1]
            with self.subTest(style=item.key):
                self.assertEqual([cell.marker for cell in grid.cells[-3:]], ["HOME", "SHOP", "BACK"])
                housing = selectors.routes[page, cm.HOUSING_ID]
                shops = selectors.routes[page, cm.TRADE_ID]
                for child in (housing, shops):
                    self.assertEqual(selectors.routes[child, cm.SELECTOR_ID], page)
                    self.assertEqual(selectors.grids[child - 1].cells[-1].marker, "BACK")
                homes = selectors.grids[housing - 1].cells[:-1]
                base, elite = style.first, style.houses[-1]
                self.assertEqual([c.ident for c in homes], [FIXED_IDS[base], base + 1, FIXED_IDS[elite], elite + 1])
                self.assertEqual([c.badge for c in homes], ["A", "B", "A", "B"])
                self.assertEqual([p[0] for p in construction_labels.choice_sources(item).values()],
                                 [style.housing[0], style.alternate_housing[0],
                                  style.housing[-1], style.alternate_housing[-1]])
                choices = selectors.grids[shops - 1].cells[:-1]
                specialists = [i for i, (src, _) in SPECIALIST_JOBS.items() if src in style.source_ids]
                tiers = [i for src in style.source_ids for i in TRADE_UPGRADES.get(src, ())]
                self.assertEqual([c.ident for c in choices], specialists + tiers)
                self.assertEqual(len(set(c.badge for c in choices[:5])), 5)
                for i, cell in enumerate(choices[len(specialists):]):
                    self.assertEqual(cell.badge, ("II", "III")[i % 2])
                    self.assertIn(("50 Settlers", "200 Citizens")[i % 2], cell.labels["en"])

    def test_counter_and_recipe_badges(self):
        first, second = self.selector.grids[3:5]
        self.assertEqual([(c.marker, c.badge) for c in first.cells[-2:]], [("NEXT", ""), ("BACK", "1/2")])
        self.assertEqual([(c.marker, c.badge) for c in second.cells[-2:]], [("PREV", ""), ("BACK", "2/2")])
        visible = {cell.ident: cell for cell in self.cells}
        for a, b in ((2874, 1472), (2866, 1473), (2770, 1474)):
            self.assertTrue(visible[a].badge and visible[b].badge)
            self.assertNotEqual(visible[a].badge, visible[b].badge)

    def test_stalls_describe_finished_goods_and_farms_describe_raw_materials(self):
        labels = {cell.ident: cell.labels for cell in self.cells}
        # Venetian retail stalls, the Polynesian silkworm farm and the paddock.
        names = {
            "en": ("tobacco products", "silk cloth", "Silk", "cattle"),
            "de": ("Tabakwaren", "Seidenstoffe", "Seide", "Schlachtvieh"),
            "nl": ("tabaksproducten", "zijde", "Natuurzijde", "vee"),
            "fr": ("produits du tabac", "tissu de soie", "Soie", "bétail"),
            "it": ("prodotti del tabacco", "tessuto di seta", "Seta", "bestiame"),
            "es": ("productos del tabaco", "tela de seda", "Seda", "ganado"),
        }
        for lang in culture.LABEL_LANGUAGES:
            tobacco, cloth, silk, cattle = names[lang]
            with self.subTest(lang=lang):
                self.assertIn(f"{tobacco})", labels[1223][lang])
                self.assertIn(f"{cloth})", labels[1225][lang])
                self.assertIn(f" · {silk} · ", labels[2947][lang])
                self.assertIn(f"> {cattle} ", labels[2928][lang])

    @unittest.skipUnless(find_spec("PIL"), "Pillow is required to generate local art.")
    def test_badges_and_navigation_are_distinct_at_every_native_size(self):
        from PIL import Image
        from anno1503_overhaul.culture_buildings import selector_art as art

        for size in ((33, 33), (33, 34), (34, 33), (42, 42)):
            pages = ["BACK", "PREV", "NEXT", "SHOP"]
            marks = [*art._GLYPHS, "1/2", "2/2"]
            rendered = [art.selector_picture(None, marker, size) for marker in pages]
            rendered.extend(art.badged(Image.new("RGB", size), badge) for badge in marks)
            self.assertTrue(all(img.size == size for img in rendered))
            self.assertEqual(len({img.tobytes() for img in rendered}), len(pages) + len(marks))

    def test_every_visible_size_and_unlock_agrees_with_the_archive(self):
        roots = [Path(os.environ[name]) for name in ("ANNO_CULTURE_STOCK", "ANNO_CULTURE_FOOD") if os.getenv(name)]
        if not roots:
            self.skipTest("Provide a licensed Culture Buildings source.")
        population = {
            "1A": 30, "1B": 80, "1C": 125,
            "2A": 25, "2B": 50, "2C": 80, "2F": 240,
            "3A": 120, "3B": 200, "3C": 400, "3D": 600, "3F": 1100,
            "4A": 250, "4C": 750, "4F": 1900, "5B": 600,
        }
        for root in roots:
            for archive in compose.ARCHIVES:
                defs = {_entry_id(e): entry_fields(e) for e in culture.archive_entries(root / archive)}
                for cell in self.cells:
                    work = defs[cell.ident]
                    width, height = work[b"HEAD"][:2]
                    gate = work[b"INFRAMIN"].rstrip(b"\0").decode("ascii").removeprefix("INFRA_STUFE_")
                    for lang in culture.LABEL_LANGUAGES:
                        text = cell.labels[lang]
                        self.assertIn(f"{width}x{height}", text, (cell.ident, archive))
                        self.assertLessEqual(len(text.encode("cp1252")), 72)
                        if gate == "FORSCH":
                            self.assertIn(construction_labels.RESEARCH[lang], text)
                        elif gate != "INFRA_EVER":
                            self.assertIn(str(population[gate]) + " ", text, cell.ident)
                for base, fixed in FIXED_IDS.items():
                    primary = defs[base]
                    head = bytearray(primary[b"HEAD"])
                    head[11] = 0
                    self.assertEqual(defs[fixed], {**primary, b"HEAD": bytes(head)})


if __name__ == "__main__":
    unittest.main()
