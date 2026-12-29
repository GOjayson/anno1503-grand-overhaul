"""Integration checks for the optional, single-player waterfront page."""

import os
import re
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import (
    canal_houses, compose, culture_menu as menu, full_cultures, quay, reviewed,
)
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields, read_entries


class VenetianSet(unittest.TestCase):
    def test_submenu_and_all_locales(self):
        selector = menu._selector(quay.water_categories(live=True, blocks=True))
        pages = {grid.key: n for n, grid in enumerate(selector.grids, 1)}
        parent, child = pages["VENETIANF1"], pages["VENETIANW"]
        self.assertEqual(selector.routes[parent, menu.WATER_ID], child)
        self.assertEqual(selector.routes[child, menu.SELECTOR_ID], parent)
        cells = selector.grids[child-1].cells
        self.assertEqual([cell.ident for cell in cells],
                         [1480, 1479, 1481, 1477, *range(1482, 1487), 1490, 1623, 1624, 1487, 1488, 1489, 520])
        plans = [cell for cell in cells if cell.ident in quay.PLAN_SIZES]
        self.assertEqual([cell.badge for cell in plans], ["2X2", "4X4", "4X8", "1X2", "2X4", "8X8"])
        self.assertEqual(set(quay.SET_IDS).union(quay.IDS), {c.ident for c in cells[:-1]} | {1478})
        for lang in full_cultures.LABEL_LANGUAGES:
            for cell, area in zip(plans, (4, 16, 32, 2, 8, 64), strict=True):
                values = [int(n) for n in re.findall(r"[0-9]+", cell.labels[lang])]
                self.assertEqual(values[:4], [n*area for n in quay.PRICE])
                self.assertEqual(tuple(values[4:]), quay.PLAN_SIZES[cell.ident])
            for cell in cells[:-1]:
                self.assertIn(lang, selector.names[cell.ident])
                self.assertLessEqual(len(cell.labels[lang].encode("cp1252")), 72)

    def test_old_submenu_keeps_its_exact_set_and_order(self):
        for legacy_spans in (False, True):
            selector = menu._selector(quay.water_categories(
                live=True, blocks=True, legacy_spans=legacy_spans, legacy_blocks=True))
            cells = next(g.cells for g in selector.grids if g.key == "VENETIANW")
            self.assertEqual([cell.ident for cell in cells],
                             [1480, 1479, 1481, 1477, *range(1482, 1487), 1623, 1624, 520])
            self.assertEqual(set(quay.OLD_SET_IDS).union(quay.IDS), {c.ident for c in cells[:-1]} | {1478})
            self.assertTrue(set(range(1487, 1491)).isdisjoint(selector.names))

    def test_removal_tool_is_separate_from_construction_and_old_island_copies(self):
        def waterfront(**flags):
            selector = menu._selector(quay.water_categories(live=True, blocks=True, **flags))
            return next(g.cells for g in selector.grids if g.key == "VENETIANW")

        old, current = waterfront(islands=True, trim=False), waterfront(islands=True)
        self.assertEqual(current[:-2] + current[-1:], old)
        tool = current[-2]
        self.assertEqual((tool.ident, tool.badge), (1491, "remove"))
        self.assertNotIn(tool.ident, quay.PLAN_SIZES)
        self.assertLessEqual(len(current), menu.GRID_SLOTS)
        self.assertEqual(tool.labels["en"], "Remove quay · Mark two corners · No refund")
        for lang in full_cultures.LABEL_LANGUAGES:
            self.assertTrue(tool.labels[lang].startswith(quay.TRIM_NAMES[lang]))
            self.assertLessEqual(len(tool.labels[lang].encode("cp1252")), 72)
            self.assertNotIn("1x1", tool.labels[lang])
        water = dict(venetian_water=True, live_quay=True, blocks=True)
        with self.assertRaises(ValueError):
            waterfront(trim=True)
        with self.assertRaises(ValueError):
            reviewed.file_policy(False, trim=True, **water)
        latest = reviewed.file_policy(False, islands=True, **water)
        earlier = reviewed.file_policy(False, islands=True, trim=False, **water)
        self.assertEqual(earlier.keys(), latest.keys())
        previous = reviewed.file_policy(False, islands=True, legacy_producers=True, **water)
        self.assertEqual({name for name in previous if previous[name] == earlier[name]}, {"AnnoGame.dll"})
        self.assertEqual({name for name in previous if previous[name] != latest[name]}, {"AnnoGame.dll"})

    def test_custom_quay_and_canal_are_opt_in_tools_before_back(self):
        flags = dict(live=True, blocks=True, islands=True)
        old = menu._selector(quay.water_categories(**flags))
        new = menu._selector(quay.water_categories(canals=True, **flags))
        previous = next(grid.cells for grid in old.grids if grid.key == "VENETIANW")
        tools = next(grid.cells for grid in new.grids if grid.key == "VENETIANW")
        self.assertEqual(tools[:-3] + tools[-1:], previous)
        self.assertLessEqual(len(tools), menu.GRID_SLOTS)
        self.assertEqual([cell.ident for cell in tools[-4:]], [1491, 1492, 1493, menu.SELECTOR_ID])
        self.assertEqual([cell.badge for cell in tools[-4:-1]], ["remove", "add", "waves"])
        self.assertEqual(new.names.keys() - old.names.keys(), {1492, 1493})
        for cell in tools[-3:-1]:
            self.assertNotIn(cell.ident, quay.PLAN_SIZES)
            for language in full_cultures.LABEL_LANGUAGES:
                self.assertTrue(cell.labels[language].startswith(new.names[cell.ident][language]))
                self.assertLessEqual(len(cell.labels[language].encode("cp1252")), 72)
                self.assertNotIn("1x1", cell.labels[language])
        self.assertIn("new tiles", tools[-3].labels["en"])
        self.assertIn("Dredging fee", tools[-2].labels["en"])
        with self.assertRaises(ValueError):
            quay.water_categories(canals=True, trim=False, **flags)
        with self.assertRaises(ValueError):
            quay.water_categories(canals=True, live=True, blocks=True)

    def test_previous_copies_and_disabled_profiles_stay_separate(self):
        for live in (False, True):
            old = menu._selector(quay.water_categories(live=live))
            self.assertTrue(set(quay.SET_IDS).isdisjoint(old.names))
            self.assertFalse(any(g.key == "VENETIANW" for g in old.grids))
            self.assertNotEqual(reviewed.file_policy(False, venetian_water=True, live_quay=live),
                                reviewed.file_policy(False, venetian_water=True, live_quay=True, blocks=True))
        with self.assertRaises(ValueError):
            quay.water_categories(blocks=True)
        for food, water, live in ((True, True, True), (False, False, True), (False, True, False)):
            with self.assertRaises(ValueError):
                reviewed.file_policy(food, venetian_water=water, live_quay=live, blocks=True)

    def test_phase_three_keeps_its_original_bridge_description_and_pins(self):
        from anno1503_overhaul.culture_buildings import live_build, waterfront_set

        water = dict(venetian_water=True, live_quay=True, blocks=True)
        old = reviewed.file_policy(False, legacy_spans=True, **water)
        current = reviewed.file_policy(False, legacy_preview=True, **water)
        aligned = reviewed.file_policy(False, legacy_outline=True, **water)
        outlined = reviewed.file_policy(False, legacy_blocks=True, **water)
        self.assertEqual(aligned.keys(), outlined.keys())
        self.assertEqual({key for key in aligned if outlined[key] != aligned[key]}, set(compose.ARCHIVES))
        self.assertEqual(aligned.keys(), current.keys())
        self.assertEqual({key for key in aligned if aligned[key] != current[key]},
                         {*compose.ARCHIVES, "ToolGfx/fenster.tex", "ToolGfx/fenster8.tex",
                          "Languages/Nl/ToolGfx/fenster.tex"})
        self.assertEqual(old.keys(), current.keys())
        self.assertEqual({key for key in old if old[key] != current[key]},
                         {"Texte.dat", "Languages/Texte.dat", "Languages/Nl/Texte.dat"})
        self.assertNotEqual(live_build.OUTPUT, live_build.PHASE3_OUTPUT)
        before = waterfront_set.waterfront_choices(legacy_spans=True, legacy_blocks=True)
        after = waterfront_set.waterfront_choices(legacy_blocks=True)
        self.assertEqual(before[:-1], after[:-1])
        self.assertEqual(before[-1].ident, after[-1].ident)
        for lang in full_cultures.LABEL_LANGUAGES:
            self.assertIn(waterfront_set._SPAN[lang], before[-1].tooltips[lang])
            self.assertIn(waterfront_set._PASSAGE[lang], after[-1].tooltips[lang])

    @unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Requires licensed stock art.")
    def test_homes_keep_all_player_geometry_and_household_fields(self):
        for archive in compose.ARCHIVES:
            path = Path(os.environ["ANNO_CULTURE_STOCK"]) / archive
            donor = read_entries(path)
            added = full_cultures.archive_entries(path)
            base, = (entry_fields(e) for e in added if _entry_id(e) == 1622)
            result = {_entry_id(e): entry_fields(e) for e in canal_houses.house_entries(path, added)}
            self.assertEqual(result.keys(), canal_houses.HOUSES.keys())
            for ident, source in canal_houses.HOUSES.items():
                target, model = result[ident], entry_fields(donor[source])
                self.assertEqual(target[b"HEAD"][:2], b"\x03\x03")
                for key in base:
                    if key == b"OBJECTPOS":
                        self.assertEqual(target[key].partition(b"CONPO2")[2], base[key].partition(b"CONPO2")[2])
                    elif key in (b"COLORS", b"HAEUSER", b"VERSION2"):
                        self.assertEqual(target[key], model[key])
                    else:
                        self.assertEqual(target[key], base[key], (archive, ident, key))
