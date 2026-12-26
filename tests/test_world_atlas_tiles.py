"""Portable single-player chart tests. No game files or installed game needed."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from navy_fixture import fixture_compiler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from anno1503_overhaul.world_atlas_tiles import apply_atlas_tiles
from anno1503_overhaul.world_options import PRIVATE, authored
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


NATIVE = r'''
#undef NDEBUG
#include <assert.h>
#include "start_visibility_chart.h"

static WSChartCore fresh(uint32_t side,uint32_t policy){
 unsigned char guid[16]={42};
 WSChartCore c={0};
 assert(wsChartCoreNew(&c,side,side,0,policy,guid));
 assert(c.tileBits&&c.tileBytes==side*side/8);
 return c;
}

static void disk(void){
 WSChartCore c=fresh(256,0x1000);
 unsigned char scratch[8194]={0};
 scratch[0]=scratch[8193]=197;
 const float spans[][5]={
  {0,0,0,0,48},{255.875f,255.501f,255.875f,255.501f,56},
  {127.5f,123.5f,127.5f,123.5f,48},{127.125f,128.75f,127.125f,128.75f,64},
  {68,71,143.5f,117.25f,72},{1.0f,1.0f,238.25f,255.99f,48},
  {5.5f,6.5f,5.5f,6.5f,0},{16.5f,11.5f,186.5f,206.5f,5}
 };
 for(unsigned i=0;i<sizeof spans/sizeof *spans;i++){
  const float*s=spans[i];
  memset(scratch+1,0,c.tileBytes);
  assert(wsAtlasMarkTiles(&c,scratch+1,s[0],s[1],s[2],s[3],s[4]));
  assert(scratch[0]==197&&scratch[8193]==197);
  for(uint32_t z=0;z<c.height;z++)for(uint32_t x=0;x<c.width;x++){
   float u=(float)x+0.5f,v=(float)z+0.5f;
   float dx=u<s[0]?s[0]-u:u>s[2]?u-s[2]:0,dz=v<s[1]?s[1]-v:v>s[3]?v-s[3]:0;
   uint32_t n=z*c.width+x;
   int expected=dx*dx+dz*dz<=s[4]*s[4];
   assert(!!(scratch[1+(n>>3)]&(1u<<(n&7)))==expected);
   assert(!wsAtlasTilePoint(&c,u,v));
  }
 }
 assert(wsAtlasMarkTiles(&c,c.tileBits,64.5f,64.5f,64.5f,64.5f,48));
 assert(wsAtlasMarkTiles(&c,c.tileBits,192,192,192,192,48));
 assert(wsAtlasTilePoint(&c,112.99f,64)&&!wsAtlasTilePoint(&c,113,64));
 assert(wsAtlasTilePoint(&c,192,192)&&!wsAtlasTilePoint(&c,NAN,192));
 assert(!wsAtlasTilePoint(&c,256,1)&&!wsAtlasTilePoint(&c,0,-0.01f));
 memset(scratch+1,0,c.tileBytes);
 assert(!wsAtlasMarkTiles(&c,scratch+1,0,0,NAN,20,48));
 assert(!wsAtlasMarkTiles(&c,scratch+1,20,20,19,20,48));
 assert(!wsAtlasMarkTiles(&c,scratch+1,0,0,256,20,48));
 assert(!wsAtlasMarkTiles(&c,scratch+1,0,0,20,20,-1));
 assert(!wsAtlasMarkTiles(&c,scratch+1,0,0,20,20,INFINITY));
 assert(wsChZero(scratch+1,c.tileBytes));
 wsChartCoreFree(&c);
}

static void seal(unsigned char*b,uint32_t size){
 wsChPut64(b+72,wsChHash(b+128,size-128));
 wsChPut64(b+80,0);
 wsChPut64(b+80,wsChHash(b,128));
}
static void refused(unsigned char*b,uint32_t size){
 WSChartCore c,prior;
 memset(&c,0xa5,sizeof c);
 memcpy(&prior,&c,sizeof c);
 seal(b,size);
 assert(!wsChartCoreDecode(b,size,&c,0,0)&&!memcmp(&c,&prior,sizeof c));
}
static void invalid(void){
 WSChartCore c=fresh(256,0x1000);
 unsigned char*b=NULL;
 uint32_t size=0;
 c.tileBits[0]=1;
 assert(!wsChartCoreEncode(&c,&b,&size,0,0));
 c.bits[0]=1;
 assert(wsChartCoreEncode(&c,&b,&size,0,0));
 uint32_t offset=128+c.bitBytes;
 assert(wsCh32(b+112)==8192);
 b[108]++;refused(b,size);b[108]--;
 b[116]=1;refused(b,size);b[116]=0;
 b[offset+1]=1;refused(b,size);b[offset+1]=0;
 wsChPut32(b+28,0x2000);refused(b,size);wsChPut32(b+28,0x1000);
 wsChPut32(b+112,UINT32_MAX);refused(b,size);
 wsChPut32(b+112,c.tileBytes-1);refused(b,size);
 wsChPut32(b+112,c.tileBytes);wsChPut32(b+60,size-129);refused(b,size-1);
 free(b);
 wsChartCoreFree(&c);
}

static void migration(void){
 for(uint32_t code=1;code<=6;code++){
  WSChartCore c=fresh(256,code<<12),loaded={0};
  unsigned char*b=NULL,*again=NULL;
  uint32_t size=0,n=0;
  assert(wsChartCoreEncode(&c,&b,&size,0,0));
  /* Exact old header, a single known 8x8 block, no fine data. */
  assert(wsChZero(b+108,20)&&size==128+c.bitBytes+8);
  b[128]=2;seal(b,size);
  assert(wsChartCoreDecode(b,size,&loaded,0,0));
  if(code==1||code==4){
   for(unsigned z=0;z<256;z++)for(unsigned x=0;x<256;x++)
    assert(wsAtlasTilePoint(&loaded,(float)x,(float)z)==(z<8&&x>=8&&x<16));
  }
  assert(wsChartCoreEncode(&loaded,&again,&n,0,0)&&size==n&&!memcmp(b,again,n));
  free(b);free(again);
  wsChartCoreFree(&loaded);wsChartCoreFree(&c);
 }
}

static void persist(void){
 for(uint32_t width=256;width<=2048;width*=2){
  WSChartCore c=fresh(width,width==512?0x4000:0x1000),loaded={0};
  unsigned char*b=NULL,*again=NULL;
  uint32_t size=0,n=0;
  assert(wsChartMapShape(&c,32,32)&&wsChartMapPut(&c,23,33));
  WSChartCell cell={{1},0,3,3,0,77,1,0};
  assert(wsChartCellSet(&c,42,42,&cell));
  assert(wsChartCoreMark(&c,64.5f,64.5f,64.5f,64.5f));
  assert(wsAtlasMarkTiles(&c,c.tileBits,64.5f,64.5f,64.5f,64.5f,48));
  assert(wsChartCorePoint(&c,113,64)&&!wsAtlasTilePoint(&c,113,64));
  assert(wsChartCoreEncode(&c,&b,&size,0,0));
  assert(!memcmp(b+108,"TIL1",4)&&wsCh32(b+112)==width*width/8);
  assert(wsChartCoreDecode(b,size,&loaded,0,0));
  assert(!memcmp(c.tileBits,loaded.tileBits,c.tileBytes));
  assert(wsAtlasTilePoint(&loaded,112,64)&&!wsAtlasTilePoint(&loaded,113,64));
  assert(loaded.mapPixels[23]==33&&loaded.cells[42*width+42].time==77);
  assert(wsChartCoreEncode(&loaded,&again,&n,0,0)&&size==n&&!memcmp(b,again,n));
  free(b);free(again);wsChartCoreFree(&loaded);wsChartCoreFree(&c);
 }
}
int main(int argc,char**argv){
 if(argc!=2)return 1;
 if(!strcmp(argv[1],"disk"))disk();
 else if(!strcmp(argv[1],"migration"))migration();
 else if(!strcmp(argv[1],"invalid"))invalid();
 else if(!strcmp(argv[1],"persist"))persist();
 else return 2;
 return 0;
}
'''


class TileChartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix='anno-atlas-chart-')
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        files = {PRIVATE + 'start_visibility_chart.h': authored('start_visibility_chart.h')}
        apply_atlas_tiles(files)
        for key, data in files.items():
            (work / Path(key).name).write_bytes(data)
        (work / 'tiles.c').write_text(NATIVE, encoding='utf-8')
        cls.exe = work / 'tiles.exe'
        args = [*fixture_compiler(), '-std=c11', '-O2', 'tiles.c', '-o', str(cls.exe)]
        if os.name != 'nt':
            args.append('-lm')
        subprocess.run(args, cwd=work, check=True, timeout=120)

    def test_exact_tile_centres_ship_unit_city_and_extended_ranges(self):
        subprocess.run([self.exe, 'disk'], check=True, timeout=30)

    def test_preserve_old_quadrants_and_all_six_policy_payloads(self):
        subprocess.run([self.exe, 'migration'], check=True, timeout=30)

    def test_reject_invalid_tiles_even_with_recomputed_checksums(self):
        subprocess.run([self.exe, 'invalid'], check=True, timeout=30)

    def test_partial_quadrants_survive_alongside_buildings_and_minimap_on_all_sizes(self):
        subprocess.run([self.exe, 'persist'], check=True, timeout=30)

    def test_reject_unknown_codec_before_installing_inputs(self):
        files = {PRIVATE + 'start_visibility_chart.h': b'changed'}
        before = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_atlas_tiles(files)
        self.assertEqual(files, before)
