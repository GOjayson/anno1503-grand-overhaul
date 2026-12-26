"""SP fixtures for the complete history-edition human scene and readback."""
from hashlib import sha256
from mmap import ACCESS_READ, mmap
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

from navy_fixture import fixture_compiler
from test_world_options_start import staged
from anno1503_overhaul.world_captain import apply_captain
from anno1503_overhaul.world_fleet3 import apply_fleet3
from anno1503_overhaul.world_options import PRIVATE, ROOT
from anno1503_overhaul.world_runtime_build import PE, RuntimeBuildError
from anno1503_overhaul.world_update2 import apply_geo_fields
from anno1503_overhaul.world_update3 import apply_econ_fields


def sources(navy, food):
    files = staged()
    apply_geo_fields(files, navy)
    if navy:
        apply_captain(files)
    apply_econ_fields(files, food=food)
    return files


FIXTURE = r'''
#define main unused_yard_demo
#include "navy_captains_fixture.c"
#undef main
#include "world_backend.h"
#include "world_ship_reserves.h"
typedef struct {unsigned char*data;uint32_t size,capacity;}WSBuffer;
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
static int wsCertRead(void*src,void*dest,uint32_t n){memcpy(dest,src,n);return 1;}
static void*wsCertPointer(void*ptr,uint32_t offset){return PTR(ptr,offset);}
#include "start_options.inc"
#include "world_size.inc"
#include "starting_fleet_certificate.inc"

/* Independently compared with Figuren.addon by the licensed-input test. */
static const unsigned holdsByClass[]={4,4,8,2,6,3}, gunsByClass[]={12,0,6,6,4,8};
static const int traders[]={1502,1505,1503};

static void read_ship(WSStartField ship,const WSWorldSettings*s,unsigned i,int def,unsigned*seen){
 unsigned prefix=i?20:16,p=prefix,career=0,holds=holdsByClass[def-1501];
 int guns=s->econ.customFleet?s->econ.shipCannons[i]:s->startingFleet==1?6:0;
 int rank=s->econ.customFleet?s->econ.shipLevel[i]:!i?s->geo.captainLevel:0;
 int totals[4]={0};
 assert(wsU16(ship.data+(i?4:2))==def);
 float x,y;
 memcpy(&x,ship.data+prefix-8,4);memcpy(&y,ship.data+prefix-4,4);
 unsigned char*actor=ships[i],figure[0x110]={0};
 wsPut16(figure+0xfa,50*256);figure[0xfe]=(unsigned char)holds;figure[0x100]=(unsigned char)gunsByClass[def-1501];
 wsPut16(figure+0xf2,9000);wsPut16(actor+0xc0,9000);
 WSStartField field,sub;
 unsigned fields=0;
 while(p<ship.size){
  assert(wsStartField(ship.data,ship.size,&p,&field));
  if(wsStartTag(ship.data+field.at,"HEAD")){
   fields|=1;assert(field.size==16&&field.data[8]==guns);actor[0xce]=field.data[8];
  }else if(wsStartTag(ship.data+field.at,"WAREN")){
   fields|=2;assert(field.size==8*holds);
   for(unsigned j=0;j<holds;j++){
    const unsigned char*slot=field.data+j*8;
    unsigned good=wsU16(slot),tons=wsU16(slot+2);
    assert(!wsU32(slot+4)&&tons<=50&&(!good==!tons));
    if(good){
     assert(good==41||good==42||good==26||good==43);
     totals[good==41?0:good==42?1:good==26?2:3]+=tons;
    }
    actor[0x148+24*j+8]=(unsigned char)good;wsPut16(actor+0x148+24*j+10,(uint16_t)(tons*256));
   }
  }else if(wsStartTag(ship.data+field.at,"PRIVAT")){
   fields|=4;
   for(unsigned j=0;j<field.size;){
    assert(wsStartField(field.data,field.size,&j,&sub));
    if(!wsStartTag(field.data+sub.at,"NAVY"))continue;
    assert(WS_GEO_NAVY&&rank&&sub.at==0&&!career++);
    assert(navy_decode(actor,sub.data,sub.size));
    assert(level(&post(actor)->captain)==(unsigned)rank);
    unsigned char saved[NAVY_SAVE_BYTES];
    assert(navy_encode(actor,saved)==NAVY_SAVE_BYTES&&!memcmp(saved,sub.data,sub.size));
    navy_forget(actor);assert(navy_decode(actor,saved,sizeof saved));
   }
  }
 }
 assert(fields==7&&career==!!rank);
 const WSEconomy*e=&s->econ;
 int want[4]={0};
 if(e->individualCargo){
  want[0]=e->shipTools[i];want[1]=e->shipWood[i];want[2]=e->shipFood[i];want[3]=e->shipBricks[i];
 }else if(def==1502||def==1503||def==1505){
  if(s->cargoMode){want[0]=25;want[1]=75;want[2]=40;}
  else if(i||(!e->customFleet&&s->startingFleet==2)){want[0]=40;want[1]=40;}
  else{want[0]=s->difficulty?80:100;want[1]=50;want[2]=10;}
 }
 assert(!memcmp(want,totals,sizeof want));
 figure[0xfe]++;assert(!wsStartingShipMatches(actor,figure,def,x,y,seen,NULL,0));figure[0xfe]--;
 figure[0x100]++;assert(!wsStartingShipMatches(actor,figure,def,x,y,seen,NULL,0));figure[0x100]--;
 actor[0xce]^=1;assert(!wsStartingShipMatches(actor,figure,def,x,y,seen,NULL,0));actor[0xce]^=1;
 actor[0x150]^=1;assert(!wsStartingShipMatches(actor,figure,def,x,y,seen,NULL,0));actor[0x150]^=1;
 assert(wsStartingShipMatches(actor,figure,def,x,y,seen,NULL,0));
 assert(!wsStartingShipMatches(actor,figure,def,x,y,seen,NULL,0));
}

static unsigned char src[65536],out[70000];
static unsigned cases;
static void generate(WSWorldSettings*s,unsigned size,int types[3]){
 assert(wsConfigureWorldSize(s)&&wsStartingInspect(src,size,s,NULL,0));
 WSBuffer b={out,0,sizeof out};
 assert(wsAppend(&b,src,32));
 for(unsigned at=32;at<size;){
  assert(wsStartingEmitExtraShips(&b,s,at,NULL,0));
  unsigned n=wsU32(src+at+12);
  if(wsTag(src+at,"SPIELER")&&!wsU32(src+at+20)){
   assert(wsStartingScenePlayer(&b,src+at+16,n,s,NULL,0));
  }else assert(wsAppend(&b,src+at,16+n));
  at+=16+n;
 }
 assert(wsRewriteSceneShips(&b,NULL,0));
 unsigned found=0,seen=0,heads=0;
 for(unsigned at=32;at<b.size;){
  unsigned n=wsU32(out+at+12);const unsigned char*p=out+at+16;
  assert(at+16+n<=b.size);
  if(wsTag(out+at,"SPIELER")&&!wsU32(p+4)){
   WSStartField field;
   for(unsigned i=8;i<n;){
    assert(wsStartField(p,n,&i,&field));
    if(wsStartTag(p+field.at,"HEAD")){
     heads++;CASH=(int)wsU32(field.data+4);
     assert(CASH==(s->econ.customMoney?s->econ.customMoney:s->startingMoney));
     assert(wsStartingMoneyCertificate(world,NULL,0));
     CASH--;assert(!wsStartingMoneyCertificate(world,NULL,0));CASH++;
    }
    int lead=wsStartTag(p+field.at,"SCHIFF");
    if(!lead&&!wsStartTag(p+field.at,"SCHI64"))continue;
    assert(found<3&&lead==!found&&types[found]);
    read_ship(field,s,found,types[found],&seen);
    found++;
   }
  }
  at+=16+n;
 }
 assert(heads==1&&found==1u+!!types[1]+!!types[2]&&seen==(1u<<found)-1);
 for(unsigned i=0;i<found;i++)navy_forget(ships[i]);
 assert(!used);cases++;
}

int main(void){
 setup();
 const char*names[]={"Easy","Medium","Hard"};
 for(int difficulty=0;difficulty<3;difficulty++){
  FILE*f=fopen(names[difficulty],"rb");assert(f);
  unsigned size=(unsigned)fread(src,1,sizeof src,f);assert(feof(f));fclose(f);
  WSWorldSettings s={0};
  s.size=sizeof s;s.difficulty=difficulty;s.islandCount=24;s.startIsland=s.startClimate=-1;s.startingMoney=50000;
  s.cargoTools=25;s.cargoWood=75;s.cargoFood=40;s.disasterSeverity=341;
  s.maxPolar=s.maxTemperate=s.maxTropical=128;
  for(int j=0;j<6;j++)s.climateMax[j]=128;
  for(int j=0;j<18;j++)s.islandSizeMax[j]=128;
  wsGeoDefaults(&s.geo);wsEconDefaults(&s.econ);s.geo.captainLevel=WS_GEO_NAVY?7:0;
  WSEconomy*e=&s.econ;
  for(int worldSize=256;worldSize<=2048;worldSize*=2){
   s.worldSize=worldSize;
   for(int mode=0;mode<3;mode++){
    s.cargoMode=!!mode;e->individualCargo=mode==2;
    for(int j=0;j<3;j++){
     e->shipTools[j]=20+j;e->shipWood[j]=e->shipFood[j]=0;e->shipBricks[j]=13+j;
    }
    int stock[][3]={{1502,0,0},{1503,1504,1504},{1503,1502,1502}};
    e->customFleet=0;e->customMoney=0;
    for(int v=0;v<3;v++){s.startingFleet=v;generate(&s,size,stock[v]);}
    e->customFleet=1;
    for(int lead=0;lead<3;lead++)for(int j=0;j<=6;j++)for(int k=0;k<=6;k++){
     if(!j&&k)continue;
     e->shipType[0]=traders[lead];e->shipType[1]=j?1500+j:0;e->shipType[2]=k?1500+k:0;
     e->customMoney=difficulty==0?1:difficulty==1?54321:100000;
     for(int i=0;i<3;i++){
      int t=e->shipType[i];
      unsigned cap=t?gunsByClass[t-1501]:0;
      e->shipCannons[i]=difficulty==0?cap:(j+k+i)%(cap+1);
      e->shipLevel[i]=WS_GEO_NAVY?(lead+j+k+i)%11:0;
      unsigned holds=t?holdsByClass[t-1501]:0;
      e->shipWood[i]=holds>3?50*(holds-3):0;
      e->shipFood[i]=holds>=3?48:0;
     }
     generate(&s,size,e->shipType);
    }
   }
  }
  e->shipType[1]=0;assert(!wsStartingInspect(src,size,&s,NULL,0));
  e->shipType[1]=1504;e->shipCannons[1]=6;e->shipFood[1]=1;assert(!wsStartingInspect(src,size,&s,NULL,0));
  e->shipFood[1]=0;e->shipCannons[1]=7;assert(!wsStartingInspect(src,size,&s,NULL,0));
  e->shipCannons[1]=1;e->shipType[1]=1502;assert(!wsStartingInspect(src,size,&s,NULL,0));
  e->shipCannons[1]=0;e->shipLevel[1]=WS_GEO_NAVY?11:1;assert(!wsStartingInspect(src,size,&s,NULL,0));
  e->shipLevel[1]=0;e->customMoney=100001;assert(!wsStartingInspect(src,size,&s,NULL,0));
 }
 assert(cases==4752);
 return 0;
}
'''


