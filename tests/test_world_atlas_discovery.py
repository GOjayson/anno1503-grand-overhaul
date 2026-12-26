"""Exercise the actual staged scene, chart and sight readers together."""
import ctypes
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_world_atlas_animals import ANIMALS, apply_atlas_animals
from test_world_atlas_fog import SCENE, apply_atlas_fog, navy_world, sources
from test_world_visibility_native import FIXTURE, NATIVE, ROOT
from anno1503_overhaul.world_atlas_discovery import apply_atlas_discovery
from anno1503_overhaul.world_options import PRIVATE
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


def staged(navy=False):
    files = sources()
    if navy:
        navy_world._chart_sources(files)
    apply_atlas_fog(files)
    apply_atlas_animals(files)
    return files


class DiscoveryStaging(unittest.TestCase):
    def test_ship_observers_keep_the_profile_radius(self):
        for navy in (False, True):
            files = staged(navy)
            apply_atlas_discovery(files)
            radius = b'((s)->radius)' if navy else b'WS_VISIBILITY_SIGHT_RADIUS'
            self.assertIn(b'#define WS_ATLAS_SOURCE_RADIUS(s) ' + radius,
                          files[PRIVATE + 'start_visibility_chart.inc'])

    def test_unknown_scene_commit_refused_without_partial_staging(self):
        files = staged()
        chart = PRIVATE + 'start_visibility_chart.inc'
        files[chart] = files[chart].replace(b'if(memcmp(wsChartActive.bits,', b'if(other(wsChartActive.bits,')
        before = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_atlas_discovery(files)
        self.assertEqual(files, before)


