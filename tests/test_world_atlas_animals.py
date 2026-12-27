"""Synthetic single-player wildlife dispatch on the current Atlas sources."""

import ctypes
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_world_atlas_fog import apply_atlas_fog, navy_world, sources
from test_world_visibility_native import FIXTURE, NATIVE, ROOT
from anno1503_overhaul.world_atlas_animals import apply_atlas_animals
from anno1503_overhaul.world_options import PRIVATE
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


class AnimalStagingTests(unittest.TestCase):
    def test_only_approved_actor_paths_change(self):
        for navy in (False, True):
            files = sources()
            if navy:
                navy_world._chart_sources(files)
            apply_atlas_fog(files)
            old = dict(files)
            apply_atlas_animals(files)
            changed = {k.removeprefix(PRIVATE) for k, v in files.items() if old.get(k) != v}
            self.assertEqual(changed, {'start_visibility_runtime.inc', 'start_visibility_vision.inc'})
            with self.assertRaises(RuntimeBuildError):
                apply_atlas_animals(files)

    def test_rejects_mismatched_runtime_before_changing_either_input(self):
        files = sources()
        files[PRIVATE + 'start_visibility_runtime.inc'] = b'unknown'
        old = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_atlas_animals(files)
        self.assertEqual(old, files)


ANIMALS = r'''
static int wildlife_dispatch(int show){
 const uint32_t kinds[]={0xf0ed0u,0xf13d0u,0xf1738u,0xf0570u,0xf0260u,0xf0bc0u};
 for(int i=0;i<6;i++){
  memset(actorBytes,0,sizeof actorBytes);ptr(actorBytes,moduleBytes+kinds[i]);
  int simple=i>=4;float pos=20;
  ptr(actorBytes+(simple?0x48:0x28),worldBytes);
  if(!simple)ptr(actorBytes+0x30,islandBytes);
  memcpy(actorBytes+(simple?0x2c:0x40),&pos,4);memcpy(actorBytes+(simple?0x34:0x48),&pos,4);
  unsigned char before[sizeof actorBytes];memcpy(before,actorBytes,sizeof actorBytes);
  spyAnimalCalls=spyResidentCalls=0;
  if(i<3){
   if(WorldSettingsVisibilityDrawWildlife(actorBytes,71,tableBytes)!=(show?(i?0x2232u:0x2231u):0u))return 10+i;
   if(WorldSettingsVisibilityDrawWildlifeClipped(actorBytes,71,tableBytes)!=(show?0x2233u:0u))return 20+i;
   if(spyAnimalCalls!=(show?2u:0u))return 30+i;
  }
  if(WorldSettingsVisibilityDispatchResident100(actorBytes,71,tableBytes)!=(show?0x3344u:0u))return 40+i;
  if(WorldSettingsVisibilityDispatchResident108(actorBytes,71,tableBytes)!=(show?0x3344u:0u))return 50+i;
  if(spyResidentCalls!=(show?2u:0u)||spyFailure||memcmp(before,actorBytes,sizeof actorBytes))return 60+i;
 }
 return 0;
}
static int wildlife_pick(int show){
 WSVisibilityWorld v;WSVisibilityDrawContext c;
 if(!wsVisibilityWorldRead(worldBytes,&v)||!wsVisibilityContextRead(&v,&c)||
    !wsVisibilityFastPrepare(&c,drawRendererBytes))return 1;
 uint32_t generation=wsChartActive.generation;
 wsVisibilityDrawContext=&c;
 if(!wsVisibilityChartBeginDraw(&c,listBytes,100,drawRendererBytes,1)){
  wsVisibilityDrawContext=0;wsVisibilityFastRelease(&c);return 2;
 }
 int result=wildlife_dispatch(show);
 if(!wsVisibilityChartEndDraw(&c)||wsChartActive.generation!=generation)result=3;
 wsVisibilityDrawContext=0;wsVisibilityFastRelease(&c);
 return result;
}
__declspec(dllexport) int wildlife_case(int map,int reveal){
 if(map<0){prepare(0,0);return wildlife_dispatch(1);}
 prepare(wsVisibilityEncode(map,reveal),1);
 if(spyFailure)return 1;
 if(!map){
  int result=wildlife_dispatch(0);if(result)return result;
  /* Neither a near ship nor picking can make an unknown square visible
   * during a hit test. A subsequent observation creates the known square. */
  float x=20;memcpy(humanShip+0x28,&x,4);memcpy(humanShip+0x30,&x,4);
  result=wildlife_pick(0);if(result)return 100+result;
  if(!wsChartCoreMark(&wsChartActive,20,20,20,20))return 2;
 }
 float z=20;memcpy(humanShip+0x30,&z,4);
 const float observer[]={20,68,68.25f,180,21};
 for(int i=0;i<5;i++){
  memcpy(humanShip+0x28,&observer[i],4);
  int show=reveal||observer[i]<=68;
  int result=wildlife_pick(show);if(result)return 200+200*i+result;
  result=wildlife_dispatch(show);if(result)return 300+200*i+result;
 }
 return 0;
}
__declspec(dllexport) int marker_case(void){
 prepare(wsVisibilityEncode(0,0),1);
 if(!wsChartCoreMark(&wsChartActive,20,20,20,20))return 1;
 float x=20;
 for(int ore=0;ore<=1;ore++){
  ptr(actorBytes,moduleBytes+(ore?0xf58e8:0xf66d0));ptr(actorBytes+0x10,ore?islandBytes:worldBytes);
  memcpy(actorBytes+0x20,&x,4);memcpy(actorBytes+0x28,&x,4);
  if(WorldSettingsVisibilityDispatchOccurrence100(actorBytes,71,tableBytes,5)!=0x3345u)return 2+ore;
 }
 ptr(actorBytes,moduleBytes+0xeb9b0);ptr(actorBytes+0x28,worldBytes);ptr(actorBytes+0xb8,humanBytes);
 if(WorldSettingsVisibilityDispatchResident100(actorBytes,71,tableBytes)!=0x3344u)return 4;
 return spyFailure?5:0;
}
'''


