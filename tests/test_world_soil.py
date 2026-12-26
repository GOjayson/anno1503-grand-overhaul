"""Crop and soil indicators on a synthetic, pitched single-player viewport."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from test_world_options_menu import native_compiler
from anno1503_overhaul.world_atlas import atlas_source
from anno1503_overhaul.world_options import PRIVATE, apply_options
from anno1503_overhaul.navy_world import _original_sources
from anno1503_overhaul.world_soil import apply_soil_guide
from anno1503_overhaul.world_atlas import apply_atlas_editor


DRIVER = r'''
#include <math.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#endif
#define CHECK(e) do{if(!(e)){fprintf(stderr,"%d %s\n",__LINE__,#e);return 1;}}while(0)
typedef struct {int marked;uint32_t width,height,viewer;int map;unsigned char*world;} WSVisibilityWorld;
typedef struct {void*object;uint32_t x,y,width,height,discovered;} WSVisibilityIsland;
typedef struct {WSVisibilityWorld view;int viewport[4];int rowPixels;unsigned char*pixels;} WSVisibilityExplorationSurface;
#define WS_VISIBILITY_ISLAND_LIMIT 1
#define WS_OPTIONAL_CROPS 0xff6u
static uint32_t cropMasks[]={0x18000,0xf009,0xf949,0xf06b,0xf6b9,0xf04d};
static unsigned char heights[81],fert[64],world[0x6648];
static int charted=1,climate=2,known=1,called;
static int wsVisibilityChartPoint(const WSVisibilityWorld*v,float x,float y){(void)v;(void)x;(void)y;return charted;}
static int wsCertRead(const void*p,void*d,size_t n){memcpy(d,p,n);return 1;}
static void*wsCertPointer(void*p,int off){(void)p;return off==0x20?heights:fert;}
static int wsVisibilityIslandRead(const WSVisibilityWorld*v,unsigned id,WSVisibilityIsland*p){
 (void)v;(void)id;*p=(WSVisibilityIsland){world,8,8,8,8,(uint32_t)known};return 1;
}
static int wsCertCall(void*p,int off,int prop,int x,int y,uintptr_t*out){
 (void)p;(void)off;(void)x;(void)y;called++;*out=prop==7?climate:0xf949;return 1;
}
#ifdef _WIN32
static int ownerOk=1;
static int wsVisibilityExplorationSurfaceSame(const WSVisibilityExplorationSurface*s){(void)s;return ownerOk;}
static void wsVisibilityExplorationWorldAt(const WSVisibilityExplorationSurface*s,unsigned x,unsigned y,double*u,double*v){
 (void)s;(void)x;(void)y;*u=11.2;*v=10.4;
}
static int cursor(POINT*p){p->x=30;p->y=110;return 1;}
#define GetActiveWindow() ((HWND)1)
#define GetForegroundWindow() ((HWND)1)
#define GetCursorPos(pt) cursor(pt)
#define ScreenToClient(w,p) (1)
#endif
#include "soil_guide.inc"
int main(void){
 WSVisibilityWorld v={1,256,256,0,0,world};
 void*addr=world;memcpy(world+0x6640,&addr,sizeof addr);
 WSSoilSample q;
 char title[96],crops[144];
 heights[21]=48;fert[19]=0xbc;
 CHECK(wsSoilSample(&v,11.2,10.4,&q)&&q.soil==12&&q.bonuses==0x940);
 wsSoilText(&q,title,crops);
 CHECK(strstr(title,"Grain")&&strstr(title,"Potatoes")&&strstr(title,"Hemp"));
 CHECK(strstr(crops,"Grapes, Hops, Herbs")&&!strstr(crops,"Potatoes"));
 called=0;charted=0;
 CHECK(!wsSoilSample(&v,11.2,10.4,&q)&&!called);
 charted=1;known=2;
 CHECK(!wsSoilSample(&v,11.2,10.4,&q)&&!called);
 v.map=1;CHECK(!wsSoilSample(&v,11.2,10.4,&q)&&!called);
 known=1;CHECK(!wsSoilSample(&v,12,10,&q)&&!called);
 CHECK(!wsSoilSample(&v,-1,10,&q)&&!wsSoilSample(&v,NAN,10,&q)&&!called);
 climate=0;CHECK(wsSoilSample(&v,11.2,10.4,&q)&&!q.soil&&!q.bonuses);
 wsSoilText(&q,title,crops);CHECK(!strstr(title,"Grain")&&strstr(crops,"None"));
 climate=2;v.map=2;CHECK(wsSoilSample(&v,11.2,10.4,&q));
 v.marked=0;CHECK(!wsSoilSample(&v,11.2,10.4,&q));v.marked=1;
 unsigned char dst[3*12];memset(dst,0xaa,sizeof dst);
 uint32_t rgb[]={0xff112233,0x76543210};
 wsSoilBlit(dst,2,3,3,rgb,2,1,1,0);wsSoilBlit(dst,2,3,3,rgb,2,1,-1,2);
 wsSoilBlit(dst,2,3,3,rgb,2,1,0,1);
 for(int i=0;i<36;i++)CHECK(dst[i]==(i>=12&&i<20&&i%4!=3?((unsigned char*)rgb)[i-12]:0xaa));
#ifdef _WIN32
 static unsigned char pixels[4*817*600];
 WSVisibilityExplorationSurface s={v,{0,0,800,600},817,pixels};
 memset(pixels,0xaa,sizeof pixels);
 ownerOk=0;wsSoilDraw(&s);
 for(size_t i=0;i<sizeof pixels;i++)CHECK(pixels[i]==0xaa);
 ownerOk=1;wsSoilDraw(&s);
 int painted=0;
 for(unsigned y=0;y<600;y++)for(unsigned x=0;x<817;x++){
  unsigned char*pixel=pixels+4*(817*y+x);
  CHECK(pixel[3]==0xaa);
  if(pixel[0]!=0xaa){CHECK(x>=48&&x<524&&y>=130&&y<196);painted++;}
 }
 CHECK(painted>20000);
#endif
 return 0;
}
'''


class SoilGuide(unittest.TestCase):
    def test_projected_sample_discovery_and_pitch(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source = atlas_source('soil_guide.inc').decode()
            if os.name != 'nt':
                source = source.split('static int wsSoilHeld')[0] + 'static void wsSoilBlit' + (
                    source.split('static void wsSoilBlit')[1].split('static void wsSoilDraw')[0])
            (folder/'soil_guide.inc').write_text(source, encoding='ascii')
            (folder/'sample.c').write_text(DRIVER, encoding='ascii')
            exe = folder/('sample.exe' if os.name=='nt' else 'sample')
            args = [*native_compiler(), '-std=c11', '-O2', '-Werror', '-Wall', '-Wno-unused-function',
                    'sample.c', '-o', str(exe)]
            if os.name == 'nt':
                args += ['-lgdi32', '-luser32']
            for cmd in (args, [str(exe)]):
                result = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=100)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_island_details_separate_staples_from_bonuses(self):
        files = apply_options(_original_sources())
        apply_atlas_editor(files)
        apply_soil_guide(files)
        details = files[PRIVATE+'menu_island_text.inc']
        self.assertIn(b'd->fertileLand&&p->climate', details)
        self.assertIn(b'Grain, Potatoes, Hemp', details)
        self.assertIn(b'p->cropMask&0xff6u', details)
        self.assertIn(b'"Staple crops",0x1009', files[PRIVATE+'menu_atlas.inc'])
