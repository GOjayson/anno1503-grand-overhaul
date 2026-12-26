"""Single-player starting ships and Navy's ordinary career codec."""
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

from navy_fixture import fixture_compiler
from test_world_options_start import staged
from anno1503_overhaul.world_captain import apply_captain, captain_record, commission_lead_ship
from anno1503_overhaul.world_options import PRIVATE, ROOT
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


def human_scene(name):
    """Keep the original single-player human records and the scene envelope."""
    catalog = (ROOT / 'legacy/world_settings' / PRIVATE / 'world_catalogue.h').read_text()
    body = re.search(r'wsScene' + name + r'\[\]\s*=\s*\{(.*?)\};', catalog, re.S)[1]
    scene = bytes(map(int, re.findall(r'\d+', body)))
    result = bytearray(scene[:32])
    cursor = 32
    while cursor < len(scene):
        size = struct.unpack_from('<I', scene, cursor + 12)[0]
        end = cursor + 16 + size
        if scene[cursor:cursor + 7] == b'SPIELER' and scene[cursor + 16:cursor + 24] == bytes(8):
            result += scene[cursor:end]
        cursor = end
    struct.pack_into('<I', result, 12, len(result) - 16)
    struct.pack_into('<I', result, 28, len(result) - 32)
    return bytes(result)


FIXTURE = r'''
#define main unused_yard_demo
#include "navy_captains_fixture.c"
#undef main
#define WS_GEO_NAVY 1
typedef struct {
 uint32_t size;
 int32_t difficulty,startingFleet,startingMoney,cargoMode,cargoTools,cargoWood,cargoFood;
 struct{int32_t captainLevel;}geo;
}WSWorldSettings;
typedef struct {unsigned char*data;uint32_t size,capacity;}WSBuffer;
static int wsAdvancedValidateSettings(const WSWorldSettings*s,char*error,uint32_t cap){
 (void)cap;(void)error;return s&&s->size==sizeof(*s);
}
static void wsWorldShipPosition(uint32_t seat,float*x,float*y){assert(!seat);*x=390.5f;*y=221.5f;}
static void wsMessage(char*out,uint32_t cap,const char*text){if(out&&cap)snprintf(out,cap,"%s",text);}
static uint32_t wsU32(const unsigned char*p){uint32_t v;memcpy(&v,p,4);return v;}
static uint16_t wsU16(const unsigned char*p){uint16_t v;memcpy(&v,p,2);return v;}
static void wsPut16(unsigned char*p,uint16_t v){memcpy(p,&v,2);}
static void wsPut32(unsigned char*p,uint32_t v){memcpy(p,&v,4);}
static int wsTag(const unsigned char*p,const char*name){return !memcmp(p,name,strlen(name));}
static int wsAppend(WSBuffer*b,const void*p,uint32_t n){
 if(n>b->capacity-b->size)return 0;
 memcpy(b->data+b->size,p,n);b->size+=n;return 1;
}
static int wsChunk(WSBuffer*b,const char*tag,const void*p,uint32_t n){
 unsigned char h[16]={0};memcpy(h,tag,strlen(tag));wsPut32(h+12,n);
 return wsAppend(b,h,16)&&wsAppend(b,p,n);
}
#include "start_options.inc"
static unsigned assemble(WSWorldSettings*s,const unsigned char*src,unsigned size,unsigned char*out){
 assert(wsStartingInspect(src,size,s,NULL,0));
 WSBuffer b={out,0,8192};
 for(unsigned at=32;at<size;){
  unsigned n=wsU32(src+at+12);
  if(!wsStartingScenePlayer(&b,src+at+16,n,s,NULL,0))return 0;
  at+=16+n;
 }
 assert(wsStartingEmitExtraShips(&b,s,size,NULL,0));return b.size;
}
static void inspect(const unsigned char*data,unsigned size,int fleetType,int rank){
 int count=0,captains=0;
 for(unsigned at=0;at<size;){
  unsigned n=wsU32(data+at+12);const unsigned char*p=data+at+16;
  assert(at+16+n<=size&&wsU32(p)==0&&wsU32(p+4)==0);
  WSStartField field,sub,child;
  for(unsigned i=8;i<n;){
   assert(wsStartField(p,n,&i,&field));
   int lead=wsStartTag(p+field.at,"SCHIFF");
   if(!lead&&!wsStartTag(p+field.at,"SCHI64"))continue;
   assert(lead==(count==0));count++;
   for(unsigned j=lead?16:20;j<field.size;){
    assert(wsStartField(field.data,field.size,&j,&sub));
    if(!wsStartTag(field.data+sub.at,"PRIVAT"))continue;
    for(unsigned k=0;k<sub.size;){
     assert(wsStartField(sub.data,sub.size,&k,&child));
     if(!wsStartTag(sub.data+child.at,"NAVY"))continue;
     assert(lead&&rank&&!child.at&&child.size==NAVY_SAVE_BYTES);
     assert(navy_decode(ships[0],child.data,child.size));
     assert(!navy_decode(ships[0],child.data,child.size));
     assert(used==1&&!post(ships[1])&&!post(ships[2]));
     const Captain*c=&post(ships[0])->captain;
     assert(level(c)==(unsigned)rank&&points(c)==rank&&c->xp==rank_xp[rank-1]);
     assert(!c->mask&&legend_open(c)==(rank==10)&&!strcmp(c->name,"Mara"));
     unsigned char saved[NAVY_SAVE_BYTES];
     assert(navy_encode(ships[0],saved)==NAVY_SAVE_BYTES&&!memcmp(saved,child.data,sizeof saved));
     navy_forget(ships[0]);assert(navy_decode(ships[0],saved,sizeof saved));
     assert(points(&post(ships[0])->captain)==rank);navy_forget(ships[0]);
     captains++;
    }
   }
  }
  at+=16+n;
 }
 assert(count==(fleetType?3:1)&&captains==!!rank&&CASH==10000);
}
int main(void){
 setup();CASH=10000;
 unsigned char src[8192],out[8192];
 for(int difficulty=0;difficulty<3;difficulty++){
  const char*names[]={"Easy","Medium","Hard"};
  FILE*f=fopen(names[difficulty],"rb");assert(f);
  unsigned size=(unsigned)fread(src,1,sizeof src,f);assert(feof(f));fclose(f);
  for(int fleetType=0;fleetType<3;fleetType++)for(int custom=0;custom<2;custom++){
   WSWorldSettings s={sizeof s,difficulty,fleetType,10000,custom,40,70,20,{0}};
   for(int rank=-1;rank<=11;rank++){
    s.geo.captainLevel=rank;
    unsigned n=assemble(&s,src,size,out);
    if(rank<0||rank>10){assert(!n);continue;}
    assert(n);inspect(out,n,fleetType,rank);
    char name[64];snprintf(name,sizeof name,"%d_%d_%d_%d",difficulty,fleetType,custom,rank);
    f=fopen(name,"wb");assert(f&&fwrite(out,1,n,f)==n);fclose(f);
   }
  }
 }
 return 0;
}
'''


