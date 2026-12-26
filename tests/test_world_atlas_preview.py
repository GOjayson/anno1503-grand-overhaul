"""Single-player preview fixtures. No game, launcher or network session."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tests')]
from anno1503_overhaul import world_atlas_preview as atlas
from anno1503_overhaul.world_options import PRIVATE, apply_options
from anno1503_overhaul.world_island_catalogue import IslandCatalogueError, template_resolver
from test_world_options_menu import VISIBILITY_SPY, c_function, native_compiler


CATALOGUE = (ROOT / 'legacy/world_settings' / PRIVATE / 'world_catalogue.h').read_bytes()


class Landmarks(unittest.TestCase):
    def test_metadata_is_bound_to_the_exact_catalogue(self):
        flags = list(map(int, atlas._landmark_flags(CATALOGUE).split(b',')))
        self.assertEqual(len(flags), 444)
        self.assertEqual([sum(bool(n & bit) for n in flags) for bit in (1, 2, 4, 8, 16, 32)],
                         [72, 9, 48, 171, 47, 134])
        with self.assertRaises(IslandCatalogueError):
            atlas._landmark_flags(CATALOGUE + b' ')
        with self.assertRaises(IslandCatalogueError):
            atlas.derive_landmarks(CATALOGUE, lambda path: b'unknown template')

    def test_level_estimate_and_coast_width_and_depth_in_all_directions(self):
        self.assertEqual(atlas._terrain_candidates(bytes([48])*101**2, 101), (True, False))
        self.assertEqual(atlas._terrain_candidates(bytes([48])*100**2, 100), (False, False))
        for width, depth in ((10, 24), (9, 24), (10, 32)):
            terrain = [[v]*width for v in (48, 48, 48, 48, 40, 32, depth, depth, depth)]
            for _ in range(4):
                grid = b''.join(map(bytes, terrain))
                self.assertEqual(atlas._terrain_candidates(grid, len(terrain[0])),
                                 (False, width >= 10 and depth <= 24))
                terrain = list(zip(*terrain[::-1]))

    def test_reproduce_landmarks_and_estimates_from_444_local_templates(self):
        host = ROOT / '.local/game-copies/World Settings'
        assets = ROOT / '.local/baselines/world_settings/assets'
        if not host.is_dir() or not assets.is_dir():
            self.skipTest('Explicit local HE island copies are unavailable.')
        result = atlas.derive_landmarks(CATALOGUE, template_resolver(host, assets))
        self.assertEqual(result, (atlas._RIVERS, atlas._VOLCANOES, atlas._LEVEL, atlas._BROAD_COAST))


API = r'''
#undef NDEBUG
#include <assert.h>
typedef unsigned UINT;
typedef uintptr_t WPARAM;
typedef struct POINT {int x,y;} POINT;
enum {ID_ZOOM_IN=386,ID_ZOOM_OUT,ID_ZOOM_FIT,ID_OVERLAY,
      CB_ADDSTRING=20,CB_SETCURSEL,WM_LBUTTONDOWN,WM_LBUTTONUP,WM_MOUSEMOVE,
      WM_MOUSEWHEEL,WM_CANCELMODE,WM_CAPTURECHANGED,WHEEL_DELTA=120};
static int selected=0,appended=0;
static HWND capture;
static unsigned char painted[40][40];
static RECT client={0,0,40,40};
static int GetClientRect(HWND h,RECT*r){(void)h;*r=client;return 1;}
static int ScreenToClient(HWND h,POINT*p){(void)h;(void)p;return 1;}
static int PtInRect(const RECT*r,POINT p){
 return p.x>=r->left&&p.x<r->right&&p.y>=r->top&&p.y<r->bottom;
}
static void SetFocus(HWND h){(void)h;}
static void SetCapture(HWND h){capture=h;}
static HWND GetCapture(void){return capture;}
static void ReleaseCapture(void){capture=0;}
static void SendMessageA(HWND h,int msg,int a,LPARAM b){
 (void)h;(void)a;(void)b;
 if(msg==CB_ADDSTRING)appended++;
}
static void wsMenuIslandInfo(DialogState*d){(void)d;}
static int WorldSettingsStartingIslandEligible(uint32_t index){
 (void)index;nativeQueries++;return 1;
}
static void FillRect(HDC dc,const RECT*r,HBRUSH b){
 (void)dc;
 if(b==RGB(255,215,100)+1u){
  assert(r->top>=0&&r->bottom<=40&&r->left>=0&&r->right<=40);
  for(int y=r->top;y<r->bottom;y++)for(int x=r->left;x<r->right;x++)painted[y][x]=1;
 }
}
static void wsMenuPreviewClick(DialogState*,HWND,LPARAM);
'''

MAIN = r'''
#define POS(x,y) ((x)|((y)<<16))
static int find(const char*name){
 for(unsigned i=0;i<WS_ATLAS_LAYERS;i++)if(!strcmp(wsAtlasLayers[i].name,name))return (int)i;
 assert(0);return -1;
}
int main(void){
 DialogState d={.window=1,.preview=2,.previewValid=1,.previewCount=1,.inspectedIsland=-1,
   .previewSettings={.worldSize=256,.mapVisibility=1},
   .previewIslands={{.x=64,.y=64,.width=128,.height=128,.mineralMask=64|4,.climate=1}}};
 currentMode=1;
 wsAtlasFillOverlay(4);
 assert((size_t)appended==WS_ATLAS_LAYERS);
 selected=find("Potential harbours");
 wsAtlasCommand(&d,ID_OVERLAY);
 assert(d.atlasMatch[0]&&strstr(statusText,"broad shores"));
 selected=find("10,000+ level tiles");
 wsAtlasCommand(&d,ID_OVERLAY);
 assert(!d.atlasMatch[0]&&strstr(statusText,"obstacles"));
 assert(wsAtlasWheel(&d,60u<<16,POS(12,21))&&d.atlasLevel==0);
 assert(wsAtlasWheel(&d,60u<<16,POS(12,21))&&d.atlasLevel==1);
 assert(d.atlasX==12&&d.atlasY==21);
 assert(!wsAtlasWheel(&d,120u<<16,POS(45,5)));
 wsAtlasMouse(&d,2,WM_LBUTTONDOWN,0,POS(14,9));
 wsAtlasMouse(&d,2,WM_MOUSEMOVE,0,POS(2,35));
 wsAtlasMouse(&d,2,WM_LBUTTONUP,0,POS(2,35));
 assert(!capture&&d.inspectedIsland==-1&&d.atlasX==24&&d.atlasY==0);
 wsAtlasCommand(&d,ID_ZOOM_FIT);
 assert(d.atlasLevel==0&&!d.atlasX&&!d.atlasY);
 wsAtlasMouse(&d,2,WM_LBUTTONDOWN,0,POS(13,13));
 wsAtlasMouse(&d,2,WM_LBUTTONUP,0,POS(13,13));
 assert(!capture&&d.inspectedIsland==0);
 wsAtlasCommand(&d,ID_ZOOM_OUT);
 assert(!d.atlasLevel);
 for(int i=0;i<6;i++)wsAtlasCommand(&d,ID_ZOOM_IN);
 assert(d.atlasLevel==3&&d.atlasX==140&&d.atlasY==140);

 selected=find("Iron + Salt");
 wsAtlasCommand(&d,ID_OVERLAY);
 assert(d.atlasMatch[0]);
 d.previewIslands[0].mineralMask=1;
 wsAtlasCommand(&d,ID_OVERLAY);
 assert(!d.atlasMatch[0]);
 const char*names[]={"Grain","Tobacco","Spices","Flax","Sugar cane","Cotton","Grapes",
                     "Cocoa","Hops","Silk","Indigo","Herbs","Potatoes"};
 for(unsigned i=0;i<13;i++){
  selected=find(names[i]);
  d.previewIslands[0].cropMask=1u<<i;
  wsAtlasCommand(&d,ID_OVERLAY);
  assert(d.atlasMatch[0]);
  d.previewIslands[0].cropMask^=8191u;
  wsAtlasCommand(&d,ID_OVERLAY);
  assert(!d.atlasMatch[0]);
 }
 selected=find("Iron");
 wsAtlasCommand(&d,ID_OVERLAY);
 for(unsigned rotation=0;rotation<4;rotation++)for(int level=0;level<=3;level++){
  d.previewIslands[0].rotation=rotation;
  d.atlasLevel=level;
  d.atlasX=level?((40<<level)-40)/2+4:0;
  d.atlasY=level?((40<<level)-40)/2+5:0;
  memset(painted,0,sizeof painted);
  paintPreview(&d,1,&client);
  unsigned hits=0;
  for(int y=0;y<40;y++)for(int x=0;x<40;x++){
   d.inspectedIsland=-1;
   wsMenuPreviewClick(&d,2,POS(x,y));
   assert((d.inspectedIsland==0)==painted[y][x]);
   hits+=painted[y][x];
  }
  assert(hits&&hits<1600);
 }

 currentMode=0;nativeQueries=0;d.inspectedIsland=-1;
 selected=find("Safe fleet starts");
 wsAtlasCommand(&d,ID_OVERLAY);
 wsAtlasFilter(&d,0);
 assert(!d.atlasLayer);
 assert(!wsAtlasWheel(&d,120u<<16,POS(12,21)));
 wsAtlasMouse(&d,2,WM_LBUTTONDOWN,0,POS(14,9));
 wsAtlasMouse(&d,2,WM_LBUTTONUP,0,POS(14,9));
 paintPreview(&d,1,&client);
 assert(!nativeQueries&&d.inspectedIsland==-1&&concealedText==1&&!capture);
 return 0;
}
'''


def staged_preview():
    inventory = json.loads((ROOT / 'provenance/legacy_import.json').read_bytes())
    prefix = 'legacy/world_settings/'
    files = apply_options({entry['path'][len(prefix):]: (ROOT / entry['path']).read_bytes()
                           for entry in inventory['source_files'] if entry['path'].startswith(prefix)})
    atlas.apply_atlas_preview(files)
    return {name[len(PRIVATE):]: data.decode() for name, data in files.items()
            if name in {PRIVATE + file for file in (
                'WorldSettings.c', 'menu_values.inc', 'menu_atlas.inc', 'menu_preview.inc',
                'world_menu_preview.inc', 'island_rotation_preview.h')}}


def native_driver(files):
    state = files['WorldSettings.c'].split(' int atlasLevel,', 1)[1].split('} DialogState;', 1)[0]
    spy = VISIBILITY_SPY.split('@FUNCTIONS@')[0]
    spy = spy.replace('} DialogState;', ' int atlasLevel,' + state + '} DialogState;')
    spy = spy.replace('WS_PREVIEW_COAST_COUNT 1u', 'WS_PREVIEW_COAST_COUNT 444u')
    spy = spy.replace('wsPreviewCoasts[1][1]={{15u}}', 'wsPreviewCoasts[444][1]={{9u}}')
    spy = spy.replace('wsTemplateFactions[1]', 'wsTemplateFactions[444]')
    spy = spy.replace('static void GetClientRect', 'static void unusedGetClientRect')
    spy = spy.replace('static void FillRect', 'static void unusedFillRect')
    spy = spy.replace('static LRESULT SendDlgItemMessageA', API + '\nstatic LRESULT SendDlgItemMessageA')
    spy = spy.replace('currentMode:6;', 'currentMode:selected;')
    return '\n'.join((spy, c_function(files['menu_values.inc'], 'wsMenuMapConcealed'),
                      c_function(files['menu_values.inc'], 'wsMenuPaintConcealed'),
                      files['island_rotation_preview.h'], files['menu_atlas.inc'],
                      files['menu_preview.inc'], c_function(files['world_menu_preview.inc'], 'paintPreview'),
                      MAIN))


class Preview(unittest.TestCase):
    def test_staged_chart_gestures_filters_and_all_rotated_pixel_hits(self):
        compiler = native_compiler()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            driver = path / 'chart.c'
            driver.write_text(native_driver(staged_preview()), encoding='utf-8')
            exe = path / ('chart.exe' if os.name == 'nt' else 'chart')
            build = subprocess.run([*compiler, '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                                    '-Wno-misleading-indentation', '-Wno-unused-function',
                                    str(driver), '-o', str(exe)], capture_output=True, text=True, timeout=90)
            self.assertEqual(build.returncode, 0, build.stderr)
            check = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(check.returncode, 0, check.stderr)
