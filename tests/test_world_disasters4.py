"""Exercise the staged single-player scheduler with synthetic HE records."""

import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tests')]

from anno1503_overhaul.world_disasters4 import apply_disasters4
from anno1503_overhaul.world_options import PRIVATE, authored
from anno1503_overhaul.world_options_disasters import apply_disaster_memory
from anno1503_overhaul.world_runtime_build import PE, STOCK_SHA256
from anno1503_overhaul.world_update4 import _header, apply_living_memory


def stage():
    files = {PRIVATE + s: authored(s) for s in ('disaster_policy.inc', 'disaster_policy.h',
                                                  'start_visibility_memory_io.inc')}
    apply_disaster_memory(files)
    apply_living_memory(files, False)
    apply_disasters4(files)
    files[PRIVATE + 'living_settings.inc'] = _header()
    return files


FIXTURE = r"""
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "living_settings.inc"
#define WS_VISIBILITY_ISLAND_LIMIT 255u
typedef struct {int disasters;uint32_t disasterMask,disasterFrequency,disasterSeverity;WSLiving living;} WSWorldSettings;
static unsigned char module[0x110000],world[0x8000],island[0x200],city[0x400],building[0x40],table[0x80],event[0x100],player[64];
static void*buildings[]={building};
static void*events[]={event};
static int seeds,ecount,dcount;
static void dummyCity(void*c){if(c==city)seeds++;}
static void*dummyEvent(void*t,uint32_t kind,uint32_t u,const float*p,int32_t owner){
 if(t==table&&(kind==29||kind==346)&&!u&&p[0]==8&&p[2]==12&&owner== -1)ecount++;
 return event;
}
static void dummyDrought(void*i){if(i==island)dcount++;}
#define WS_CERT_MODULE(name) module
static int wsCertMemory(const void*p,size_t n,int execute){return p&&n>0&&execute<=1;}
static int wsCertRead(const void*p,void*out,size_t n){if(!p)return 0;memcpy(out,p,n);return 1;}
static void*wsCertPointer(const void*p,size_t off){void*r=NULL;if(p)memcpy(&r,(const unsigned char*)p+off,8);return r;}
static void wsMessage(char*p,uint32_t cap,const char*s){if(p&&cap)snprintf(p,cap,"%s",s);}
#include "disaster_policy.inc"
static void ptr(unsigned char*a,size_t off,void*p){memcpy(a+off,&p,8);}
static void value(unsigned char*a,size_t off,uint32_t v){memcpy(a+off,&v,4);}
static void init(void){
 memset(world,0,sizeof world);memset(island,0,sizeof island);memset(city,0,sizeof city);
 memset(table,0,sizeof table);memset(building,0,sizeof building);memset(player,0,sizeof player);
 memset(&wsDisasterCurrent,0,sizeof wsDisasterCurrent);
 wsDisasterCurrent.world=world;wsDisasterCurrent.active=wsDisasterCurrent.master=1;
 wsDisasterCurrent.mask=31;wsDisasterCurrent.frequency=wsDisasterCurrent.severity=341;
 ptr(world,0x6640,island);ptr(island,0,module+0xf37a0);ptr(island,0x38,world);
 ptr(island,0x68,city);ptr(city,0,module+0xfc678);ptr(city,0x20,island);ptr(city,0x28,player);
 ptr(player,0,module+0xfabe0);ptr(player,0x10,world);
 ptr(city,0x1b0,module+0xfc228);ptr(city,0x2b0,buildings);ptr(city,0x2b8,buildings+1);
 ptr(island,0x58,table);ptr(table,0,module+0xf2588);ptr(table,0x38,island);
 ptr(module+0xf2588,0,module+0x371c0);ptr(event,0,module+0xf2130);ptr(event,8,island);
 value(island,0xc,0x00400040u);island[0x148]=2;
 memcpy(module+0xb1650,"\x48\x89\x4c\x24\x08",5);memcpy(module+0xb1860,"\x48\x89\x5c\x24\x18",5);
 memcpy(module+0xb1c6b,"\xe8\xe0\xf9\xff\xff",5);memcpy(module+0xb1d5f,"\xe8\xfc\xfa\xff\xff",5);
 seeds=ecount=dcount=0;
}
static int reload(void){
 unsigned char bytes[16+WS_LIVING_SIZE];
 if(!wsLivingSize(&wsDisasterCurrent))return 0;
 wsLivingSave(bytes,&wsDisasterCurrent);
 memset(&wsDisasterCurrent.living,0,sizeof(WSLiving));
 memset(wsDisasterCurrent.state,0,sizeof wsDisasterCurrent.state);
 if(!wsLivingCheck(bytes+16,wsDisasterCurrent.guid))return 0;
 wsLivingRestore(&wsDisasterCurrent,bytes+16);return 1;
}
#define CHECK(c) do{if(!(c))return __LINE__;}while(0)
__declspec(dllexport) int fixture(int which){
 init();WSLiving*l=&wsDisasterCurrent.living;
 uint32_t*state=WorldSettingsLivingState();
 float pos[4]={8,0,12,0};
 if(which==0){
  CHECK(!wsLivingSize(&wsDisasterCurrent));
  /* The first v9 save format allowed 1 in the now retired word. */
  l->reserved27=1;l->fogPalette=2;l->seatGold0=19000;
  state[35]=2;
  CHECK(reload()&&!l->reserved27&&l->fogPalette==2&&l->seatGold0==19000&&state[35]==2);
  init();
  CHECK(WorldSettingsDisasterFireRandom(2,31,city)==2);
  CHECK(WorldSettingsDisasterPlagueRandom(49,31,city)==49);
  CHECK(WorldSettingsDisasterEarthquakeThreshold(world)==450000);
  CHECK(WorldSettingsDisasterDroughtThreshold(island)==300);
  CHECK(WorldSettingsDisasterVolcanoInterval(7111,world)==7111);
  l->disasterGrace=15;value(world,0x6ef0,800);value(world,0x1fc,49999);
  CHECK(wsD4Clock(world)==899);
  CHECK(WorldSettingsDisasterFireRandom(0,31,city)==4);
  WorldSettingsDisasterDroughtBegin(island);
  CHECK(!dcount&&!WorldSettingsDisasterCreateEvent(table,29,0,pos,-1));
  value(world,0x1fc,50000);l->disasterCooldown=3;
  CHECK(WorldSettingsDisasterFireRandom(1,31,city)==1&&state[0]==1080);
  CHECK(reload()&&state[0]==1080);
  CHECK(WorldSettingsDisasterPlagueRandom(1,31,city)==4);
  value(world,0x6ef0,980);
  CHECK(WorldSettingsDisasterPlagueRandom(1,31,city)==1);
  world[0x6e4c]=1;CHECK(WorldSettingsDisasterFireRandom(2,31,city)==2);
 }else if(which==1){
  l->disasterProgress=2;l->disasterGrace=15;
  CHECK(WorldSettingsDisasterDroughtThreshold(island)==600);
  value(world,0x6ef0,4500);CHECK(WorldSettingsDisasterDroughtThreshold(island)==300);
  value(world,0x6ef0,8100);CHECK(WorldSettingsDisasterDroughtThreshold(island)==150);
  CHECK(WorldSettingsDisasterVolcanoInterval(100,world)==50);
  CHECK(WorldSettingsDisasterEarthquakeThreshold(world)==225000);
  l->disasterProgress=0;l->disasterRegion=1;
  island[0x148]=1;CHECK(WorldSettingsDisasterDroughtThreshold(island)==600);
  island[0x148]=5;CHECK(WorldSettingsDisasterDroughtThreshold(island)==150);
  CHECK(WorldSettingsDisasterFireRandom(16,31,city)==0);
  CHECK(WorldSettingsDisasterPlagueRandom(16,31,city)==16);
  island[0x148]=4;CHECK(WorldSettingsDisasterPlagueRandom(16,31,city)==0);
 }else if(which==2){
  l->disasterLimit=1;
  CHECK(WorldSettingsDisasterFireRandom(2,31,city)==2);
  building[0x10]=16;CHECK(WorldSettingsDisasterPlagueRandom(2,31,city)==4);
  building[0x10]=48;ptr(island,0x100,building);
  ptr(table,0x18,events);ptr(table,0x20,events+1);
  CHECK(!wsD4Capacity(module,world,4));CHECK(wsD4Capacity(module,world,5));
  l->disasterLimit=0;l->fireImpact=1;l->plagueImpact=1;
  CHECK(WorldSettingsDisasterPlagueRandom(1,31,city)==4);
  CHECK(WorldSettingsDisasterFireRandom(1,31,city)==4);
  building[0x10]=0;CHECK(WorldSettingsDisasterPlagueRandom(1,31,city)==1);
  l->plagueImpact=2;CHECK(WorldSettingsDisasterPlagueRandom(1,31,city)==1&&seeds==1);
  ptr(city,0x2b0,buildings+1);
  ptr(city,0x2b8,buildings);CHECK(!wsD4Capacity(module,world,5));
 }else if(which==3){
  l->disasterWarning=1;l->fireImpact=2;
  CHECK(WorldSettingsDisasterFireRandom(1,31,city)==4);
  CHECK(WorldSettingsDisasterPlagueRandom(1,31,city)==4);
  WorldSettingsDisasterDroughtBegin(island);
  CHECK(!WorldSettingsDisasterCreateEvent(table,29,0,pos,-1));
  CHECK(!WorldSettingsDisasterCreateEvent(table,346,0,pos,-1));
  CHECK(!seeds&&!dcount&&!ecount&&reload());
  CHECK(state[1]==30&&state[7]==30&&state[13]==30&&state[19]==30&&state[25]==30);
  value(world,0x6ef0,29);WorldSettingsDisasterEarthquakeThreshold(world);
  CHECK(!seeds&&!dcount&&!ecount);
  value(world,0x6ef0,30);WorldSettingsDisasterEarthquakeThreshold(world);
  CHECK(seeds==3&&dcount==1&&ecount==2);
  WorldSettingsDisasterEarthquakeThreshold(world);
  CHECK(seeds==3&&dcount==1&&ecount==2);
 }else if(which==4){
  l->disasterWarning=1;
  CHECK(WorldSettingsDisasterFireRandom(2,31,city)==4);
  CHECK(WorldSettingsDisasterPlagueRandom(1,31,city)==4);
  CHECK(!WorldSettingsDisasterCreateEvent(table,346,0,pos,-1));
  CHECK(!WorldSettingsDisasterCreateEvent(table,29,0,pos,-1));
  WorldSettingsDisasterDroughtBegin(island);CHECK(reload());
  state[2]=255;state[9]=16;state[17]=0x7fc00000;state[22]=17;
  wsDisasterCurrent.mask=15;
  value(world,0x6ef0,30);WorldSettingsDisasterEarthquakeThreshold(world);
  CHECK(!seeds&&!dcount&&!ecount);
 }
 return 0;
}
"""


