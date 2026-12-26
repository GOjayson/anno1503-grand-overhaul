"""Single-player observer, journal and discovery checks using synthetic HE data."""
import ctypes
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from test_world_visibility_native import FIXTURE, NATIVE, ROOT
from anno1503_overhaul.world_explore4 import apply_explore4
from anno1503_overhaul.world_atlas import apply_singleplayer_atlas
from anno1503_overhaul.world_options import PRIVATE, apply_options
from anno1503_overhaul.navy_world import _original_sources, _chart_sources
from anno1503_overhaul.world_soil import apply_soil_guide
from anno1503_overhaul.world_update4 import _header


def stage(navy):
    files = apply_options(_original_sources())
    if navy:
        _chart_sources(files)
    apply_singleplayer_atlas(files)
    apply_soil_guide(files)
    apply_explore4(files, navy=navy)
    return files


class ExploreStage(unittest.TestCase):
    def test_radius_specialization_does_not_import_navy_in_stock_profile(self):
        for navy in (False, True):
            files = stage(navy)
            observers = files[PRIVATE + 'start_visibility_vision.inc']
            self.assertEqual(b'wsNavyChartRadius' in observers, navy)
            self.assertEqual(PRIVATE + 'navy_observer.inc' in files, navy)
            self.assertIn(b'((s)->radius)', files[PRIVATE + 'start_visibility_chart.inc'])