def player_chunks(data):
    at = 0
    while at < len(data):
        size = struct.unpack_from('<I', data, at + 12)[0]
        yield data[at + 16:at + 16 + size]
        at += 16 + size


class StartingCaptainTests(unittest.TestCase):
    def test_refuse_changed_assembly_without_partial_staging(self):
        files = staged()
        key = PRIVATE + 'start_options.inc'
        files[key] = files[key].replace(b'wsStartTag(p+f.at,"SCHIFF")', b'other()')
        before = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_captain(files)
        self.assertEqual(files, before)

    def test_rank_and_ship_guards(self):
        for value in (0, -1, 11, 1.5, True):
            with self.assertRaises(ValueError):
                captain_record(value)
        player = next(p for p in player_chunks(human_scene('Medium')[32:]) if b'SCHIFF' in p)
        offset = player.index(b'SCHIFF')
        assigned = commission_lead_ship(player, offset, 0, 7)
        for invalid in (player[:offset + 18], assigned, player.replace(b'PRIVAT', b'OTHER_')):
            with self.assertRaises(ValueError):
                commission_lead_ship(invalid, offset, 0, 1)

    def test_all_ranks_stock_difficulties_fleets_and_custom_cargo(self):
        files = staged()
        apply_captain(files)
        with tempfile.TemporaryDirectory(prefix='anno-starting-captain-') as name:
            work = Path(name)
            for entry in ('start_options.inc', 'start_cargo.inc', 'starting_captain.inc'):
                (work / entry).write_bytes(files[PRIVATE + entry])
            for scene in ('Easy', 'Medium', 'Hard'):
                (work / scene).write_bytes(human_scene(scene))
            (work / 'fixture.c').write_text(FIXTURE, encoding='ascii')
            exe = work / 'fixture.exe'
            subprocess.run([*fixture_compiler(), '-O2', '-std=c11', '-fno-strict-aliasing',
                            '-I', str(ROOT / 'tests'), 'fixture.c', '-o', str(exe)],
                           check=True, cwd=work, timeout=120)
            subprocess.run([exe], check=True, cwd=work, timeout=30)
            for difficulty in range(3):
                for fleet in range(3):
                    for cargo in range(2):
                        prefix = f'{difficulty}_{fleet}_{cargo}_'
                        original = list(player_chunks((work / (prefix + '0')).read_bytes()))
                        for level in range(1, 11):
                            actual = list(player_chunks((work / (prefix + str(level))).read_bytes()))
                            expected = [commission_lead_ship(p, p.index(b'SCHIFF'), 0, level)
                                        if b'SCHIFF' in p else p for p in original]
                            self.assertEqual(actual, expected)