class Staging(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Windows checkpoint fixture')
    def test_solo_checkpoint_with_pending_forecast(self):
        # Reuse the reviewed temporary-file and owner/factory boundaries.
        # The test struct retains the original quota prefix and appends the
        # actual generated fields used by the disaster and save routines.
        import test_world_options_disaster_memory as prior
        files = stage()
        def inline(name):
            text = files[PRIVATE + name].decode('ascii')
            for dep in ('living_runtime.inc', 'disasters4_census.inc', 'disasters4.inc',
                        'disaster_memory.inc'):
                marker = '#include "' + dep + '"'
                if marker in text:
                    text = text.replace(marker, inline(dep))
            return text.replace('#include "disasters4_warning.inc"',
                                'static void wsD4Warn(uint32_t type){(void)type;}')

        model = _header().decode() + prior.POLICY_STRUCT.replace(
            '} WSWorldSettings;', 'WSLiving living;} WSWorldSettings;').replace(
            'sizeof(WSWorldSettings)==368', 'sizeof(WSWorldSettings)==368+sizeof(WSLiving)').replace(
            '#include "disaster_policy.inc"', inline('disaster_policy.inc'))
        extra = r"""
__declspec(dllexport) int fixture_forecast(int write){
 WSDisasterContext*c=&wsDisasterCurrent;
 if(write){
  c->living.disasterGrace=15;c->living.disasterWarning=1;
  c->state[0]=1700;c->state[25]=1550;c->state[26]=2;
 }
 return c->living.disasterGrace==15&&c->living.disasterWarning==1&&
        c->state[0]==1700&&c->state[25]==1550&&c->state[26]==2;
}
"""
        def memory_patch(output):
            output[PRIVATE + 'start_visibility_memory_io.inc'] = inline(
                'start_visibility_memory_io.inc').encode('ascii')

        class Checkpoint(prior.DisasterMemoryIOTests):
            def round_trip(self):
                self.enable()
                self.assertEqual(self.lib.fixture_forecast(1), 1)
                path = self.save('test.sav')
                raw = path.read_bytes()
                self.assertEqual(self.lib.fixture_parse(raw, len(raw)), 1)
                self.assertEqual([tag for tag, at, n in prior.chunks(raw)][-3:],
                                 [b'WSDISAST', b'WSLIVING', b'WSCHART'])
                self.enable()
                self.assertEqual(self.lib.fixture_forecast(0), 0)
                self.assertEqual(self.lib.fixture_load(os.fsencode(path)), 1)
                self.assertEqual(self.lib.fixture_forecast(0), 1)

        result = unittest.TestResult()
        with patch.object(prior, 'POLICY_STRUCT', model), \
             patch.object(prior, 'POLICY_EXPORTS', prior.POLICY_EXPORTS + extra), \
             patch.object(prior, 'apply_disaster_memory', memory_patch):
            unittest.TestSuite([Checkpoint('round_trip')]).run(result)
        if result.skipped:
            self.skipTest(result.skipped[0][1])
        self.assertTrue(result.wasSuccessful(), result.errors + result.failures)

    def test_exact_native_city_selectors_and_clock(self):
        import hashlib
        image = ROOT / '.local/game-copies/World Settings/AnnoWelt.dll'
        if not image.is_file():
            raise unittest.SkipTest('Private HE fixture unavailable')
        raw = image.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), STOCK_SHA256[image.name])
        pe = PE(raw)
        for rva, code in ((0xb1650, '48894c2408'), (0xb1860, '48895c2418'),
                          (0xb1c6b, 'e8e0f9ffff'), (0xb1d5f, 'e8fcfaffff'),
                          (0xd196e, 'b8d34d6210f7a1fc010000c1ea050391f06e0000')):
            expected = bytes.fromhex(code)
            self.assertEqual(pe.read(rva, len(expected)), expected)

    def test_exports_remain_single(self):
        staged = stage()[PRIVATE + 'disaster_policy.inc'] + stage()[PRIVATE + 'disasters4.inc']
        for name in ('FireRandom', 'PlagueRandom', 'EarthquakeThreshold', 'DroughtThreshold',
                     'DroughtBegin', 'VolcanoInterval', 'CreateEvent'):
            self.assertEqual(staged.count(b'__declspec(dllexport) ' +
                                         (b'void ' if name == 'DroughtBegin' else
                                          b'void*' if name == 'CreateEvent' else b'uint32_t ') +
                                         b'WorldSettingsDisaster' + name.encode() + b'('), 1)