EDGE = r'''
__declspec(dllexport) int geography_sight_case(void){
 WSVisibilityWorld v;
 prepare(wsVisibilityEncode(1,0),1);
 if(spyFailure||!wsVisibilityWorldRead(worldBytes,&v))return 1;
 move_ship(22);
 if(!chartFixtureObserve(100)||fog_state(&v,20,20)!=1||fog_state(&v,128,128)!=3)return 2;
 WSVisibilityChartReadView read;
 if(!wsVisibilityChartReadBegin(&v,&read))return 3;
 int full=wsAtlasBlockFog(&v,32,2,2),distant=wsAtlasBlockFog(&v,32,16,16);
 int partial=wsAtlasBlockFog(&v,32,8,2);
 wsVisibilityChartReadEnd(&read);
 if(full!=1||distant!=3||partial!=2)return 4;
 for(uint32_t i=0;i<wsChartActive.tileBytes;i++)if(wsChartActive.tileBits[i])return 5;
 move_ship(128);
 if(!chartFixtureObserve(200)||fog_state(&v,20,20)!=3||fog_state(&v,128,128)!=1)return 6;
 unsigned char *blob=NULL;uint32_t size=0;char error[128];
 if(!WorldSettingsVisibilitySaveBlob(&blob,&size,error,sizeof error))return 7;
 int staged=WorldSettingsVisibilityStageBlob(blob,size,error,sizeof error);free(blob);
 if(!staged||!WorldSettingsVisibilityApplyBlob(worldBytes,error,sizeof error))return 8;
 if(fog_state(&v,128,128)!=3||!chartFixtureObserve(300)||fog_state(&v,128,128)!=1)return 9;
 return 0;
}
__declspec(dllexport) int huge_edge_case(void){
 WSVisibilityWorld v;
 prepare(0,0);
 wsPut32(worldBytes+0x1d8,2048);wsPut32(worldBytes+0x1dc,2048);
 wsPut32(worldBytes+0x6eec,wsVisibilityEncode(0,0)|0x86);
 if(!WorldSettingsVisibilityStageBlob(0,0,0,0)||!WorldSettingsVisibilityApplyBlob(worldBytes,0,0)||
    !wsVisibilityWorldRead(worldBytes,&v)||v.width!=2048||v.height!=2048)return 1;
 float x=2019.5f,z=2020.5f;
 memcpy(humanShip+0x28,&x,4);memcpy(humanShip+0x30,&z,4);
 if(!chartFixtureObserve(10)||fog_state(&v,2047,2047)!=1||
    fog_state(&v,1971,2020)!=1||fog_state(&v,1970,2020)!=0)return 2;
 x-=300;memcpy(humanShip+0x28,&x,4);
 if(!chartFixtureObserve(11)||fog_state(&v,2047,2047)!=3||
    fog_state(&v,1671,2020)!=1||fog_state(&v,1670,2020)!=0)return 3;
 return 0;
}
__declspec(dllexport) int rejected_scene_case(void){
 WSVisibilityWorld v;
 prepare(wsVisibilityEncode(0,0),1);
 if(spyFailure||!wsVisibilityWorldRead(worldBytes,&v)||!chartFixtureObserve(50))return 1;
 uint32_t generation=wsChartActive.generation;
 uint64_t tiles=wsChHash(wsChartActive.tileBits,wsChartActive.tileBytes);
 chartFixtureHouse(23,23);move_ship(24);
 spyChartProducerCalls=0;spyChartProducerFail=2;
 if(chartFixtureObserve(100)||spyChartProducerCalls!=2)return 2;
 if(wsChartActive.generation!=generation||tiles!=wsChHash(wsChartActive.tileBits,wsChartActive.tileBytes)||
    fog_state(&v,128,128)!=1||fog_state(&v,24,24)!=0)return 3;
 spyChartProducerFail=0;
 if(!chartFixtureObserve(200)||fog_state(&v,128,128)!=3||fog_state(&v,24,24)!=1)return 4;
 return 0;
}
__declspec(dllexport) int invalid_minimap_case(void){
 prepare(wsVisibilityEncode(0,0),1);
 int32_t rect[4]={0,0,256,256};
 /* The native renderer produces an out-of-range palette value. Even
  * during a failed frame, no raw terrain can remain in the bitmap. */
 spyMapOwnerColor=10;
 if(WorldSettingsVisibilityCreateMap(mapBytes,3,rect)||spyFailure||!spyCalls)return 1;
 for(unsigned i=0;i<64*64;i++)if(pixelBytes[i]!=0x90)return 2;
 spyMapOwnerColor=8;
 if(WorldSettingsVisibilityCreateMap(mapBytes,3,rect)!=0x1236||spyFailure||
    pixelBytes[0]!=0x90||pixelBytes[32*64+32]!=0x8b)return 3;
 return 0;
}
__declspec(dllexport) int fine_minimap_case(int reveal){
 WSVisibilityWorld v;WSVisibilityDrawContext c;
 prepare(wsVisibilityEncode(0,reveal),1);
 ptr(worldBytes+0x220,mapBytes);spyMapPartial=1;
 if(spyFailure||!wsVisibilityWorldRead(worldBytes,&v))return 1;
 /* Both ship positions touch exactly the same 8x8 blocks. Newly
  * charted minimap samples include tiles (126,50) and (138,62). */
 float x=98.75f,z=90.0f;
 memcpy(humanShip+0x28,&x,4);memcpy(humanShip+0x30,&z,4);
 int32_t empty[4]={0};
 if(WorldSettingsVisibilityCreateMap(mapBytes,0,empty)!=0x1236||spyFailure||
    pixelBytes[12*64+31]!=0x90||pixelBytes[15*64+34]!=0x90)return 2;
 unsigned char coarse[128];
 if(wsChartActive.bitBytes!=sizeof coarse)return 3;
 memcpy(coarse,wsChartActive.bits,sizeof coarse);
 x+=0.5f;memcpy(humanShip+0x28,&x,4);
 if(!chartFixtureObserve(100)||memcmp(coarse,wsChartActive.bits,sizeof coarse))return 4;
 if(!wsVisibilityContextRead(&v,&c)||!wsVisibilityChartReadBegin(&v,&c.chart))return 5;
 uint32_t calls=spyCalls;spyMapHeightPixels=0;
 int result=0;
 if(!wsVisibilityMapRefreshFromDraw(&c)||spyFailure||spyCalls!=calls+1||spyMapFlags!=3||
    !spyMapHeightPixels||spyMapHeightPixels>=64*64)result=6;
 /* Compare every pixel, including still-unknown neighbours and the
  * remembered trailing edge, with the union of the two sight circles. */
 for(int j=0;j<64&&!result;j++)for(int i=0;i<64;i++){
  float dx=4*i+2.5f-x,dz=4*j+2.5f-z;
  int known=dx*dx+dz*dz<=48*48||(dx+0.5f)*(dx+0.5f)+dz*dz<=48*48;
  if(pixelBytes[64*j+i]!=(known?0x8b:0x90)){result=7;break;}
 }
 if(!result&&(!wsVisibilityMapRefreshFromDraw(&c)||spyFailure||spyCalls!=calls+1))result=8;
 wsVisibilityChartReadEnd(&c.chart);return result;
}
static int edge_map(WSVisibilityWorld*v){
 WSVisibilityDrawContext c;
 if(!wsVisibilityContextRead(v,&c)||!wsVisibilityFastPrepare(&c,drawRendererBytes))return 0;
 int ok=0;
 if(wsVisibilityChartReadBegin(v,&c.chart)){
  ok=wsVisibilityChartMarkContext(&c);
  wsVisibilityChartReadEnd(&c.chart);
 }
 wsVisibilityFastRelease(&c);return ok;
}
static int block_oracle(WSVisibilityWorld*v,int ship,int maxX,int live){
 WSVisibilityChartReadView read;
 if(!wsVisibilityChartReadBegin(v,&read))return 0;
 int ok=1;
 for(int z=0;z<256;z+=8)for(int x=0;x<256;x+=8){
  int value=-1;
  for(int j=z;j<z+8;j++)for(int i=x;i<x+8;i++){
   int dz=j-96,dx=i-ship,inRange=live&&dx*dx+dz*dz<=48*48;
   int edge=i<99?i-99:(i>maxX?i-maxX:0);
   int charted=edge*edge+dz*dz<=48*48;
   int expected=!charted?0:(v->enemy||inRange?1:3);
   if(value<0)value=expected;
   if(expected!=value)value=2;
   if(wsVisibilityChartPoint(v,i+0.5f,j+0.5f)!=charted||wsAtlasTileFog(v,i,j)!=expected)ok=0;
  }
  if(wsAtlasBlockFog(v,32,x>>3,z>>3)!=value)ok=0;
 }
 wsVisibilityChartReadEnd(&read);return ok;
}
__declspec(dllexport) int edge_case(int reveal){
 WSVisibilityWorld v;
 prepare(wsVisibilityEncode(0,reveal),1);
 if(spyFailure||!wsVisibilityWorldRead(worldBytes,&v))return 1;
 float x=99.5f,z=96.5f;
 memcpy(humanShip+0x28,&x,4);memcpy(humanShip+0x30,&z,4);
 if(!chartFixtureObserve(100)||!block_oracle(&v,99,99,1))return 2;
 if(fog_state(&v,147,96)!=1||fog_state(&v,148,96)!=0)return 3;
 uint32_t first=wsChartActive.generation;
 if(!chartFixtureObserve(101)||wsChartActive.generation!=first)return 4;
 memset(wsAtlasMapDirty,0,sizeof wsAtlasMapDirty);
 x+=1.0f;memcpy(humanShip+0x28,&x,4);
 /* The map can gain history before a scene commits new sight. */
 if(!edge_map(&v)||!block_oracle(&v,99,100,1))return 5;
 if(wsChartActive.generation==first||wsAtlasMapDirty[0]>148||wsAtlasMapDirty[1]>96||
    wsAtlasMapDirty[2]<=148||wsAtlasMapDirty[3]<=96)return 6;
 if(!chartFixtureObserve(102)||!block_oracle(&v,100,100,1))return 7;
 if(fog_state(&v,148,96)!=1||fog_state(&v,149,96)!=0||fog_state(&v,51,96)!=(reveal?1:3))return 8;
 unsigned char*blob=NULL;uint32_t size=0;char error[128];
 if(!WorldSettingsVisibilitySaveBlob(&blob,&size,error,sizeof error))return 9;
 int ok=size>128&&!memcmp(blob+108,"TIL1",4)&&WorldSettingsVisibilityStageBlob(blob,size,error,sizeof error);
 free(blob);
 if(!ok||!WorldSettingsVisibilityApplyBlob(worldBytes,error,sizeof error))return 10;
 if(!block_oracle(&v,100,100,0))return 11;
 if(!chartFixtureObserve(103)||!block_oracle(&v,100,100,1))return 12;
 prepare(wsVisibilityEncode(0,reveal),1);
 if(!wsVisibilityWorldRead(worldBytes,&v)||fog_state(&v,148,96)!=0)return 13;
 return 0;
}
'''


