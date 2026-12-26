"""Single-player chart/sight and synthetic native viewport checks, without Anno."""
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from navy_fixture import fixture_compiler
from test_world_visibility_exploration import SOURCE
from test_world_visibility_native import FIXTURE, NATIVE, ROOT

sys.path.insert(0, str(ROOT / 'src'))
from anno1503_overhaul import navy_world
from anno1503_overhaul.world_atlas_fog import apply_atlas_fog
from anno1503_overhaul.world_options import PRIVATE, authored
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


def sources():
    return {PRIVATE + name: authored(name) for name in (
        'start_visibility_runtime.inc', 'start_visibility_vision.inc',
        'start_visibility_chart.h', 'start_visibility_chart.inc',
        'start_visibility_map_refresh.inc', 'start_visibility_exploration.inc')}


class FogStagingTests(unittest.TestCase):
    def test_strict_staging_after_ship_radius_specialisation_keeps_chart_and_save_abi(self):
        for navy in (False, True):
            files = sources()
            if navy:
                navy_world._chart_sources(files)
            before = dict(files)
            apply_atlas_fog(files)
            self.assertEqual({name.removeprefix(PRIVATE) for name in files if files[name] != before.get(name)},
                             {'atlas_fog.inc', 'start_visibility_chart.inc', 'start_visibility_exploration.inc'})
            chart = files[PRIVATE + 'start_visibility_chart.inc']
            self.assertEqual(chart.count(b'wsChartCoreMark(&marked,'), 2)
            self.assertEqual(chart.count(b'c->vision[n].radius)'), 2 if navy else 0)
            self.assertIn(b'wsAtlasMergeSight', chart)
            with self.assertRaises(RuntimeBuildError):
                apply_atlas_fog(files)

    def test_changed_pixel_loop_is_refused_before_any_source_is_modified(self):
        files = sources()
        files[PRIVATE + 'start_visibility_exploration.inc'] = b'unknown'
        before = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_atlas_fog(files)
        self.assertEqual(files, before)

    def test_ship_losing_navy_bonus_preserves_chart_but_loses_live_sight(self):
        compiler = fixture_compiler()
        files = sources()
        navy_world._chart_sources(files)
        apply_atlas_fog(files)
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            for item in ('start_visibility_chart.h', 'atlas_fog.inc'):
                (folder / item).write_bytes(files[PRIVATE + item])
            (folder / 'radius.c').write_text(RADIUS, encoding='utf-8')
            exe = folder / 'radius.exe'
            subprocess.run([*compiler, '-std=c11', '-O2', '-Werror', '-Wall', '-Wextra',
                            'radius.c', '-o', exe], cwd=folder, check=True, timeout=120)
            subprocess.run([exe], cwd=folder, check=True, timeout=30)


RADIUS = r'''
#undef NDEBUG
#include <assert.h>
#include "start_visibility_chart.h"
typedef struct {int map,enemy;} WSVisibilityWorld;
static WSChartCore history;
static int wsVisibilityChartPoint(const WSVisibilityWorld*v,float x,float z){
 (void)v;
 return wsChartCorePoint(&history,x,z);
}
#include "atlas_fog.inc"
int main(void){
 WSVisibilityWorld view={0};
 unsigned char guid[16]={1},bits[128];
 assert(wsChartCoreNew(&history,256,256,0,0x1000,guid));
 wsAtlasResetSight();
 for(int radius=72;radius>=48;radius-=24){
  WSChartCore temp=history;temp.bits=bits;memset(bits,0,sizeof bits);
  assert(wsChartCoreMark(&temp,16,16,16,16,(float)radius));
  wsAtlasMergeSight(&view,bits,history.bits,sizeof bits);
  memcpy(history.bits,bits,sizeof bits);
  assert(wsAtlasFogCell(&view,32,2,2)==1);
  assert(wsAtlasFogCell(&view,32,10,2)==(radius==72?1:3));
  assert(wsAtlasFogCell(&view,32,14,2)==0);
 }
 uint32_t colors[]={0x00111111u,0xaaff0000u,0xbb123456u};
 wsAtlasFogRun((unsigned char*)colors,2);
 assert(colors[0]==0x00111111u&&colors[1]==0xaab31a1au&&colors[2]==0xbb123456u);
 for(uint32_t v=0;v<=255u;v++){
  uint32_t neutral=v*0x01010101u;
  wsAtlasFogRun((unsigned char*)&neutral,1);
  assert(neutral==v*0x01010101u);
 }
 wsChartCoreFree(&history);
 return 0;
}
'''