DEFS = r'''
#include "living_settings.inc"
static WSLiving rules;
const WSLiving *WorldSettingsLiving(void){return &rules;}
static int wsAssignedStartCount,wsAssignedStartIsland[4];
'''
CASES = r'''
#define REQUIRE(test) if(!(test))return __LINE__
typedef struct WSVisibilityExplorationSurface {
 WSVisibilityWorld view;int32_t viewport[4];float matrix[8];unsigned char*pixels;uint32_t rowPixels;
} WSVisibilityExplorationSurface;
#include "explore4_palette.inc"
static int wsSoilHeld(void){return 0;}
#include "explore4_log.inc"
__declspec(dllexport) int logcase(void){
 WSExploreLog*b=&wsExploreBook;memset(b,0,sizeof(*b));
 b->count=2;b->ids[0]=4;b->ids[1]=7;b->focus=1;b->tenths=405;b->names[7][0]='R';
 b->font=GetStockObject(DEFAULT_GUI_FONT);b->paper=GetStockObject(WHITE_BRUSH);
 b->self=GetModuleHandleW(NULL);b->epoch=wsExploreEpoch;
 b->owner=CreateWindowExW(0,L"STATIC",L"",WS_POPUP,0,0,800,600,NULL,NULL,b->self,NULL);
 REQUIRE(b->owner&&!IsWindowVisible(b->owner));
 struct {DLGTEMPLATE dlg;WORD menu,klass,title;} layout={0};
 layout.dlg.style=WS_POPUP|WS_CAPTION|WS_SYSMENU|DS_MODALFRAME;
 layout.dlg.cx=220;layout.dlg.cy=130;
 HWND dlg=CreateDialogIndirectParamW(b->self,&layout.dlg,b->owner,wsExploreLogProc,0);
 REQUIRE(dlg&&!IsWindowVisible(dlg));
 REQUIRE(SendDlgItemMessageW(dlg,301,CB_GETCOUNT,0,0)==2);
 REQUIRE(SendDlgItemMessageW(dlg,301,CB_GETCURSEL,0,0)==1);
 wchar_t text[24];
 REQUIRE(GetDlgItemTextW(dlg,302,text,24)==1&&text[0]=='R');
 SetDlgItemTextW(dlg,302,L"  East Haven  ");SendMessageW(dlg,WM_COMMAND,IDOK,0);
 REQUIRE(!IsWindow(dlg)&&b->ok&&b->selected==7&&!wcscmp((wchar_t*)b->names[7],L"East Haven"));
 MSG msg;PeekMessageW(&msg,NULL,WM_QUIT,WM_QUIT,PM_REMOVE);DestroyWindow(b->owner);
 return 0;
}
__declspec(dllexport) int palettecase(void){
 rules=(WSLiving){0};REQUIRE(wsExploreCover()==0xff000000u);
 rules.fogPalette=1;REQUIRE(wsExploreCover()==0xff10263eu);
 rules.fogPalette=2;REQUIRE(wsExploreCover()==0xffcbb183u);
 rules.rememberedTowns=1;wsExploreResetPins();wsExplorePin(20,20);
 REQUIRE(wsExplorePins.count==1);
 prepare(wsVisibilityEncode(1,0),1);wsExplorePin(20,20);
 uint32_t pixels[32*39];for(unsigned i=0;i<32*39;i++)pixels[i]=0x42000000;
 WSVisibilityExplorationSurface s={.viewport={0,0,32,32},.matrix={1,0,0,-1,0,0,0,0},
         .pixels=(unsigned char*)pixels,.rowPixels=39};
 REQUIRE(wsVisibilityWorldRead(worldBytes,&s.view));wsExploreDrawPins(&s);
 REQUIRE(pixels[20*39+22]==0x42ffd682&&pixels[20*39+23]==0x42422612);
 for(int i=0;i<32;i++)for(int x=32;x<39;x++)REQUIRE(pixels[i*39+x]==0x42000000);
 rules.rememberedTowns=0;wsExploreResetPins();wsExplorePin(20,20);
 REQUIRE(!wsExplorePins.count);
 return 0;
}
__declspec(dllexport) int sight(int base,int extra){
 rules=(WSLiving){.shipSight=base,.militarySight=31,.buildingSight=28};
 prepare(wsVisibilityEncode(0,0),1);
 WSVisibilityWorld v; WSVisibilityDrawContext c;
 REQUIRE(!spyFailure&&wsVisibilityWorldRead(worldBytes,&v)&&wsVisibilityContextRead(&v,&c));
 REQUIRE(c.visionCount==1&&wsExploreSight(1)==31&&wsExploreSight(2)==28);
 int r=(base?base:48)+extra;
 REQUIRE(c.vision[0].radius==r&&wsVisibilityInSight(&c,(float)(128+r),128));
 REQUIRE(!wsVisibilityInSight(&c,(float)(129+r),128));
 REQUIRE(chartFixtureObserve(101)&&wsVisibilityChartReadBegin(&v,&c.chart));
 REQUIRE(wsAtlasTileFog(&v,127+r,128)==1&&wsAtlasTileFog(&v,128+r,128)==0);
 wsVisibilityChartReadEnd(&c.chart);
 return 0;
}
__declspec(dllexport) int initial(int mode,int percent){
 rules=(WSLiving){.shipSight=12,.startCharts=mode,.chartPercent=percent};
 prepare(wsVisibilityEncode(0,0),1);
 WSVisibilityWorld v; WSVisibilityDrawContext c;
 REQUIRE(!spyFailure&&wsVisibilityWorldRead(worldBytes,&v)&&wsVisibilityContextRead(&v,&c));
 wsChartActive.newVoyage=1;wsChartActive.startAnchor=1;
 wsExploreSeed(&c);
 REQUIRE(!wsChartActive.newVoyage);
 unsigned marked=0;
 for(unsigned i=0;i<wsChartActive.tileBytes;i++)for(unsigned j=0;j<8;j++)marked+=(wsChartActive.tileBits[i]>>j)&1;
 if(mode==2)REQUIRE(marked==64*((1024*(percent?percent:10)+50)/100));
 if(mode==1)REQUIRE(wsAtlasTilePoint(&wsChartActive,20,20)&&!wsAtlasTilePoint(&wsChartActive,128,128));
 if(mode==0)REQUIRE(!marked);
 uint64_t before=wsChHash(wsChartActive.tileBits,wsChartActive.tileBytes);
 c.vision[0].left=2;rules.chartPercent=88;wsExploreSeed(&c);
 REQUIRE(before==wsChHash(wsChartActive.tileBits,wsChartActive.tileBytes));
 REQUIRE(chartFixtureObserve(101)&&wsVisibilityChartReadBegin(&v,&c.chart));
 REQUIRE(wsAtlasTileFog(&v,128,128)==1);
 if(mode==1)REQUIRE(wsAtlasTileFog(&v,20,20)==3);
 wsVisibilityChartReadEnd(&c.chart);
 return 0;
}
__declspec(dllexport) int namecase(void){
 rules=(WSLiving){0};prepare(wsVisibilityEncode(0,0),1);
 REQUIRE(!spyFailure&&chartFixtureObserve(101));
 unsigned char *buf=0;uint32_t size=0;char error[128];WSChartCore next={0};
 REQUIRE(wsChartCoreEncode(&wsChartActive,&buf,&size,error,sizeof error));
 REQUIRE(wsChZero(buf+116,12)&&wsChartCoreDecode(buf,size,&next,error,sizeof error));
 REQUIRE(!next.aliases);wsChartCoreFree(&next);free(buf);
 wsChartActive.aliases=calloc(255,sizeof(*wsChartActive.aliases));
 REQUIRE(wsChartActive.aliases);
 wsChartActive.aliases[2][0]='A';wsChartActive.aliases[2][1]=0x00e9;wsChartActive.aliases[254][0]='Z';
 REQUIRE(wsChartCoreEncode(&wsChartActive,&buf,&size,error,sizeof error));
 REQUIRE(!memcmp(buf+116,"NMS1",4)&&wsCh32(buf+120)==10);
 REQUIRE(wsChartCoreDecode(buf,size,&next,error,sizeof error)&&next.aliases&&next.aliases[2][1]==0xe9&&next.aliases[254][0]=='Z');
 REQUIRE(!next.newVoyage&&!next.startAnchor);wsChartCoreFree(&next);
 /* Duplicate IDs, even with both chart checksums recomputed. */
 size_t at=128+wsCh32(buf+52)+wsCh32(buf+100)+wsCh32(buf+104)+wsCh32(buf+112);
 buf[at+6]=2;wsChPut64(buf+72,wsChHash(buf+128,size-128));memset(buf+80,0,8);wsChPut64(buf+80,wsChHash(buf,128));
 REQUIRE(!wsChartCoreDecode(buf,size,&next,error,sizeof error));free(buf);
 wsChartActive.aliases[2][0]=10;REQUIRE(!wsChartCoreEncode(&wsChartActive,&buf,&size,error,sizeof error));
 return 0;
}
'''


