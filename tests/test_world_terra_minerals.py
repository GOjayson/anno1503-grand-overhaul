"""Staged single-player mineral visibility, using synthetic HE draw adapters."""
import ctypes
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_navy_world import sources
from test_world_visibility_minerals import _fixture
from test_world_visibility_native import NATIVE, ROOT
from anno1503_overhaul import navy_world
from anno1503_overhaul.world_mineral_visibility import terra_runtime
from anno1503_overhaul.world_options import PRIVATE, authored, replace


RUNTIME = 'start_visibility_runtime.inc'

# Dispatch the same deposit four times in one world. Move from unknown to
# foreign-only, then discovered by both and finally discovered by us alone.
# Return one bit per call reaching HE's draw routine, or a negative setup error.
CASES = r'''
__declspec(dllexport) int terra_draws(int map,int enemy,int fast,int charted,unsigned viewer){
 prepare(map<0?0:wsVisibilityEncode(map,enemy),1);
 if(map<0)worldBytes[0x6ee9]=1;
 if(!WorldSettingsVisibilityWorldLoaded(worldBytes,0,0)||worldBytes[0x6ee9]!=1)return -1;
 if(viewer){
  wsPut32(worldBytes+0x1e4,viewer);
  if(!WorldSettingsVisibilityStageBlob(0,0,0,0)||!WorldSettingsVisibilityApplyBlob(worldBytes,0,0))return -2;
 }
 if(charted&&!wsChartCoreMark(&wsChartActive,20,20,20,20))return -3;
 ptr(actorBytes,moduleBytes+0xf58e8u);ptr(actorBytes+0x10,islandBytes);
 float p=20.0f;memcpy(actorBytes+0x20,&p,4);memcpy(actorBytes+0x28,&p,4);
 wsPut32(actorBytes+0x38,512000u);
 WSVisibilityWorld v;WSVisibilityDrawContext c={0};
 if(fast){
  ptr(worldBytes+0x200,catalogueBytes);ptr(catalogueBytes,moduleBytes+0x20300u);
  ptr(moduleBytes+0x20300u+0xe8,moduleBytes+0xb4d0u);
  if(!wsVisibilityWorldRead(worldBytes,&v)||!wsVisibilityContextRead(&v,&c)||
     !wsVisibilityFastPrepare(&c,drawRendererBytes))return -4;
  if(!wsVisibilityChartReadBegin(&v,&c.chart)){wsVisibilityFastRelease(&c);return -5;}
  wsVisibilityDrawContext=&c;
 }
 unsigned own=1u<<viewer,foreign=viewer?1u:8u,masks[]={0,foreign,own|foreign,own};
 int result=0;
 for(unsigned i=0;i<4;i++){
  wsPut32(actorBytes+0x3c,masks[i]);
  unsigned before=spyResidentCalls;visibilityReadChecks=0;
  uintptr_t value=WorldSettingsVisibilityDispatchOccurrence100(actorBytes,71,tableBytes,0x12345678u);
  if(spyFailure||spyResidentCalls!=before+(value!=0)||
     (value&&(value!=0x3345u||spyOccurrenceFlags!=0x12345678u))){result=-6;break;}
  if(wsU32(actorBytes+0x3c)!=masks[i]||worldBytes[0x6ee9]!=1){result=-7;break;}
  if(fast&&visibilityReadChecks>2u){result=-8;break;}
  if(value)result|=1<<i;
 }
 if(fast){wsVisibilityDrawContext=0;wsVisibilityChartReadEnd(&c.chart);wsVisibilityFastRelease(&c);}
 return result;
}
'''


