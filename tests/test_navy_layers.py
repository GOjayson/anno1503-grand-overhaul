"""Navy over independently verified Food, Culture and LAN layers. No launch."""
from hashlib import sha256
from pathlib import Path
import os
import struct
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from anno1503_overhaul import (
    alcohol, alcohol_culture_art, alcohol_culture_native, food_artwork, food_world_runtime, navy, navy_atlas,
    navy_layers as layers, navy_native, vanilla,
)
from anno1503_overhaul.culture_buildings import reviewed
from anno1503_overhaul.world_runtime_build import PE, STOCK_SHA256


def crowded_host():
    """Synthetic image with only one free slot and three debug pointers."""
    image = bytearray(1024 + 11 * 512)
    image[0:2] = b'MZ'
    struct.pack_into('<I', image, 60, 280)
    struct.pack_into('<4sHH', image, 280, b'PE\0\0', 0x8664, 11)
    struct.pack_into('<H', image, 300, 240)
    struct.pack_into('<H', image, 304, 0x20b)
    struct.pack_into('<II', image, 304+56, 12 * 4096, 1024)
    struct.pack_into('<I', image, 304+108, 16)
    struct.pack_into('<II', image, 304+112+6*8, 4096, 84)
    for i in range(11):
        struct.pack_into('<8sIIII12xI', image, 544 + 40*i,
                         b'.stub', 512, (i+1)*4096, 512, 1024 + 512*i, 0x40000040)
    for i in range(3):
        struct.pack_into('<III', image, 1024+28*i+16, 1, 8192+i, 1536+i)
    image[1536:1539] = b'abc'
    return bytes(image)


