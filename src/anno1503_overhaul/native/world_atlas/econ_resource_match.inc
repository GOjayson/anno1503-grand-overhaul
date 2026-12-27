/* A bounded capacitated bipartite matching. Each ordinary island has a
 * single edge to each supported good, even if it has several deposits.
 * Reserve starts, meet hard minima, then share remaining space among the
 * requested density targets. Never delete or duplicate an occurrence. */
typedef struct WSEconMatch{
 uint32_t seed;
 int first,end,mode;
 uint32_t old[WS_LIMIT],support[WS_LIMIT],assigned[WS_LIMIT],locked[WS_LIMIT];
 int capacity[WS_LIMIT],used[15],goal[15];
} WSEconMatch;

/* A mask identifies which of the four selected starts can use this island.
 * Keep a smallest cover, favouring existing bonuses and open deposit slots.
 * This allows a single shared region to satisfy several player guarantees. */
static int wsEconCover(WSEconMatch*m,const WSEconAccess*a,int k){
 uint32_t bit=wsEconBit[k],need=a->required[k];
 if(!need)return 1;
 typedef struct Choice{int cost;uint32_t count,rows[4];} Choice;
 Choice best[16]={0};
 for(int i=1;i<16;i++)best[i].cost=100000;
 for(uint32_t i=0;i<planCount;i++){
  uint32_t cover=a->nearOwners[i]&need;
  int room=m->capacity[i]-wsPop(m->assigned[i]);
  if(!cover||!(m->support[i]&bit)||room<=0)continue;
  int cost=1000+((m->old[i]&bit)?0:100)-room;
  for(uint32_t mask=0;mask<16;mask++){
   uint32_t next=mask|cover;
   if(best[mask].cost+cost>=best[next].cost)continue;
   best[next]=best[mask];best[next].cost+=cost;
   best[next].rows[best[next].count++]=i;
  }
 }
 if(!best[need].count)return 0;
 m->used[k]=(int)best[need].count;
 for(uint32_t j=0;j<best[need].count;j++){
  uint32_t i=best[need].rows[j];
  m->locked[i]|=bit;m->assigned[i]|=bit;
 }
 return 1;
}

/* Find an augmenting path. A displaced edge is re-homed before its source
 * is touched. Each resource vertex is visited once in this search. */
