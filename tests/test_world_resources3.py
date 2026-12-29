"""Run the staged single-player planner in isolation against the real catalogue."""

import ctypes as C
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_world_geography import Geography, Island, PRIVATE, apply_geography, options, stage
from test_world_options_menu import native_compiler
from anno1503_overhaul.world_options_snapshot import ECON_FIELDS
from anno1503_overhaul.world_resources3 import apply_resources3
from anno1503_overhaul.world_runtime_build import RuntimeBuildError
from anno1503_overhaul.world_update3 import apply_econ_fields


class Economy(Geography):
    _fields_ = [(name, C.c_int32) for name in ECON_FIELDS]


def settings(**overrides):
    value = Economy()
    C.memmove(C.byref(value), C.byref(options()), C.sizeof(Geography))
    value.size = C.sizeof(value)
    value.spacing = 0
    value.mapSeed = 123456789
    for i in range(15):
        setattr(value, f'resourceMax{i}', 128)
    for name, argument in overrides.items():
        if not hasattr(value, name):
            raise KeyError(name)
        setattr(value, name, argument)
    return value


# Only the preview/selection portion of the staged backend is linked. No
# native loading, AI activation, ship serialization or game installation.
PRELUDE = r'''
#ifndef _WIN32
#define __declspec(x)
#define __stdcall
#endif
#define LONG int32_t
#define InterlockedIncrement(p) (++*(p))
#define InterlockedCompareExchange(p,a,b) (*(p))
#define MemoryBarrier() ((void)0)
static int WorldSettingsAIExperimentConfigured(void){return 1;}
'''

CHECKS = r'''
__declspec(dllexport) int fixture_recheck(const WSWorldSettings*s,char*err){
 return wsConfigureWorldSize(s)&&wsApplyPreferredStart(s,err,512)&&
        wsValidateFairStarts(s,err,512)&&wsValidatePlan(s,err,512);
}
__declspec(dllexport) int fixture_ordinary(uint32_t i){return wsResourceOrdinary(i);}
__declspec(dllexport) int fixture_anchor(const WSWorldSettings*s,uint32_t owner){
 uint32_t i;
 return wsStartResourceAnchor(s,owner,&i)?(int)i:-1;
}
__declspec(dllexport) int fixture_shore(uint32_t i){return !!(wsGeoLandscape[planned[i].templateIndex]&0xf00u);}
__declspec(dllexport) int fixture_slots(uint32_t i){return (int)wsTemplates[planned[i].templateIndex].oreSlots;}
'''


def build(base, path, *, previous=False, food=False):
    files = dict(base)
    if not previous:
        apply_econ_fields(files, food=food)
        apply_resources3(files, food=food)
    path.mkdir()
    for name, data in files.items():
        if name.startswith(PRIVATE) and name.endswith(('.h', '.inc')):
            (path / Path(name).name).write_bytes(data)
    source = files[PRIVATE + 'world_backend.c'].decode()
    source = (source[source.index('#include <stdint.h>'):source.index('#include "world_ai.h"')]
              + source[source.index('#define WS_LIMIT'):source.index('static uint32_t planCount,')]
              + 'static uint32_t planCount,planSpacing,rngState,planFactions;\nstatic int pending;\n'
              + source[source.index('#include "preview_state.inc"'):source.index('static uint32_t wsU32(')])
    (path / 'fixture.c').write_text(PRELUDE + source + CHECKS, encoding='ascii')
    binary = path / ('resources.dll' if os.name == 'nt' else 'resources.so')
    # MinGW also diagnoses compact statements in the shared legacy planner.
    # Keep these diagnostics visible without blocking the resource assertions.
    flags = [] if os.name == 'nt' else ['-fPIC']
    subprocess.run(native_compiler() + flags + ['-std=c11', '-O2', '-shared', '-Wall', '-Wextra', '-Werror',
                   '-Wno-error=misleading-indentation', '-Wno-unused-function', '-Wno-unused-const-variable',
                   'fixture.c', '-o', str(binary)],
                   cwd=path, check=True, timeout=120)
    return C.CDLL(str(binary))


