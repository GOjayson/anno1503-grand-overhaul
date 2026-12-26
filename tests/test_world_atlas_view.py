"""Single-player tile discovery on synthetic, guarded History Edition surfaces."""
import ctypes
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_world_atlas_fog import PRIVATE, ROOT, SOURCE, apply_atlas_fog, sources
from anno1503_overhaul.world_atlas_view import apply_atlas_view
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


VIEW = PRIVATE + 'start_visibility_exploration.inc'


class TileViewStaging(unittest.TestCase):
    def test_only_staged_view_changes_and_unrecognized_loop_is_refused(self):
        files = sources()
        apply_atlas_fog(files)
        old = dict(files)
        apply_atlas_view(files)
        self.assertEqual({name for name in files if old.get(name) != files[name]}, {VIEW})
        old[VIEW] = old[VIEW].replace(b'8u<<level', b'4u<<level')
        before = dict(old)
        with self.assertRaises(RuntimeBuildError):
            apply_atlas_view(old)
        self.assertEqual(old, before)


# Deliberately use an unmistakable marker for remembered spans. The separate
# fog tests check the real palette, while these tests isolate projection and
# the choice of which pixels to write, including the final padded row.
CALLBACKS = r'''
enum { WS_ATLAS_UNCHARTED=0, WS_ATLAS_VISIBLE=1, WS_ATLAS_REMEMBERED=3 };
static uint32_t mode,tileCalls,blockCalls,fault;
static unsigned char wsAtlasBlockFog(const WSVisibilityWorld*v,uint32_t side,uint32_t x,uint32_t z){
 blockCalls++;
 if(beginCalls!=1||endCalls||side!=v->width/8||x>=side||z>=side)fault=1;
 if(!mode)return (unsigned char)wsVisibilityChartPoint(v,(float)(8*x+4),(float)(8*z+4));
 if(mode==3)return WS_ATLAS_REMEMBERED;
 if(mode==1)return 2;
 return (unsigned char)((x+3*z)%4);
}
static unsigned char wsAtlasTileFog(const WSVisibilityWorld*v,uint32_t x,uint32_t z){
 tileCalls++;
 if(beginCalls!=1||endCalls||x>=v->width||z>=v->height||!mode||
    (mode==2&&((x/8)+3*(z/8))%4!=2))fault=1;
 unsigned state=(x+2*z)%3;
 return state==2?WS_ATLAS_REMEMBERED:(unsigned char)state;
}
static void wsAtlasFogRun(unsigned char*row,uint32_t n){
 for(uint32_t i=0;i<n;i++)u32(row+4*i,0x77334455u);
}
'''