static int wsEconPlace(WSEconMatch*m,int k,uint32_t*seen){
 uint32_t bit=wsEconBit[k];
 if(*seen&bit)return 0;
 *seen|=bit;
 uint32_t best=WS_LIMIT,tie=0;
 int64_t bestScore=0;
 for(uint32_t i=0;i<planCount;i++){
  if(!(m->support[i]&bit)||(m->assigned[i]&bit)||wsPop(m->assigned[i])>=m->capacity[i])continue;
  /* Retain the selected spread/region pattern before filling new slots. */
  int64_t score=(m->old[i]&bit)?INT64_C(100000000000):0;
  /* Use a new coast or mountain before stacking bonuses, except when the
   * player explicitly wants concentrated regions. No extra RNG draws. */
  if(m->mode!=2)score-=INT64_C(200000000000)*wsPop(m->assigned[i]);
  if(m->mode)for(uint32_t j=0;j<planCount;j++)if(m->assigned[j]&bit){
   int64_t distance=(int64_t)wsResourceCentreDistance(i,j);
   score+=m->mode==1?distance:-distance;
  }
  uint32_t rank=wsResourceHash(m->seed,i,(uint32_t)k);
  if(best==WS_LIMIT||score>bestScore||(score==bestScore&&rank>tie)){best=i;bestScore=score;tie=rank;}
 }
 if(best<planCount){m->assigned[best]|=bit;return 1;}
 for(uint32_t i=0;i<planCount;i++){
  if(!(m->support[i]&bit)||(m->assigned[i]&bit))continue;
  uint32_t moveable=m->assigned[i]&~m->locked[i];
  for(int j=m->first;j<m->end;j++)if((moveable&wsEconBit[j])&&wsEconPlace(m,j,seen)){
   m->assigned[i]=(m->assigned[i]&~wsEconBit[j])|bit;return 1;
  }
 }
 return 0;
}
static int wsEconAssign(const WSWorldSettings*s,const WSEconAccess*a,int mineral,uint32_t seed,
                        uint32_t*out,char*error,uint32_t cap){
 const WSEconomy*e=&s->econ;
 int manual=e->resourceOverride==WS_ECON_MANUAL;
 int limit=manual?(mineral?e->mineralCap:e->cropCap):0;
 WSEconMatch m={0};
 m.first=mineral?10:0;m.end=mineral?15:10;m.seed=seed;m.mode=s->resourceDistribution;
 uint32_t bits=mineral?0x2fu:WS_OPTIONAL_CROPS,fixed=0;
 for(uint32_t i=0;i<planCount;i++){
  out[i]=mineral?planned[i].mineralMask:planned[i].cropMask;
  if(!wsResourceOrdinary(i)){fixed|=out[i];continue;}
  int slots=mineral?(int)wsTemplates[planned[i].templateIndex].oreSlots:10;
  m.capacity[i]=limit&&limit<slots?limit:slots;
  m.support[i]=slots?wsResourceSupported(i,mineral):0;
  m.old[i]=out[i]&bits;
 }
 if(e->resourceOverride==WS_ECON_LEGACY){
  /* The ordinary profile retains every assignment. Food alone can add a
   * requested bonus, but must never lower density, move a deposit or trade
   * away an existing guarantee for another player. */
  if(mineral)return 1;
  WSEconAccess missing=*a;
  for(int k=m.first;k<m.end;k++){
   for(uint32_t i=0;i<planCount;i++)if(m.old[i]&wsEconBit[k])missing.required[k]&=~a->nearOwners[i];
   if(!wsEconCover(&m,&missing,k))
    return wsEconFailure(k,error,cap,"no suitable land near a start. Change climates or seed.");
  }
  for(uint32_t i=0;i<planCount;i++)out[i]|=m.assigned[i];
  return 1;
 }
 /* Salt is more climate-restricted than iron. Crops requiring a nearby
  * guarantee (hops and cane) never share a climate with one another. */
 for(int k=m.end-1;k>=m.first;k--)if(!wsEconCover(&m,a,k))
  return wsEconFailure(k,error,cap,"no suitable space near a start. Change climates, caps or seed.");
 for(int k=m.first;k<m.end;k++){
  int available=0,original=0,rate=manual?e->resourceRate[k]:0;
  for(uint32_t i=0;i<planCount;i++){
   available+=!!(m.support[i]&wsEconBit[k]);original+=!!(m.old[i]&wsEconBit[k]);
  }
  int low=manual?e->resourceMin[k]:0,high=manual?e->resourceMax[k]:128;
  if(!low&&!(fixed&wsEconBit[k]))low=1;
  if(low>high||m.used[k]>high)
   return wsEconFailure(k,error,cap,"raise the maximum to keep essential or nearby resources.");
  if(low>available)
   return wsEconFailure(k,error,cap,"too few compatible islands. Lower its minimum or add islands.");
  int target=original;
  if(rate){
   int divisor=1<<(4-rate);
   target=(available+divisor-1)/divisor;
  }else if(available){
   /* Inhabited land cannot count toward an automatic target. Base the
    * target on compatible, usable islands, not the global roll. Keep the
    * Low/Mixed roll and raise a missing regional good to one if possible. */
   int fertility=mineral?s->mineralFertility:s->plantFertility;
   int floor=fertility==0?available:fertility==1?(available+1)/2:1;
   if(target<floor)target=floor;
  }
  m.goal[k]=target>high?high:target;
  while(m.used[k]<low){
   uint32_t seen=0;
   if(!wsEconPlace(&m,k,&seen))
    return wsEconFailure(k,error,cap,"more compatible slots are needed. Raise the island cap or lower minima.");
   m.used[k]++;
  }
 }
 /* Try one source of every remaining type before adding duplicates. Hard
  * limits and guaranteed starts always win. Tiny, pinned or tightly capped
  * maps may still have to trade for a type with no room on ordinary land. */
 for(int k=m.first;k<m.end;k++)if(!m.used[k]&&m.goal[k]){
  uint32_t seen=0;
  if(wsEconPlace(&m,k,&seen))m.used[k]++;
 }
 /* Explicit rates before additional automatic density. */
 for(int automatic=0;automatic<=1;automatic++){
  int more;
  do{
   more=0;
   for(int k=m.first;k<m.end;k++)if((!manual||!e->resourceRate[k])==automatic&&m.used[k]<m.goal[k]){
    uint32_t seen=0;
    if(wsEconPlace(&m,k,&seen)){m.used[k]++;more=1;}
    else m.goal[k]=m.used[k];
   }
  }while(more);
 }
 for(uint32_t i=0;i<planCount;i++)if(wsResourceOrdinary(i))out[i]=(out[i]&~bits)|m.assigned[i];
 return 1;
}
