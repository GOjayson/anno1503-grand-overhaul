"""Verify the Culture-on-Food archives with the three-drink Tavern recipes."""

from hashlib import sha256
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import alcohol_culture_archives as drinks, alcohol_data
from anno1503_overhaul.culture_buildings import fountain, full_cultures, functional, reviewed
from anno1503_overhaul.food_world_policy import FOOD_FILES


FOOD = Path(os.environ.get("ANNO_CULTURE_FOOD", os.environ.get(
    "ANNO_ALCOHOL_FOOD", ROOT / ".local/game-copies/Food 0.6 Development")))
TAVERN = Path(os.environ.get("ANNO_TAVERN_FOOD", ROOT / ".local/game-copies/Food Tavern Development"))
ARCHIVES = ("Anlagen.dat", "Anlagen.classic", "Anlagen.addon")
# Native art -> functional player save ID and player template.
ROLES = {3613: (2934, 814), 3857: (2957, 1335), 3872: (2972, 809)}


class CultureDrinkArchives(unittest.TestCase):
    def test_distinct_profiles_and_no_unreviewed_producer_copies(self):
        policy = reviewed.file_policy(True)
        self.assertEqual(set(drinks.OUTPUT_SHA256), set(ARCHIVES))
        for name in ARCHIVES:
            self.assertEqual(drinks.OUTPUT_SIZES[name], policy[name]["after_size"])
            self.assertNotEqual(drinks.OUTPUT_SHA256[name], policy[name]["after_sha256"])
        relevant = {809, 814, 815, 1013, 1014, 1335, 1336}
        self.assertEqual({art: (full_cultures.WORK_IDS[art], template)
                          for art, template in functional.FUNCTIONAL.items() if template in relevant},
                         ROLES)
        self.assertFalse(any(template in relevant for _, template in functional.EXTRA_JOBS.values()))

    def test_unknown_or_incomplete_archive_is_rejected(self):
        for name, value in (("Anlagen.dat", bytearray()), ("Anlagen.classic", b""),
                            ("Anlagen.addon", b"ANNO"), ("other", b""), (None, b"")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                drinks.transform_archive(name, value)

    @unittest.skipUnless(all((FOOD / name).is_file() for name in ARCHIVES),
                         "The optional Food 0.6 archive fixture is unavailable.")
    def test_real_archives_change_only_brewery_and_distillery_outputs(self):
        for name in ARCHIVES:
            with self.subTest(name=name):
                self.check_archive(name)

    @unittest.skipUnless(all((TAVERN / name).is_file() for name in ARCHIVES),
                         "The optional three-drink Tavern fixture is unavailable.")
    def test_building_cultures_on_tavern_first_has_identical_outputs(self):
        full_cultures.require_endpoint_rules(TAVERN / "Data/BGruppen.dat")
        for name in ARCHIVES:
            with self.subTest(name=name):
                path = TAVERN / name
                self.assertEqual(sha256(path.read_bytes()).hexdigest(), alcohol_data.OUTPUT_SHA256[name])
                combined = fountain.append_entries(path, full_cultures.archive_entries(path))
                self.assertEqual(sha256(combined).hexdigest(), drinks.OUTPUT_SHA256[name])
                del combined

    def check_archive(self, name):
        path = FOOD / name
        original = fountain.append_entries(path, full_cultures.archive_entries(path))
        changed = drinks.transform_archive(name, original)
        self.assertEqual(len(changed), len(original))
        self.assertEqual(sha256(changed).hexdigest(), drinks.OUTPUT_SHA256[name])
        with self.assertRaises(ValueError):
            drinks.transform_archive(name, changed)

        start, end = fountain._archive_catalogue(original)
        self.assertEqual((start, end), fountain._archive_catalogue(changed))
        self.assertEqual(start, FOOD_FILES[name]["offset"])
        self.assertTrue(memoryview(original)[:start] == memoryview(changed)[:start])
        self.assertTrue(memoryview(original)[end:] == memoryview(changed)[end:])
        old = fountain._catalogue_entries(original, start, end)
        new = fountain._catalogue_entries(changed, start, end)
        self.assertEqual(list(new), list(old))
        self.assertEqual({i for i in new if new[i] != old[i]}, {1013, 1014})
        self.assertLessEqual(full_cultures.save_targets().keys(), new.keys())
        for ident, product in ((1013, b"RUM"), (1014, b"BEER")):
            output = (product + b"\0UNUSED\0").ljust(15, b"\0")
            self.assertEqual(new[ident], fountain.make_entry(old[ident], ident, {b"WARE": output}))

        for ident, player in ROLES.values():
            fields = fountain.entry_fields(new[ident])
            template = fountain.entry_fields(new[player])
            for key in (b"PRODTYPE", b"INFRAMIN", b"WARE", b"ROHSTOFF"):
                self.assertEqual(fields[key], template[key])
        # Both player farms enter the same production handler. The second raw
        # ID stays distinct for the native loader, but no grazing job runs.
        farm = fountain.entry_fields(new[2972])
        self.assertEqual(farm[b"PRODTYPE"].rstrip(b"\0"), b"UNIVERSAL")
        self.assertEqual(farm[b"WARE"].rstrip(b"\0"), b"ALKOHOL\0KART2")
        self.assertEqual(farm[b"ROHSTOFF"].rstrip(b"\0"), b"KARTOFFEL\0GRAS")
        self.assertEqual(farm[b"PROD3"], fountain.entry_fields(new[809])[b"PROD3"])
        self.assertEqual(struct.unpack_from("<4f", farm[b"PROD3"], 8), (20, 70, 10, 13.671875))
        self.assertEqual(fountain.entry_fields(new[3872])[b"WARE"].rstrip(b"\0"), b"ALKOHOL\0NAHRUNG")
        self.assertEqual(fountain.entry_fields(new[2957])[b"WARE"], b"WIRTSHAUS\0UNUSED\0")
        self.assertEqual(fountain.entry_fields(new[2934])[b"WARE"], b"ZUCKER\0UNUSED\0")