def _compile(folder, zig, combined):
    files = sources()
    files[PRIVATE + RUNTIME] = terra_runtime(authored(RUNTIME))
    fixture = _fixture().encode()
    if combined:
        navy_world._chart_sources(files)
        # Only the existing fixture calls lack the Navy per-observer radius.
        include = b'#include "start_visibility_runtime.inc"'
        fixture = replace(fixture, include,
                          include + b'\n#define wsChartCoreMark(...) wsChartCoreMark(__VA_ARGS__,48.0f)',
                          'Navy fixture chart radius')
    for name, data in files.items():
        (folder / Path(name).name).write_bytes(data)
    # The historical fixture expects activity alone to permit case 1.
    # Also revoke discovery between actor dispatch and the final sprite.
    fixture = replace(fixture, b'ore_submit_case(uint32_t which){\n prepare(wsVisibilityEncode(0,0),1);',
                      b'ore_submit_case(uint32_t which,int map){\n prepare(wsVisibilityEncode(map,0),1);',
                      'Exercise remembered ore on both surveyable maps')
    fixture = replace(fixture, b'which==0||which==1||which==4', b'which==0||which==4',
                      'Terra fixture discovery expectation')
    fixture = replace(fixture, b'if(oreBridgeMutate==15)',
                      b'if(oreBridgeMutate==18)wsPut32(actorBytes+0x3c,8u);\n if(oreBridgeMutate==15)',
                      'Terra fixture late discovery change')
    source, dll = folder / 'terra.c', folder / 'terra.dll'
    source.write_bytes(fixture + CASES.encode())
    subprocess.run([zig, 'cc', '-target', 'x86_64-windows-gnu', '-std=c11', '-shared',
                    '-O2', '-Wall', '-Wextra', '-Werror', '-DHAS_ORE_SUBMIT',
                    '-I', NATIVE, source, '-o', dll], check=True, timeout=120)
    return ctypes.CDLL(str(dll))


@unittest.skipUnless(os.name == 'nt', 'HE visibility uses Windows memory guards.')
class TerraMineralTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import _ctypes
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            raise unittest.SkipTest('The reviewed local Zig toolchain is absent.')
        cls.profiles = {}
        for name in ('World', 'Navy + World'):
            temp = tempfile.TemporaryDirectory(prefix='anno-terra-mineral-')
            cls.addClassCleanup(temp.cleanup)
            lib = _compile(Path(temp.name), zig, name == 'Navy + World')
            cls.addClassCleanup(_ctypes.FreeLibrary, lib._handle)
            lib.terra_draws.argtypes = [ctypes.c_int] * 4 + [ctypes.c_uint]
            lib.ore_submit_case.argtypes = [ctypes.c_uint, ctypes.c_int]
            cls.profiles[name] = lib

    def test_chart_and_viewer_discovery_are_both_required_with_activity_enabled(self):
        for name, lib in self.profiles.items():
            for fast in (0, 1):
                for enemy in (0, 1):
                    for viewer in (0, 3):
                        with self.subTest(profile=name, fast=fast, enemy=enemy, viewer=viewer):
                            self.assertEqual(lib.terra_draws(0, enemy, fast, 1, viewer), 0b1100)
                            self.assertEqual(lib.terra_draws(0, enemy, fast, 0, viewer), 0)

    def test_geography_revealed_requires_viewer_discovery_without_chart(self):
        for name, lib in self.profiles.items():
            for fast in (0, 1):
                for enemy in (0, 1):
                    for viewer in (0, 3):
                        with self.subTest(profile=name, fast=fast, enemy=enemy, viewer=viewer):
                            self.assertEqual(lib.terra_draws(1, enemy, fast, 0, viewer), 0b1100)

    def test_unmarked_and_fully_explored_maps_still_delegate_to_native_draw(self):
        for name, lib in self.profiles.items():
            with self.subTest(profile=name, map=-1):
                self.assertEqual(lib.terra_draws(-1, 0, 0, 0, 0), 0b1111)
            for fast in (0, 1):
                for enemy in (0, 1):
                    with self.subTest(profile=name, map=2, fast=fast, enemy=enemy):
                        self.assertEqual(lib.terra_draws(2, enemy, fast, 0, 0), 0b1111)

    def test_remembered_mine_sprite_rechecks_discovery_and_quantity(self):
        for name, lib in self.profiles.items():
            for mode in (0, 1):
                # Cases 7 and 15 remove chart coverage, relevant only in Terra.
                for case in (0, 1, 3, 4, 12, 18) + ((7, 15) if mode == 0 else ()):
                    with self.subTest(profile=name, map=mode, case=case):
                        self.assertEqual(lib.ore_submit_case(case, mode), 0)


if __name__ == '__main__':
    unittest.main()
