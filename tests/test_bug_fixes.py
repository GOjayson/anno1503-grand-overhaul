"""Verify quest and audio transforms, including optional local scene checks."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from anno1503_overhaul import bug_fixes


class KingOfOreTests(unittest.TestCase):
    def test_local_english_and_italian_scenes_match_the_manifest_and_stockpile_rule(self):
        source = os.environ.get('ANNO1503_TEST_STOCK_GAME')
        game = Path(source) if source else ROOT / '.local/game-copies/World Settings'
        scene = game / bug_fixes.KING_OF_ORE_SCENE_PATH
        if not scene.is_file():
            self.skipTest('Local Dutch History Edition King of Ore scene is unavailable.')
        original = scene.read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(), bug_fixes.KING_OF_ORE_SCENE_SHA256)
        # The localized scenario differs only in its title and enclosing chunk sizes.
        # Verify the full retail fingerprint before using it as a parser fixture.
        start = original.index(b'ALIASNAME') + 16
        old_size, = struct.unpack_from('<I', original, start - 4)
        for locale, title in (('Eng', b'The King of Ore\0'), ('Ita', b'Il re dei minerali\0')):
            with self.subTest(locale=locale):
                variant = bytearray(original[:start] + title + original[start + old_size:])
                for offset, size in ((12, len(variant) - 16), (28, len(variant) - 32), (start - 4, len(title))):
                    struct.pack_into('<I', variant, offset, size)
                pin = bug_fixes._KING_OF_ORE_BASELINES[locale]
                self.assertEqual(len(variant), pin.scene_size)
                self.assertEqual(hashlib.sha1(variant, usedforsecurity=False).hexdigest(), pin.scene_sha1)
                bug_fixes._verify_ore_scene(bytes(variant), locale)

    def test_both_objective_rows_are_corrected_and_other_bytes_are_kept(self):
        before = bug_fixes._ORE_OBJECTIVE_BEFORE
        after = (
            b'Zorg dat je binnen de tijdslimiet in elk van je zes startsteden\r\n'
            b'  minstens 170 ton ijzererts op voorraad hebt.'
        )
        head = b'<html>\r\n<a name="single14_300170"></a><p>'
        middle = b'</p>\r\n<a name="single14_300171"></a><p>***HIDE***</p><p>'
        tail = b'</p>\r\n<p>Stad met caf\xe9</p>\r\n</html>\r\n'
        original = head + before + middle + before + tail
        with patch.object(bug_fixes, 'KING_OF_ORE_SHA256', hashlib.sha256(original).hexdigest()):
            self.assertEqual(bug_fixes.fix_king_of_ore(original), head + after + middle + after + tail)
            with self.assertRaises(bug_fixes.BugFixError):
                bug_fixes.fix_king_of_ore(original + b' ')

    def test_correct_fingerprint_without_two_objective_rows_is_refused(self):
        original = bug_fixes._ORE_OBJECTIVE_BEFORE
        with patch.object(bug_fixes, 'KING_OF_ORE_SHA256', hashlib.sha256(original).hexdigest()):
            with self.assertRaises(bug_fixes.BugFixError):
                bug_fixes.fix_king_of_ore(original)


class LocalizedKingOfOreTests(unittest.TestCase):
    fixture_objectives = {
        'Eng': 'Mine 170 tons of ore in each city.',
        'Fra': 'Extrayez 170 tonnes de fer dans chaque ville.',
        'Ger': 'Fördere 170 Tonnen Erz in jeder Stadt.',
        'Ita': 'Estrai 170 tonnellate di ferro in ogni città.',
        'Spa': 'Extrae 170 toneladas de mena en cada ciudad.',
    }
    kernel = b'IF OBJECT "O_CITY1" WARECOUNT "EISENERZ" > 169 THEN { WON("HUMAN"); }'
    scene = (
        b'ANNO\0\0\0\0\0\0\0\0'
        b'QUEST\0\x14\0\x12Singleplayer14.htm\0'
        b'[SCRIPT_KERNEL]\n$ Fixture comment\r\r\n'
        + kernel.replace(b' THEN ', b' THEN\r\r\n')
        + b'\n[SIGNALS]\n'
    )

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.baselines = dict(bug_fixes._KING_OF_ORE_BASELINES)
        for patcher in (
            patch.object(bug_fixes, '_KING_OF_ORE_BASELINES', self.baselines),
            patch.object(bug_fixes, '_ORE_KERNEL_SHA256', hashlib.sha256(self.kernel).hexdigest()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def write_fixture(self, locale, quest, scene=None):
        scene = self.scene if scene is None else scene
        directory = self.root / 'Languages' / locale / 'Scenes' / '0200Single'
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'Single_14.sze').write_bytes(scene)
        (directory / 'Singleplayer14.htm').write_bytes(quest)
        self.baselines[locale] = replace(
            self.baselines[locale],
            quest_size=len(quest), quest_sha1=hashlib.sha1(quest, usedforsecurity=False).hexdigest(),
            scene_size=len(scene), scene_sha1=hashlib.sha1(scene, usedforsecurity=False).hexdigest(),
        )

    def fixture_quest(self, locale, *, encoding='cp1252'):
        original = self.fixture_objectives[locale].encode(encoding)
        return (
            b'<html><meta charset="' + encoding.encode() + b'"><table>\r\n'
            b'<tr><td><p><a name="single14_300170">#300170*</a></p></td>\r\n'
            b'<td><p><![if !vml]><img src="image001.gif"><![endif]>' + original
            + b'</p></td></tr>\r\n'
            b'<tr><td><p><a name="SINGLE14_300171">#300171*</a></p>'
            b'<p>***HIDE***</p></td><td><p><span>' + original
            + b'</span></p></td></tr>\r\n'
            b'<tr><td>Non-objective text</td><td><p>' + original
            + b'</p></td></tr>\r\n</table></html>\r\n'
        )

    def test_all_installed_locales_are_patched_in_order_and_only_two_spans_change(self):
        for locale in reversed(tuple(self.fixture_objectives)):
            self.write_fixture(locale, self.fixture_quest(locale))
        assets = bug_fixes.king_of_ore_assets(self.root)
        self.assertEqual(tuple(asset.locale for asset in assets), ('Eng', 'Fra', 'Ger', 'Ita', 'Spa'))
        for asset in assets:
            with self.subTest(locale=asset.locale):
                objective = self.fixture_objectives[asset.locale].encode('cp1252')
                replacement = self.baselines[asset.locale].objective.encode('cp1252')
                self.assertEqual(asset.after, asset.before.replace(objective, replacement, 2))
                self.assertEqual(asset.before, (self.root / asset.quest_path).read_bytes())
                self.assertEqual(asset.scene_sha256, hashlib.sha256(self.scene).hexdigest())

    def test_exact_locale_selection_ignores_unrelated_partial_locale(self):
        self.write_fixture('Ger', self.fixture_quest('Ger', encoding='utf-8'))
        self.write_fixture('Eng', self.fixture_quest('Eng'))
        (self.root / 'Languages/Eng/Scenes/0200Single/Single_14.sze').unlink()
        asset, = bug_fixes.king_of_ore_assets(self.root, locales=('Ger',))
        self.assertIn('Startstädte'.encode(), asset.after)
        with self.assertRaisesRegex(bug_fixes.BugFixError, 'required for Eng'):
            bug_fixes.king_of_ore_assets(self.root)

    def test_marker_and_link_can_be_in_different_cells_and_keep_all_formatting(self):
        for locale, text in self.fixture_objectives.items():
            with self.subTest(locale=locale):
                original = text.encode('cp1252')
                corrected = self.baselines[locale].objective.encode('cp1252')
                rows = [
                    b'<tr><td>#' + key + b'</td><td><p><img src="icon.gif">'
                    b'<a name="single14_' + key + b'">' + original + b'</a></p>' +
                    (b'<p>***HIDE***</p>' if key == b'300171' else b'') + b'</td></tr>'
                    for key in (b'300170', b'300171')
                ]
                body = b''.join(rows)
                other = b'<tr><td><a name="auftragsingle_301014">' + original + b'</a></td></tr>'
                self.write_fixture(locale, other + body + other)
                asset, = bug_fixes.king_of_ore_assets(self.root, locales=(locale,))
                self.assertEqual(asset.after, other + body.replace(original, corrected) + other)

    def test_inline_quest_controls_and_split_text_keep_their_tags_and_ids(self):
        template = (b'<tr><td><a name=single14_300170>#300170*</a>OBJECTIVE</td></tr>'
                    b'<tr><td><a name="single14_300171">#300171*</a>***HIDE***OBJECTIVE</td></tr>')
        quest = template.replace(b'OBJECTIVE', b'Mine <b>170</b> tons of iron ore.')
        self.write_fixture('Eng', quest)
        edit, = bug_fixes.king_of_ore_assets(self.root)
        corrected = self.baselines['Eng'].objective.encode()
        self.assertEqual(edit.after, template.replace(b'OBJECTIVE', corrected.replace(b'170', b'<b>170</b>')))

    def test_ambiguous_objectives_and_incorrect_quantities_are_refused(self):
        quest = self.fixture_quest('Eng')
        original = self.fixture_objectives['Eng'].encode()
        for malformed in (
            quest.replace(original, original + b'</p><p>' + original, 1),
            quest.replace(b'single14_300170', b'single14_300171'),
            quest.replace(original, original.replace(b'170', b'1170'), 1),
            quest.replace(original, b'Bring 170 tons of timber before noon.', 1),
        ):
            with self.subTest(malformed=malformed):
                self.write_fixture('Eng', malformed)
                with self.assertRaises(bug_fixes.BugFixError):
                    bug_fixes.king_of_ore_assets(self.root)

    def test_translated_line_wrap_preserves_existing_crlf_and_indent(self):
        quest = self.fixture_quest('Fra').replace(b'dans chaque ville.', b'\r\n  dans chaque ville.', 2)
        self.write_fixture('Fra', quest)
        asset, = bug_fixes.king_of_ore_assets(self.root)
        self.assertEqual(asset.after.count(b'\r\n'), asset.before.count(b'\r\n'))
        self.assertEqual(asset.after.count(b'\r\n  '), 2)

    def test_refuses_modified_quest_and_even_a_pinned_wrong_scene_rule(self):
        quest = self.fixture_quest('Eng')
        self.write_fixture('Eng', quest)
        (self.root / 'Languages/Eng/Scenes/0200Single/Singleplayer14.htm').write_bytes(
            quest.replace(b'Mine', b'Sell', 1),
        )
        with self.assertRaisesRegex(bug_fixes.BugFixError, 'reviewed Ubisoft installation'):
            bug_fixes.king_of_ore_assets(self.root)
        self.write_fixture('Eng', quest, scene=self.scene.replace(b'169', b'170'))
        with self.assertRaisesRegex(bug_fixes.BugFixError, 'reviewed stockpile rule'):
            bug_fixes.king_of_ore_assets(self.root)

    def test_refuses_even_a_pinned_quest_missing_one_objective(self):
        quest = self.fixture_quest('Eng').replace(b'SINGLE14_300171', b'SINGLE14_300172')
        self.write_fixture('Eng', quest)
        with self.assertRaisesRegex(bug_fixes.BugFixError, 'both King of Ore objectives'):
            bug_fixes.king_of_ore_assets(self.root)


class LivestockSampleTests(unittest.TestCase):
    def test_gain_preserves_sample_layout_and_header(self):
        sample = bug_fixes.LIVESTOCK_SAMPLE_PATHS[0]
        header = b'H' * 4096
        original = header + struct.pack('<5h', -32768, -1000, 0, 1000, 32767)
        digest = hashlib.sha256(original).hexdigest()
        with patch.dict(bug_fixes._LIVESTOCK_SAMPLE_SHA256, {sample: digest}, clear=True):
            result = bug_fixes.quieter_livestock_sample(sample, original)
            self.assertEqual(result[:4096], header)
            self.assertEqual(struct.unpack('<5h', result[4096:]), (-10362, -316, 0, 316, 10362))
            with self.assertRaises(bug_fixes.BugFixError):
                bug_fixes.quieter_livestock_sample(sample, result)
            with self.assertRaises(bug_fixes.BugFixError):
                bug_fixes.quieter_livestock_sample(sample.replace('/Nl/', '/Eng/'), original)
