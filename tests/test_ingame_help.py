"""Portable Help tests use synthetic articles, never original game data."""
from __future__ import annotations

import ast
from hashlib import sha1
from itertools import product
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import ingame_help as help_mod, installer, legacy_adapter, multiplayer_menu_entry
from anno1503_overhaul import filesystem, navy, profile, vanilla, world_only_package


MODULES = ("food_overhaul", "world_settings", "culture_buildings", "bug_fixes", "lan_multiplayer",
           "navy_overhaul")


def flags(*enabled):
    return dict({name: name in enabled for name in MODULES}, ingame_help=True)


def fixture(stem, locale=None):
    if stem == "index":
        body = ('<p><a href="Apple.doc">Apple</a></p>'
                '<p><u><a href="Nahrungsstand.doc">Old stand</a></u></p>'
                '<p><a href="Zone.doc">Zone</a></p>')
    else:
        body = ('<h1>Title</h1><p>Old advice</p><p><img width=120 height=80 src="image001.gif"></p>'
                '<p>Cost 135</p><p>Wood 4</p><p>Old outlet</p>')
    if stem.startswith("ih_"):
        body = "<p>Old tip</p>"
    if locale == "Nl":
        # Model the two retail typos. Only changed files get a Navy backup.
        if stem == "ih_waffefehlt":
            body += '<p><a\r\n  href="H_Waffefehlt_wie.doc">Meer</a></p>'
        if stem == "baeckerei":
            body += '<p><a\r\n  href="GB_Nahrungsstand.doc">Stand</a></p>'
    table = '<table><tr><td><p>Key</p></td>\r\n<td>' + body + '</td></tr></table>'
    if stem.startswith("pk_"):
        table += '<MAP NAME="stale"><AREA HREF="old.htm"></MAP>'
    return ('<html><head><title>Key</title></head>' + table + '</html>').encode("cp1252")


def stock_fixture(root, locales):
    pins = {}
    for locale in locales:
        folder = root / "Languages" / locale / ("help" if locale in ("Eng", "Spa") else "Help")
        folder.mkdir(parents=True)
        pins[locale] = {}
        for spelling in help_mod.help_baselines.ARTICLES[locale]:
            data = fixture(spelling.lower(), locale)
            (folder / (spelling + ".htm")).write_bytes(data)
            pins[locale][spelling] = len(data), sha1(data, usedforsecurity=False).hexdigest()
    return patch.object(help_mod.help_baselines, "ARTICLES", pins)


