"""Managed captain profiles and the singleplayer / multiplayer boundary."""
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul import __main__, alcohol, alcohol_culture_art, installer, navy, navy_install, profile
from anno1503_overhaul import multiplayer_menu_entry as menu, multiplayer_recipe as recipe
from anno1503_overhaul import navy_layers, unified_world, vanilla
from anno1503_overhaul.culture_buildings import reviewed


def selected(**options):
    value = profile.default_profile()
    value['features'].update(world_settings=False, navy_overhaul=True)
    value['features'].update(options)
    return installer._selection(value)


def installation(**options):
    value = selected(**options)
    mode = installer._install_mode(value['features'])
    result = dict(status='installed', profile=value, launch_mode=mode, navy_version=navy.VERSION)
    if mode != 'navy':
        result['multiplayer'] = dict(unified_world=mode == 'unified')
    return result


class NavySetup(unittest.TestCase):
    def test_existing_profiles_do_not_acquire_captains(self):
        value = profile.default_profile()
        del value['features']['navy_overhaul']
        old = installer._selection(value)
        self.assertFalse(old['features']['navy_overhaul'])
        self.assertEqual(installer._install_mode(old['features']), 'singleplayer')

    def test_all_sixty_four_selections_have_exact_module_sets(self):
        hosts = set()
        keys = ('food_overhaul', 'bug_fixes', 'world_settings', 'culture_buildings',
                'ingame_help', 'lan_multiplayer')
        for states in product((False, True), repeat=len(keys)):
            with self.subTest(states=states):
                record = installation(**dict(zip(keys, states)))
                flags = record['profile']['features']
                food, guard, world, culture, help_on, lan = states
                self.assertEqual([flags[k] for k in keys], list(states))
                self.assertEqual(installer.installed_launch_kind(record),
                                 ('unified' if world else 'multiplayer') if lan else 'navy')
                pins = navy_install.expected_host(flags)
                self.assertEqual(set(pins), recipe._GAME_MODULES | {navy.LIBRARY}
                                 | ({recipe.ADAPTER_NAME} if lan else set()))
                self.assertEqual(pins[navy.LIBRARY], navy.managed_pin(lan))
                navy_install.verify_host(pins, flags, alcohol=food, version=alcohol.VERSION if food else None)
                if world:
                    runtime = navy_install._world_files(flags)[unified_world.WORLD_RUNTIME]
                    self.assertRegex(runtime, r'^[0-9a-f]{64}$')
                    if lan:
                        self.assertEqual(runtime, unified_world.runtime_pin(
                            food, guard, culture, alcohol=food, navy=True))
                        self.assertEqual(pins[recipe.ADAPTER_NAME], navy_install._ADAPTERS[runtime])
                else:
                    runtime = None
                hosts.add((tuple(sorted(pins.items())), runtime))
        # Help and standalone asset fixes leave the executable gameplay profile intact.
        self.assertEqual(len(hosts), 24)

    def test_stale_versions_modes_and_removed_flags_do_not_launch(self):
        for opts in ({}, dict(lan_multiplayer=True), dict(lan_multiplayer=True, world_settings=True)):
            record = installation(**opts)
            self.assertIsNone(installer.installed_launch_kind(dict(record, navy_version='stale')))
            self.assertIsNone(installer.installed_launch_kind(dict(record, launch_mode='singleplayer')))
            record['profile']['features']['navy_overhaul'] = False
            self.assertIsNone(installer.installed_launch_kind(record))

    def test_ui_inventory_for_every_language_pack_combination_and_menu(self):
        culture = reviewed.file_policy(False)
        # Empty files stand in for the inventory only. All fingerprints come
        # from reviewed inputs, independent of the test folder's contents.
        for states in product((False, True), repeat=len(vanilla.LOCALES)):
            locales = {key for key, on in zip(vanilla.LOCALES, states) if on}
            if not locales:
                continue
            with self.subTest(locales=locales), TemporaryDirectory() as name:
                root = Path(name)
                expected = {key for key in vanilla.VANILLA_UI_HASHES
                            if key.startswith('ToolGfx/') or key.split('/')[1] in locales}
                for key in expected:
                    path = root / key
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                found = navy.navy_atlas.names(root)
                self.assertCountEqual(found, expected)
                self.assertEqual(len(found), 4 + 2 * len(locales))
                for key in found:
                    template = ('Languages/Nl/ToolGfx/' + Path(key).name
                                if key.startswith('Languages/') else key)
                    for before in (vanilla.VANILLA_UI_HASHES[key], culture[template]['after_sha256'],
                                   alcohol._RESOURCES[template], alcohol_culture_art.OUTPUT_SHA256[template]):
                        for lan in (False, True):
                            policy = navy_install.composed_policy(
                                key, dict(after_sha256=before), dict(lan_multiplayer=lan))
                            self.assertEqual((policy['after_sha256'], policy['after_size']),
                                             navy_layers.output_pin(template, before))

    def test_host_parts_cannot_be_substituted_between_profiles(self):
        flags = selected(world_settings=True, lan_multiplayer=True, food_overhaul=True,
                         culture_buildings=True, bug_fixes=True)['features']
        pins = navy_install.expected_host(flags)
        for name in pins:
            with self.subTest(name=name), self.assertRaises(ValueError):
                navy_install.verify_host({**pins, name: '0' * 64}, flags, alcohol=True)
        for key in ('food_overhaul', 'culture_buildings', 'bug_fixes', 'lan_multiplayer', 'world_settings'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                navy_install.verify_host(pins, {**flags, key: False}, alcohol=True)
        with self.assertRaises(ValueError):
            navy_install.verify_host(pins, flags, alcohol=True, version=alcohol.PREVIOUS_VERSION)

    def test_navy_alone_does_not_require_food_or_world(self):
        choice = selected()
        self.assertEqual([name for name, on in choice['features'].items() if on], ['navy_overhaul'])
        with self.assertRaisesRegex(installer.InstallerError, 'Navy'):
            installer.check_install(Path('source'), Path('copy'), choice, baseline_dir=Path('old'))

    def test_command_line_selection_reaches_preflight_and_install(self):
        for command, method in [('check-install', 'check_install'), ('install', 'install')]:
            with patch.object(installer, method, return_value={}) as run, redirect_stdout(StringIO()):
                self.assertEqual(__main__.main([command, '--source', 'source', '--copy', 'copy', '--navy']), 0)
                self.assertTrue(run.call_args.args[2]['features']['navy_overhaul'])

    def test_solo_world_shortcut_dispatches_to_navy_launcher(self):
        with TemporaryDirectory() as name:
            root = Path(name).resolve()
            record = installation(world_settings=True)
            with patch.object(installer, 'require_game_closed'), \
                    patch.object(installer, '_read_install', return_value=record), \
                    patch.object(installer, 'read_copy_marker', return_value={'phase': 'installed'}), \
                    patch.object(installer, '_verify_journal', return_value={}), \
                    patch.object(navy_install, 'launch', return_value=123) as launch:
                self.assertEqual(installer.launch_world_settings(root), 123)
                launch.assert_called_once_with(root, record, progress=None)

    def test_worker_profile_preserves_legacy_selections_and_requires_explicit_navy(self):
        with TemporaryDirectory() as name:
            root = Path(name).resolve()
            path = root / menu.MANAGED_CONFIG
            path.parent.mkdir()
            flags = {k: k == 'lan_multiplayer' for k in menu._FEATURES}
            data = dict(schema=1, features=flags, world_pin=None, faction_ai_pins=None,
                        pins={'AnnoDisplay.dll': '1' * 64}, **{k: False for k in menu._WORLD_OPTIONS})
            path.write_text(json.dumps(data))
            self.assertEqual(menu._managed_config(root)[0]['config_features'], flags)
            flags['navy_overhaul'] = True
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'Navy'):
                menu._managed_config(root)
            expected = navy_install.expected_host(flags)
            data['pins'].update({k: expected[k] for k in (navy.LIBRARY, 'View.dll')})
            path.write_text(json.dumps(data))
            self.assertEqual(menu._managed_config(root)[0]['config_features'], flags)
            for invalid in (False, 1, None):
                flags['navy_overhaul'] = invalid
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    menu._managed_config(root)
