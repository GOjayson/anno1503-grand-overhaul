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
from anno1503_overhaul.world_atlas import apply_singleplayer_atlas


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
static void*wsCertPointer(void*p,int off){
 if(p==world)return off==0x20?heights:fert;
 void*v;memcpy(&v,(unsigned char*)p+off,sizeof v);return v;
}
static void put(unsigned char*p,int off,void*v){memcpy(p+off,&v,sizeof v);}
static int wsVisibilityIslandRead(const WSVisibilityWorld*v,unsigned id,WSVisibilityIsland*p){
 (void)v;(void)id;*p=(WSVisibilityIsland){world,8,8,8,8,(uint32_t)known};return 1;
}
static int wsCertCall(void*p,int off,int prop,int x,int y,uintptr_t*out){
 (void)p;(void)off;(void)x;(void)y;called++;*out=prop==7?climate:0xf949;return 1;
}
#include "soil_row.inc"
static int checkBar(WSVisibilityWorld v){
 static unsigned char module[0xb0000],game[0xc03f0],city[0x60],bar[0x2f0],tiles[2][0x58];
 unsigned char*view=game+0x78;
 put(game,0,module+0xa1788);put(game,0x28,world);put(game,0xc03e8,city);
 put(view,0,module+0xa0c98);put(view,0x18,world);
 put(city,0,module+0xa19c0);put(city,0x18,world);put(city,0x28,bar);
 put(bar,0,module+0xaa140);put(bar,0x10,game);put(bar,0x20,world);
 uint16_t pos[]={11,10},slots[]={62,64,67,65535};
 int rect[]={0,1223,1463,1293};
 memcpy(city+0x52,pos,sizeof pos);memcpy(bar+0x190,rect,sizeof rect);memcpy(bar+0x2e0,slots,sizeof slots);
 for(int i=0;i<2;i++){
  int item[]={547+i*40,1260,30,30};
  put(bar,0x258+i*8,tiles[i]);put(tiles[i],0x40,bar);
  memcpy(tiles[i]+0x18,item,sizeof item);
 }
 WSSoilRow a,b;v.map=0;
 CHECK(wsSoilPlacement(&v,view,game,module,&a));
 CHECK(a.x==667&&a.y==1260&&a.side==30&&a.stride==40&&a.bottom==1293);
 fert[19]=0;heights[21]=0;
 CHECK(wsSoilPlacement(&v,view,game,module,&b)&&!memcmp(&a,&b,sizeof a));
 charted=0;CHECK(!wsSoilPlacement(&v,view,game,module,&b));
 charted=1;known=0;CHECK(!wsSoilPlacement(&v,view,game,module,&b));
 known=1;city[8]=255;CHECK(!wsSoilPlacement(&v,view,game,module,&b));city[8]=0;
 climate=0;CHECK(!wsSoilPlacement(&v,view,game,module,&b));
 climate=4;CHECK(!wsSoilPlacement(&v,view,game,module,&b));
 uint16_t jungle[]={60,61,65,66};memcpy(bar+0x2e0,jungle,sizeof jungle);
 CHECK(wsSoilPlacement(&v,view,game,module,&b)&&b.x==707);
 rect[2]=826;memcpy(bar+0x190,rect,sizeof rect);
 CHECK(wsSoilPlacement(&v,view,game,module,&b)&&b.x==427);
 put(tiles[0],0x40,world);CHECK(!wsSoilPlacement(&v,view,game,module,&b));
 uint32_t art[3][900]={{0}};
 for(int i=0;i<3;i++){
  art[i][0]=0x123450+i;
  CHECK(wsSoilPixel(art,40*i,0)==0xff123450u+i);
  for(int j=1;j<=28;j++)CHECK(wsSoilPixel(art,40*i+26,j)==0xff21e900u);
  CHECK(wsSoilPixel(art,40*i+29,20)==0xff000000u);
  if(i<2)CHECK(!wsSoilPixel(art,40*i+33,0));
 }
 return 0;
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
 ownerOk=1;known=0;wsSoilDraw(&s);
 for(size_t i=0;i<sizeof pixels;i++)CHECK(pixels[i]==0xaa);
 known=1;v.map=0;s.view=v;charted=0;wsSoilDraw(&s);
 for(size_t i=0;i<sizeof pixels;i++)CHECK(pixels[i]==0xaa);
 charted=1;wsSoilDraw(&s);
 int painted=0;
 for(unsigned y=0;y<600;y++)for(unsigned x=0;x<817;x++){
  unsigned char*pixel=pixels+4*(817*y+x);
  CHECK(pixel[3]==0xaa);
  if(pixel[0]!=0xaa){CHECK(x>=48&&x<524&&y>=130&&y<196);painted++;}
 }
 CHECK(painted>20000);
#endif
 CHECK(checkBar(v)==0);
 return 0;
}
'''


class SoilGuide(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'The status bar uses Windows layers')
    def test_inactive_inline_layer_at_native_and_scaled_resolutions(self):
        source = r'''
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"%d %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {int marked;} WSVisibilityWorld;
#define WS_CERT_MODULE(n) NULL
static int wsSoilArt(uint32_t pixels[3][900]){(void)pixels;return 0;}
#include "soil_row.inc"
static int wsSoilPlacement(const WSVisibilityWorld*v,void*c,void*d,unsigned char*f,WSSoilRow*r){
 (void)v;(void)c;(void)d;(void)f;(void)r;return 0;
}
#include "soil_status.inc"
int main(void){
 HWND before=GetActiveWindow();
 HWND owner=CreateWindowExW(0,L"STATIC",L"",WS_POPUP,0,0,1600,1293,NULL,NULL,NULL,NULL);
 HWND layer=CreateWindowExW(WS_EX_LAYERED|WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW,
     L"STATIC",L"",WS_POPUP,0,0,0,0,owner,NULL,NULL,NULL);
 CHECK(owner&&layer);
 uint32_t art[3][900]={{0}};
 WSSoilRow r={667,1260,40,30,1293,1463};
 for(int i=2;i<=4;i++){
  int height=(1293*i+1)/2;
  POINT pt={MulDiv(r.x,height,r.bottom),MulDiv(r.y,height,r.bottom)};
  CHECK(wsSoilPaint(layer,&r,art,pt,height));
  RECT rect;
  CHECK(GetWindowRect(layer,&rect)&&rect.left==pt.x&&rect.top==pt.y);
  CHECK(rect.right-rect.left==55*i&&rect.bottom-rect.top==15*i);
  CHECK(GetActiveWindow()==before&&!IsWindowVisible(layer));
 }
 DestroyWindow(layer);DestroyWindow(owner);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            row = atlas_source('soil_row.inc').decode()
            row = row[:row.index('static int wsSoilPlacement')] + row[row.index('static uint32_t wsSoilPixel'):]
            (folder/'soil_row.inc').write_text(row, encoding='ascii')
            (folder/'soil_status.inc').write_bytes(atlas_source('soil_status.inc'))
            (folder/'layer.c').write_text(source, encoding='ascii')
            exe = folder/'layer.exe'
            subprocess.run([*native_compiler(), '-std=c11', '-O2', '-Werror', '-Wall', '-Wno-unused-function',
                            'layer.c', '-o', str(exe), '-lgdi32', '-luser32'], cwd=folder, check=True, timeout=100)
            subprocess.run([str(exe)], cwd=folder, check=True, timeout=30)

    def test_projected_sample_discovery_and_pitch(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source = atlas_source('soil_guide.inc').decode()
            if os.name != 'nt':
                source = source.split('static int wsSoilHeld')[0] + 'static void wsSoilBlit' + (
                    source.split('static void wsSoilBlit')[1].split('#include "soil_art.inc"')[0])
            # Compile the portable status placement code in the driver above.
            source = source.replace('#include "soil_art.inc"', '').replace('#include "soil_row.inc"', '')
            source = source.replace('#include "soil_status.inc"', '')
            (folder/'soil_row.inc').write_bytes(atlas_source('soil_row.inc'))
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
        apply_singleplayer_atlas(files)
        apply_soil_guide(files)
        details = files[PRIVATE+'menu_island_text.inc']
        self.assertIn(b'd->fertileLand&&p->climate', details)
        self.assertIn(b'Grain, Potatoes, Hemp', details)
        self.assertIn(b'p->cropMask&0xff6u', details)
        self.assertIn(b'"Staple crops",0x1009', files[PRIVATE+'menu_atlas.inc'])
