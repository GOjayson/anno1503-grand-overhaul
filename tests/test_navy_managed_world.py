"""Navy on the managed World Settings host, including the shared LAN menu."""
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from anno1503_overhaul import alcohol, navy_world, unified_world
from anno1503_overhaul.world_options import PRIVATE, authored
from anno1503_overhaul.world_runtime_build import RuntimeBuildError
import test_world_settings_multiplayer_visibility as multiplayer


class ManagedNavyWorldTests(unittest.TestCase):
    def test_each_native_host_has_its_own_runtime(self):
        reviewed = set()
        for lan, food, guard, culture in product((False, True), repeat=4):
            with self.subTest(lan=lan, food=food, guard=guard, culture=culture):
                pin = navy_world.runtime_pin(food, guard, culture, multiplayer=lan)
                self.assertRegex(pin, '^[a-f0-9]{64}$')
                if lan:
                    self.assertEqual(pin, unified_world.runtime_pin(food, guard, culture, alcohol=food, navy=True))
                self.assertNotEqual(pin, unified_world.runtime_pin(food, guard, culture, alcohol=food))
                if not food and guard:
                    self.assertEqual(pin, navy_world.runtime_pin(food, False, culture, multiplayer=lan))
                else:
                    self.assertNotIn(pin, reviewed)
                    reviewed.add(pin)
        self.assertEqual(len(reviewed), 12)
        self.assertEqual(navy_world.runtime_pin(False, False, False), navy_world.RUNTIME_SHA256)
        with self.assertRaises(RuntimeBuildError):
            navy_world.runtime_pin(False, False, 1)
        with self.assertRaises(ValueError):
            unified_world.runtime_pin(True, False, False, navy=True)
        with self.assertRaises(ValueError):
            unified_world.runtime_pin(True, False, False, alcohol=True, navy=True,
                                      version=alcohol.PREVIOUS_VERSION)

    def test_missing_host_legacy_food_and_crossed_menu_modes_cannot_compile(self):
        for args in (
            dict(_navy_overhaul=True),
            dict(_navy_overhaul=True, _public_inputs={}),
            dict(_navy_overhaul=True, _public_inputs={'navy_images': {}}, _food06_profile=True),
            dict(_navy_overhaul=True, _public_inputs={'navy_images': {}}, _multiplayer_preview=True),
            dict(_navy_overhaul=True, _public_inputs={'navy_images': {}}, publish=True),
            dict(_navy_overhaul=True, _unified_host={'navy': False}),
            dict(_navy_overhaul=False, _unified_host={'navy': True}),
        ):
            with self.subTest(args=args), self.assertRaisesRegex(RuntimeBuildError, 'Navy'):
                navy_world.options._build_options_runtime('world-only', None, **args)

    def test_mismatched_host_is_rejected_before_staging(self):
        features = dict(navy_overhaul=True, food_overhaul=False, world_settings=True,
                        lan_multiplayer=False, culture_buildings=False, bug_fixes=False)
        with patch.object(navy_world.beta_inputs, 'prepare_beta_inputs') as prepare:
            with self.assertRaisesRegex(RuntimeBuildError, 'selected features'):
                navy_world.managed_payload(None, {'View.dll': b'unknown'}, None, None, features)
            features['lan_multiplayer'] = True
            with self.assertRaisesRegex(RuntimeBuildError, 'single-player'):
                navy_world.managed_payload(None, {}, None, None, features)
            prepare.assert_not_called()

    def test_real_singleplayer_rebind_preserves_the_stock_engine_plan(self):
        stock = Path(os.environ.get('ANNO_TEST_NAVY_STOCK', navy_world.navy.DEFAULT.with_name('Grand Overhaul')))
        if not all((stock / name).is_file() for name in navy_world._host()):
            self.skipTest('Optional stock History Edition reference copy is unavailable.')
        original = navy_world._original_sources()
        assets, ai, proofs = navy_world._payloads(stock)
        with TemporaryDirectory() as name:
            work = Path(name)
            navy_world._write(work, assets)
            files, proof = navy_world.options._derive_sources_exact(
                'world-only', original, stock, asset_root=work / 'assets', activity_inputs=(ai, proofs))
            before = proof['visibility_runtime_module_pins']
            projected = {name: (stock / name).read_bytes() for name in before}
            bind = navy_world.bind_managed_host
            blob = original[navy_world.base.BLOBS]
            with self.assertRaisesRegex(RuntimeBuildError, 'does not match'):
                bind(files, proof, blob, {**projected, 'View.dll': b'changed'}, food=False, guard=False)
            with self.assertRaisesRegex(RuntimeBuildError, 'engine plan'):
                bind({**files, navy_world.PLAN: b'changed'}, proof, blob, projected, food=False, guard=False)
            bind(files, proof, blob, projected, food=False, guard=False)
            self.assertEqual(proof['navy_host']['hook_sites_verified'], 9)
            self.assertEqual(proof['navy_host']['engine_sites_verified'], 173)
            for name, digest in navy_world.navy.EXPECTED.items():
                self.assertEqual(proof['visibility_runtime_module_pins'][name], digest)
                self.assertIn(navy_world.base._c_digest(digest), files[navy_world.PINS])
            self.assertEqual(navy_world.navy._hashes(projected), before)

    def test_navy_chart_keeps_the_local_observer_and_native_discovery_checks(self):
        files = _shared_sources()
        vision = files[PRIVATE + 'start_visibility_vision.inc']
        self.assertIn(b'c->human=c->view.multiplayerPlayer?', vision)
        self.assertIn(b'if(c->view.map==0)source.radius=wsNavyChartRadius(object);', vision)
        self.assertIn(b'wsVisibilityMultiplayerIslandKnown', vision)
        runtime = files[PRIVATE + 'start_visibility_runtime.inc']
        self.assertIn(b'1u<<context->view.viewer', runtime)
        self.assertIn(b'if(v.multiplayerPlayer)return 1;', runtime)