ORACLE = r'''
__declspec(dllexport) int geography_case(int reveal,int faulted){
 prepare(79,48,96,71,41,256,0,1.0f,120,120);
 mode=3;tileCalls=blockCalls=fault=0;
 view.map=1;view.enemy=reveal;view.flags=reveal?0x5000u:0x2000u;
 chartFault=faulted;
 int ok=wsVisibilityApplyExploredSea(drawBytes,contextBytes);
 if(ok==!!faulted||fault||!canaries()||tileCalls||beginCalls!=!reveal){dispose();return 1;}
 for(uint32_t y=0;y<height;y++)for(uint32_t x=0;x<rowPixels;x++){
  uint32_t wanted=originalPixel(x,y);
  if(x<viewWidth&&y<viewHeight&&!reveal&&!faulted)wanted=0x77334455u;
  if(wsU32(pixels+((size_t)y*rowPixels+x)*4u)!=wanted){dispose();return 2;}
 }
 dispose();mode=0;return 0;
}
__declspec(dllexport) int tiles_case(uint32_t which){
 uint32_t quarter=which%4,zoom=(which/4)%10,phase=(which/40)%8,side=256u<<(which/320);
 const float scales[]={0.25f,0.5f,1,2,4,0.3f,0.7f,1.1f,3.7f,16};
 double offsets[]={0,0.125,7.5,8,8.5,side/2,side-1,side};
 prepare(79,48,96,71,41,side,quarter,scales[zoom],offsets[phase],offsets[(phase+3)%8]);
 mode=1+(phase%2);tileCalls=blockCalls=fault=0;
 int ok=wsVisibilityApplyExploredSea(drawBytes,contextBytes);
 uint32_t probes=tileCalls;
 mode=0;
 if(!ok||fault||!canaries()||beginCalls!=1||endCalls!=1||blockCalls!=(side/8)*(side/8)||
    probes>viewWidth*viewHeight){dispose();return 1;}
 float a,b,c,d,tx,ty;
 memcpy(&a,drawBytes+0xd8,4);memcpy(&b,drawBytes+0xdc,4);
 memcpy(&c,drawBytes+0xf8,4);memcpy(&d,drawBytes+0xfc,4);
 memcpy(&tx,drawBytes+0x118,4);memcpy(&ty,drawBytes+0x11c,4);
 double determinant=(double)a*d-(double)b*c;
 uint32_t mixedPixels=0;
 for(uint32_t y=0;y<height;y++)for(uint32_t x=0;x<rowPixels;x++){
  uint32_t wanted=originalPixel(x,y);
  if(x<viewWidth&&y<viewHeight){
   double u=x+7.5-tx,v=ty-(y+11.5);
   int32_t i=(int32_t)floor((u*d-v*c)/determinant),j=(int32_t)floor((v*a-u*b)/determinant);
   int state=0;
   if(i>=0&&j>=0&&i<(int32_t)side&&j<(int32_t)side){
    state=(phase%2)?(i/8+3*(j/8))%4:2;
    if(state==2){
     mixedPixels++;
     state=(i+2*j)%3;
     if(state==2)state=3;
    }
   }
   if(!state)wanted=0xff000000u;
   else if(state==3)wanted=0x77334455u;
  }
  if(wsU32(pixels+((size_t)y*rowPixels+x)*4u)!=wanted){dispose();return 2;}
 }
 dispose();
 /* At 16x and well inside the world, consecutive pixels share probes. */
 if(probes>mixedPixels||(zoom==9&&mixedPixels>1000&&probes*2>mixedPixels))return 3;
 return 0;
}
__declspec(dllexport) int uniform_case(void){
 mode=tileCalls=blockCalls=fault=0;
 int result=sea_oracle_case(1111);
 return result?result:(tileCalls||fault?4:0);
}
'''


@unittest.skipUnless(os.name == 'nt', 'The synthetic display surfaces need Windows memory guards.')
class TileViewNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            raise unittest.SkipTest('The reviewed local native toolchain is unavailable.')
        temp = tempfile.TemporaryDirectory(prefix='anno-tile-view-')
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        files = sources()
        apply_atlas_fog(files)
        apply_atlas_view(files)
        (work / Path(VIEW).name).write_bytes(files[VIEW])
        directive = '#include "start_visibility_exploration.inc"'
        # The old bypass case now applies to Geography only with Reveal all.
        source = SOURCE.replace('view.map=mode;view.marked=', 'view.map=mode;view.enemy=mode==1;view.marked=')
        (work / 'tiles.c').write_text(source.replace(directive, CALLBACKS + directive) + ORACLE,
                                      encoding='utf-8')
        dll = work / 'tiles.dll'
        subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu', '-std=c11', '-O2', '-shared',
                        'tiles.c', '-o', dll], cwd=work, check=True, timeout=120)
        cls.lib = ctypes.CDLL(str(dll))
        import _ctypes
        cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)

    def test_partial_blocks_match_independent_pixel_oracle(self):
        for case in range(4 * 4 * 10 * 8):
            with self.subTest(case=case):
                self.assertEqual(self.lib.tiles_case(case), 0)

    def test_uniform_blocks_require_no_tile_queries(self):
        self.assertEqual(self.lib.uniform_case(), 0)

    def test_geography_strict_tints_only_the_viewport_and_never_blacks_the_map(self):
        for reveal, rejected in ((0, 0), (0, 1), (1, 0)):
            self.assertEqual(self.lib.geography_case(reveal, rejected), 0)

    def test_surface_and_projection_guards(self):
        for case in range(18):
            with self.subTest(case=case):
                self.assertEqual(self.lib.sea_guard_case(case), 0)
