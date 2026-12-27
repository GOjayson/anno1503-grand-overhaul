"""Geography selection on a private native fixture with no engine or network."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from navy_fixture import fixture_compiler
from test_world_atlas_editor import ROOT, PRIVATE, editor_inputs, world_atlas
from anno1503_overhaul.world_geography import apply_geography
from anno1503_overhaul.world_island_catalogue import IslandCatalogueError, template_resolver
from anno1503_overhaul.world_selection2 import apply_selection2, derive_terrain, _TERRAIN
from anno1503_overhaul.world_update2 import apply_geo_fields
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


def inputs():
    files = editor_inputs()
    world_atlas.apply_singleplayer_atlas(files)
    apply_geo_fields(files)
    return files


class TerrainStaging(unittest.TestCase):
    def test_exact_native_landscape_census(self):
        host = ROOT / '.local/game-copies/World Settings'
        assets = ROOT / '.local/baselines/world_settings/assets'
        if not host.is_dir() or not assets.is_dir():
            self.skipTest('Explicit local HE island copies are unavailable.')
        data = inputs()[PRIVATE + 'world_catalogue.h']
        self.assertEqual(derive_terrain(data, template_resolver(host, assets)), _TERRAIN)
        self.assertEqual(sum(bool(x & 0xf0) for x in _TERRAIN), 72)
        self.assertEqual(sum(bool(x & 0x10000) for x in _TERRAIN), 65)
        with self.assertRaises(IslandCatalogueError):
            derive_terrain(data, lambda _: b'unknown template')

    def test_unknown_selection_and_catalogue_changes_refused_atomically(self):
        source = inputs()
        for name, old in [('world_catalogue.h', b'WSTemplate'), ('world_backend.c', b'wsIslandSelectionAdded'),
                          ('island_rotation_plan.h', b'wsAssignIslandRotations')]:
            files = dict(source)
            files[PRIVATE + name] = files[PRIVATE + name].replace(old, b'other')
            before = dict(files)
            with self.assertRaises((IslandCatalogueError, RuntimeBuildError)):
                apply_selection2(files)
            self.assertEqual(files, before)


HEADER = r'''
#ifndef _WIN32
#define __declspec(x)
#define __stdcall
#endif
#undef NDEBUG
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "world_backend.h"
#include "world_catalogue.h"
#include "world_ship_reserves.h"
#include "world_factions.h"
#define MAX_PATH 260
static WSPreviewSnapshot wsPreviewCache;
static void wsPreviewClear(void){wsPreviewCache.state=0;}
static void wsPreviewRemember(const WSWorldSettings*s,uint32_t seed){(void)s;(void)seed;}
static int WorldSettingsAIExperimentConfigured(void){return 1;}
'''

TESTS = r'''
static WSWorldSettings defaults(void){
 WSWorldSettings s={0};
 s.size=sizeof s;s.worldSize=1024;s.islandSize=3;s.mapVisibility=1;s.islandCount=24;
 s.maxPolar=s.maxTemperate=s.maxTropical=128;
 for(int i=0;i<6;i++)s.climateMax[i]=128;
 for(int i=0;i<18;i++)s.islandSizeMax[i]=128;
 wsGeoDefaults(&s.geo);
 return s;
}
static int select_plan(const WSWorldSettings*s,uint32_t seed){
 char msg[512]={0};
 if(wsGeoValidate(s)||!wsConfigureWorldSize(s)||!wsIslandQuotaCatalogue(s,msg,sizeof msg))return 0;
 rngState=seed;
 for(int attempt=0;attempt<32;attempt++){
  wsSelectionBeginAttempt(s,attempt);wsGeoSelectionBegin(s,attempt);
  uint32_t n=0;
  if(wsSelectIslands(s,&n,cultureNames,climateNames,msg,sizeof msg)!=1)continue;
  assert(n==(uint32_t)s->islandCount);
  uint32_t climates=0,cultures=0,factions=0,minerals=0,crops=0,whales=0;
  for(uint32_t i=0;i<n;i++){
   planned[i].id=i;
   planned[i].x=s->geo.pins[i].x;planned[i].y=s->geo.pins[i].y;
   const WSTemplate*t=&wsTemplates[planned[i].templateIndex];
   climates|=1u<<t->climate;cultures|=t->cultures;minerals|=planned[i].mineralMask;
   assert(!(factions&wsTemplateFaction(t)));factions|=wsTemplateFaction(t);
   crops|=planned[i].cropMask;whales+=t->whales;
  }
  assert(climates==63&&cultures==s->cultures&&factions==s->factions);
  assert(whales&&(minerals&0x2fu)==0x2fu&&crops==0x1ffffu);
  assert(wsAssignIslandRotations(s,seed,planned,n,msg,sizeof msg));
  assert(wsIslandRotationsValid(s,planned,n));
  assert(wsGeoSelectionCertificate(s,planned,n));
  assert(wsClimateQuotaCertificate(s,planned,n));
  return 1;
 }
 return 0;
}
static int volcanoes(int n){
 int count=0;for(int i=0;i<n;i++)count+=wsGeoVolcano(planned[i].templateIndex);return count;
}
static void quotas(void){
 WSWorldSettings s=defaults();
 s.cultures=255;s.factions=3;
 s.geo.emptyMin[2]=s.geo.emptyMax[2]=3;
 s.geo.emptySizeMin[6]=s.geo.emptySizeMax[6]=2;
 s.geo.volcanoMin=s.geo.volcanoMax=2;
 s.islandVariety=2;
 for(uint32_t seed=1;seed<=12;seed++){
  assert(select_plan(&s,seed));
  int ordinary=0,small=0;
  for(int i=0;i<s.islandCount;i++){
   WSPlanIsland*p=planned+i;
   if(p->climate==2&&!p->cultures&&!wsTemplateFactions[p->templateIndex]){
    ordinary++;small+=p->width<128u&&p->height<128u;
   }
  }
  assert(ordinary==3&&small==2&&volcanoes(s.islandCount)==2);
 }
 s.geo.volcanoMax=1;s.geo.volcanoMin=0;
 assert(!wsGeoSelectionCertificate(&s,planned,24));
 s.geo.volcanoMax=0;assert(select_plan(&s,54321)&&volcanoes(24)==0);
 s=defaults();s.geo.emptyMax[0]=0;
 assert(!select_plan(&s,3719));
 s=defaults();s.geo.volcanoMin=23;
 assert(!select_plan(&s,3719));
}
static int sum_metric(const WSWorldSettings*s,int shift,int mask){
 int score=0;
 for(uint32_t seed=1;seed<=6;seed++){
  assert(select_plan(s,seed));
  for(int j=0;j<s->islandCount;j++)score+=(int)(wsGeoLandscape[planned[j].templateIndex]>>shift)&mask;
 }
 return score;
}
static void preferences(void){
 WSWorldSettings s=defaults();
 s.geo.mountain=1;int flat=sum_metric(&s,0,15);
 s.geo.mountain=2;int mixed=sum_metric(&s,0,15);
 s.geo.mountain=3;int steep=sum_metric(&s,0,15);
 assert(flat<mixed&&mixed<steep);
 s.geo.mountain=0;
 s.geo.river=1;int dry=sum_metric(&s,4,15);
 s.geo.river=2;int temperate=sum_metric(&s,4,15);
 s.geo.river=3;int wet=sum_metric(&s,4,15);
 assert(dry<temperate&&temperate<wet);
 s.geo.river=0;
 for(int c=1;c<4;c++){
  int shift=c==1?16:4*c,mask=c==1?1:15;
  s.geo.coast=0;int before=sum_metric(&s,shift,mask);
  s.geo.coast=c;assert(sum_metric(&s,shift,mask)>before);
 }
 s.geo.coast=0;s.layoutStyle=12;
 assert(select_plan(&s,1)&&volcanoes(24)>=3);
 s.geo.volcanoMax=0;assert(select_plan(&s,1)&&volcanoes(24)==0);
}
static void pins(void){
 WSWorldSettings s=defaults();
 s.factions=3;s.cultures=255;s.islandRotation=1;
 assert(select_plan(&s,3719));
 WSPlanIsland first[24];memcpy(first,planned,sizeof first);
 int turn=-1,replace=-1;
 for(int j=0;j<24;j++){
  uint32_t t=first[j].templateIndex;
  s.geo.pins[j]=(WSGeoPin){11,t,8u*(uint32_t)j,16,first[j].rotation};
  if(wsGeoRotationEligible(t))turn=j;
  if(wsGeoReplacementAvailable(t,&s))replace=j;
 }
 assert(turn>=0&&replace>=0);
 s.geo.pins[turn].rotation=1;s.islandRotation=0;
 assert(select_plan(&s,4781));
 assert(planned[turn].rotation==1);
 for(int j=0;j<24;j++)assert(planned[j].templateIndex==first[j].templateIndex);
 planned[turn].rotation=2;
 assert(!wsIslandRotationsValid(&s,planned,24)&&!wsGeoSelectionCertificate(&s,planned,24));
 s.geo.pins[replace].flags=6;
 assert(select_plan(&s,493));
 assert(wsTemplateShapeIds[first[replace].templateIndex]!=wsTemplateShapeIds[planned[replace].templateIndex]);
 for(int j=0;j<24;j++)if(j!=replace)assert(planned[j].templateIndex==first[j].templateIndex);
 wsGeoDefaults(&s.geo);
 s.geo.pins[19]=(WSGeoPin){3,first[turn].templateIndex,88,256,3};
 assert(select_plan(&s,591));
 assert(planned[19].templateIndex==first[turn].templateIndex&&planned[19].rotation==3);
 planned[19].x+=8;assert(!wsGeoSelectionCertificate(&s,planned,24));
 s.geo.pins[19].templateIndex=first[0].templateIndex;
 assert(!wsGeoRotationEligible(first[0].templateIndex));
 assert(!select_plan(&s,8912));
}
/* Use the production selection, packing, fertility, starting position and
 * final validation passes together. A single manual rotation on a valid
 * plan must not move any neighbouring island in any of the 13 layouts. */
static void geography(void){
 WSWorldSettings s=defaults();
 s.difficulty=1;s.startClimate=-1;s.startIsland=-1;s.startingMoney=30000;s.aiDifficulty=1;
 s.mapSeed=123456789;s.disasters=1;s.disasterMask=31;s.disasterFrequency=341;s.disasterSeverity=341;
 s.cultures=255;s.factions=3;s.islandVariety=2;
 s.geo.emptyMin[2]=s.geo.emptyMax[2]=3;s.geo.emptySizeMin[6]=s.geo.emptySizeMax[6]=2;
 s.geo.mountain=1;s.geo.river=3;s.geo.coast=1;s.geo.volcanoMin=s.geo.volcanoMax=2;
 for(int style=0;style<13;style++){
  s.layoutStyle=style;
  char reason[512]={0};
  assert(WorldSettingsBuildPlan(&s,s.mapSeed,reason,sizeof reason));
  assert(planCount==24&&volcanoes(24)==2);
  WSWorldSettings pinned=s;
  WSPlanIsland prior[24];memcpy(prior,planned,sizeof prior);
  int turn=-1;
  for(uint32_t i=0;i<planCount;i++){
   WSPlanIsland*p=planned+i;
   pinned.geo.pins[i]=(WSGeoPin){11,p->templateIndex,p->x,p->y,p->rotation};
   if(wsGeoRotationEligible(p->templateIndex))turn=i;
  }
  assert(turn>=0);
  pinned.geo.pins[turn].flags=3;pinned.geo.pins[turn].rotation=1;
  assert(WorldSettingsBuildPlan(&pinned,s.mapSeed,reason,sizeof reason));
  assert(planCount==24&&planned[turn].rotation==1);
  prior[turn].rotation=1;
  assert(!memcmp(prior,planned,sizeof prior));
 }
}
int main(int argc,char**argv){
 if(argc!=2)return 1;
 if(!strcmp(argv[1],"quotas"))quotas();
 else if(!strcmp(argv[1],"preferences"))preferences();
 else if(!strcmp(argv[1],"pins"))pins();
 else if(!strcmp(argv[1],"geography"))geography();
 else return 2;
 return 0;
}
'''


class SelectorNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix='anno-geo-selection-')
        cls.addClassCleanup(temp.cleanup)
        folder = Path(temp.name)
        files = inputs()
        apply_selection2(files)
        apply_geography(files)
        for key, value in files.items():
            if key.startswith(PRIVATE) and key.endswith(('.inc', '.h')):
                (folder / Path(key).name).write_bytes(value)
        backend = files[PRIVATE + 'world_backend.c'].decode()
        planner = backend[backend.index('#define WS_LIMIT'):backend.index('static uint32_t wsU32(')]
        fixture = HEADER + planner.replace('#include "preview_state.inc"', '') + TESTS
        (folder / 'select.c').write_text(fixture, encoding='ascii')
        cls.exe = folder / 'selection.exe'
        subprocess.run([*fixture_compiler(), '-std=c11', '-O2', 'select.c', '-o', str(cls.exe)],
                       cwd=folder, check=True, timeout=100)

    def test_nested_uninhabited_intervals_and_volcano_limits(self):
        subprocess.run([self.exe, 'quotas'], check=True, timeout=30)

    def test_mountains_rivers_coasts_and_volcanic_ring(self):
        subprocess.run([self.exe, 'preferences'], check=True, timeout=30)

    def test_sparse_anchor_automatic_rotation_and_compatible_replacement(self):
        subprocess.run([self.exe, 'pins'], check=True, timeout=30)

    def test_manual_rotation_preserves_resources_and_anchored_map_in_every_layout(self):
        subprocess.run([self.exe, 'geography'], check=True, timeout=30)
