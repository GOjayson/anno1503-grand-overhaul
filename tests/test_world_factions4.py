"""Synthetic SP faction controllers and local AMD64 preimage checks. No game launch."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from anno1503_overhaul.world_atlas import atlas_source
from anno1503_overhaul.world_runtime_build import PE, STOCK_SHA256
from anno1503_overhaul.world_update4 import _header
from test_world_options_menu import native_compiler


_HARNESS = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "living_settings.inc"
#define CHECK(e) do { if(!(e)){fprintf(stderr,"%d %s\n",__LINE__,#e);return 1;} }while(0)
typedef struct {int unused;} MEMORY_BASIC_INFORMATION;
#define WS_FACTIONS_NAVY 0
#define WS_AI_WORLD_MODULE() welt
static unsigned char welt[0x110000],ai[0x98000],world[0x7100],table[0x120],pirate[0x360],trader[0x360];
static unsigned char ship[0x300],figure[32],town[0x500],node[32],job[0x100],controller[0x2300],citylink[32];
static WSLiving rules;
static uint32_t state[64],spawns,called,hull,ammo,restored,mask,step;
static int priceDelta;
static int wsAIRead(const void*p,void*out,size_t n){if(!p)return 0;memcpy(out,p,n);return 1;}
static int wsAIWritable(void*p,size_t n){return !!p&&n;}
static void*wsAIPointer(const void*p,size_t n){
 void*a=NULL;if(p)memcpy(&a,(unsigned char*)p+n,sizeof a);return a;
}
static int wsFactionActivityDecode(uint32_t f,uint32_t t,uint32_t*freq,uint32_t*strength){
 (void)f;(void)t;*freq=*strength=1;return 1;
}
const WSLiving*WorldSettingsLivingFor(void*w){return w==world?&rules:NULL;}
uint32_t*WorldSettingsLivingState(void){return state;}
static int createSpy(void*c,int x,int z,uint32_t id,uint32_t def,uint32_t guns){
 if(c!=controller+8||x<8||z<8||x>1016||z>1016||id!=3)return -1;
 hull=def;ammo=guns;spawns++;return 10+(int)spawns;
}
static void gunSpy(void*s,uint32_t k,uint32_t guns){if(s==ship&&k==5)restored=guns;}
#include "factions4.inc"
#define AT WS4_AT
static void original(void*c,void*t){
 if(c==controller&&t==job){called++;mask=AT(uint32_t,c,0xab8);step=AT(uint32_t,c,0xb1c);}
}
static int transaction(void*w,const void*o,void*s,int a,void*t){
 (void)w;(void)o;(void)s;(void)a;(void)t;
 AT(int32_t,trader,0x98)+=priceDelta;AT(int32_t,pirate,0x98)-=priceDelta;
 return 256;
}
static void place(void*p,unsigned id){
 AT(void*,table,8+8*id)=p;AT(void*,p,0)=welt+0xfabe0;AT(void*,p,0x10)=world;AT(uint32_t,p,8)=id;
}
int main(void){
 const WS4Family*f=&ws4Families[0];
 CHECK(!ws4PirateControl(&rules)&&wsLivingValid(&rules));
 AT(void*,world,0x210)=table;AT(void*,table,0)=welt+0xfdbc0;
 AT(uint32_t,world,0x1d8)=AT(uint32_t,world,0x1dc)=1024;
 place(pirate,3);place(trader,7);
 AT(uint16_t,pirate,0x9c)=15;AT(uint16_t,pirate,0x9e)=11;memcpy(pirate+0x68,"PIRAT01",8);
 AT(uint16_t,trader,0x9c)=16;AT(uint16_t,trader,0x9e)=12;memcpy(trader+0x68,"VENEZIA01",10);
 AT(uint16_t,controller,0xa64)=3;AT(uint32_t,controller,0xa68)=3;
 AT(uint32_t,controller,0xa4c)=15;AT(void*,pirate,0x18)=controller;
 CHECK(ws4Owner(controller,world,welt,1)==pirate&&ws4Owner(controller,world,welt,0)==NULL);
 AT(uint32_t,ai,f->step)=50;AT(uint32_t,controller,0xb1c)=40;
 AT(uint32_t,job,0x2c)=110;
 rules.pirateArrival=1;rules.pirateAggression=1;
 ws4PirateTick(controller,job,&rules,world,pirate,welt,ai,f,original,2,2);
 CHECK(spawns==1&&hull==1508&&ammo==15&&called==1&&step==50);
 CHECK(AT(uint32_t,controller,0xb1c)==40&&AT(uint32_t,controller,0x218c)==110);
 rules.pirateAggression=3;AT(uint32_t,job,0x2c)+=180000;
 ws4PirateTick(controller,job,&rules,world,pirate,welt,ai,f,original,2,2);
 CHECK(spawns==1&&step==41);
 AT(uint32_t,job,0x2c)++;
 ws4PirateTick(controller,job,&rules,world,pirate,welt,ai,f,original,2,2);
 CHECK(spawns==2);
 AT(uint32_t,world,0x6eec)=32;AT(uint32_t,job,0x2c)+=190000;
 ws4PirateTick(controller,job,&rules,world,pirate,welt,ai,f,original,2,2);
 CHECK(spawns==2&&called==4);
 AT(uint32_t,world,0x6eec)=0;
 for(unsigned difficulty=0;difficulty<8;difficulty++)
  for(unsigned growth=0;growth<4;growth++)
   for(unsigned power=0;power<3;power++){
    rules.pirateArrival=growth;
    WS4FleetPlan p=ws4FleetPlan(&rules,difficulty,6,18,1,power);
    CHECK(p.guns>=4&&p.guns<=18&&p.count<=3);
    CHECK(p.minimum==(growth==0?3:growth==1?0:growth==2?1:6));
   }
 rules.pirateArrival=3;rules.pirateFleet=2;rules.pirateRespawn=1;rules.piratePatrol=2;
 WS4FleetPlan p=ws4FleetPlan(&rules,7,0,0,1,1);
 CHECK(p.count==4&&p.budget==4);
 uint32_t s[5]={0},saved[5]={0};CHECK(ws4Due(&rules,p,s,100,0,0));
 s[3]=2;CHECK(!ws4Due(&rules,p,s,200000,5,0));
 memcpy(saved,s,sizeof s);CHECK(ws4Due(&rules,p,saved,1,6,0));
 saved[3]=4;CHECK(!ws4Due(&rules,p,saved,500000,7,0));
 rules.pirateRespawn=2;CHECK(ws4FleetPlan(&rules,3,6,20,2,0).budget==12);
 rules.pirateRespawn=3;CHECK(ws4FleetPlan(&rules,3,6,20,2,0).budget==UINT32_MAX);

 AT(void*,trader,0x318)=citylink;AT(void*,citylink,16)=town;
 AT(void*,town,0)=welt+0xfc678;AT(void*,town,0x420)=welt+0xfc8c8;AT(void*,town,0x28)=trader;
 AT(uint32_t,town,0x438)=21;
 AT(void*,ship,0)=welt+0xee000;AT(void*,ship,0x10)=figure;AT(void*,ship,0x20)=world;
 AT(void*,ship,0x270)=pirate;AT(void*,pirate,0x2e8)=node;AT(void*,node,16)=ship;
 AT(uint32_t,ship,8)=33;AT(int16_t,ship,0xc0)=50;AT(uint32_t,figure,8)=1508;
 AT(void*,welt+0xee000,0x118)=welt+0x19fb0;
 AT(uint8_t,ship,0xce)=17;
 WorldSettingsCapturePirateFleet(world,state);CHECK(state[44]==33&&state[45]==17);
 AT(uint8_t,ship,0xce)=6;WorldSettingsRestorePirateFleet(world,state);CHECK(restored==17);
 restored=0;state[45]=19;WorldSettingsRestorePirateFleet(world,state);CHECK(!restored);
 state[45]=17;state[44]=32;WorldSettingsRestorePirateFleet(world,state);CHECK(!restored);
 state[44]=33;AT(uint8_t,ship,0xce)=4;WorldSettingsRestorePirateFleet(world,state);CHECK(!restored);
 AT(float,ship,0x28)=500;AT(float,ship,0x30)=510;AT(uint32_t,figure,8)=1505;
 WS4Census census={0};rules.pirateTerritory=1;rules.pirateTargets=1;
 CHECK(ws4Census(&census,pirate,world,&rules,welt));
 CHECK(census.towns==1&&census.preferred==8&&census.focusX==500&&census.focusZ==510);
 CHECK(ws4MerchantGoal(1,1)==1&&ws4MerchantGoal(2,2)==10&&ws4MerchantGoal(2,0)==3);
 AT(uint32_t,controller,0xab8)=0x57550122;AT(uint32_t,controller,0xc88)=1;
 rules.merchantFleet=1;
 ws4MerchantTick(controller,job,&rules,world,pirate,welt,ai,f,original,1);
 CHECK(mask==0x57550522&&AT(uint32_t,controller,0xab8)==0x57550122);
 rules.merchantFleet=2;
 ws4MerchantTick(controller,job,&rules,world,pirate,welt,ai,f,original,1);
 CHECK(spawns==3&&hull==1507&&ammo==24);
 int32_t a=100,b=5;CHECK(!ws4Settle(2,0,105,&a,&b)&&a==100&&b==5);
 AT(int32_t,pirate,0x98)=AT(int32_t,trader,0x98)=1000;
 priceDelta=100;ws4TradeOriginal=transaction;rules.merchantPrices=1;
 CHECK(ws4Trade(world,job,ship,0,town)==256);
 CHECK(AT(int32_t,pirate,0x98)==920&&AT(int32_t,trader,0x98)==1080);
 priceDelta=-100;rules.merchantPrices=2;
 CHECK(ws4Trade(world,job,ship,1,town)==256);
 CHECK(AT(int32_t,pirate,0x98)==1000&&AT(int32_t,trader,0x98)==1000);
 return 0;
}
'''


class Factions4Tests(unittest.TestCase):
    def test_controller_tick_and_verified_equipment_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'living_settings.inc').write_bytes(_header())
            (root/'main.c').write_text(_HARNESS, encoding='ascii')
            for leaf in ('factions4_policy.inc', 'factions4_ships.inc', 'factions4_trade.inc', 'factions4.inc'):
                code = atlas_source(leaf).decode('ascii')
                # Use observers in place of native calls, no installation or game process.
                code = code.replace('#include "factions4_slots.inc"', '')
                code = code.replace('((WS4Create)(module+f->create))', 'createSpy')
                code = code.replace('((void(*)(void*,uint32_t,uint32_t))(w+0x19fb0))', 'gunSpy')
                (root/leaf).write_text(code, encoding='ascii')
            exe = root/('fleet.exe' if os.name == 'nt' else 'fleet')
            subprocess.run([*native_compiler(), '-std=c11', '-O2', '-Werror', '-Wall',
                            '-Wno-unused-function', '-fno-strict-aliasing', 'main.c', '-o', str(exe)],
                           cwd=root, check=True, timeout=100)
            subprocess.run([str(exe)], cwd=root, check=True, timeout=20)

    def test_four_local_single_player_dispatch_layouts(self):
        from test_world_options_factions import inputs
        from anno1503_overhaul.world_options_factions import derive_faction_ai
        try:
            import pefile
        except ImportError:
            raise unittest.SkipTest('Private PE fixtures require pefile')
        for profile, name, raw, expected in inputs():
            payload, _ = derive_faction_ai(name, raw, expected)
            pe = pefile.PE(data=payload)
            data = pe.get_memory_mapped_image()
            classic = name=='CompLogicClassic.dll'
            step, spawn = (0x90748, 0x513f0) if classic else (0x93768, 0x53e90)
            rows = ((0x85aa0,0x7c6c0),(0x85258,0x6fab0)) if classic else ((0x88ba8,0x7f1f0),(0x883c0,0x72b20))
            for vt, target in rows:
                slot = vt+(0x68 if classic else 0x70)
                with self.subTest(profile=profile, name=name, slot=slot):
                    self.assertEqual(struct.unpack_from('<Q',data,slot)[0], pe.OPTIONAL_HEADER.ImageBase+target)
                    self.assertEqual(data[target:target+5], bytes.fromhex('4889542410'))
                    self.assertEqual(data[spawn:spawn+5], bytes.fromhex('48895c2410'))
                    self.assertEqual(pe.get_section_by_rva(slot).Characteristics&0xe0000000,0x40000000)
                    self.assertEqual(pe.get_section_by_rva(step).Characteristics&0xe0000000,0xc0000000)

    def test_solo_world_dispatch_and_cannon_selector(self):
        image = Path(__file__).resolve().parents[1]/'.local/game-copies/World Settings/AnnoWelt.dll'
        if not image.is_file():
            raise unittest.SkipTest('Private stock History Edition fixture unavailable')
        raw = image.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), STOCK_SHA256[image.name])
        pe = PE(raw)
        base, = pe.unpack('<Q', pe.optional+24)
        for slot, method in ((0xff858, 0xddd80), (0xee118, 0x19fb0),
                             (0xfc678+0xc0, 0xb5410), (0xfc8c8, 0xa5020), (0xfc8d0, 0xa5010)):
            self.assertEqual(pe.read(slot, 8), struct.pack('<Q', base+method))
        for rva, value in ((0x1a148+5*4,0x1a085),(0xd19cc,0xd192f),(0xd19cc+6*4,0xd1967)):
            self.assertEqual(pe.read(rva, 4), struct.pack('<I', value))
        for rva, code in ((0x1a088,'448883ce000000'),(0xde2dc,'4129be98000000'),
                          (0xde8f8,'41019e98000000'),(0xb5410,'488d8120040000c3'),
                          (0xd1967,'8b81ec6e0000c3')):
            expected = bytes.fromhex(code)
            self.assertEqual(pe.read(rva,len(expected)),expected)
