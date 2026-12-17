"""Verify the scenario name in the inspected native cache layout."""

from hashlib import sha256
from struct import pack
import unittest
from unittest.mock import patch

from anno1503_overhaul import world_settings_multiplayer_catalogue as catalogue


def cache_entry(kind, path, filename, alias, *, seats=(1, 1), guid=bytes(16)):
    metadata = bytes((kind, 0, *seats)) + bytes(4) + guid
    return (
        pack("<12sI", b"ENTRY", 384)
        + metadata
        + path.ljust(48, b"\0")
        + filename.ljust(48, b"\0")
        + alias.ljust(260, b"\0")
        + b"\0\0\x01\0"
    )


def fixture():
    single_player = [
        cache_entry((0, 2, 4, 8)[index % 4], b"Languages\\Nl\\Scenes\\", f"Test{index}.sze".encode(), b"Test")
        for index in range(50)
    ]
    multiplayer_path = b"Scenes\\0500MultiEndlos\\"
    alternate_multiplayer = [
        cache_entry(3, multiplayer_path, b"Multi01_04.sze", b"Classic", seats=(2, 4)),
        cache_entry(5, multiplayer_path, b"LastWager.sze", b"Last Wager", seats=(2, 2)),
        cache_entry(5, multiplayer_path, b"MoralHighGround.sze", b"Moral High Ground", seats=(3, 4)),
        cache_entry(5, b"Scenes\\0700Multi\\", b"Multi001.sze", b"Imperial Legacy", seats=(4, 4)),
    ]
    new_earth = cache_entry(
        5, multiplayer_path, b"NewEarth.sze", b"Nieuwe aarde (2-4)",
        seats=(2, 4), guid=bytes.fromhex("8c93300df2fe494880c43080ca511525"),
    )
    entries = single_player[:13] + alternate_multiplayer + [new_earth] + single_player[13:]
    return b"".join(entries), entries, new_earth


class GeneratedWorldCatalogueTests(unittest.TestCase):
    def test_changes_only_the_new_earth_name(self):
        stock, original_entries, new_earth = fixture()
        with patch.object(catalogue, "STOCK_SCENE_CACHE_SHA256", sha256(stock).hexdigest()):
            result = catalogue.derive_generated_world_catalogue(stock)
        entries = [result[index:index + 400] for index in range(0, len(result), 400)]
        generated = entries[17]
        self.assertEqual(len(entries), 55)
        self.assertEqual(entries[:17] + entries[18:], original_entries[:17] + original_entries[18:])
        self.assertEqual(generated[:136], new_earth[:136])
        self.assertEqual(generated[136:396], b"Custom world (2-4)".ljust(260, b"\0"))
        self.assertEqual(generated[396:], new_earth[396:])

    def test_rejects_an_unreviewed_cache(self):
        stock, _, _ = fixture()
        with self.assertRaisesRegex(ValueError, "reviewed History Edition"):
            catalogue.derive_generated_world_catalogue(stock)

    def test_labels_and_locale_paths_vary_but_index_and_scene_records_must_match(self):
        _, entries, _ = fixture()
        index = sha256(b"".join(row[:136] + row[396:] for row in entries)).hexdigest()
        with patch.object(catalogue, "_STOCK_INDEX_SHA256", index):
            for locale in ("Eng", "Fra", "Ger", "Ita", "Spa"):
                localized = []
                for row in entries:
                    folder = row[40:88].rstrip(b"\0").replace(b"\\Nl\\", f"\\{locale}\\".encode())
                    label = f"{locale} label".encode()
                    localized.append(row[:40] + folder.ljust(48, b"\0") + row[88:136]
                                     + label.ljust(260, b"\0") + row[396:])
                stock = b"".join(localized)
                self.assertTrue(catalogue.is_stock_catalogue(stock))
                result = catalogue.derive_generated_world_catalogue(stock)
                self.assertEqual(result[:17 * 400 + 136], stock[:17 * 400 + 136])
                self.assertEqual(result[18 * 400:], stock[18 * 400:])
                self.assertIn(b"Custom world (2-4)", result)
                for unexpected in (
                    stock.replace(f"\\{locale}\\".encode(), b"\\Bad\\"),
                    stock.replace(b"NewEarth.sze", b"BadEarth.sze"),
                    stock.replace(b"Test1.sze", b"Test2.sze"),
                    stock.replace(catalogue._NEW_EARTH_GUID, bytes(16)),
                    result,
                    result.replace(b"Custom world (2-4)\0\0", b"Custom world (2-4)\0x"),
                ):
                    self.assertFalse(catalogue.is_stock_catalogue(unexpected))

    def test_rejects_a_changed_new_earth_identity_even_if_repinning(self):
        stock, _, new_earth = fixture()
        changed = stock.replace(new_earth, new_earth[:24] + bytes(16) + new_earth[40:])
        self.assertNotEqual(changed, stock)
        with patch.object(catalogue, "STOCK_SCENE_CACHE_SHA256", sha256(changed).hexdigest()):
            with self.assertRaisesRegex(ValueError, "New Earth scenario cache identity"):
                catalogue.derive_generated_world_catalogue(changed)