def _shared_sources():
    files = multiplayer.staged_visibility_sources()
    files[PRIVATE + 'start_visibility_chart.h'] = authored('start_visibility_chart.h')
    fresh = PRIVATE + 'mineral_persistence.inc'
    files[fresh] = (multiplayer.ROOT / 'legacy/world_settings' / fresh).read_bytes()
    navy_world.stage_terra_minerals(files)
    navy_world._chart_sources(files)
    multiplayer.add_visibility(files, peaceful_ai=True)
    return files


class NavyMultiplayerVisibilityTests(multiplayer.MultiplayerVisibilityNativeTests):
    """Run the same draw, seat, reload and isolation checks on the Navy variant."""

    @staticmethod
    def stage_fixture():
        files = _shared_sources()
        # Supply only the captain's read-only radius in synthetic memory.
        observer = PRIVATE + 'navy_observer.inc'
        files[observer] = b'''
static unsigned captainRadius = 48;
static unsigned fixtureRadius(void *ship) { return ship == humanShip ? captainRadius : 48; }
#define GetModuleHandleW(name) ((HMODULE)humanShip)
#define GetProcAddress(module, name) fixtureRadius
''' + files[observer] + b'''
#undef GetProcAddress
#undef GetModuleHandleW
'''
        # Existing fixture calls outside the runtime model ordinary observers.
        include = '#include "start_visibility_runtime.inc"'
        fixture = multiplayer.FIXTURE.replace(include, include + '''
#define wsChartCoreMark(c,l,t,r,b) wsChartCoreMark(c,l,t,r,b,48.0f)
''')
        return files, fixture, multiplayer.NATIVE_CASES + NAVY_CASE

    def test_only_local_terra_ships_get_their_captain_radius(self):
        for seat, mode, radius in product((0, 7), (0, 1), (48, 56, 64, 72, 255)):
            expected = radius if mode == 0 and radius <= 72 else 48
            with self.subTest(seat=seat, mode=mode, radius=radius):
                self.assertEqual(self.native.navySight(seat, mode, radius, expected), 0)


NAVY_CASE = r'''
__declspec(dllexport) int navySight(unsigned seat, unsigned map, unsigned radius, unsigned expected)
{
    prepare(0, 1u << seat);
    HWND window = multiplayerFrame(seat);
    if (!window) return 1;
    captainRadius = radius;
    int result = 0;
    WSVisibilityWorld view;
    WSVisibilityDrawContext *context = calloc(1, sizeof *context);
    if (!WorldSettingsSetMultiplayerVisibility(wsVisibilityEncode(map, 0)) ||
        !context || !wsVisibilityWorldRead(worldBytes, &view) ||
        !wsVisibilityContextRead(&view, context) || context->human != humanBytes ||
        context->visionCount != 1 || context->vision[0].radius != expected)
        result = 2;
    else if (!wsVisibilityInSight(context, 128.0f + expected, 128.0f) ||
             wsVisibilityInSight(context, 129.0f + expected, 128.0f))
        result = 3;
    captainRadius = 48;
    free(context);
    WorldSettingsDisableMultiplayerVisibility();
    DestroyWindow(window);
    return result;
}
'''