SCENE = r'''
static int fog_state(const WSVisibilityWorld*v,uint32_t x,uint32_t z){
 WSVisibilityChartReadView read;
 if(!wsVisibilityChartReadBegin(v,&read))return -1;
 int state=wsAtlasFogCell(v,v->width>>3,x>>3,z>>3);
 wsVisibilityChartReadEnd(&read);
 return state;
}
static void move_ship(float p){
 memcpy(humanShip+0x28,&p,4);memcpy(humanShip+0x30,&p,4);
}
__declspec(dllexport) int sight_case(void){
 WSVisibilityWorld v;
 prepare(wsVisibilityEncode(0,0),1);chartFixtureHouse(20,20);
 if(spyFailure||!wsVisibilityWorldRead(worldBytes,&v)||fog_state(&v,20,20)!=0)return 1;
 move_ship(22);
 if(!chartFixtureObserve(100)||fog_state(&v,20,20)!=1||fog_state(&v,128,128)!=0)return 2;
 move_ship(128);
 if(!chartFixtureObserve(200)||fog_state(&v,20,20)!=3||fog_state(&v,128,128)!=1)return 3;
 if(wsChartActive.cells[20u*256u+20u].time!=100||fog_state(&v,240,240)!=0)return 4;
 unsigned char *data=NULL;uint32_t size=0;char error[128];
 if(!WorldSettingsVisibilitySaveBlob(&data,&size,error,sizeof error))return 5;
 int staged=WorldSettingsVisibilityStageBlob(data,size,error,sizeof error);free(data);
 if(!staged||!WorldSettingsVisibilityApplyBlob(worldBytes,error,sizeof error))return 6;
 /* A checkpoint restores charting but cannot import a live observer. */
 if(fog_state(&v,128,128)!=3||fog_state(&v,20,20)!=3||fog_state(&v,240,240)!=0)return 7;
 if(!chartFixtureObserve(300)||fog_state(&v,128,128)!=1||fog_state(&v,20,20)!=3)return 8;
 move_ship(22);
 if(!chartFixtureObserve(400)||fog_state(&v,20,20)!=1||fog_state(&v,128,128)!=3)return 9;
 if(wsChartActive.cells[20u*256u+20u].time!=400)return 10;
 ptr(humanBytes+0x2e8,NULL);ptr(humanBytes+0x2f0,NULL);
 if(!chartFixtureObserve(500)||fog_state(&v,20,20)!=3||fog_state(&v,128,128)!=3)return 11;
 return 0;
}
'''

