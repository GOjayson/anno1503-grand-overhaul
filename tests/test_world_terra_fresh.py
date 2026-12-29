"""Compile the staged new-world mineral pass with synthetic HE occurrence lists."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from anno1503_overhaul.world_mineral_visibility import terra_fresh
from anno1503_overhaul.world_options import PRIVATE


FIXTURE = r'''
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#undef NDEBUG
#include <assert.h>
#include "world_backend.h"
#include "start_visibility_policy.h"
#define WS_LIMIT 128
#define WS_COUNT 128
static uint32_t wsFreshVisibilityCode;
static struct { uint32_t oreSlots; } wsTemplates[WS_COUNT];
static WSPlanIsland planned[WS_LIMIT];
static uint32_t planCount=1;
static int pending=1,prepared=1;
static unsigned char scene[0x168],world[0x7100],island[0x158],collection[0x60];
static unsigned char welt[0x110000],game[0x22000],defs[6][0x168];
static void*preparedScene=scene;
#define WS_CERT_MODULE(name) (strcmp(name,"AnnoGame.dll")?welt:game)
#define AT(T,p,n) (*(T*)((unsigned char*)(p)+(n)))
static unsigned char*ore[6];
static void wsMessage(char*out,uint32_t cap,const char*message){snprintf(out,cap,"%s",message);}
#include "cert_reads.inc"

/* Keep the real memory checks and policy decoder. The certificate calls
 * below follow the synthetic list and read its native-shaped fields. */
static int wsCertCall(void*o,uint32_t slot,uintptr_t a,uintptr_t b,uintptr_t c,uintptr_t*out){
 (void)b;(void)c;
 switch(slot){
 case 0x238:*out=(uintptr_t)collection;return o==island;
 case 0x28:*out=(uintptr_t)ore[0];return o==collection;
 case 0x20:
  for(int i=0;i<6;i++)if(a==(uintptr_t)ore[i]){*out=i<5?(uintptr_t)ore[i+1]:0;return o==collection;}
  return 0;
 case 0xe8:*out=AT(uintptr_t,o,8);return 1;
 case 0x88:*out=AT(uint32_t,o,8);return 1;
 case 0x118:*out=AT(uint32_t,o,0x38);return 1;
 case 0xf8:*out=a==0?AT(uint32_t,o,0x3c):AT(uint8_t,o,a==1?0x40:0x41);return 1;
 default:return 0;
 }
}
#define wsCertNative(o,m,v,s,f,n) (wsCertMemory(o,n,0)?(void*)(o):NULL)
#define wsCertMethod(o,s) ((void*)(o))
#include "mineral_persistence.inc"

static void check(uint32_t code,int success,int clear){
 unsigned char expected[6][0x48];
 for(int i=0;i<6;i++)memcpy(expected[i],ore[i],0x48);
 if(clear)for(int i=0;i<3;i++)expected[i][0x3c]&=0xfe;
 wsFreshVisibilityCode=code;
 char err[256]={0};
 int result=wsStabilizeMineralAbsence(scene,err,sizeof err);
 if(result!=success)fprintf(stderr,"policy %u, expected %d, got %d: %s\n",code,success,result,err);
 assert(result==success);
 for(int i=0;i<6;i++)assert(!memcmp(expected[i],ore[i],0x48));
}

int main(void){
 AT(void*,scene,0x160)=world;AT(void*,world,0)=welt+0xff650;
 AT(void*,world,0x6640)=island;AT(void*,island,0)=welt+0xf33e8;
 AT(void*,island,0x38)=world;AT(void*,island,0x48)=collection;
 AT(void*,collection,0)=welt+0xf42f8;AT(void*,collection,0x58)=island;
 wsTemplates[0].oreSlots=5;
 /* Active shallow iron, gold and salt, exhausted, disabled and whale. */
 const uint32_t id[]={1661,1561,1562,1661,1661,1559};
 const uint32_t mask[]={0x101,0x80000001u,0x20,0x43,0x11,1};
 for(int i=0;i<6;i++){
  ore[i]=VirtualAlloc(NULL,4096,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);assert(ore[i]);
  AT(void*,ore[i],0)=welt+(i==5?0xf66d0:0xf58e8);
  AT(void*,ore[i],8)=defs[i];AT(void*,ore[i],0x10)=island;
  AT(void*,defs[i],0)=game+0x211b0;AT(uint32_t,defs[i],8)=id[i];
  AT(uint32_t,ore[i],0x38)=i<3?0x19000:0;
  AT(uint32_t,ore[i],0x3c)=mask[i];ore[i][0x41]=(i==4);
 }
 uint32_t terra=wsVisibilityEncode(0,0);
 pending=0;check(terra,0,0);pending=1;
 prepared=0;check(terra,0,0);prepared=1;
 ore[2][0x41]=1;check(terra,0,0);ore[2][0x41]=0;
 AT(void*,ore[2],0x10)=NULL;check(terra,0,0);AT(void*,ore[2],0x10)=island;
 AT(void*,ore[2],0)=welt+0xf66d0;check(terra,0,0);AT(void*,ore[2],0)=welt+0xf58e8;
 wsTemplates[0].oreSlots=1;check(terra,0,0);
 /* Two positive discoveries already occupy the last two slots. An
  * exhausted deposit needing conversion must not overwrite those slots. */
 wsTemplates[0].oreSlots=2;
 AT(uint32_t,defs[3],8)=1561;check(terra,0,0);AT(uint32_t,defs[3],8)=1661;
 wsTemplates[0].oreSlots=5;
 DWORD old;
 assert(VirtualProtect(ore[1],4096,PAGE_READONLY,&old));
 check(terra,0,0);
 check(wsVisibilityEncode(1,0),0,0);
 assert(VirtualProtect(ore[1],4096,PAGE_READWRITE,&old));
 check(0,1,0);  /* no visibility policy */
 for(int enemy=0;enemy<2;enemy++){
  check(wsVisibilityEncode(2,enemy),1,0);
  for(int map=0;map<=1;map++){
   check(wsVisibilityEncode(map,enemy),1,1);
   check(wsVisibilityEncode(map,enemy),1,1);
   for(int i=0;i<6;i++)AT(uint32_t,ore[i],0x3c)=mask[i];
  }
 }
 for(int i=0;i<6;i++)assert(VirtualFree(ore[i],0,MEM_RELEASE));
 return 0;
}
'''


@unittest.skipUnless(os.name == 'nt', 'HE mineral persistence uses Windows page protection.')
class FreshTerraTests(unittest.TestCase):
    def test_only_active_human_discovery_is_cleared_after_full_validation(self):
        zig = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not zig.is_file():
            self.skipTest('The reviewed local Zig toolchain is absent.')
        private = ROOT / 'legacy/world_settings' / PRIVATE
        native = ROOT / 'src/anno1503_overhaul/native/world_options'
        with tempfile.TemporaryDirectory(prefix='anno-terra-fresh-') as name:
            temp = Path(name)
            certificate = (private / 'validated_world.inc').read_text(encoding='ascii')
            reads = certificate[:certificate.index('static void *wsCertNative')]
            reads += certificate[certificate.index('static uint32_t wsCertMineral'):
                                 certificate.index('static int wsCertShipWater')]
            (temp / 'cert_reads.inc').write_text(reads, encoding='ascii')
            source = (private / 'mineral_persistence.inc').read_bytes()
            (temp / 'mineral_persistence.inc').write_bytes(terra_fresh(source))
            (temp / 'fixture.c').write_text(FIXTURE, encoding='ascii')
            exe = temp / 'fixture.exe'
            subprocess.run([zig, 'cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                            '-fno-strict-aliasing', '-I', private, '-I', native,
                            temp / 'fixture.c', '-o', exe], cwd=temp, check=True, timeout=120)
            subprocess.run([exe], cwd=temp, check=True, timeout=30)
