"""Isolated native placement of real catalogue entries, without a game process."""
import ctypes as C
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

from test_world_options_planner import Island, ROOT, SOURCE, Settings, settings, separated
from anno1503_overhaul import navy_world
from anno1503_overhaul.world_atlas import apply_atlas_editor
from anno1503_overhaul.world_geography import apply_geography
from anno1503_overhaul.world_options import PRIVATE, apply_options
from anno1503_overhaul.world_options_snapshot import GEO_FIELDS, GEO_SETTINGS_SIZE
from anno1503_overhaul.world_selection2 import apply_selection2
from anno1503_overhaul.world_update2 import apply_geo_fields
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


class Geography(Settings):
    _fields_ = [(name, C.c_int32) for name in GEO_FIELDS]


def options(**fields):
    value = Geography()
    C.memmove(C.byref(value), C.byref(settings()), C.sizeof(Settings))
    value.size = C.sizeof(value)
    value.volcanoMax = 128
    for i in range(6):
        setattr(value, f'emptyMax{i}', 128)
    for i in range(18):
        setattr(value, f'emptySizeMax{i}', 128)
    for name, field in fields.items():
        if not hasattr(value, name):
            raise KeyError(name)
        setattr(value, name, field)
    return value


def stage():
    files = apply_options(navy_world._original_sources())
    apply_atlas_editor(files)
    apply_geo_fields(files)
    apply_selection2(files)
    return files


class PlacementSourceGuards(unittest.TestCase):
    def test_refuses_unrecognized_starting_rules_atomically(self):
        files = stage()
        name = PRIVATE + 'start_position.inc'
        files[name] = files[name].replace(b'if(s->fairStarts)', b'if(1)')
        old = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_geography(files)
        self.assertEqual(old, files)


DRIVER = r'''
#include "island_rotation_plan.h"
#include "island_selection.inc"
static WSPreviewSnapshot wsPreviewCache;
static uint32_t planCount,planSpacing;
static void wsMessage(char*dest,uint32_t cap,const char*message){
 if(dest&&cap)snprintf(dest,cap,"%s",message);
}
#include "start_position.inc"
__declspec(dllexport) int fixture_build(const WSWorldSettings*s,WSPlanIsland*out,char*err){
 if(!wsAdvancedValidateSettings(s,err,512)||!wsConfigureWorldSize(s)||!wsIslandQuotaCatalogue(s,err,512))return 0;
 rngState=s->mapSeed;
 wsPreviewCache.state=0;
 for(unsigned attempt=0;attempt<32u;attempt++){
  wsSelectionBeginAttempt(s,attempt);wsGeoSelectionBegin(s,attempt);
  uint32_t count=0;int selected=wsSelectIslands(s,&count,NULL,NULL,err,512);
  if(selected<=0)continue;
  if(!wsConfigureWorldSize(s))return 0;
  planSpacing=(uint32_t)s->spacing;
  uint32_t before=rngState;
  if(!wsPack(s,count,planSpacing))continue;
  if(before!=rngState)return -1;
  planCount=count;
  if(!wsAssignIslandRotations(s,s->mapSeed,planned,count,err,512)||
     !wsAdvancedLayoutMatches(s,count)||!wsGeoSelectionCertificate(s,planned,count))return -2;
  for(uint32_t i=0;i<count;i++){
   const WSPlanIsland*q=planned+i;
   if(q->id!=i||((q->x|q->y)&7u)||q->x+q->width>wsWorld||q->y+q->height>wsWorld)return -3;
   for(uint32_t j=0;j<wsActiveShipReserveCount;j++)if(!wsSeparated(q,wsActiveShipReserves+j,planSpacing))return -4;
   for(uint32_t j=0;j<i;j++)if(!wsSeparated(q,planned+j,planSpacing))return -5;
  }
  if(!wsApplyPreferredStart(s,err,512)||!wsValidateFairStarts(s,err,512)){
   if(s->layoutStyle==6&&s->startIsland<0)continue;
   return -6;
  }
  wsPreviewCache.state=1;
  if(!wsConfigureWorldSize(s)||!wsApplyPreferredStart(s,err,512)||!wsValidateFairStarts(s,err,512))return -7;
  if(s->layoutStyle==6){
   for(uint32_t i=0;i<wsExpectedSceneShipCount;i++){
    const WSSceneShip*b=wsExpectedSceneShips+i;
    if(b->owner<=(uint32_t)s->aiCount&&b->x>=(float)wsWorld/2.0f)return -8;
   }
   if(wsStartOverrideMask!=((1u<<(s->aiCount+1))-1u))return -9;
  }
  memcpy(out,planned,count*sizeof(*planned));return 1;
 }
 return 0;
}
__declspec(dllexport) int fixture_cert(const WSWorldSettings*s,const WSPlanIsland*input){
 if(!wsConfigureWorldSize(s)||s->islandCount<1||s->islandCount>128)return 0;
 memcpy(planned,input,(uint32_t)s->islandCount*sizeof(*planned));
 return wsAdvancedLayoutMatches(s,(uint32_t)s->islandCount);
}
__declspec(dllexport) int fixture_volcano(uint32_t index){return wsGeoVolcano(index);}
'''


class PlacementNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix='anno-update2-geography-')
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        if os.name == 'nt':
            zig = ROOT / '.local/toolchain/ziglang/zig.exe'
            if not zig.is_file():
                raise unittest.SkipTest('Native fixture requires the local Zig compiler')
            compiler = [str(zig), 'cc', '-target', 'x86_64-windows-gnu']
            library = work / 'placement.dll'
        else:
            cc = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
            if not cc:
                raise unittest.SkipTest('Native fixture requires a C compiler')
            compiler = [cc, '-fPIC', '-Wno-misleading-indentation']
            library = work / 'placement.so'
        files = stage()
        apply_geography(files)
        for key, data in files.items():
            if key.startswith(PRIVATE) and key.endswith(('.inc', '.h')):
                (work / Path(key).name).write_bytes(data)
        original = (SOURCE / 'developer/world_sizes/layout/layout_fixture.c').read_text()
        text = original.split('__declspec(dllexport) uint32_t FixtureABI', 1)[0].replace(
            '#include "../../source/engine_resume/ai_food/experiment_runtime/', '#include "')
        text = text.replace('p->cropMask=cropMasks[t->climate];return 1;}',
                            'p->cropMask=cropMasks[t->climate];wsIslandSelectionAdded(index);wsGeoAdded(index);return 1;}')
        text = '#include <stdlib.h>\n#ifndef _WIN32\n#define __declspec(x)\n#define __stdcall\n#endif\n' + text + DRIVER
        (work / 'fixture.c').write_text(text, encoding='ascii')
        subprocess.run(compiler + ['-std=c11', '-O2', '-shared', '-Wall', '-Wextra', '-Werror',
                                  '-Wno-unused-function', '-Wno-unused-const-variable', 'fixture.c', '-o', str(library)],
                       cwd=work, check=True, timeout=120)
        cls.lib = C.CDLL(str(library))
        if os.name == 'nt':
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)

    def plan(self, s, wanted=1):
        self.assertEqual(C.sizeof(s), GEO_SETTINGS_SIZE)
        rows = (Island*s.islandCount)()
        error = C.create_string_buffer(512)
        rc = self.lib.fixture_build(C.byref(s), rows, error)
        self.assertEqual(rc, wanted, (s.layoutStyle, s.mapSeed, error.value))
        return rows

    def test_all_layouts_are_repeatable_and_preserve_grid_bounds_and_reserves(self):
        plans = set()
        for style in range(13):
            with self.subTest(style=style):
                s = options(layoutStyle=style, worldSize=2048, aiCount=2, startingFleet=1)
                rows = self.plan(s)
                self.assertEqual(bytes(rows), bytes(self.plan(s)))
                plans.add(tuple((r.x, r.y) for r in rows))
        self.assertEqual(len(plans), 13)

    def test_climate_bands_and_custom_regions(self):
        for mode in range(7):
            with self.subTest(mode=mode):
                rows = self.plan(options(climatePlacement=mode, worldSize=2048, climateRegion0=9,
                                         climateRegion4=1, mapSeed=123456789))
                def mean(climates, axis):
                    dimension = 'width' if axis == 'x' else 'height'
                    values = [getattr(row, axis)+getattr(row, dimension)/2 for row in rows if row.climate in climates]
                    return sum(values)/len(values)
                if mode == 1:
                    self.assertLess(mean([0, 1], 'y'), mean([2, 3], 'y'))
                    self.assertLess(mean([2, 3], 'y'), mean([4, 5], 'y'))
                if mode == 2:
                    self.assertGreater(mean([0, 1], 'y'), mean([4, 5], 'y'))
                if mode == 3:
                    def distance(band):
                        distances = [abs(row.y+row.height/2-1024) for row in rows if row.climate in band]
                        return sum(distances)/len(distances)
                    self.assertLess(distance([4, 5]), distance([0, 1]))
                if mode == 6:
                    for axis in ('x', 'y'):
                        self.assertGreater(mean([0], axis), mean([4], axis)+512)

    def test_configured_groups_and_automatic_group_count(self):
        for style in (1, 10):
            for groups in (0, 4):
                s = options(layoutStyle=style, groupCount=groups, groupDistance=112,
                            groupMin=6, groupMax=6, worldSize=2048)
                rows = self.plan(s)
                clusters = [[], [], [], []]
                for r in rows:
                    cluster = (r.x+r.width/2 >= 1024) + 2*(r.y+r.height/2 >= 1024)
                    clusters[cluster].append(r)
                self.assertEqual([len(c) for c in clusters], [6]*4)
                for i, group in enumerate(clusters):
                    for other in clusters[:i]:
                        self.assertTrue(all(separated(a, b, 112) for a in group for b in other))
        self.plan(options(layoutStyle=1, groupCount=4, groupMax=5), 0)

    def test_all_group_counts_including_non_square_sectors(self):
        for style in (1, 10):
            for count in range(1, 17):
                with self.subTest(style=style, groups=count):
                    s = options(layoutStyle=style, groupCount=count, groupMin=1, groupMax=32,
                                groupDistance=16, worldSize=2048)
                    rows = self.plan(s)
                    self.assertTrue(self.lib.fixture_cert(C.byref(s), rows))

    def test_symmetry_prefers_opposite_islands_on_the_chart(self):
        rows = self.plan(options(layoutStyle=11, worldSize=2048))
        def distance(a, b):
            return (abs(a.x+a.width/2+b.x+b.width/2-2048) +
                    abs(a.y+a.height/2+b.y+b.height/2-2048))
        # Allow modest offsets for ship reservations, grid rounding and unequal templates.
        paired = sum(min(distance(a, b) for b in rows if a.id != b.id) <= 16 for a in rows)
        self.assertGreaterEqual(paired, 16)

    def test_empty_water_and_certificate(self):
        for style in (0, 2, 8, 9):
            s = options(layoutStyle=style, worldSize=2048, border=49, oceanSize=800, laneWidth=144)
            rows = self.plan(s)
            for r in rows:
                self.assertGreaterEqual(min(r.x, r.y, 2048-r.x-r.width, 2048-r.y-r.height), 49)
                self.assertTrue(r.x+r.width <= 952 or r.x >= 1096)
                if style == 9:
                    self.assertTrue(r.y+r.height <= 952 or r.y >= 1096)
                if style in (2, 8):
                    self.assertTrue(r.x+r.width <= 624 or r.y+r.height <= 624 or r.x >= 1424 or r.y >= 1424)
            self.assertTrue(self.lib.fixture_cert(C.byref(s), rows))
            rows[0].x = 1024
            self.assertFalse(self.lib.fixture_cert(C.byref(s), rows))

    def test_locked_positions_survive_regeneration_and_fail_on_collisions(self):
        s = options(layoutStyle=4, worldSize=2048)
        previous = self.plan(s)
        a = previous[0]
        s.mapSeed += 100
        s.pin0_flags, s.pin0_x, s.pin0_y, s.pin0_templateIndex = 3, a.x, a.y, a.templateIndex
        rows = self.plan(s)
        self.assertEqual((rows[0].x, rows[0].y, rows[0].templateIndex), (a.x, a.y, a.templateIndex))
        rows[0].x += 8
        self.assertFalse(self.lib.fixture_cert(C.byref(s), rows))
        s.pin1_flags, s.pin1_x, s.pin1_y, s.pin1_templateIndex = 3, a.x, a.y, previous[1].templateIndex
        self.plan(s, 0)
        s.pin1_x += 1
        self.plan(s, 0)

    def test_new_world_fleets_west_and_ring_of_fire(self):
        self.plan(options(layoutStyle=6, worldSize=1024, mapSeed=19, aiCount=3, fairStarts=1))
        for fair in (0, 1):
            s = options(layoutStyle=6, worldSize=2048, startingFleet=2, aiCount=2, fairStarts=fair)
            rows = self.plan(s)
            self.assertTrue(any(r.x > 1024 for r in rows))
            self.assertTrue(all(r.x+r.width <= 1024 for r in rows if self.lib.WorldSettingsStartOwner(r.id) >= 0))
        rows = self.plan(options(layoutStyle=12, worldSize=2048, volcanoMin=3))
        volcanic = [r for r in rows if self.lib.fixture_volcano(r.templateIndex)]
        self.assertGreaterEqual(len(volcanic), 3)
        for r in volcanic:
            radius = ((r.x+r.width/2-1024)**2 + (r.y+r.height/2-1024)**2)**.5
            self.assertTrue(550 < radius < 860, radius)