@unittest.skipUnless(os.name == 'nt', 'The native scene uses Windows memory checks.')
class DiscoveryNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            raise unittest.SkipTest('The reviewed local native toolchain is unavailable.')
        temp = tempfile.TemporaryDirectory(prefix='anno-atlas-discovery-')
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        files = staged()
        apply_atlas_discovery(files)
        for name, data in files.items():
            (work / Path(name).name).write_bytes(data)
        scene = SCENE.replace('wsAtlasFogCell(v,v->width>>3,x>>3,z>>3)', 'wsAtlasTileFog(v,x,z)')
        seed = 'wsChartCoreMark(&wsChartActive,20,20,20,20)'
        animals = ANIMALS.replace(seed, '(' + seed + '&&wsAtlasMarkTiles(&wsChartActive,'
                                  'wsChartActive.tileBits,20,20,20,20,48))')
        (work / 'tiles.c').write_text(FIXTURE + scene + animals + EDGE, encoding='utf-8')
        dll = work / 'tiles.dll'
        subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu', '-std=c11', '-O2', '-shared',
                        '-I', NATIVE, 'tiles.c', '-o', dll], cwd=work, check=True, timeout=120)
        cls.lib = ctypes.CDLL(str(dll))
        import _ctypes
        cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)

    def test_every_tile_and_block_before_and_after_a_one_tile_move_and_reload(self):
        for reveal in (0, 1):
            with self.subTest(reveal=reveal):
                self.assertEqual(self.lib.edge_case(reveal), 0)

    def test_minimap_redraws_only_changed_area_then_stays_idle_with_same_coarse_blocks(self):
        for reveal in (0, 1):
            with self.subTest(reveal=reveal):
                self.assertEqual(self.lib.fine_minimap_case(reveal), 0)

    def test_setup_load_and_last_seen_building(self):
        self.assertEqual(self.lib.sight_case(), 0)

    def test_geography_uses_current_sight_without_creating_terra_history(self):
        self.assertEqual(self.lib.geography_sight_case(), 0)

    def test_last_tile_of_a_huge_world(self):
        self.assertEqual(self.lib.huge_edge_case(), 0)

    def test_rejected_frame_preserves_discovery_and_current_sight(self):
        self.assertEqual(self.lib.rejected_scene_case(), 0)

    def test_invalid_minimap_frame_covers_raw_terrain_and_recovers(self):
        self.assertEqual(self.lib.invalid_minimap_case(), 0)

    def test_wildlife_and_markers_with_the_precise_chart(self):
        self.assertEqual(self.lib.marker_case(), 0)
        for reveal in (0, 1):
            for mode in (0, 1, 2):
                with self.subTest(reveal=reveal, mode=mode):
                    self.assertEqual(self.lib.wildlife_case(mode, reveal), 0)
