"""Verify single-player runtime selection without opening a game or a process."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from anno1503_overhaul import navy_install, unified_launch, world_options_snapshot as layout
from anno1503_overhaul.unified_world import WORLD_RUNTIME


class NavySoloCompatibility(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'The native preview reader uses Win32')
    def test_solo_reader_default_matches_living_world(self):
        # Exercise the actual reader before the old-version overrides below.
        tx = unified_launch._transaction(geography=True)
        self.assertEqual(tx['SNAPSHOT_SIZE'], layout.LIVING_SNAPSHOT_SIZE)
        self.assertIs(tx['decode_preview_snapshot'], layout.decode)

    flags = dict(lan_multiplayer=False, food_overhaul=True, bug_fixes=False,
                 culture_buildings=False, navy_overhaul=True, world_settings=True)
    retained = (
        '48f60d24b38cb533ae5d858eacb5f9305f671f3c30a63adbccad75c1ae0fd493',
        '313ee56110d82a0ade8f17fb7d9c9135232ea0eb1b0a7f5fa17edbfe583fc857',
        'a1f3df28c5ddad6263456bcfe11c7c8400cdf68f4a6feca6ff312ed6c42cbeb5',
    )
    first_v9 = '8978bce938605ca610f66bb8b827925c5c3676855e9f2fe70d458dd25c1599ac'

    @patch.object(navy_install, '_runtime_pin', return_value='a' * 64)
    def test_retained_food_runtime_requires_its_exact_original_profile(self, _pin):
        current = navy_install._world_files(self.flags)
        self.assertEqual(current[WORLD_RUNTIME], 'a' * 64)
        for previous in (*self.retained, self.first_v9):
            self.assertEqual(navy_install._world_files(self.flags, installed_pin=previous),
                             {**current, WORLD_RUNTIME: previous})
            for key in ('food_overhaul', 'bug_fixes', 'culture_buildings', 'world_settings', 'navy_overhaul'):
                with self.subTest(key=key, digest=previous), self.assertRaises(ValueError):
                    navy_install._world_files({**self.flags, key: not self.flags[key]}, installed_pin=previous)
        with self.assertRaises(ValueError):
            navy_install._world_files(self.flags, installed_pin='e' * 64)

    @patch.object(navy_install, '_runtime_pin', return_value='a' * 64)
    def test_retained_reader_size_follows_the_runtime_generation(self, _pin):
        def fake_transaction(*, geography):
            self.assertTrue(geography)
            return dict(SNAPSHOT_SIZE=layout.LIVING_SNAPSHOT_SIZE, REQUIRED_NATIVE=set(),
                        exported_rvas=lambda: None)

        for digest, expected in ((navy_install._V7_SOLO[True, False][0], layout.GEO_SNAPSHOT_SIZE),
                                 *((pin, layout.ECON_SNAPSHOT_SIZE) for pin in self.retained),
                                 (self.first_v9, layout.LIVING_SNAPSHOT_SIZE),
                                 ('a' * 64, layout.LIVING_SNAPSHOT_SIZE)):
            with (
                self.subTest(digest=digest),
                patch.object(navy_install, 'safe_child', side_effect=lambda root, name, **_: root / name),
                patch.object(navy_install, 'file_sha', return_value=digest),
                patch.object(unified_launch, '_transaction', side_effect=fake_transaction),
                patch.object(unified_launch, '_bind_transaction', side_effect=lambda tx, data: (tx, data)),
            ):
                tx, inputs = navy_install.prepare_activation(Path('test-copy'), self.flags, {})
                self.assertEqual(tx['SNAPSHOT_SIZE'], expected)
                self.assertEqual(inputs['runtime_sha256'], digest)
