"""Verify retail scene selection and native route generation without starting Anno."""

import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import vanilla
from anno1503_overhaul import world_scene_routes as routes
from anno1503_overhaul import world_scenes as scenes
from anno1503_overhaul import world_settings_multiplayer_ai as ai
from anno1503_overhaul import world_settings_multiplayer_cultures as cultures
from anno1503_overhaul.world_settings_multiplayer_catalogue import is_stock_catalogue
from anno1503_overhaul.beta_inputs import derive_beta_assets


EASY = "0010SingleEndlos/01_1024_easy_256.sze"


class SceneLocaleTests(unittest.TestCase):
    def test_native_registry_covers_all_routes_and_retains_imported_dutch_sha256(self):
        files = {path: (ROOT / "legacy/world_settings" / path).read_bytes()
                 for path in (routes.ROUTE_UNIT, routes.ROUTE_HEADER)}
        original = files[routes.ROUTE_HEADER].decode("ascii")
        routes.stage_endless_routes(files)
        staged = files[routes.ROUTE_HEADER].decode("ascii")
        rows = re.findall(r'^\{(".*?"),\{(.*?)\}\},', original, re.MULTILINE)
        self.assertEqual(len(rows), 12)
        self.assertEqual(len(scenes.SCENES), 12)
        self.assertEqual(staged.count('{"Languages'), 72)
        for path, digest in rows:
            relative = json.loads(path).replace("\\", "/").split("/Scenes/", 1)[1]
            expected = bytes(int(value, 16) for value in digest.split(","))
            self.assertEqual(scenes.SCENES[relative]["Nl"][1], expected.hex())
            self.assertEqual(set(scenes.SCENES[relative]), set(vanilla.LOCALES))
            for locale in vanilla.LOCALES:
                spelling = f"Languages/{locale}/Scenes/{relative}".replace("/", "\\")
                self.assertIn(json.dumps(spelling), staged)
        self.assertIn(b"BCRYPT_SHA256_ALGORITHM", files[routes.ROUTE_UNIT])
        self.assertIn(b"BCRYPT_SHA1_ALGORITHM", files[routes.ROUTE_UNIT])

    @unittest.skipUnless(os.name == "nt", "The native selector uses Windows BCrypt.")
    def test_native_selector_rejects_last_byte_change_on_every_route(self):
        import ctypes
        import _ctypes

        zig = ROOT / ".local/toolchain/ziglang/zig.exe"
        if not zig.is_file():
            self.skipTest("The local Zig compiler is unavailable.")
        files = {path: (ROOT / "legacy/world_settings" / path).read_bytes()
                 for path in (routes.ROUTE_UNIT, routes.ROUTE_HEADER)}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            pins = {}
            paths = []
            for relative, locales in scenes.SCENES.items():
                pins[relative] = {}
                for locale, (size, digest) in locales.items():
                    name = f"Languages/{locale}/Scenes/{relative}".encode("ascii")
                    path = root / name.decode("ascii")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    data = name.ljust(size, b"\0")
                    path.write_bytes(data)
                    block = 3 * 1024 * 1024
                    if len(digest) == 64:
                        pin = hashlib.sha256(data).hexdigest()
                    else:
                        pin = "".join(hashlib.sha1(data[i:i + block]).hexdigest()
                                      for i in range(0, size, block))
                    pins[relative][locale] = (size, pin)
                    paths.append((name, path))
            with patch.dict(routes.SCENES, pins, clear=True):
                routes.stage_endless_routes(files)
            for name, body in files.items():
                (root / Path(name).name).write_bytes(body)
            subprocess.run([str(zig), "cc", "-DWS_ROUTE_TESTING", "-O2", "-shared", "-lbcrypt",
                            "selection.c", "-o", "route.dll"], cwd=root, check=True, timeout=120,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            native = ctypes.WinDLL(str(root / "route.dll"))
            try:
                classify = native.WorldSettingsClassifyDirectSelectionAtRoot
                classify.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_wchar_p]
                classify.restype = ctypes.c_int
                for name, path in paths:
                    self.assertEqual(classify(name, 260, str(root)), 1, name)
                    with path.open("r+b") as stream:
                        stream.seek(-1, 2)
                        stream.write(b"x")
                    self.assertEqual(classify(name, 260, str(root)), -1, name)
            finally:
                _ctypes.FreeLibrary(native._handle)

    def test_all_63_installed_language_sets_select_a_checked_donor(self):
        fixtures = {locale: f"scene-{locale}".encode() for locale in vanilla.LOCALES}
        pins = {k: (len(v), hashlib.sha1(v).hexdigest()) for k, v in fixtures.items()}
        with tempfile.TemporaryDirectory() as folder, patch.dict(scenes.SCENES, {EASY: pins}):
            for n in range(1, 7):
                for subset in itertools.combinations(vanilla.LOCALES, n):
                    game = Path(folder) / "-".join(subset)
                    for locale in reversed(subset):
                        path = game / "Languages" / locale / "Scenes" / EASY
                        path.parent.mkdir(parents=True)
                        path.write_bytes(fixtures[locale])
                    chosen = "Nl" if "Nl" in subset else subset[0]
                    self.assertEqual(scenes.read_scene(game, EASY),
                                     (f"Languages/{chosen}/Scenes/{EASY}", fixtures[chosen]))
                    self.assertEqual(ai.read_donor(game, 0), fixtures[chosen])
            # A preferred verified copy must never hide a broken second pack.
            path = game / "Languages/Eng/Scenes" / EASY
            path.write_bytes(fixtures["Fra"])
            with self.assertRaisesRegex(ValueError, "Languages/Eng"):
                scenes.read_scene(game, EASY)
            path.unlink()
            with self.assertRaisesRegex(ValueError, "Missing stock"):
                scenes.read_scene(game, EASY)

    def test_second_block_is_required_for_large_addon_donor(self):
        part = b"x" * (3 * 1024 * 1024)
        tail = b"last block"
        pin = len(part) + len(tail), hashlib.sha1(part).hexdigest() + hashlib.sha1(tail).hexdigest()
        self.assertTrue(scenes.matches_scene(part + tail, pin))
        self.assertFalse(scenes.matches_scene(part + tail.upper(), pin))
        self.assertFalse(scenes.matches_scene(part + tail + b"x", pin))
        self.assertFalse(scenes.matches_scene(part + tail, (pin[0], pin[1][:40])))

    def test_local_retail_scene_inventory_and_cache(self):
        source = os.environ.get("ANNO1503_TEST_STOCK_GAME")
        game = Path(source) if source else ROOT / ".local/game-copies/World Settings"
        if not (game / "Languages").exists():
            self.skipTest("Local History Edition scene files are unavailable.")
        for relative in scenes.SCENES:
            scenes.read_scene(game, relative)
        for difficulty in range(3):
            ai._verified_donor(ai.read_donor(game, difficulty), difficulty)
        self.assertEqual(cultures.donor_names(game, {1, 2, 4, 128}).keys(), {1, 2, 4, 128})
        cache = game / "Scenes/Scenes.cach"
        if cache.exists():
            stock = cache.read_bytes()
            self.assertTrue(is_stock_catalogue(stock))
            if b"Languages\\Nl\\" in stock:
                for locale in vanilla.LOCALES:
                    if locale == "Nl":
                        continue
                    variant = bytearray(stock)
                    for start in range(0, len(stock), 400):
                        path = stock[start + 40:start + 88].rstrip(b"\0")
                        path = path.replace(b"\\Nl\\", f"\\{locale}\\".encode())
                        variant[start + 40:start + 88] = path.ljust(48, b"\0")
                    self.assertTrue(is_stock_catalogue(bytes(variant)))

    def test_local_retail_donor_variants_match_unmodified_fingerprints_and_gameplay(self):
        source = os.environ.get("ANNO1503_TEST_STOCK_GAME")
        game = Path(source) if source else ROOT / ".local/game-copies/World Settings"
        original = game / "Languages/Nl/Scenes"
        if not (original / EASY).exists():
            self.skipTest("Local Dutch History Edition donor scenes are unavailable.")
        expected_assets, proof = derive_beta_assets(game)
        # These retail files differ only by their fixed-length ALIASNAME.
        # Check each reconstructed fixture against its actual manifest pin.
        aliases = {
            "Eng": (b"Baron", b"Count", b"Prince"),
            "Fra": (b"Baron", b"Comte", b"Prince"),
            "Ita": (b"Barone", b"Conte", b"Principe"),
        }
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder)
            for relative in proof["source_sha256"]:
                if relative.startswith("Scenes/"):
                    destination = copy / relative
                    destination.parent.mkdir(exist_ok=True, parents=True)
                    destination.write_bytes((game / relative).read_bytes())
            for language in ("Ita", "Fra", "Eng"):
                for difficulty, alias in enumerate(aliases[language]):
                    relative = ai._DONORS[difficulty][0]
                    donor = (original / relative).read_bytes()
                    at = donor.index(b"ALIASNAME") + 16
                    variant = donor[:at] + alias.ljust(128, b"\0") + donor[at + 128:]
                    path = copy / "Languages" / language / "Scenes" / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(variant)
                    self.assertEqual(ai.read_donor(copy, difficulty), variant)
                    local = ai._verified_donor(variant, difficulty)
                    stock = ai._verified_donor(donor, difficulty)
                    self.assertEqual(local[1:], stock[1:])
                    self.assertEqual(ai._donor_seats(local[0], {1, 2, 3}),
                                     ai._donor_seats(stock[0], {1, 2, 3}))
                assets, proof = derive_beta_assets(copy)
                self.assertEqual(assets, expected_assets)
                self.assertIn(f"Languages/{language}/Scenes/" + EASY, proof["source_sha256"])
                self.assertEqual(proof["venetian_buildings"], 73)