class HelpTests(unittest.TestCase):
    def test_default_and_old_profiles_leave_help_off(self):
        old = profile.default_profile()
        self.assertIs(old["features"].pop("ingame_help"), False)
        self.assertIs(old["features"].pop("navy_overhaul"), False)
        self.assertFalse(profile.validate_profile(old)["features"]["ingame_help"])
        self.assertFalse(profile.validate_profile(old)["features"]["navy_overhaul"])
        self.assertEqual(help_mod.articles(Path("missing"), old["features"]), [])
        with self.assertRaisesRegex(installer.InstallerError, "at least one other"):
            installer._selection(dict(old, features=flags()))

    def test_every_combination_and_language_uses_only_selected_topics(self):
        expected = ("Nahrung", "Inseln", "Wohnhaus", "R_Eisenerz", "Optionsmenue", "Schiffsmenue")
        for locale in vanilla.LOCALES:
            available = {name.lower() for name in help_mod.help_baselines.ARTICLES[locale]}
            covered = set()
            for values in product((False, True), repeat=len(MODULES)):
                if not any(values):
                    continue
                selected = dict(zip(MODULES, values), ingame_help=True)
                with self.subTest(locale=locale, enabled=values):
                    pages, links, markets = help_mod._contents(locale, selected)
                    self.assertEqual(tuple(name in pages for name in expected), values)
                    self.assertEqual("PK_Alkohol" in pages, selected["food_overhaul"])
                    self.assertEqual("Fischerhuette" in pages, values[0] or values[2])
                    self.assertEqual(links["Grand Overhaul"], "Aktive_Hilfe")
                    self.assertLessEqual(set(links.values()), set(pages))
                    self.assertEqual(len(pages["Aktive_Hilfe"]), 1 + sum(values) + values[0])
                    self.assertEqual("Terra Incognita" in links, selected["world_settings"])
                    self.assertEqual("72" in " ".join(pages.get("Entdecken_und_Erkunden", ())),
                                     selected["navy_overhaul"] and selected["world_settings"])
                    navy_lan = selected["navy_overhaul"] and selected["lan_multiplayer"]
                    self.assertEqual("[Optionsmenue|" in " ".join(pages.get("Schiffsmenue", ())), navy_lan)
                    self.assertEqual("[Optionsmenue|" in " ".join(pages.get("Entdecken_und_Erkunden", ())),
                                     navy_lan and selected["world_settings"])
                    scout = "[Scout|" in " ".join(pages.get("Uebersichtskarte", ()))
                    self.assertEqual(scout, selected["world_settings"] and (
                        selected["navy_overhaul"] or not (selected["food_overhaul"] or selected["lan_multiplayer"])))
                    for name, lines in pages.items():
                        key = name.lower()
                        covered.add(key)
                        data = help_mod._render(key, fixture(key), lines, links, markets,
                                                replace=bool(markets) and name in help_mod.help_food.REPLACE,
                                                keep_costs=name in help_mod.help_food.KEEP_COSTS)
                        self.assertIn(b"<td><p>Key</p></td>", data)
                        self.assertNotIn(b"[", data)
                        if key == "index":
                            self.assertEqual(data.count(b"Grand Overhaul"), 1)
                            self.assertEqual(b"Old stand" in data, not values[0])
            self.assertEqual(covered, available)

    def test_tavern_prices_and_cultural_houses_are_specific_to_the_selected_features(self):
        for locale in vanilla.LOCALES:
            food, _, _ = help_mod._contents(locale, flags("food_overhaul"))
            combined, _, _ = help_mod._contents(locale, flags("food_overhaul", "culture_buildings"))
            for pages in (food, combined):
                rows = [line for line in pages["Wirtshaus"] if "PK_Alkohol_KF" in line]
                self.assertEqual([[int(n) for n in re.findall(r"\d+", row)] for row in rows],
                                 [[20, 50, 55, 60], [30, 55, 60, 65]])
                self.assertIn("IH_Infrahausfehlt_Wirtshaus_wie", pages["IH_Infrahausfehlt_Wirtshaus"][0])
            self.assertNotIn("Wohnhaus", food)
            self.assertEqual(len(combined["Wirtshaus"]), len(food["Wirtshaus"]) + 1)
            for size in ("3x3", "4x4"):
                self.assertIn(size, " ".join(combined["Wohnhaus"]))
            for key in ("IH_Keinwohnhaus_wie", "IH_Wohnhausfehlt_Wie"):
                self.assertIn("Wohnhaus", " ".join(combined[key]))
        pages, links, _ = help_mod._contents("Eng", flags(*MODULES))
        self.assertIn("Pirate Tavern", " ".join(pages["Wirtshaus"]))
        self.assertIn("1,900 Merchants", " ".join(pages["Aristokraten"]))
        self.assertIn("250 coins", " ".join(pages["Aristokraten"]))
        self.assertEqual(links["Tavern prices"], "Wirtshaus")
        self.assertEqual(links["Tavern service"], "Einwohnerstatus")
        self.assertEqual(links["House variations"], "Wohnhaus")
        self.assertEqual(links["Cultural house upgrades"], "Aufstiegsbedingungen")
        self.assertIn("Schiffsmenue", pages)
        self.assertNotIn("Schiffsmenue", combined)

    def test_cultural_building_links_match_the_working_menu(self):
        from anno1503_overhaul.culture_buildings import categories
        from anno1503_overhaul.culture_buildings.culture_menu import LANGUAGES

        inuit = next(group for group in categories() if group.key == "INUIT")
        buildings = {item.art_source: item for item in inuit.functional}
        for locale in vanilla.LOCALES:
            lang, _ = LANGUAGES[Path("Languages") / locale / "Texte.dat"]
            _, food_links, _ = help_mod._contents(locale, flags("food_overhaul"))
            for food in (False, True):
                with self.subTest(locale=locale, food=food):
                    selected = dict(flags("culture_buildings"), food_overhaul=food)
                    pages, links, _ = help_mod._contents(locale, selected)
                    for source, size in ((3506, "2x2"), (3505, "3x3")):
                        label = buildings[source].tooltips[lang]
                        self.assertEqual(links[label], "Fischerhuette")
                        self.assertIn(f"{label} ({size})", " ".join(pages["Fischerhuette"]))
                        self.assertNotIn(label, food_links)
                    for topic in ("Kapelle", "Kirche"):
                        self.assertIn(f"[{topic}|", " ".join(pages["B_Baumenue"]))
                        self.assertGreaterEqual(len(pages[topic]), 2)

    def test_terra_mineral_guidance_tracks_runtime_and_navy_selection(self):
        world = flags("world_settings")
        for extra in (None, "culture_buildings", "food_overhaul", "lan_multiplayer", "navy_overhaul"):
            chosen = dict(world)
            if extra:
                chosen[extra] = True
            pages, links, _ = help_mod._contents("Eng", chosen)
            self.assertEqual(links["Terra Incognita"], "Uebersichtskarte")
            self.assertEqual("Bodenschaetze" in pages, extra not in ("food_overhaul", "lan_multiplayer"))
            self.assertEqual("Captains" in links, extra == "navy_overhaul")
        pages, links, _ = help_mod._contents("Eng", dict(navy_overhaul=True, food_overhaul=True))
        self.assertIn("Captains", links)
        self.assertIn("PK_Alkohol", pages)

    def test_navy_builds_back_up_and_verify_their_own_localized_help(self):
        for world in (False, True):
            with self.subTest(world=world), tempfile.TemporaryDirectory() as folder:
                source, copy = (Path(folder).resolve() / name for name in ("source", "copy"))
                source.mkdir()
                (source / "Anno1503.exe").write_bytes(b"fixture")
                with stock_fixture(source, ("Eng", "Nl")):
                    name = "Languages/Eng/help/Erzvorkommen.htm"
                    data = (source / name).read_bytes().replace(b"Old advice", b'<a href="Scout.doc">scout</a>')
                    (source / name).write_bytes(data)
                    pins = help_mod.help_baselines.ARTICLES["Eng"]
                    pins["Erzvorkommen"] = (len(data), sha1(data, usedforsecurity=False).hexdigest())
                    filesystem.clone_game(source, copy)
                    (copy / ".navy-original").mkdir()
                    if world:
                        filesystem.update_copy_marker(copy, phase="copying", navy_world=navy.VERSION)
                    navy._stage_help(copy)
                    marker = filesystem.update_copy_marker(copy, phase="installed", navy=navy.VERSION)
                    navy._verify_help(copy, marker)
                    self.assertEqual((source / name).read_bytes(), data)
                    self.assertEqual((copy / ".navy-original/help" / name).read_bytes(), data)
                    self.assertIn(b"or a captain with Survey", (copy / name).read_bytes())
                    dutch = (copy / "Languages/Nl/Help/Index.htm").read_bytes()
                    self.assertIn(b"Kapiteins", dutch)
                    self.assertEqual(b"Terra Incognita" in dutch, world)
                    with self.assertRaisesRegex(ValueError, "fresh"):
                        navy._stage_help(copy)
                    (copy / name).write_bytes(b"changed")
                    with self.assertRaisesRegex(ValueError, "Erzvorkommen"):
                        navy._verify_help(copy, marker)

    def test_combined_content_is_contextual_and_retains_costs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with stock_fixture(root, ("Eng", "Nl")):
                combined = {x.name: x.after.decode("cp1252") for x in help_mod.articles(root, flags(*MODULES))}
                food = {x.name: x.after for x in help_mod.articles(root, flags("food_overhaul"))}
            index = combined["Languages/Eng/help/Index.htm"]
            self.assertLess(index.index("Apple.doc"), index.index("Grand Overhaul"))
            self.assertLess(index.index("Grand Overhaul"), index.index("Zone.doc"))
            self.assertIn('href="PK_Alkohol_B.doc">Beer', index)
            self.assertIn("Wodka", combined["Languages/Nl/Help/Index.htm"])
            self.assertIn("45%", combined["Languages/Nl/Help/nahrung.htm"])
            self.assertNotIn("Old tip", combined["Languages/Eng/help/IH_Produktionfehlt_Nahrung.htm"])
            self.assertNotIn("<MAP", combined["Languages/Eng/help/PK_Nahrung.htm"])
            self.assertNotIn("Old advice", combined["Languages/Eng/help/Marktstaende.htm"])
            market = combined["Languages/Eng/help/Nahrungsstand.htm"]
            for fragment in ("Food market", "Cost 135", "Wood 4", "image001.gif"):
                self.assertIn(fragment, market)
            for fragment in ("Old outlet", "Old advice"):
                self.assertNotIn(fragment, market)
            fishing = "Languages/Eng/help/Fischerhuette.htm"
            self.assertIn("Inuit", combined[fishing])
            self.assertNotIn(b"Inuit", food[fishing])
            self.assertNotIn(b"World Settings", food["Languages/Eng/help/Nahrung.htm"])
            self.assertIn("World Settings", combined["Languages/Eng/help/Nahrung.htm"])
            self.assertIn("Join a World Settings map", combined["Languages/Eng/help/Spielstand_laden.htm"])
            self.assertIn("500", combined["Languages/Eng/help/Sprachmeldungen.htm"])

    def test_one_install_localizes_the_index_guide_articles_and_tips_in_every_pack(self):
        labels = {
            "Eng": ("World Settings", "Fish", "Select a house", "More"),
            "Fra": ("Paramètres du monde", "Poisson", "Sélectionnez une maison", "Détails"),
            "Ger": ("Welteinstellungen", "Fisch", "Wählen Sie ein Haus", "Mehr"),
            "Ita": ("Impostazioni del mondo", "Pesce", "Seleziona una casa", "Dettagli"),
            "Nl": ("Wereldinstellingen", "Vis", "Klik op een huis", "Meer"),
            "Spa": ("Ajustes del mundo", "Pescado", "Selecciona una casa", "Detalles"),
        }
        self.assertEqual(set(labels), set(vanilla.LOCALES))
        captains = {"Eng": "Captains", "Fra": "Capitaines", "Ger": "Kapitäne",
                    "Ita": "Capitani", "Nl": "Kapiteins", "Spa": "Capitanes"}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with stock_fixture(root, vanilla.LOCALES):
                updates = help_mod.articles(root, flags(*MODULES))
            pages = {(Path(x.name).parts[1], Path(x.name).stem.lower()): x.after.decode("cp1252")
                     for x in updates}
            self.assertEqual(len(pages), len(updates))
            for locale, (world, fish, diet, more) in labels.items():
                with self.subTest(locale=locale):
                    index = pages[locale, "index"]
                    self.assertIn('href="Aktive_Hilfe.doc">Grand Overhaul</a>', index)
                    self.assertIn(f'href="PK_Nahrung_FH.doc">{fish}</a>', index)
                    self.assertIn(f'href="Inseln.doc">{world}</a>', pages[locale, "aktive_hilfe"])
                    self.assertIn(f'href="Schiffsmenue.doc">{captains[locale]}</a>', index)
                    self.assertIn(f'Navy Overhaul - {captains[locale]}', pages[locale, "aktive_hilfe"])
                    self.assertIn("Survey", pages[locale, "entdecken_und_erkunden"])
                    self.assertIn("72", pages[locale, "entdecken_und_erkunden"])
                    self.assertIn("Terra Incognita", pages[locale, "bodenschaetze"])
                    self.assertIn("70", pages[locale, "schiffskanonen"])
                    self.assertIn(diet, pages[locale, "nahrung"])
                    self.assertIn(f'_wie.doc">{more}</a>', pages[locale, "ih_produktionfehlt_nahrung"])

    def test_dutch_link_repairs_preserve_labels_and_food_can_replace_the_bakery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with stock_fixture(root, ("Nl",)):
                expected = {}
                for stem, old, target in (
                    ("IH_Waffefehlt", "H_Waffefehlt_wie", "IH_Waffefehlt_wie"),
                    ("Baeckerei", "GB_Nahrungsstand", "Nahrungsstand"),
                ):
                    name = f"Languages/Nl/Help/{stem}.htm"
                    raw = (root / name).read_bytes()
                    self.assertIn(old.encode(), raw)
                    expected[name] = raw.replace(old.encode(), target.encode())
                for selected in (flags("world_settings"), flags("food_overhaul")):
                    edits = {a.name: a.after for a in help_mod.articles(root, selected)}
                    for name, fixed in expected.items():
                        if selected["food_overhaul"] and "Baeckerei" in name:
                            self.assertIn(b"PK_Nahrung_GF.doc", edits[name])
                            self.assertNotIn(b"GB_Nahrungsstand.doc", edits[name])
                        else:
                            self.assertEqual(edits[name], fixed)

    def test_bad_preimages_block_only_the_affected_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with stock_fixture(root, ("Nl",)):
                path = root / "Languages/Nl/Help/nahrung.htm"
                data = path.read_bytes()
                path.write_bytes(data[:-1] + b"!")
                self.assertTrue(help_mod.file_policy(root, flags("world_settings")))
                with self.assertRaisesRegex(ValueError, "nahrung.htm"):
                    help_mod.file_policy(root, flags("food_overhaul"))
                self.assertEqual(path.read_bytes(), data[:-1] + b"!")

    def test_world_packages_bind_the_specific_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with stock_fixture(root, ("Eng",)):
                spec = dict(food_enabled=False, introduced_files={}, culture_files={"asset": {}})
                module = "world/world_mod.py"
                files = {module: (ROOT / "src/anno1503_overhaul/world_only_backend.py").read_bytes()}
                world_only_package._bind_help(files, spec, root, False)
                self.assertNotIn("help_files", spec)
                world_only_package._bind_help(files, spec, root, True)
                expected = help_mod.file_policy(root, flags("world_settings", "culture_buildings"))
                self.assertEqual(spec["help_files"], expected)
                declaration = next(line for line in files[module].splitlines()
                                   if line.startswith(b"HELP_SELECTION, HELP_FILES = "))
                selection, pins = ast.literal_eval(declaration.split(b" = ", 1)[1].decode("ascii"))
                self.assertEqual(selection, {k: v for k, v in flags("world_settings", "culture_buildings").items()
                                             if k != "navy_overhaul"})
                self.assertEqual(pins, expected)
                compile(files[module], module, "exec")

    def test_verified_local_help_is_outside_the_multiplayer_fingerprint(self):
        selected = flags("lan_multiplayer")
        config = {k: selected[k] for k in MODULES if k != "navy_overhaul"}
        record = dict(status="installed", source_root="fixture", profile=dict(features=selected),
                      launch_mode="multiplayer", multiplayer=dict(schema=1, profile_sha256="digest"))
        journal = {"edits": [
            {"name": multiplayer_menu_entry.MANAGED_CONFIG, "after_sha256": "digest"},
            {"name": "Languages/Eng/help/Index.htm", "after_sha256": "localized"},
            {"name": "Languages/Eng/Scenes/world.sze", "after_sha256": "gameplay"},
        ]}
        with (patch.object(installer, "_read_install", return_value=record),
              patch.object(installer, "_verify_journal", return_value=journal)):
            inputs, identity = multiplayer_menu_entry._installed_profile(
                ROOT, dict(source_root="fixture"), "digest", config, None)
        self.assertNotIn("localized", inputs.values())
        self.assertIn("gameplay", inputs.values())
        self.assertEqual(identity["features"], config)

    def test_navy_matches_between_players_even_when_help_differs(self):
        installed = profile.default_profile()
        selected = installed["features"]
        selected.update(flags("lan_multiplayer", "navy_overhaul"))
        config = {k: selected[k] for k in MODULES}
        record = dict(status="installed", source_root="fixture", profile=installed,
                      navy_version=navy.VERSION, launch_mode="multiplayer",
                      multiplayer=dict(schema=1, profile_sha256="digest"))
        changes = [{"name": multiplayer_menu_entry.MANAGED_CONFIG, "after_sha256": "digest"},
                   {"name": navy.LIBRARY, "after_sha256": "captains"}]
        with (patch.object(installer, "_read_install", return_value=record),
              patch.object(installer, "_verify_journal", return_value={"edits": changes})):
            def identity():
                return multiplayer_menu_entry._installed_profile(
                    ROOT, dict(source_root="fixture"), "digest", config, None)

            selected["ingame_help"] = False
            expected = identity()
            selected["ingame_help"] = True
            changes.append({"name": "Languages/Nl/Help/Schiffsmenue.htm", "after_sha256": "local"})
            self.assertEqual(identity(), expected)
            self.assertIn("captains", expected[0].values())
            self.assertEqual(expected[1]["navy_version"], navy.VERSION)
            del config["navy_overhaul"]
            with self.assertRaisesRegex(multiplayer_menu_entry.LanRoomError, "submod selections"):
                identity()

    def test_transaction_detects_changed_help_and_restores_exact_originals(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            selected = flags("world_settings")
            with stock_fixture(root, ("Nl",)):
                pages = help_mod.articles(root, selected)
                record = dict(schema=1, copy_root=str(root), baseline="vanilla", status="installed",
                              profile=dict(features=selected), help_pages=len(pages))
                path = root / installer.INSTALL_RECORD
                path.write_text(json.dumps(record))
                edit = legacy_adapter._transactions().Edit
                legacy_adapter.install_prepared(root, None, "vanilla", additional_edits=tuple(
                    edit(x.name, x.before, x.after, len(x.before)) for x in pages))
                installer._verify_journal(root)
                selected["ingame_help"] = False
                path.write_text(json.dumps(record))
                with self.assertRaises(installer.InstallerError):
                    installer._verify_journal(root)
                article = root / pages[0].name
                article.write_bytes(b"edited")
                with self.assertRaises(installer.InstallerError):
                    installer._verify_journal(root, installed=False)
                article.write_bytes(pages[0].after)
                self.assertEqual(legacy_adapter.restore(root), "vanilla")
                for page in pages:
                    self.assertEqual((root / page.name).read_bytes(), page.before)
                self.assertFalse(help_mod.articles(root, selected))


if __name__ == "__main__":
    unittest.main()
