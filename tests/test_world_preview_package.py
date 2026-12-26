"""Verify the standalone preview reader shipped with each solo profile."""

import struct
import unittest

from test_world_options_snapshot import fixture
from anno1503_overhaul import alcohol, world_options_snapshot as snapshot
from anno1503_overhaul.world_preview_package import current_food_preview, stage_preview_reader


class PreviewPackageTests(unittest.TestCase):
    def test_select_food_reader_by_runtime_generation(self):
        self.assertFalse(current_food_preview(False, None))
        self.assertFalse(current_food_preview(True, alcohol.PREVIOUS_VERSION))
        self.assertTrue(current_food_preview(True, alcohol.VERSION))
        self.assertTrue(current_food_preview(True, None))

    def test_frozen_and_current_flat_activation_scripts(self):
        legacy = fixture()
        current = bytearray(legacy)
        options = {name: 128 if name.startswith(('emptyMax', 'emptySizeMax', 'volcanoMax')) else 0
                   for name in snapshot.GEO_FIELDS}
        options.update(captainLevel=10, pin0_flags=3, pin0_rotation=1)
        current[384:384] = struct.pack(f'<{len(options)}i', *options.values())
        struct.pack_into('<I', current, 0, len(current))
        struct.pack_into('<I', current, 16, 3200)
        struct.pack_into('<I', current, 16 + 3200 + 40, 1)
        for geography, size, capacity in ((False, 368, 6016), (True, 3200, 8848)):
            files, namespace = {}, {}
            metadata = stage_preview_reader(files, geography=geography)
            self.assertEqual(metadata, dict(settings_size=size, preview_size=capacity))
            code = files['world/activation/preview_snapshot.py']
            exec(compile(code, 'preview_snapshot.py', 'exec'), namespace)
            self.assertEqual(namespace['SNAPSHOT_SIZE'], capacity)
            self.assertEqual(namespace['decode'](legacy)['seed'], 0xffffffff)
            if geography:
                view = namespace['decode'](current)
                self.assertEqual(view['settings']['captainLevel'], 10)
                self.assertEqual(view['islands'][0]['rotation'], 1)
            else:
                with self.assertRaises(ValueError):
                    namespace['decode'](current)