class NavyLayers(unittest.TestCase):
    def test_expansion_preserves_mapped_sections_and_fixes_debug_offsets(self):
        before = PE(crowded_host())
        after = navy_native._expand_headers(before)
        self.assertEqual(after.header_size, 1536)
        self.assertEqual(after.bytes(984, 80), bytes(80))
        self.assertEqual(after.image_size, before.image_size)
        self.assertEqual(after.read(8192, 3), b'abc')
        for i in range(3):
            size, rva, raw = after.unpack('<III', after.offset(4096, 84)+28*i+16)
            self.assertEqual(after.read(rva, size), after.bytes(raw, size))
            self.assertEqual(raw, 2048+i)
        self.assertIs(navy_native._expand_headers(after), after)

    def test_expansion_rejects_bad_debug_offsets_and_coff_symbols(self):
        for at in (1024+24, 280+12):
            with self.subTest(offset=at):
                image = bytearray(crowded_host())
                image[at] ^= 1
                with self.assertRaisesRegex(ValueError, 'combined Navy'):
                    navy_native._expand_headers(PE(bytes(image)))

    def test_original_and_current_food_hosts_have_exact_derivatives(self):
        for name in navy_native.IMPORTS:
            digest, _ = layers.output_pin(name, STOCK_SHA256[name])
            self.assertEqual(digest, navy.EXPECTED[name])
        for culture in (False, True):
            for guard in (False, True):
                host = food_world_runtime.expected_native_hashes(
                    city_statistics_guard=guard, alcohol=True, culture_buildings=culture)
                for name in navy_native.IMPORTS:
                    digest, size = layers.output_pin(name, host[name])
                    self.assertEqual(len(bytes.fromhex(digest)), 32)
                    self.assertEqual(size % 512, 0)
                    with self.assertRaises(ValueError):
                        layers.output_pin(name, digest)
        with self.assertRaises(ValueError):
            layers.output_pin('View.dll', alcohol.PREVIOUS_VIEW_PINS[0])
        with self.assertRaises(ValueError):
            layers.output_pin('AnnoWelt.dll', alcohol.PREVIOUS_WELT_PINS[0])

    def test_unrecognized_inputs_never_reach_the_linker(self):
        with patch.object(navy_native, '_transform_reviewed') as transform:
            for name in ('Anno1503.exe', *navy_native.IMPORTS):
                with self.assertRaises(ValueError):
                    layers.compose(name, b'MZ' + bytes(1024))
            transform.assert_not_called()

    def test_expanded_culture_menus_use_matching_navy_profiles(self):
        # Atlas composition chooses the same profile position for every pair.
        # A previous View or atlas must not slip through alongside new menus.
        stock = reviewed.file_policy(False)
        drinks = {**alcohol_culture_art.OUTPUT_SHA256, **alcohol_culture_native.OUTPUT_SHA256}
        for name in ('View.dll', *[key for key in stock if key.endswith(('.inc', '.tex'))]):
            with self.subTest(name=name):
                rows = layers._rows(name)
                self.assertEqual(len(rows), 4)
                self.assertEqual(rows[1][0], stock[name]['after_sha256'])
                self.assertEqual(rows[3][0], drinks[name])
                self.assertEqual(len({before for before, _, _ in rows}), 4)
                self.assertEqual(len({after for _, after, _ in rows}), 4)
        for previous in ('1f8bc342de6aaba2bc88d3e59a5925b515926d97ee162bcfddbb60f85c888367',
                         '6cf330f2e9867d679e476058935b03098ab3d03b838226fdbc0861281f421e3b'):
            with self.assertRaisesRegex(ValueError, 'Unreviewed Navy input'):
                layers.output_pin('View.dll', previous)

    def test_six_locales_share_only_the_reviewed_template(self):
        culture = reviewed.file_policy(False)
        for name, stock in vanilla.VANILLA_UI_HASHES.items():
            template = 'Languages/Nl/ToolGfx/' + Path(name).name if name.startswith('Languages/') else name
            for pin in (stock, culture[template]['after_sha256'], alcohol._RESOURCES[template],
                        alcohol_culture_art.OUTPUT_SHA256[template]):
                self.assertEqual(layers.output_pin(name, pin), layers.output_pin(template, pin))
            with self.assertRaises(ValueError):
                layers.output_pin('../' + name, stock)

    def test_derived_output_is_independently_checked(self):
        before = b'example'
        rows = ((sha256(before).hexdigest(), '0' * 64, 5),)
        with patch.dict(layers._IMAGES, {'View.dll': rows}), \
                patch.object(navy_native, '_transform_reviewed', return_value=b'wrong'):
            with self.assertRaisesRegex(ValueError, 'output'):
                layers.compose('View.dll', before)

    @unittest.skipUnless(os.environ.get('ANNO_TEST_NAVY_HOSTS'),
                         'Optional staged HE hosts under sp000..sp111 and mp000..mp111')
    def test_all_staged_hosts_keep_prior_imports_and_function_tables(self):
        import pefile
        folder = Path(os.environ['ANNO_TEST_NAVY_HOSTS'])
        seen = set()
        for mode in ('sp', 'mp'):
            for profile in ('000', '001', '100', '101', '110', '111'):
                for name in navy_native.IMPORTS:
                    with self.subTest(mode=mode, profile=profile, module=name):
                        data = (folder/(mode+profile)/name).read_bytes()
                        key = name, sha256(data).hexdigest()
                        if key in seen:
                            continue
                        seen.add(key)
                        result = layers.compose(name, data)
                        self.assertEqual(PE(result).function_table(), PE(data).function_table())
                        with pefile.PE(data=data) as old, pefile.PE(data=result) as new:
                            def imports(pe):
                                return [(row.dll, [(x.address, x.name, x.ordinal) for x in row.imports])
                                        for row in pe.DIRECTORY_ENTRY_IMPORT]
                            self.assertEqual(imports(old), imports(new)[:-1])
                            group = new.DIRECTORY_ENTRY_IMPORT[-1]
                            self.assertEqual(group.dll.decode(), navy_native.LIBRARY)
                            self.assertEqual(tuple(x.name.decode() for x in group.imports),
                                             navy_native.IMPORTS[name])
                            self.assertEqual(new.OPTIONAL_HEADER.CheckSum, new.generate_checksum())
                            for section in new.sections:
                                flags = section.Characteristics
                                self.assertNotEqual(flags & 0xA0000000, 0xA0000000)
                        with self.assertRaises(ValueError):
                            layers.compose(name, result)
        self.assertEqual(len(seen), 12)

    @unittest.skipUnless(os.environ.get('ANNO_TEST_NAVY_SHEETS'),
                         'Optional verified stock, cult, food and all UI input folders')
    def test_captain_frames_follow_each_existing_ui(self):
        parent = Path(os.environ['ANNO_TEST_NAVY_SHEETS'])
        for profile in ('stock', 'cult', 'food', 'all'):
            folder = parent/profile
            result = layers.atlases(folder, lambda n: (folder/n).read_bytes())
            self.assertEqual(set(result), set(navy_atlas.names(folder)))
            for name, data in result.items():
                with self.subTest(profile=profile, name=name):
                    original = (folder/name).read_bytes()
                    if name.endswith('.inc'):
                        self.assertEqual(food_artwork._access(data)[:-1], food_artwork._access(original))
                        self.assertEqual(food_artwork._access(data)[-1][0], 'NAVY_CAPTAIN')
                    else:
                        self.assertEqual(data[16:len(original)], original[16:])
        with self.assertRaisesRegex(ValueError, 'atlas inputs'):
            layers.atlases(parent/'food', lambda n: (
                parent/('food' if n.endswith('.inc') else 'all')/n).read_bytes())