# Independent expected pixel values use the ground projection directly. The
# pattern intentionally includes sight bits in unknown cells to check precedence.
SURFACE = r'''
static uint32_t expected_grey(uint32_t p){
 unsigned char b[4];memcpy(b,&p,4);
 unsigned grey=(b[0]+2*b[1]+b[2]+2)/4;
 for(unsigned i=0;i<3;i++)b[i]=(unsigned char)((102*grey+154*b[i]+128)/256);
 return wsU32(b);
}
/* Compare the packed lanes to the independent per-channel blend. Vary
 * alpha as well, so one bad carry cannot hide behind an opaque surface. */
__declspec(dllexport) int palette_case(void){
 uint32_t row[256];
 for(uint32_t rg=0;rg<65536u;rg++){
  for(uint32_t b=0;b<256u;b++)row[b]=(b<<24)|(rg<<8)|b;
  wsAtlasFogRun((unsigned char*)row,256u);
  for(uint32_t b=0;b<256u;b++){
   uint32_t p=(b<<24)|(rg<<8)|b;
   if(row[b]!=expected_grey(p))return 1;
   int before=(int)(b+2*(rg&255u)+(rg>>8));
   int after=(int)((row[b]&255u)+2*((row[b]>>8)&255u)+((row[b]>>16)&255u));
   if(abs(before-after)>4)return 2;
   for(unsigned shift=0;shift<24;shift+=8){
    int ideal=(60*(int)((p>>shift)&255u)+40*((before+2)/4)+50)/100;
    if(abs(ideal-(int)((row[b]>>shift)&255u))>1)return 3;
   }
  }
 }
 return 0;
}
__declspec(dllexport) int viewport_case(uint32_t quarter,uint32_t size,uint32_t mode){
 const uint32_t large=mode==3u;
 const float scale=large?16.0f:0.7f;
 prepare(large?3840:137,large?2050:101,large?3856:160,large?3840:119,large?2050:89,
         size,quarter,scale,size/2+0.125,size/2-0.125);
 view.enemy=mode==1u;
 uint32_t side=size>>3;
 wsAtlasResetSight();
 for(uint32_t n=0;n<side*side;n++){
  if(large||n%3u)bits[n>>3]|=(unsigned char)(1u<<(n&7u));
  if(!large&&(n%5u)<2u)wsAtlasSight[n>>3]|=(unsigned char)(1u<<(n&7u));
 }
 if(mode==2u)view.map=1;
 int ok=wsVisibilityApplyExploredSea(drawBytes,contextBytes);
 if(!ok||!canaries()||pointCalls!=(view.map?0:side*side)){dispose();return 1;}
 float a,b,c,d,tx,ty;
 memcpy(&a,drawBytes+0xd8,4);memcpy(&b,drawBytes+0xdc,4);memcpy(&c,drawBytes+0xf8,4);memcpy(&d,drawBytes+0xfc,4);
 memcpy(&tx,drawBytes+0x118,4);memcpy(&ty,drawBytes+0x11c,4);
 double determinant=(double)a*d-(double)c*b;
 for(uint32_t y=0;y<height;y++)for(uint32_t x=0;x<rowPixels;x++){
  uint32_t wanted=originalPixel(x,y);
  if(x<viewWidth&&y<viewHeight&&!view.map){
   double u=7.5+x-tx,v=ty-(11.5+y);
   int32_t cx=(int32_t)floor((u*d-c*v)/determinant/8.0),cz=(int32_t)floor((a*v-u*b)/determinant/8.0);
   uint32_t index=(uint32_t)cz*side+(uint32_t)cx;
   if(!bitAt(cx,cz))wanted=0xff000000u;
   else if(!view.enemy&&(large||index%5u>=2u))wanted=expected_grey(wanted);
  }
  if(wsU32(pixels+((size_t)y*rowPixels+x)*4u)!=wanted){dispose();return 2;}
 }
 dispose();return 0;
}
'''


@unittest.skipUnless(os.name == 'nt', 'The synthetic display surfaces need Windows memory guards.')
class FogNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            raise unittest.SkipTest('The reviewed local native toolchain is unavailable.')
        temp = tempfile.TemporaryDirectory(prefix='anno-atlas-fog-')
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        files = sources()
        apply_atlas_fog(files)
        for name, data in files.items():
            (work / Path(name).name).write_bytes(data)
        (work / 'scene.c').write_text(FIXTURE + SCENE, encoding='utf-8')
        surface = SOURCE.replace('#include "start_visibility_exploration.inc"',
                                 '#include "atlas_fog.inc"\n#include "start_visibility_exploration.inc"')
        (work / 'surface.c').write_text(surface + SURFACE, encoding='utf-8')
        dll = work / 'fog.dll'
        subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu', '-std=c11', '-O2', '-shared',
                        '-I', NATIVE, 'scene.c', 'surface.c', '-o', dll], cwd=work, check=True, timeout=120)
        cls.lib = ctypes.CDLL(str(dll))
        import _ctypes
        cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)
        cls.lib.viewport_case.argtypes = [ctypes.c_uint32] * 3

    def test_ship_moves_away_and_returns_after_checkpoint_reload(self):
        self.assertEqual(self.lib.sight_case(), 0)

    def test_three_states_reveal_all_and_non_terra_pixel_oracles(self):
        for size in (256, 512, 1024, 2048):
            for quarter in range(4):
                for mode in range(3):
                    with self.subTest(size=size, quarter=quarter, mode=mode):
                        self.assertEqual(self.lib.viewport_case(quarter, size, mode), 0)

    def test_full_size_remembered_surface_preserves_alpha_padding_and_bounds(self):
        self.assertEqual(self.lib.viewport_case(0, 2048, 3), 0)

    def test_remembered_blend_keeps_brightness_and_60_percent_colour_for_every_rgb_value(self):
        self.assertEqual(self.lib.palette_case(), 0)

    def test_invalid_surfaces_and_chart_failure_remain_guarded(self):
        for case in range(18):
            with self.subTest(case=case):
                self.assertEqual(self.lib.sea_guard_case(case), 0)

    def test_original_checkpoint_and_town_memory_contracts(self):
        for case in range(8):
            with self.subTest(case=case):
                self.assertEqual(self.lib.chart_case(case), 0)
