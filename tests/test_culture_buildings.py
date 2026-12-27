"""Culture registry, menu data and synthetic sprite tests without a game install."""

from dataclasses import replace
from hashlib import sha1, sha256
from importlib.util import find_spec
from itertools import combinations
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul import vanilla
from anno1503_overhaul.culture_buildings import compose, culture_menu, full_cultures, menu, reviewed, structure_art
from anno1503_overhaul.food_locales import localized_food_text


LANGUAGES = {"de", "en", "nl", "fr", "it", "es"}
CATALOGUE = (
    ("VENETIAN", 49), ("AFRICAN", 15), ("MOORISH", 19), ("BEDOUIN", 11),
    ("MONGOLIAN", 15), ("AZTEC", 17), ("INUIT", 18), ("NATIVEAM", 15),
    ("POLYNESIAN", 14), ("PIRATE", 23),
)


class CultureRegistryTests(unittest.TestCase):
    def test_catalogue_covers_every_style_and_persistent_house_tier(self):
        from anno1503_overhaul.culture_buildings.functional import EXTRA_JOBS, FUNCTIONAL
        from anno1503_overhaul.culture_buildings.home_choice import FIXED_IDS

        categories = full_cultures.categories()
        self.assertEqual(tuple((category.key, len(category.buildings)) for category in categories), CATALOGUE)
        targets = full_cultures.save_targets()
        seen = set()
        for category, style in zip(categories, full_cultures.STYLES, strict=True):
            with self.subTest(culture=category.key):
                self.assertEqual(set(category.labels), LANGUAGES)
                self.assertEqual(category.key, style.key)
                pioneer, aristocrat, *businesses = category.functional
                self.assertEqual((pioneer.icon, aristocrat.icon), ("residence", "aristocrat"))
                self.assertEqual(pioneer.alternate_ids, tuple(range(pioneer.ident + 20, pioneer.ident + 80, 20)))
                self.assertEqual(aristocrat.ident, pioneer.ident + 80)
                tiers = (pioneer.ident, *pioneer.alternate_ids, aristocrat.ident)
                self.assertEqual([targets[ident][1] for ident in tiers],
                                 ["Pioneer", "Settler", "Citizen", "Merchant", "Aristocrat"])
                self.assertTrue(all(targets[ident][2] for ident in tiers))
                for base in tiers:
                    self.assertEqual(targets[base + 1], targets[base])
                self.assertTrue(businesses)
                self.assertEqual({entry.art_source for entry in businesses}, set(style.source_ids) & FUNCTIONAL.keys())
                for entry in businesses:
                    if entry.ident in EXTRA_JOBS:
                        self.assertEqual(EXTRA_JOBS[entry.ident][0], entry.art_source)
                    else:
                        self.assertEqual(entry.ident, full_cultures.WORK_IDS[entry.art_source])
                self.assertEqual({entry.art_source for entry in category.buildings},
                                 set(style.source_ids) - {3215})
                for entry in category.buildings:
                    self.assertEqual(entry.icon, "ornament")
                    self.assertFalse(entry.alternate_ids)
                    self.assertEqual(entry.ident, full_cultures.OBJECT_IDS[entry.art_source])
                    self.assertFalse(targets[entry.ident][2])
                for building in (*category.buildings, *category.functional):
                    self.assertEqual(set(building.labels), LANGUAGES)
                    self.assertTrue(all(0 < len(label.encode("cp1252")) <= 31
                                        for label in building.labels.values()))
                    self.assertIsInstance(building.art_source, int)
                    self.assertTrue(3000 <= building.art_source < 4000)
                    for ident in building.named_ids:
                        self.assertNotIn(ident, seen)
                        seen.add(ident)
        self.assertEqual(set(targets), seen)
        self.assertEqual(len(seen), 196 + 2 * 50 + len(FIXED_IDS) + len(FUNCTIONAL) + 32 + 8 + len(EXTRA_JOBS))
        for base, fixed in FIXED_IDS.items():
            self.assertEqual(targets[fixed], targets[base])
            self.assertEqual(full_cultures.residence_footprint(fixed), full_cultures.residence_footprint(base))

    def test_short_titles_keep_the_full_menu_descriptions_in_every_language(self):
        categories = full_cultures.categories()
        selector = culture_menu._selector(categories)
        tooltips = {cell.ident: cell.labels for grid in selector.grids for cell in grid.cells}
        modes = {
            "en": ("decorative", "decor"), "de": ("Dekoration", "Deko"),
            "nl": ("decoratie", "sier"), "fr": ("décoration", "déco"),
            "it": ("decorazione", "dec."), "es": ("decoración", "dec."),
        }
        for language, (mode, short) in modes.items():
            titles = set()
            for category in categories:
                with self.subTest(language=language, culture=category.key):
                    pioneer, aristocrat, *_ = category.functional
                    title = selector.names[aristocrat.ident][language]
                    titles.add(title)
                    self.assertNotEqual(title, pioneer.labels[language])
                    self.assertNotEqual(title, tooltips[aristocrat.ident][language])
                    self.assertEqual(selector.names[aristocrat.ident + 1][language], title)
                    for building in category.buildings:
                        asset = full_cultures._labels(full_cultures.ASSETS[building.art_source])[language]
                        tooltip = f"{asset} ({mode})"
                        self.assertTrue(tooltips[building.ident][language].startswith(tooltip + " · "))
                        panel = selector.names[building.ident][language]
                        if len(tooltip.encode("cp1252")) > 31:
                            self.assertTrue(panel.endswith(f" ({short})"), panel)
                        else:
                            self.assertEqual(panel, tooltip)
            self.assertEqual(len(titles), len(categories))

    def test_separate_save_ids_for_each_mode_and_legacy_ornaments(self):
        from anno1503_overhaul.culture_buildings.functional import FUNCTIONAL

        self.assertEqual(full_cultures.OBJECT_IDS[3971], 1611)
        self.assertEqual(full_cultures.OBJECT_IDS[3310], 1751)
        self.assertEqual(full_cultures.OBJECT_IDS[3004], 2358)
        self.assertEqual(full_cultures.OBJECT_IDS[3862], 2490)
        self.assertEqual(full_cultures.OBJECT_IDS[3872], 2711)
        self.assertEqual(len(full_cultures.ASSETS), 196)
        self.assertTrue(set(full_cultures.OBJECT_IDS.values()).isdisjoint(full_cultures.WORK_IDS.values()))
        for source in (3978, 3510):
            self.assertEqual(FUNCTIONAL[source], 810)
            self.assertIn("fishing hut", full_cultures.ASSETS[source])

    def test_selector_routes_to_all_ten_cultures_and_keeps_hidden_tiers_off_the_parent_page(self):
        from anno1503_overhaul.culture_buildings.specialists import SPECIALIST_JOBS

        categories = full_cultures.categories()
        selector = culture_menu._selector(categories)
        self.assertEqual(selector.main_link.ident, culture_menu.SELECTOR_ID)
        self.assertEqual(selector.routes[0, culture_menu.SELECTOR_ID], 1)
        self.assertEqual(selector.routes[1, culture_menu.ORNAMENTS_ID], 0)
        modes = selector.grids[0]
        self.assertEqual([c.marker for c in modes.cells], ["DEC", "FUN", "BACK"])
        self.assertEqual(set(selector.names), set(full_cultures.save_targets()))
        for n, field in enumerate(("buildings", "functional"), 2):
            self.assertEqual(selector.routes[1, modes.cells[n-2].ident], n)
            index = selector.grids[n-1]
            self.assertEqual(len(index.cells), 11)
            self.assertEqual(selector.routes[n, index.cells[-1].ident], 1)
            for category, link in zip(categories, index.cells[:-1], strict=True):
                with self.subTest(culture=category.key, mode=field):
                    self.assertEqual(link.labels, category.labels)
                    self.assertEqual(link.marker, category.key[:3])
                    page = selector.routes[n, link.ident]
                    shown = []
                    while True:
                        grid = selector.grids[page-1]
                        self.assertEqual(selector.routes[page, grid.cells[-1].ident], n)
                        shown.extend(cell.ident for cell in grid.cells if cell.ident not in selector.navigation_ids)
                        if (page, culture_menu.NEXT_ID) not in selector.routes:
                            break
                        page = selector.routes[page, culture_menu.NEXT_ID]
                    self.assertEqual(shown, [building.ident for building in getattr(category, field)
                                             if building.ident not in SPECIALIST_JOBS])
                    for building in getattr(category, field):
                        for ident in building.named_ids[1:]:
                            self.assertNotIn(ident, shown)
                            self.assertEqual(selector.names[ident], building.labels)

    def test_native_pages_clear_the_entire_ornaments_grid_without_extra_choices(self):
        selector = culture_menu._selector(full_cultures.categories())
        payload, _, pages = culture_menu._menu_data(0, selector.grids, selector)
        for grid, (start, art, tooltip, count) in zip(selector.grids, pages, strict=True):
            with self.subTest(page=grid.key):
                self.assertEqual(count, 32)
                self.assertEqual(art, start + count * 8)
                self.assertEqual(payload[art:tooltip], grid.art.encode("ascii") + b"\0")
                entries = list(struct.iter_unpack("<II", payload[start:art]))
                active = [(cell.ident, 0) for cell in grid.cells]
                self.assertEqual(entries, active + [(1, 0)] * (count - len(active)))
                self.assertNotIn((1, 0), active)
        modes = selector.grids[0]
        oversized = replace(modes, cells=modes.cells * 11)
        with self.assertRaisesRegex(ValueError, "Too many entries"):
            culture_menu._menu_data(0, (oversized,), selector)

    def test_classic_and_addon_tooltips_keep_every_original_label(self):
        selector = culture_menu._selector(full_cultures.categories())
        classic = b"[TOOLTIP:BAUMENU_WIGWAMS]"
        addon = b"[TOOLTIP:BAUMENU_WIGWAMS_ADDON]"
        choices = [f"Choice {i}\r\n".encode() for i in range(30)]
        labels = [*choices[:18], b"Cathedral\r\n", b"Flower bed\r\n"]
        base = classic + b"\r\n" + b"".join(labels)
        expansion = addon + b"\r\n" + b"".join(choices)
        data = expansion + base + b"[ANLAGEN]\r\n1:Existing\r\n[END]\r\n"
        for path, (language, _) in culture_menu.LANGUAGES.items():
            with (self.subTest(language=language),
                  patch.dict(menu.CLASSIC_TOOLTIP_HASHES, {path: sha256(base).hexdigest()}),
                  patch.dict(menu.ADDON_TOOLTIP_HASHES, {path: sha256(expansion).hexdigest()})):
                output = culture_menu._localized_selector(data, path, selector)
                link = (selector.main_link.labels[language] + "\r\n").encode("cp1252")
                for tag, expected in ((classic, [*labels[:18], link, *labels[18:]]),
                                      (addon, [*choices, link])):
                    start, end = menu._section(output, tag)
                    self.assertEqual(output[start:end], tag + b"\r\n" + b"".join(expected))
                for page in selector.grids:
                    self.assertEqual(output.count(f"[{page.tooltip}]\r\n".encode()), 1)
                start, end = menu._section(output, b"[ANLAGEN]")
                names = output[start:end].splitlines()
                for style in full_cultures.STYLES:
                    for tier in style.houses:
                        label = selector.names[tier][language]
                        for ident in (tier, tier + 1):
                            self.assertEqual(names.count(f"{ident}:{label}".encode("cp1252")), 1)
                for changed in (data.replace(b"Cathedral", b"Other"), data.replace(b"Choice 29", b"Other")):
                    with self.assertRaisesRegex(ValueError, "ornament tooltips"):
                        culture_menu._localized_selector(changed, path, selector)

    def test_pagination_stays_inside_each_culture(self):
        first, second, *_ = full_cultures.categories()
        prototype = first.buildings[0]
        items = tuple(replace(prototype, ident=3100 + i, alternate_ids=()) for i in range(61))
        selector = culture_menu._selector((replace(first, buildings=items), second))
        _, index, _, first_page, middle_page, last_page, second_culture, *_ = selector.grids
        self.assertEqual([len(grid.cells) for grid in (first_page, middle_page, last_page)], [31, 32, 5])
        self.assertEqual(selector.routes[2, index.cells[0].ident], 4)
        self.assertEqual(selector.routes[2, index.cells[1].ident], 7)
        self.assertEqual(selector.routes[5, culture_menu.PREVIOUS_ID], 4)
        self.assertEqual(selector.routes[5, culture_menu.NEXT_ID], 6)
        self.assertNotIn((4, culture_menu.PREVIOUS_ID), selector.routes)
        self.assertNotIn((6, culture_menu.NEXT_ID), selector.routes)
        back = culture_menu.SELECTOR_ID
        previous = culture_menu.PREVIOUS_ID
        following = culture_menu.NEXT_ID
        self.assertEqual([cell.ident for cell in first_page.cells[-2:]], [following, back])
        self.assertEqual([cell.ident for cell in middle_page.cells[-3:]], [previous, following, back])
        self.assertEqual([cell.ident for cell in last_page.cells[-2:]], [previous, back])
        self.assertEqual(second_culture.cells[-1].ident, back)
        listed = (cell.ident for page in (first_page, middle_page, last_page) for cell in page.cells
                  if cell.ident not in selector.navigation_ids)
        self.assertEqual(tuple(listed), tuple(building.ident for building in items))

    def test_selector_rejects_id_collisions_and_ambiguous_labels(self):
        first, second, *_ = full_cultures.categories()
        building = first.buildings[0]
        for invalid in (
            replace(first, buildings=(building, building)),
            replace(first, functional=(building,)),
            replace(first, functional=()),
            replace(first, buildings=(replace(building, ident=first.functional[0].ident + 1),)),
            replace(first, functional=(replace(first.functional[0], ident=first.functional[0].ident + 1),)),
            replace(first, buildings=(replace(building, ident=culture_menu.SELECTOR_ID),)),
            replace(first, buildings=(replace(building, alternate_ids=(building.ident,)),)),
            replace(first, buildings=(replace(building, labels={"en": "Only English"}),)),
            replace(first, buildings=(replace(building, labels={**building.labels, "fr": "é" * 32}),)),
            replace(first, buildings=(replace(building, icon="unregistered"),)),
            replace(first, key=second.key + "OTHER"),
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    culture_menu._selector((invalid, second))


class CultureOverlayTests(unittest.TestCase):
    def test_exact_profile_accepts_effective_staged_paths_and_rejects_mixed_build(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            resolved, pins = {}, {}
            for name in compose.OVERLAY_INPUTS:
                original = ("stock " + name).encode()
                installed = ("food " + name).encode()
                staged = root / "staged" / name
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(installed)
                resolved[name] = staged
                pins[name] = {"before_sha256": sha256(original).hexdigest(),
                              "after_sha256": sha256(installed).hexdigest()}

            replacements = {name: ("culture " + name).encode() for name in compose.OVERLAY_OUTPUTS}
            output_policy = {name: {"after_size": len(content), "after_sha256": sha256(content).hexdigest()}
                             for name, content in replacements.items()}
            with (patch.object(compose, "FOOD_FILES", pins),
                  patch.object(compose, "file_policy", return_value=output_policy),
                  patch.object(compose, "_build_overlay",
                               side_effect=lambda *_, **kw: iter(replacements.items())) as build):
                self.assertEqual(compose.prepare_overlay(resolved.__getitem__, food_overhaul=True), replacements)
                self.assertEqual(build.call_args.args[0], {name: path.resolve() for name, path in resolved.items()})
                self.assertEqual(build.call_args.kwargs, {"food_overhaul": True})
                game = "AnnoGame.dll"
                resolved[game].write_bytes(("stock " + game).encode())
                with self.assertRaisesRegex(ValueError, r"reviewed Food 0.6 input for AnnoGame.dll"):
                    compose.prepare_overlay(resolved.__getitem__, food_overhaul=True)
                resolved[game].write_bytes(("food " + game).encode())
                atlas = "ToolGfx/fenster.inc"
                resolved[atlas].write_bytes(("stock " + atlas).encode())
                with self.assertRaisesRegex(ValueError, r"reviewed Food 0.6 input for ToolGfx/fenster.inc"):
                    compose.prepare_overlay(resolved.__getitem__, food_overhaul=True)
                build.assert_called_once()
                resolved[atlas].write_bytes(("food " + atlas).encode())
                replacements[atlas] = b"unexpected composition output"
                with self.assertRaisesRegex(ValueError, r"unexpected ToolGfx/fenster.inc output"):
                    compose.prepare_overlay(resolved.__getitem__, food_overhaul=True)


def fixture_text(locale):
    lines = []
    for section, count in (("WARE_ROHSTOFF", 21), ("WARE_BAUMAT", 4), ("WARE_BEDARF", 14),
                           ("TOOLTIP:BAUMENU_WIGWAMS", 20), ("TOOLTIP:BAUMENU_WIGWAMS_ADDON", 30)):
        lines.append("[" + section + "]")
        lines.extend(f"{locale} {i}" for i in range(count))
    lines.extend(["[ANLAGEN]", "1310:Market", "1313:Jewelry", "1316:Wine", "[END]", ""])
    return "\r\n".join(lines).encode("cp1252")


class CultureLocaleTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.texts = {}
        self.selector = culture_menu._selector(full_cultures.categories())
        pins = {}
        for locale in vanilla.LOCALES:
            path = Path("Languages", locale, "Texte.dat")
            data = fixture_text(locale)
            (self.root / path).parent.mkdir(parents=True)
            (self.root / path).write_bytes(data)
            self.texts[locale] = data
            pins[locale] = (len(data), sha1(data).hexdigest())
        patcher = patch.dict(vanilla.TEXT_BASELINES, pins)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_existing_name_for_an_alternate_house_is_not_overwritten(self):
        path = Path("Languages/Eng/Texte.dat")
        text = self.texts["Eng"].replace(b"[END]", b"1621:Existing name\r\n[END]")
        with self.assertRaisesRegex(ValueError, "name already exists"):
            culture_menu._localized_selector(text, path, self.selector, expected_text=text)

    def test_journal_inventory_matches_every_pack_subset_with_both_diets(self):
        for food in (False, True):
            reference = reviewed.file_policy(food)
            all_packs = reviewed.file_policy(food, source=self.root)
            self.assertEqual(len(all_packs), 29)
            self.assertEqual({name: all_packs[name] for name in reference}, reference)
            for n in range(1, len(vanilla.LOCALES) + 1):
                for locales in combinations(vanilla.LOCALES, n):
                    with self.subTest(food=food, locales=locales), patch.object(
                            vanilla, "installed_locales", return_value=locales):
                        policy = reviewed.file_policy(food, source=self.root)
                        names = compose.overlay_files(locales)
                        self.assertIn("AnnoGame.dll", names)
                        self.assertEqual(len(names), 11 + 3 * n)
                        self.assertEqual(policy, {name: all_packs[name] for name in names})
                        for locale in locales:
                            for suffix in ("inc", "tex"):
                                self.assertEqual(policy[f"Languages/{locale}/ToolGfx/fenster.{suffix}"],
                                                 reference[f"Languages/Nl/ToolGfx/fenster.{suffix}"])

    def test_locale_entries_come_from_original_text_and_the_selected_food_recipe(self):
        for food in (False, True):
            policy = reviewed.file_policy(food, source=self.root)
            for locale, original in self.texts.items():
                if locale == "Nl":  # Dutch entries use previously recorded fixed SHA-256 pins.
                    continue
                with self.subTest(food=food, locale=locale):
                    path = Path("Languages", locale, "Texte.dat")
                    language, _ = culture_menu.LANGUAGES[path]
                    effective = localized_food_text(locale, original) if food else original
                    result = culture_menu._localized_selector(effective, path, self.selector,
                                                              expected_text=effective)
                    self.assertEqual(policy[path.as_posix()], {
                        "before_size": len(original), "before_sha256": sha256(original).hexdigest(),
                        "after_size": len(result), "after_sha256": sha256(result).hexdigest(), "offset": None,
                    })
                    self.assertEqual(result.split(b"[TOOLTIP:", 1)[0], effective.split(b"[TOOLTIP:", 1)[0])
                    self.assertIn(f"{locale} 29\r\n".encode(), result)
                    for ident, labels in self.selector.names.items():
                        self.assertIn(f"\r\n{ident}:{labels[language]}\r\n".encode("cp1252"), result)
                    with self.assertRaisesRegex(ValueError, "text input"):
                        culture_menu._localized_selector(effective + b"!", path, self.selector,
                                                        expected_text=effective)

    def test_french_aristocrat_titles_and_tooltips_with_both_diets(self):
        path = Path("Languages/Fra/Texte.dat")
        original = self.texts["Fra"]
        reported = (
            (1700, "Aristocrates vénitiens", "Maison vénitienne (aristocrates)"),
            (2380, "Aristocrates amérindiens", "Tente amérindienne (aristocrates)"),
            (2480, "Aristocrates polynésiens", "Maison polynésienne (aristocrates)"),
        )
        for food in (False, True):
            effective = localized_food_text("Fra", original) if food else original
            output = culture_menu._localized_selector(effective, path, self.selector, expected_text=effective)
            start, end = menu._section(output, b"[ANLAGEN]")
            names = output[start:end].decode("cp1252").splitlines()
            tooltips = output[:start].decode("cp1252").splitlines()
            for base, title, tooltip in reported:
                with self.subTest(food=food, base=base):
                    self.assertEqual(sum(text.startswith(tooltip + " · ") for text in tooltips), 1)
                    for ident in (base, base + 1):
                        self.assertEqual(names.count(f"{ident}:{title}"), 1)

    def test_accented_labels_use_the_packs_encoding_and_line_endings(self):
        path = Path("Languages/Fra/Texte.dat")
        original = self.texts["Fra"].replace(b"\r\n", b"\n")
        with patch.dict(vanilla.TEXT_BASELINES, {"Fra": (len(original), sha1(original).hexdigest())}):
            output = culture_menu._localized_selector(original, path, self.selector)
        self.assertNotIn(b"\r", output)
        self.assertIn(b"B\xe2timents culturels\n", output)
        self.assertIn(b"Fontaine v\xe9nitienne", output)

    def test_unrecognized_or_incomplete_pack_fails_closed(self):
        path = Path("Languages/Fra/Texte.dat")
        original = self.texts["Fra"]
        (self.root / path).write_bytes(self.texts["Eng"])
        with self.assertRaisesRegex(ValueError, "Languages/Fra/Texte.dat"):
            reviewed.file_policy(False, source=self.root)
        with self.assertRaisesRegex(ValueError, "Languages/Fra/Texte.dat"):
            culture_menu._localized_selector(self.texts["Eng"], path, self.selector)
        short = original.replace(b"Fra 29\r\n", b"")
        with (patch.dict(vanilla.TEXT_BASELINES, {"Fra": (len(short), sha1(short).hexdigest())}),
              self.assertRaisesRegex(ValueError, "number of ornament tooltips")):
            culture_menu._localized_selector(short, path, self.selector)

    def test_shared_localized_atlas_is_rendered_once_but_every_file_is_checked(self):
        locales = ("Eng", "Spa")
        index, texture = {}, {}
        for path, template in menu.atlas_paths(locales):
            for suffix, pins in ((".inc", index), (".tex", texture)):
                data = template.with_suffix(suffix).as_posix().encode()
                target = self.root / path.with_suffix(suffix)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                pins[template.with_suffix(suffix)] = {sha256(data).hexdigest()}
        with (patch.dict(menu.INDEX_HASHES, index), patch.dict(menu.ATLAS_HASHES, texture),
              patch.object(culture_menu, "_texture_selector", return_value=(b"index", b"atlas")) as render):
            outputs = culture_menu._selector_atlases(self.root.joinpath, self.selector, locales=locales)
            self.assertEqual(render.call_count, 3)
            self.assertEqual(len(outputs), 8)
            for locale in locales:
                self.assertEqual(outputs[Path(f"Languages/{locale}/ToolGfx/fenster.tex")], b"atlas")
            (self.root / "Languages/Spa/ToolGfx/fenster.inc").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "fenster.inc"):
                culture_menu._selector_atlases(self.root.joinpath, self.selector, locales=locales)


def archive_chunk(tag, payload):
    return struct.pack("<12sI", tag, len(payload)) + payload


def palette_entry(ident, rgb):
    blue, green, red = reversed(rgb)
    palette = bytearray(1024)
    palette[4:8] = bytes((blue, green, red, 0))
    header = struct.pack("<II", 0, ident) + b"BODY\0\0\0\x04"
    return archive_chunk(b"ENTRY", header + palette)


def synthetic_archive():
    # Two frames per zoom use different palette slots, texture offsets and encodings.
    opaque = bytes((1, 1, 90, 1, 255))
    translucent = bytes((0, 0x41, 200, 1, 255))
    pixels = opaque + translucent
    model_tables = []
    texture_data = []
    for zoom in range(3):
        header = struct.pack("<II", zoom, 2)
        first = struct.pack("<IHH12s4xII4x", 0, 0, 0, b"BSH_RGBZ", 0, len(opaque))
        second = struct.pack("<IHH12s4xII4x", 0, 1, 0, b"BSH_RGBAZ", len(opaque), len(translucent))
        model_tables.append(archive_chunk(b"TEXTURES", header + first + second))
        texture_data.append(archive_chunk(b"TEXTURES", header + pixels))
    model = archive_chunk(b"ENTRY", bytes(16) + b"".join(model_tables))
    definition = archive_chunk(b"ENTRY", struct.pack("<II", 0, 1234)
                               + archive_chunk(b"COLORS", struct.pack("<II", 7, 19))
                               + archive_chunk(b"HAEUSER", model))
    palettes = archive_chunk(b"COLORS", palette_entry(7, (240, 80, 20)) + palette_entry(19, (10, 100, 210)))
    return archive_chunk(b"ANNO", palettes + archive_chunk(b"ANLAGEN", definition) + b"".join(texture_data))


class StructureDecoderTests(unittest.TestCase):
    def setUp(self):
        self.palette = tuple(bytes((n, 255 - n, n // 2)) for n in range(256))

    def test_rgba_runs_take_the_second_sample_byte_as_palette_and_use_run_opacity(self):
        stream = bytes((1, 0x41, 230, 1, 0, 0xC1, 1, 2, 254, 0, 0x81, 250, 3, 255))
        dimensions, pixels = structure_art._decode_frame(stream, self.palette, True)
        self.assertEqual(dimensions, (3, 2))
        clear = bytes(4)
        self.assertEqual(pixels, clear + self.palette[1] + b"\x80" + self.palette[2] + b"\xff"
                         + self.palette[3] + b"\xbf" + clear + clear)

    def test_rgb_run_does_not_mask_a_wide_count(self):
        stream = bytes((0, 65)) + bytes((220, 8)) * 65 + b"\xff"
        dimensions, pixels = structure_art._decode_frame(stream, self.palette, False)
        self.assertEqual(dimensions, (65, 1))
        self.assertEqual(pixels, (self.palette[8] + b"\xff") * 65)

    def test_malformed_sprite_runs_are_refused(self):
        valid = bytes((0, 1, 30, 1, 255))
        for body in (
            b"\xff", valid[:-1], valid + b"\0", b"\0", b"\0\x02\0\1\xff",
            bytes((253, 0)) * 9 + valid,
        ):
            with self.subTest(body=body):
                with self.assertRaises(ValueError):
                    structure_art._decode_frame(body, self.palette, False)

    def test_synthetic_archive_indexes_all_zoom_blocks_and_palettes(self):
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "Anlagen.addon"
            archive.write_bytes(synthetic_archive())
            with structure_art.StructureArt(archive) as art:
                self.assertEqual(set(art._textures), {0, 1, 2})
                self.assertEqual(art._palettes[7][1], bytes((240, 80, 20)))
                self.assertEqual(art._palettes[19][1], bytes((10, 100, 210)))


@unittest.skipUnless(find_spec("PIL"), "Pillow is optional for thumbnail composition")
class ThumbnailCompositionTests(unittest.TestCase):
    def test_native_sprite_and_triplets_keep_original_border_and_metadata(self):
        from anno1503_overhaul.culture_buildings import building_icons, menu

        formats = menu.formats
        palette = building_icons.indexed_palette([(n, n, n) for n in range(256)])
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "Anlagen.addon"
            archive.write_bytes(synthetic_archive())
            with structure_art.StructureArt(archive) as art:
                first = art.sprite(1234, zoom=1)
                second = art.sprite(1234, rotation=1, zoom=2)
                self.assertEqual(first.size, (1, 1))
                self.assertEqual(first.getpixel((0, 0)), (240, 80, 20, 255))
                self.assertEqual(second.getpixel((0, 0)), (10, 100, 210, 128))

                painter = building_icons.BuildingIcons(art, {1800: (1234, False), 1880: (1234, True)})
                for width, highlight_border in ((39, 3), (50, 4)):
                    with self.subTest(width=width):
                        triplet = []
                        for state, border in enumerate((2, highlight_border, 2)):
                            old = bytes(13 if min(x, y, width - 1 - x, width - 1 - y) < border else 55
                                        for y in range(width) for x in range(width))
                            head = formats._chunk("HEAD", struct.pack("<HHHH", width, width, 9, 8))
                            prefix = struct.pack("<II", 0, 90 + state)
                            body = formats._chunk("BODY", formats._encode(width, width, old))
                            frame = formats._chunk("TEXTURE", prefix + head + body)
                            updated = painter.paint(frame, 1800, state, lambda ident: palette)
                            self.assertEqual(updated[16:24 + len(head)], prefix + head)
                            actual_width, actual_height, pixels = formats._decode(updated)
                            self.assertEqual((actual_width, actual_height), (width, width))
                            self.assertNotIn(-1, pixels)
                            for i, value in enumerate(old):
                                if value == 13:
                                    self.assertEqual(pixels[i], value)
                            triplet.append(bytes(pixels))
                            if state == 0:
                                noble = painter.paint(frame, 1880, state, lambda ident: palette)
                                self.assertNotEqual(formats._decode(noble)[2], pixels)
                        self.assertEqual(len(set(triplet)), 3)


if __name__ == "__main__":
    unittest.main()
