"""Verify the district tool page, native navigation and working harbour recipes."""

import os
from pathlib import Path
from struct import iter_unpack, pack, unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import (
    block_models, canal_houses, compose, construction_labels, culture_menu as cm,
    district_catalog, full_cultures, quay, quay_pins, quay_prices, reviewed,
)
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields, read_entries
from anno1503_overhaul.world_runtime_build import PE


FLAGS = dict(live=True, blocks=True, islands=True, canals=True)


class WaterfrontDistrict(unittest.TestCase):
    def test_submenus_use_existing_ids_and_always_return_to_the_quay(self):
        old = cm._selector(quay.water_categories(**FLAGS))
        catalog = quay.water_categories(**FLAGS, districts=True)
        current = cm._selector(catalog)
        self.assertEqual(current.names.keys() - old.names.keys(), set(quay.DISTRICT_IDS))
        self.assertEqual(current.navigation_ids, old.navigation_ids)
        self.assertEqual(len(current.grids), len(old.grids)+2)
        pages = {grid.key: n for n, grid in enumerate(current.grids, 1)}
        water = pages["VENETIANW"]
        tools = current.grids[water-1].cells
        self.assertEqual(tools[:18], old.grids[water-1].cells[:-1])
        self.assertEqual([c.ident for c in tools[18:]], [*range(1494, 1501), 521, 522, 520])
        self.assertEqual(len({c.badge for c in tools[18:25]}), 7)
        for key, link in (("VENETIANA", 521), ("VENETIANP", 522)):
            self.assertEqual(current.routes[water, link], pages[key])
            self.assertEqual(current.routes[pages[key], cm.SELECTOR_ID], water)
            cells = current.grids[pages[key]-1].cells
            self.assertEqual(len(cells), len({c.ident for c in cells}))
            for entry in cells[:-1]:
                self.assertIn(entry.ident, current.names)
                self.assertNotIn((pages[key], entry.ident), current.routes)
        self.assertEqual([c.ident for c in current.grids[pages["VENETIANP"]-1].cells[:6]],
                         [2805, 2741, 2769, 1353, 1470, 1471])
        retired = {1351, 1352}
        self.assertTrue(retired.isdisjoint(current.names))
        self.assertTrue(retired.isdisjoint(district_catalog.BADGES))
        self.assertEqual(district_catalog.PLOTS, {1353: (4, 4), 1354: (4, 3)})
        for grid in current.grids:
            self.assertLessEqual(len(grid.cells), cm.GRID_SLOTS)
            for cell in grid.cells:
                self.assertNotIn(cell.ident, retired)
                cm._labelset(cell.labels)
        self.assertEqual(tools[24].labels["nl"].split(" · ")[0], "Aanlegplaats openen/sluiten")
        for item in catalog[0].functional:
            if item.ident in quay.DISTRICT_TOOLS:
                self.assertEqual(construction_labels.footprint(item), (1, 1))
                self.assertNotIn(item.ident, quay.PLAN_SIZES)

    def test_districts_are_separate_from_previous_profiles(self):
        with self.assertRaises(ValueError):
            quay.water_categories(live=True, blocks=True, islands=True, districts=True)
        profile = dict(venetian_water=True, live_quay=True, blocks=True, islands=True, districts=True)
        with self.assertRaises(ValueError):
            reviewed.file_policy(False, **profile)
        policy = reviewed.file_policy(False, **profile, canals=True)
        self.assertEqual({name: (p["after_size"], p["after_sha256"]) for name, p in policy.items()},
                         quay_pins.DISTRICT_SET)
        self.assertEqual(quay_prices.DISTRICT_OUTPUT, quay_pins.DISTRICT_SET["View.dll"][1])


@unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Needs licensed stock files.")
class LicensedWaterfrontDistrict(unittest.TestCase):
    def test_tools_homes_and_businesses_on_all_archives(self):
        for name in compose.ARCHIVES:
            with self.subTest(archive=name):
                path = Path(os.environ["ANNO_CULTURE_STOCK"]) / name
                stock = read_entries(path)
                plans = block_models.block_entries(path, districts=True)
                keys = [*range(1491, 1501)]
                self.assertEqual([_entry_id(row) for row in plans[:10]], keys)
                for tool in plans[1:10]:
                    self.assertEqual(entry_fields(tool), entry_fields(plans[0]))
                base = full_cultures.archive_entries(path)
                houses = {_entry_id(e): entry_fields(e) for e in (*base, *canal_houses.house_entries(
                    path, base, districts=True))}
                self.assertEqual(len({houses[i][b"HAEUSER"] for i in range(1621, 1629)}), 8)
                for i in range(1623, 1629):
                    target = houses[i]
                    self.assertEqual(target[b"PRODTYPE"], b"PIONIER\0")
                    self.assertEqual(target[b"HEAD"][:2], houses[1640][b"HEAD"][:2])
                    for field in (b"HEAD", b"ENTRANCE", b"WALKMASK", b"SHOTMASK", b"OWNMASK"):
                        self.assertEqual(target[field], houses[1622][field])
                jobs = {_entry_id(e): entry_fields(e) for e in district_catalog.district_entries(path)}
                self.assertEqual(set(jobs), {1353, 1354})
                for ident, recipe in ((1353, 1306), (1354, 1335)):
                    template = entry_fields(stock[recipe])
                    actual = jobs[ident]
                    self.assertEqual(actual.keys(), template.keys())
                    self.assertEqual(tuple(actual[b"HEAD"][:2]), district_catalog.PLOTS[ident])
                    self.assertNotEqual(actual[b"HAEUSER"], template[b"HAEUSER"])
                    for field in template.keys() - {b"HAEUSER", b"COLORS"}:
                        self.assertEqual(actual[field], template[field], (ident, field))
                    self.assertLessEqual(len(actual[b"COLORS"]), 12)
                self.assertEqual(jobs[1353][b"HAEUSER"], entry_fields(stock[3978])[b"HAEUSER"])

    def _navigate(self, *, city=False):
        from test_culture_ornaments_native import BASE, STACK, VIEW, mapped_view, resume

        selector = cm._selector(quay.water_categories(**FLAGS, districts=True, city=city))
        source = (Path(os.environ["ANNO_CULTURE_STOCK"]) / "View.dll").read_bytes()
        menu = cm._build_view(source, selector.grids, selector=selector, venetian_water=True)
        with self.assertRaises(ValueError):
            quay_prices.derive_view(menu, canals=True)
        image = PE(quay_prices.derive_view(menu, districts=True, city=city))
        vm, regs = mapped_view(image)
        state = BASE + next(s["rva"] for s in image.sections if s["name"] == ".venvars")
        vm.mem_write(VIEW, pack("<Q", BASE + cm.ORNAMENTS_VTABLE))
        vm.mem_write(BASE + cm.REBUILD_GRID, b"\xc3")
        vm.mem_write(state, pack("<Q", VIEW))

        def execute(site, end):
            vm.emu_start(BASE + site[0], BASE + end, count=300)
            self.assertEqual(vm.reg_read(regs.UC_X86_REG_RIP), BASE + end)

        def click(ident):
            vm.reg_write(regs.UC_X86_REG_RBX, VIEW)
            vm.reg_write(regs.UC_X86_REG_RDI, 1)
            vm.mem_write(STACK + 0x38, pack("<I", ident))
            page, = unpack("<i", vm.mem_read(state + 16, 4))
            target = selector.routes.get((page, ident))
            if target is None:
                execute(cm.CLICK, resume(cm.CLICK))
                self.assertEqual(unpack("<ii", vm.mem_read(state + 16, 8)), (page, -1))
                return
            execute(cm.CLICK, cm.EXIT_CLICK)
            execute(cm.FLUSH, resume(cm.FLUSH))
            self.assertEqual(unpack("<ii", vm.mem_read(state + 16, 8)), (target, -1))
            grid = selector.grids[target-1]
            for mode in (0, 2):
                vm.reg_write(regs.UC_X86_REG_EAX, mode)
                execute((0x35D6E,), 0x35DC8)
                addr = vm.reg_read(regs.UC_X86_REG_RBX)
                values = [n for n, _ in iter_unpack("<II", vm.mem_read(addr, 32*8))]
                self.assertEqual(values, [c.ident for c in grid.cells] + [1]*(32-len(grid.cells)))
            return grid

        click(cm.SELECTOR_ID)
        click(cm.FUNCTIONAL_ID)
        venice = click(cm.CULTURE_IDS[0])
        return click, venice

    def test_native_city_build_buttons_and_back_links(self):
        click, venice = self._navigate(city=True)
        for link in venice.cells[:-1]:
            child = click(link.ident)
            for item in child.cells[:-1]:
                click(item.ident)
            self.assertEqual(click(cm.SELECTOR_ID), venice)

    def test_native_navigation_and_two_levels_of_back_buttons(self):
        click, venice = self._navigate()
        water = click(cm.WATER_ID)
        for tool in quay.DISTRICT_TOOLS:
            click(tool)
        for nav in (cm.HOUSING_ID, cm.TRADE_ID):
            for item in click(nav).cells[:-1]:
                click(item.ident)
            self.assertEqual(click(cm.SELECTOR_ID), water)
        self.assertEqual(click(cm.SELECTOR_ID), venice)


if __name__ == "__main__":
    unittest.main()