@unittest.skipUnless(os.name == 'nt', 'Single-player Windows rendering fixture')
class ExploreNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            raise unittest.SkipTest('The reviewed Windows toolchain is unavailable')
        temp = tempfile.TemporaryDirectory(prefix='anno-solo-chart-')
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        cls.libs = []
        for navy in (False, True):
            files = stage(navy)
            if navy:
                files[PRIVATE + 'navy_observer.inc'] = b'static int wsNavyChartRadius(void*p){return 64;}'
            for key, data in files.items():
                if key.startswith(PRIVATE) and Path(key).name.startswith(
                        ('start_visibility_', 'explore4_', 'atlas_', 'navy_')):
                    (work / Path(key).name).write_bytes(data)
            (work / 'living_settings.inc').write_bytes(_header())
            code = FIXTURE.replace('#include "start_visibility_runtime.inc"',
                                   DEFS+'\n#include "start_visibility_runtime.inc"')
            code = re.sub(r'wsChartCoreMark\(&wsChartActive,[\d,]+\)', lambda m: m[0][:-1]+',48)', code)
            (work / 'solo.c').write_text(code+CASES, encoding='utf-8')
            dll = work / f'chart{int(navy)}.dll'
            subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu', '-std=c11', '-O2', '-shared',
                            '-I', NATIVE, 'solo.c', '-o', dll, '-luser32', '-lgdi32'],
                           cwd=work, check=True, timeout=120)
            lib = ctypes.CDLL(str(dll))
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary, lib._handle)
            cls.libs.append(lib)

    def test_ship_range_and_additive_captain_bonus(self):
        for lib, extra in zip(self.libs, (0, 16)):
            for base in (0, 8, 24, 76):
                self.assertEqual(lib.sight(base, extra), 0)

    def test_charts_reveal_terrain_once_without_granting_live_sight(self):
        for mode, percent in ((0, 0), (1, 0), (2, 0), (2, 1), (2, 42), (2, 90)):
            self.assertEqual(self.libs[0].initial(mode, percent), 0)

    def test_legacy_and_unicode_annotations_with_malformed_record_refusal(self):
        self.assertEqual(self.libs[0].namecase(), 0)

    def test_hidden_chart_log_selection_and_name_entry(self):
        self.assertEqual(self.libs[0].logcase(), 0)

    def test_opaque_cover_colours_and_padded_marker_surface(self):
        self.assertEqual(self.libs[0].palettecase(), 0)