class FleetSceneTests(unittest.TestCase):
    def test_pinned_history_edition_ware_and_ship_tables(self):
        copy = ROOT / '.local/game-copies/World Settings'
        if not all((copy / name).is_file() for name in ('AnnoGame.dll', 'Figuren.addon')):
            self.skipTest('Optional licensed History Edition inputs are unavailable')
        from anno1503_overhaul.navy import ASSETS
        data = (copy / 'AnnoGame.dll').read_bytes()
        self.assertIn(sha256(data).hexdigest(), {
            '06af5111316276c73efe9dde355b06c479fa36d617478722a9700c36225b15bf',
            'e6f01d19e8e16e6716c0a6c7d3ba00273c9df493e051b8ba62865ee4b53dfdea'})
        pe = PE(data)
        base, = pe.unpack('<Q', pe.optional + 24)
        self.assertEqual(pe.read(0x19a98, 8), bytes.fromhex('488b8cc1b02d0200'))
        for good, expected in ((41, b'WERKZEUG'), (42, b'HOLZ'), (43, b'ZIEGEL')):
            pointer, = struct.unpack('<Q', pe.read(0x22db0 + 8*good, 8))
            self.assertEqual(pe.read(pointer - base, 16).split(b'\0')[0], expected)

        with (copy / 'Figuren.addon').open('rb') as file, mmap(file.fileno(), 0, access=ACCESS_READ) as figures:
            self.assertEqual(sha256(figures).hexdigest(), ASSETS['Figuren.addon'])

            def fields(offset, end):
                while offset < end:
                    name, size = struct.unpack_from('<12sI', figures, offset)
                    offset += 16
                    self.assertLessEqual(offset+size, end)
                    yield name.rstrip(b'\0'), offset, offset+size
                    offset += size

            tag, start, end = next(fields(16, len(figures)))
            self.assertEqual(tag, b'FIGUREN')
            actual = {}
            for name, lo, hi in fields(start, end):
                if name != b'ENTRY':
                    continue
                ship, = struct.unpack_from('<I', figures, lo+4)
                if not 1501 <= ship <= 1506:
                    continue
                row = {tag: figures[p:q] for tag, p, q in fields(lo+8, hi)
                       if tag in (b'LOGIC', b'WARE', b'BEWOHNTYPE', b'HEAD')}
                self.assertEqual(row[b'BEWOHNTYPE'], b'SHIP\0')
                self.assertLess(struct.unpack_from('<f', row[b'HEAD'], 16)[0], 3.0)
                # LOGIC +0x10 contains capacity in 1/256 tonnes, +0x13 is
                # the hold count, and +0x26 the maximum number of cannons.
                actual[ship] = (row[b'WARE'].rstrip(b'\0'), *struct.unpack_from('<HxB18xB', row[b'LOGIC'], 16))
            self.assertEqual(actual, {1501: (b'KRIEGSCHIFF3', 50*256, 4, 12),
                                      1502: (b'HANDELSCHIFF1', 50*256, 4, 0),
                                      1503: (b'HANDELSCHIFF3', 50*256, 8, 6),
                                      1504: (b'KRIEGSCHIFF1', 50*256, 2, 6),
                                      1505: (b'HANDELSCHIFF2', 50*256, 6, 4),
                                      1506: (b'KRIEGSCHIFF2', 50*256, 3, 8)})

    def test_refuse_unknown_certificate_without_partial_staging(self):
        files = sources(True, True)
        name = PRIVATE + 'starting_fleet_certificate.inc'
        files[name] = files[name].replace(b'guns!=', b'other!=')
        before = dict(files)
        with self.assertRaises(RuntimeBuildError):
            apply_fleet3(files, navy=True)
        self.assertEqual(files, before)

    def test_single_player_economy_fleets(self):
        legacy = ROOT / 'legacy/world_settings' / PRIVATE
        catalogue = (legacy / 'world_catalogue.h').read_text()
        with tempfile.TemporaryDirectory(prefix='world-fleet3-') as name:
            work = Path(name)
            for scene in ('Easy', 'Medium', 'Hard'):
                data = re.search(r'wsScene' + scene + r'\[\]\s*=\s*\{(.*?)\};', catalogue, re.S)[1]
                (work / scene).write_bytes(bytes(map(int, re.findall(r'\d+', data))))
            (work / 'fixture.c').write_text(FIXTURE, encoding='ascii')
            (work / 'world_size.inc').write_bytes((legacy / 'world_size.inc').read_bytes())
            for navy in (False, True):
                for food in (False, True):
                    with self.subTest(navy=navy, food=food):
                        files = sources(navy, food)
                        apply_fleet3(files, navy=navy)
                        for path, data in files.items():
                            if path.endswith('world_backend.h'):
                                data = data.replace(b'__declspec(dllexport)', b'').replace(b'__stdcall', b'')
                            (work / Path(path).name).write_bytes(data)
                        exe = work / 'fixture.exe'
                        subprocess.run([*fixture_compiler(), '-O2', '-std=c11', '-fno-strict-aliasing',
                                        '-I', str(ROOT / 'tests'), 'fixture.c', '-o', str(exe)],
                                       check=True, cwd=work, timeout=120)
                        subprocess.run([exe], check=True, cwd=work, timeout=30)