@unittest.skipUnless(os.name == 'nt', 'The synthetic visibility fixture requires Windows memory checks.')
class AnimalNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            raise unittest.SkipTest('The reviewed local native toolchain is unavailable.')
        temp = tempfile.TemporaryDirectory(prefix='anno-atlas-animals-')
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        files = sources()
        apply_atlas_fog(files)
        apply_atlas_animals(files)
        for name, data in files.items():
            (work / Path(name).name).write_bytes(data)
        (work / 'animals.c').write_text(FIXTURE + ANIMALS, encoding='utf-8')
        dll = work / 'animals.dll'
        subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu', '-std=c11', '-O2', '-shared',
                        '-I', NATIVE, 'animals.c', '-o', dll], cwd=work, check=True, timeout=120)
        cls.lib = ctypes.CDLL(str(dll))
        import _ctypes
        cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)

    def test_wildlife_leaves_sight_and_returns_in_each_strict_mode(self):
        for mode in range(3):
            with self.subTest(mode=mode):
                self.assertEqual(self.lib.wildlife_case(mode, 0), 0)

    def test_original_and_reveal_all_still_respect_chart_policy(self):
        for mode in (-1, 0, 1, 2):
            with self.subTest(mode=mode):
                self.assertEqual(self.lib.wildlife_case(mode, 1), 0)

    def test_whale_and_ore_markers_pack_animals_and_ships(self):
        self.assertEqual(self.lib.marker_case(), 0)
        self.assertEqual(self.lib.memory_case(17), 0)
        self.assertEqual(self.lib.memory_case(18), 0)
        self.assertEqual(self.lib.scoped_reads_case(2), 0)