class NativeResources3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix='anno-update3-resources-')
        cls.addClassCleanup(temp.cleanup)
        cls.files = stage()
        apply_geography(cls.files)
        for version in ('previous', 'stock', 'food'):
            lib = build(cls.files, Path(temp.name) / version, previous=version == 'previous', food=version == 'food')
            setattr(cls, version, lib)
            if os.name == 'nt':
                import _ctypes
                cls.addClassCleanup(_ctypes.FreeLibrary, lib._handle)

    def plan(self, s, lib=None, *, reject=None):
        lib = lib or self.stock
        err = C.create_string_buffer(512)
        ok = lib.WorldSettingsBuildPlan(C.byref(s), C.c_uint32(s.mapSeed), err, 512)
        if reject is not None:
            self.assertFalse(ok)
            self.assertIn(reject, err.value.decode('ascii'))
            self.assertEqual(lib.WorldSettingsPlanCount(), 0)
            return
        self.assertTrue(ok, (s.mapSeed, err.value))
        self.assertTrue(lib.fixture_recheck(C.byref(s), err), err.value)
        self.assertEqual(lib.WorldSettingsPlanCount(), s.islandCount)
        rows = (Island*s.islandCount)()
        for i, row in enumerate(rows):
            self.assertTrue(lib.WorldSettingsPlanIsland(i, C.byref(row)))
        return rows

    def test_strict_staging_rejects_moved_planner_call(self):
        files = dict(self.files)
        key = PRIVATE + 'world_backend.c'
        files[key] = files[key].replace(b'wsGuaranteeStartResources(', b'other(')
        before = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_resources3(files)
        self.assertEqual(files, before)

    def test_legacy_presets_keep_the_exact_previous_world(self):
        for mode in range(3):
            s = settings(resourceDistribution=mode, resourceMin6=45, resourceMax6=0,
                         resourceRate4=4, cropCap=1, mineralCap=1)
            previous = Geography.from_buffer_copy(bytes(s))
            previous.size = C.sizeof(previous)
            old = bytes(self.plan(previous, self.previous))
            self.assertEqual(bytes(self.plan(s)), old)
            self.assertEqual(bytes(self.plan(s, self.food)), old)
            s.resourceOverride = 2
            balanced = bytes(self.plan(s))
            s.resourceOverride = 1
            s.resourceMin6, s.resourceMax6 = 0, 128
            s.resourceRate4 = s.cropCap = s.mineralCap = 0
            self.assertEqual(bytes(self.plan(s)), balanced)

    def test_uninhabited_world_has_crops_and_minerals_even_with_all_factions(self):
        for seed in (1748712660, 123456789, 3498395320, 62, 54321):
            for mode in (1, 2):
                with self.subTest(seed=seed, mode=mode):
                    s = settings(mapSeed=seed, worldSize=1024, spacing=16, islandSize=3,
                                 islandCount=24, cultures=255, factions=3, aiCount=0,
                                 mineralFertility=1, plantFertility=1, resourceOverride=mode,
                                 foodGuarantees=5, resourceMin10=1, resourceMax10=3,
                                 resourceRate11=3, resourceRate12=3, resourceRate13=3, resourceRate14=3)
                    rows = self.plan(s, self.food)
                    ordinary = [p for p in rows if self.food.fixture_ordinary(p.id)]
                    crops = minerals = 0
                    for p in ordinary:
                        crops |= p.cropMask
                        minerals |= p.mineralMask
                        self.assertLessEqual(p.mineralMask.bit_count(), self.food.fixture_slots(p.id))
                    self.assertEqual(crops & 0xFF6, 0xFF6)
                    self.assertEqual(minerals & 0x2F, 0x2F)
                    if mode == 1:
                        self.assertIn(sum(bool(p.mineralMask & 1) for p in ordinary), range(1, 4))
                    self.assertGreaterEqual(sum(bool(p.mineralMask) for p in ordinary), 6)
                    self.assertEqual(bytes(rows), bytes(self.plan(s, self.food)))

    def test_hard_counts_caps_and_resources_survive_replay(self):
        for mode in range(3):
            s = settings(resourceOverride=1, resourceMin6=4, resourceMax6=4,
                         resourceMin10=7, resourceMax10=7, resourceMin12=3, resourceMax12=3,
                         cropCap=2, mineralCap=2, resourceDistribution=mode,
                         worldSize=2048, islandCount=48, islandRotation=1)
            rows = self.plan(s)
            ordinary = [p for p in rows if self.stock.fixture_ordinary(p.id)]
            self.assertEqual(sum(bool(p.cropMask & 256) for p in ordinary), 4)
            self.assertEqual(sum(bool(p.mineralMask & 1) for p in ordinary), 7)
            self.assertEqual(sum(bool(p.mineralMask & 4) for p in ordinary), 3)
            crops = minerals = 0
            for row in rows:
                crops |= row.cropMask
                minerals |= row.mineralMask
            self.assertEqual((crops, minerals), (0x1FFFF, 0x2F))
            for row in ordinary:
                self.assertLessEqual((row.cropMask & 0xFF6).bit_count(), 2)
                self.assertLessEqual(row.mineralMask.bit_count(), min(2, self.stock.fixture_slots(row.id)))
            self.assertEqual(bytes(rows), bytes(self.plan(s, self.food)))
            s.resourceMax6 = 3
            err = C.create_string_buffer(512)
            self.assertFalse(self.stock.fixture_recheck(C.byref(s), err))
            self.assertIn(b'Hops', err.value)

    def test_automatic_balancing_preserves_fertility_levels(self):
        for mode in range(3):
            with self.subTest(distribution=mode):
                counts = []
                for fertility in (2, 1, 0):
                    s = settings(mapSeed=1748712660, worldSize=1024, spacing=16, islandSize=3,
                                 islandCount=24, cultures=255, factions=3, aiCount=0,
                                 mineralFertility=fertility, plantFertility=fertility,
                                 resourceOverride=2, resourceDistribution=mode)
                    rows = self.plan(s)
                    ordinary = [p for p in rows if self.stock.fixture_ordinary(p.id)]
                    counts.append((sum((p.cropMask & 0xFF6).bit_count() for p in ordinary),
                                   sum((p.mineralMask & 0x2F).bit_count() for p in ordinary)))
                for low, medium, very in zip(*counts):
                    self.assertLess(low, medium)
                    self.assertLess(medium, very)

    def test_rates_are_rounded_up_fractions_of_eligible_islands(self):
        for rate in range(1, 5):
            s = settings(islandCount=42, worldSize=2048, cultures=0, factions=0,
                         resourceOverride=1, resourceRate6=rate)
            rows = self.plan(s)
            eligible = sum(p.climate == 2 for p in rows)
            self.assertGreaterEqual(eligible, 5)
            divisor = 1 << (4-rate)
            self.assertEqual(sum(bool(p.cropMask & 256) for p in rows), (eligible+divisor-1)//divisor)

    def test_impossible_coverage_is_rejected(self):
        self.plan(settings(resourceOverride=1, cultures=0, factions=0, resourceMax6=0), reject='Hops')
        self.plan(settings(resourceOverride=1, resourceMin6=22), reject='Hops')
        self.plan(settings(foodGuarantees=1), reject='Food Overhaul')

    def test_food_guarantees_and_all_player_scope(self):
        s = settings(islandCount=30, cultures=0, factions=0, aiCount=1, fairStarts=1,
                     foodGuarantees=1|4|8|16|32, resourceOverride=1, resourceMin6=3, resourceMin2=3)
        rows = self.plan(s, self.food)
        for owner in range(2):
            anchor = self.food.fixture_anchor(C.byref(s), owner)
            self.assertGreaterEqual(anchor, 0)
            home = rows[anchor]
            self.assertTrue(home.cropMask & 0x1000)
            crops = 0
            for p in rows:
                dx = max(0, p.x-home.x-home.width, home.x-p.x-p.width)
                dy = max(0, p.y-home.y-home.height, home.y-p.y-p.height)
                if self.food.fixture_ordinary(p.id) and dx*dx+dy*dy <= (s.worldSize//4)**2:
                    crops |= p.cropMask
            self.assertEqual(crops & 0x111, 0x111)

    def test_coastal_food_option_checks_the_starting_landscape(self):
        s = settings(foodGuarantees=3, cultures=0, factions=0)
        self.plan(s, self.food)
        anchor = self.food.fixture_anchor(C.byref(s), 0)
        self.assertGreaterEqual(anchor, 0)
        self.assertTrue(self.food.fixture_shore(anchor))

    def test_food_alone_only_adds_the_requested_crop_bonuses(self):
        s = settings(islandCount=28, cultures=255, factions=3, mapSeed=3,
                     plantFertility=2, resourceDistribution=1)
        original = self.plan(s, self.food)
        s.foodGuarantees = 8 | 16
        changed = self.plan(s, self.food)
        self.assertNotEqual(bytes(original), bytes(changed))
        for before, after in zip(original, changed):
            self.assertEqual(before.cropMask & after.cropMask, before.cropMask)
            self.assertFalse((before.cropMask ^ after.cropMask) & ~0x110)
            if self.food.fixture_ordinary(after.id):
                after.cropMask = before.cropMask
            self.assertEqual(bytes(before), bytes(after))

    def test_guaranteed_minerals_respect_one_slot_on_four_solo_starts(self):
        s = settings(islandCount=48, worldSize=2048, aiCount=3, cultures=0, factions=0,
                     guaranteeBasics=1, resourceOverride=1, resourceRate10=1, resourceRate12=1,
                     mineralCap=1, fairStarts=1)
        rows = self.plan(s)
        for p in rows:
            self.assertLessEqual(p.mineralMask.bit_count(), 1)
        for owner in range(4):
            anchor = self.stock.fixture_anchor(C.byref(s), owner)
            self.assertGreaterEqual(anchor, 0)
            home, ore = rows[anchor], 0
            for p in rows:
                dx = max(0, p.x-home.x-home.width, home.x-p.x-p.width)
                dy = max(0, p.y-home.y-home.height, home.y-p.y-p.height)
                if dx*dx+dy*dy <= (s.worldSize//4)**2:
                    ore |= p.mineralMask
            self.assertEqual(ore & 5, 5)

    def test_rate_edits_preserve_geometry_and_every_occupied_assignment(self):
        s = settings(islandCount=24, cultures=255, factions=3, resourceOverride=1)
        original = self.plan(s)
        for i in range(15):
            setattr(s, f'resourceRate{i}', 1)
        changed = self.plan(s)
        self.assertNotEqual(bytes(original), bytes(changed))
        for before, after in zip(original, changed):
            if self.stock.fixture_ordinary(after.id):
                self.assertEqual(before.cropMask & ~0xFF6, after.cropMask & ~0xFF6)
                after.cropMask = before.cropMask
                after.mineralMask = before.mineralMask
            self.assertEqual(bytes(before), bytes(after))
