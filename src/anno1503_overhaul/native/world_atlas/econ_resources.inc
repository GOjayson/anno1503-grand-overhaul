/* Advanced availability counts ordinary islands, never native towns or
 * special factions. Grain, flax and potatoes are climate defaults. Whales
 * belong to the template. None is a writable resource row. */
static const uint32_t wsEconBit[15]={2,4,16,32,64,128,256,512,1024,2048,1,2,4,8,32};
static const char*const wsEconResourceName[15]={
 "Tobacco","Spices","Sugar cane","Cotton","Grapes","Cocoa","Hops","Silk","Indigo","Herbs",
 "Iron","Gold","Salt","Gems","Marble"
};
static int wsEconActive(const WSWorldSettings*s){
 return s->econ.resourceOverride||(s->econ.foodGuarantees&31);
}
static uint32_t wsEconLast(const WSWorldSettings*s){
#if WS_ECON_UNIFIED
 return wsLastStartingParticipant(s);
#else
 return (uint32_t)s->aiCount;
#endif
}
static int wsEconFailure(int k,char*error,uint32_t cap,const char*reason){
 char message[320];
 snprintf(message,sizeof message,"%s on uninhabited islands - %s",wsEconResourceName[k],reason);
 wsMessage(error,cap,message);return 0;
}
typedef struct WSEconAccess{
 uint32_t nearOwners[WS_LIMIT],required[15];
} WSEconAccess;
static int wsEconAccess(const WSWorldSettings*s,WSEconAccess*a,char*error,uint32_t cap){
 memset(a,0,sizeof *a);
 int flags=s->econ.foodGuarantees;
 if((!WS_ECON_FOOD&&flags)||(flags&~63)||wsEconLast(s)>=4u){
  wsMessage(error,cap,"Invalid Food Overhaul or starting player choices.");return 0;
 }
 for(uint32_t owner=0;owner<=wsEconLast(s);owner++){
  int food=(!owner||(flags&32))?(flags&31):0;
  if(!food&&!s->guaranteeBasics)continue;
  uint32_t anchor;
  if(!wsStartResourceAnchor(s,owner,&anchor)||!wsResourceOrdinary(anchor)){
   wsMessage(error,cap,"Choose an uninhabited starting island near each fleet or regenerate for these resources.");return 0;
  }
  const WSPlanIsland*p=&planned[anchor];
  if((food&1)&&(!(p->cropMask&0x1000u)||!wsTemplates[p->templateIndex].fertileLand||!p->climate)){
   wsMessage(error,cap,"Potatoes need fertile land on a nonpolar starting island. Choose another start or regenerate.");return 0;
  }
  /* A terrain proxy, never a promise of fish spawns, dock placement or
   * pathfinding. The catalogue's beach score is the flat run minus six. */
  if((food&2)&&!(wsGeoLandscape[p->templateIndex]&0xf00u)){
   wsMessage(error,cap,"No long flat shore with deep water on a starting island. Change the start or regenerate.");return 0;
  }
  if((food&4)||s->guaranteeBasics){
   uint32_t c=0;wsResourceNearby(anchor,&c,NULL);
   uint32_t needed=s->guaranteeBasics?WS_RESOURCE_BASIC_CROPS:1u;
   if((c&needed)!=needed){wsMessage(error,cap,"Basic crops need nearby fertile uninhabited land. Change the start or regenerate.");return 0;}
  }
  uint32_t seat=1u<<owner,radius=wsResourceRadius();
  for(uint32_t i=0;i<planCount;i++)if(wsResourceOrdinary(i)&&
      wsResourceDistanceSquared(p,&planned[i])<=(uint64_t)radius*radius)a->nearOwners[i]|=seat;
  if(food&8)a->required[6]|=seat;
  if(food&16)a->required[2]|=seat;
  if(s->guaranteeBasics){a->required[10]|=seat;a->required[12]|=seat;}
 }
 return 1;
}
#include "econ_resource_match.inc"

