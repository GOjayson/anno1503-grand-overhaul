"""Food language fixtures use synthetic local text, never original game data."""
from hashlib import sha1, sha256
from itertools import combinations
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import food06_package as food, food_locales, food_world_package, packages, vanilla


def fixture_text(locale):
    rows = ["; " + locale, "[WARE_ROHSTOFF]", *("raw " + str(i) for i in range(21)),
            "[WARE_BAUMAT]", "tool", "timber", "bricks", "marble",
            "[WARE_BEDARF]", *("consumer " + str(i) for i in range(14)),
            "[NAMES]", "1310:market", "1313:jewels", "1316:wine", "1317:café"]
    return ("\r\n".join(rows) + "\r\n").encode("cp1252")


class FoodLocalesTests(unittest.TestCase):
    def test_native_slots_and_latin_text_for_each_language(self):
        labels = {
            "Eng": ("Game meat", "Bread", "Potatoes", "Fish", "Food market"),
            "Fra": ("Gibier", "Pain", "Pommes de terre", "Poisson", "Marché alimentaire"),
            "Ger": ("Wildbret", "Brot", "Kartoffeln", "Fisch", "Lebensmittelmarkt"),
            "Ita": ("Selvaggina", "Pane", "Patate", "Pesce", "Mercato alimentare"),
            "Nl": ("Wildvlees", "Brood", "Aardappelen", "Vis", "Voedselmarkt"),
            "Spa": ("Carne de caza", "Pan", "Patatas", "Pescado", "Mercado de alimentos"),
        }
        self.assertEqual(set(labels), set(vanilla.LOCALES))
        for locale, (game, bread, potatoes, fish, market) in labels.items():
            with self.subTest(locale=locale):
                result = food_locales.localized_food_text(locale, fixture_text(locale)).decode("cp1252")
                self.assertIn(f"raw 20\r\n{game}\r\n{bread}\r\n\r\n[WARE_BAUMAT]", result)
                self.assertIn(f"[WARE_BEDARF]\r\n{fish}\r\nconsumer 1\r\n", result)
                self.assertIn(f"consumer 13\r\n{potatoes}\r\n\r\n[NAMES]\r\n1310:{market}\r\n", result)
                self.assertTrue(result.endswith("1317:café\r\n"))

    def test_unknown_language_and_altered_table_layout_are_rejected(self):
        data = fixture_text("Eng")
        for language, changed in (
                ("Unknown", data), ("Eng", data + data), ("Eng", data.replace(b"raw 12\r\n", b"")),
                ("Eng", data.replace(b"1316:", b"1313:")), ("Eng", data.replace(b"WARE_BAUMAT", b"?")),
                ("Eng", food_locales.localized_food_text("Eng", data))):
            with self.assertRaises(ValueError):
                food_locales.localized_food_text(language, changed)

    def test_all_63_installed_language_sets_bind_the_same_worker_and_world_files(self):
        with tempfile.TemporaryDirectory() as temp:
            for count in range(1, 7):
                for locales in combinations(vanilla.LOCALES, count):
                    with self.subTest(locales=locales):
                        source = Path(temp).resolve() / "-".join(locales)
                        for locale in locales:
                            path = source / f"Languages/{locale}/Texte.dat"
                            path.parent.mkdir(parents=True)
                            path.write_bytes(fixture_text(locale))
                        fixtures = {locale: (len(fixture_text(locale)), sha1(fixture_text(locale)).hexdigest())
                                    for locale in locales}
                        with patch.dict(vanilla.TEXT_BASELINES, fixtures):
                            policy = food._locale_policy(source)
                        inputs = {food.LOCALE_POLICY: packages._encoded(policy)} if policy else {}
                        generated, full_policy = food_world_package._native_food_policy(
                            city_statistics_guard=True, food_inputs=inputs)
                        staged = {}
                        exec(generated, staged)
                        self.assertEqual(staged["food_files"](), full_policy)
                        self.assertEqual(full_policy["AnnoWelt.dll"]["after_sha256"],
                                         food._welt_policy(city_statistics_guard=True))
                        self.assertEqual({name for name in full_policy if name.count("/") >= 2
                                          and name.startswith("Languages/")},
                                         {f"Languages/{locale}/{file}" for locale in locales for file in (
                                             "Texte.dat", "ToolGfx/fenster.inc", "ToolGfx/fenster.tex")})
                        for locale in set(locales) - {"Nl"}:
                            record = full_policy[f"Languages/{locale}/Texte.dat"]
                            original = fixture_text(locale)
                            result = food_locales.localized_food_text(locale, original)
                            self.assertEqual(record["before_sha256"], sha256(original).hexdigest())
                            self.assertEqual(record["after_sha256"], sha256(result).hexdigest())
                        self.assertEqual(bool(policy), locales != ("Nl",))

    def test_worker_skips_missing_dutch_text_and_verifies_all_four_states(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            name = "Languages/Eng/Texte.dat"
            original = fixture_text("Eng")
            (root / name).parent.mkdir(parents=True)
            (root / name).write_bytes(original)
            with self.assertRaises(packages.PackageError):
                food._locale_policy(root)
            with patch.dict(vanilla.TEXT_BASELINES, {"Eng": (len(original), sha1(original).hexdigest())}):
                policy = food._locale_policy(root)
            spec = json.loads((ROOT / "legacy/food_overhaul/food_patch.json").read_bytes())

            def prepare(folder, filtered, progress):
                self.assertNotIn("Languages/Nl/Texte.dat", filtered["files"])
                self.assertEqual(set(filtered["text_files"]), {"Texte.dat", "Languages/Texte.dat"})
                return "vanilla", []

            def edit(name, before, after, size):
                return SimpleNamespace(name=name, before=before, after=after, file_size=size, offset=None)

            base = SimpleNamespace(build_edits=prepare, fm=SimpleNamespace(safe_path=lambda p, n: p / n),
                                   tx=SimpleNamespace(Edit=edit))
            state, edits = food_locales.build_edits(base, root, spec, None, policy)
            self.assertEqual(state, "vanilla")
            self.assertIn("Languages/Nl/Texte.dat", spec["files"])
            self.assertEqual(len(edits), 1)
            label_policy = {name: policy[name]}
            food_locales.verify_edits(edits, label_policy)
            with self.assertRaises(ValueError):  # missing UI pair
                food_locales.verify_edits(edits, policy)
            with self.assertRaises(ValueError):
                food_locales.verify_edits(edits + edits, label_policy)
            edits[0].after += b"modified"
            with self.assertRaises(ValueError):
                food_locales.verify_edits(edits, label_policy)
            (root / name).write_bytes(b"!" + original[1:])
            with self.assertRaises(ValueError):
                food_locales.build_edits(base, root, spec, None, policy)


if __name__ == "__main__":
    unittest.main()