@unittest.skipUnless(os.name == 'nt', 'Win64 native fixtures')
class Scheduler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            raise unittest.SkipTest('Pinned native compiler unavailable')
        cls.tmp = tempfile.TemporaryDirectory(prefix='anno-scheduler-')
        cls.addClassCleanup(cls.tmp.cleanup)
        folder = Path(cls.tmp.name)
        files = stage()
        for key, raw in files.items():
            raw = raw.replace(b'((void(*)(void*))entry)(city)', b'dummyCity(city)')
            raw = raw.replace(b'((void(*)(void*))(w+0x58890u))(island)', b'dummyDrought(island)')
            raw = raw.replace(b'((void*(*)(void*,uint32_t,uint32_t,const float*,int32_t))(w+0x371c0u))',
                              b'dummyEvent')
            (folder / Path(key).name).write_bytes(raw)
        (folder / 'fixture.c').write_text(FIXTURE)
        command = [str(zig), 'cc', '-target', 'x86_64-windows-gnu', '-shared', '-O2', '-Wall',
                   '-Wextra', '-Werror', '-Wno-unused-function', str(folder / 'fixture.c'),
                   '-o', str(folder / 'fixture.dll'), '-lkernel32', '-luser32', '-lgdi32']
        subprocess.run(command, check=True, timeout=100)
        import _ctypes
        cls.dll = ctypes.CDLL(str(folder / 'fixture.dll'))
        cls.addClassCleanup(_ctypes.FreeLibrary, cls.dll._handle)

    def test_grace_cooldown_default_and_unknown_world(self):
        self.assertEqual(self.dll.fixture(0), 0)

    def test_game_clock_and_regional_progression(self):
        self.assertEqual(self.dll.fixture(1), 0)

    def test_census_and_city_seeding(self):
        self.assertEqual(self.dll.fixture(2), 0)

    def test_pending_warnings_survive_save(self):
        self.assertEqual(self.dll.fixture(3), 0)

    def test_stale_targets_removed_on_dispatch(self):
        self.assertEqual(self.dll.fixture(4), 0)