/* Recount the actual assignments, including climate support, native slots and
 * the requested start coverage. No cached counters from the matching pass. */
static int wsEconRecheckResources(const WSWorldSettings*s,char*error,uint32_t cap){
 if(!wsEconActive(s))return 1;
 const WSEconomy*e=&s->econ;
 WSEconAccess a;
 if(!wsEconAccess(s,&a,error,cap))return 0;
 int counts[15]={0};
 uint32_t crops=0,ore=0;
 for(uint32_t i=0;i<planCount;i++){
  const WSPlanIsland*p=&planned[i];
  crops|=p->cropMask;ore|=p->mineralMask;
  if(!wsResourceOrdinary(i))continue;
  uint32_t c=p->cropMask&WS_OPTIONAL_CROPS,m=p->mineralMask;
  if((c&~wsResourceSupported(i,0))||(m&~wsResourceSupported(i,1))||
     (uint32_t)wsPop(m)>wsTemplates[p->templateIndex].oreSlots||
     (e->resourceOverride==WS_ECON_MANUAL&&((e->cropCap&&wsPop(c)>e->cropCap)||(e->mineralCap&&wsPop(m)>e->mineralCap)))){
   wsMessage(error,cap,"An uninhabited island exceeds its climate, deposits or resource cap.");return 0;
  }
  for(int k=0;k<15;k++)if((k<10?c:m)&wsEconBit[k]){
   counts[k]++;a.required[k]&=~a.nearOwners[i];
  }
 }
 for(int k=0;k<15;k++){
  if(!((k<10?crops:ore)&wsEconBit[k]))
   return wsEconFailure(k,error,cap,"essential world coverage is missing.");
  if(a.required[k])return wsEconFailure(k,error,cap,"missing near a selected starting island.");
  if(e->resourceOverride==WS_ECON_MANUAL&&(counts[k]<e->resourceMin[k]||counts[k]>e->resourceMax[k]))
   return wsEconFailure(k,error,cap,"count outside the selected range.");
 }
 return 1;
}

static int wsEconApplyResources(const WSWorldSettings*s,uint32_t seed,char*error,uint32_t cap){
 if(!s||!wsEconActive(s))return wsGuaranteeStartResources(s,seed,error,cap);
 if(!planCount||planCount>WS_LIMIT||!wsResourceCensusValid||wsResourceCensusCount!=planCount){
  wsMessage(error,cap,"Create a valid resource preview first.");return 0;
 }
 const char*issue=wsEconValidate(s);
 if(issue){wsMessage(error,cap,issue);return 0;}
 uint32_t old[2][WS_LIMIT],next[2][WS_LIMIT];
 for(uint32_t i=0;i<planCount;i++){old[0][i]=planned[i].cropMask;old[1][i]=planned[i].mineralMask;}
 /* With custom mineral limits, reserve iron and salt in the same solve.
  * The ordinary guarantee can only add to an existing full allocation. */
 if(s->econ.resourceOverride==WS_ECON_LEGACY&&!wsGuaranteeStartResources(s,seed,error,cap))return 0;
 WSEconAccess a;
 if(!wsEconAccess(s,&a,error,cap))goto fail;
 for(int mineral=0;mineral<=1;mineral++){
  if(!wsEconAssign(s,&a,mineral,seed,next[mineral],error,cap))goto fail;
 }
 for(uint32_t i=0;i<planCount;i++){planned[i].cropMask=next[0][i];planned[i].mineralMask=next[1][i];}
 if(!wsEconRecheckResources(s,error,cap))goto fail;
 wsResourceCensus(wsResourceCrops,wsResourceMinerals);return 1;
fail:
 for(uint32_t i=0;i<planCount;i++){planned[i].cropMask=old[0][i];planned[i].mineralMask=old[1][i];}
 wsResourceCensus(wsResourceCrops,wsResourceMinerals);return 0;
}
