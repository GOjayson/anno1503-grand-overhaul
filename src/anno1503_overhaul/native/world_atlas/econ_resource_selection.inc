/* Prefer an ordinary template which can satisfy several outstanding minima.
 * No preference bypasses the climate, size, empty-island or volcano filters.
 * If no minimum is waiting we call the exact prior filler with no RNG draw. */
static int wsEconFill(const WSWorldSettings*s,uint32_t count){
 const WSEconomy*e=&s->econ;
 if(!e->resourceOverride)return wsChooseBalancedFill(s,count);
 int missing[15]={0},any=0;
 for(int k=0;k<15;k++){
  int n=e->resourceMin[k];
  for(uint32_t i=0;n>0&&i<count;i++){
   const WSTemplate*t=&wsTemplates[planned[i].templateIndex];
   if(t->cultures||wsTemplateFaction(t))continue;
   uint32_t mask=k<10?(t->fertileLand?cropMasks[t->climate]:0u):(t->oreSlots?mineralMasks[t->climate]:0u);
   n-=!!(mask&wsEconBit[k]);
  }
  missing[k]=n;any|=n;
 }
 if(!any)return wsChooseBalancedFill(s,count);
 int best=0,climate=-1,ore=0;
 uint32_t tie=0;
 for(uint32_t i=0;i<WS_COUNT;i++){
  const WSTemplate*t=&wsTemplates[i];
  if(!wsSelectionMatch(i,s,0,-1,0,0,1,0)||!wsClimateQuotaFiller(s,t->climate))continue;
  int score=0,priority=0,want=0;
  for(int k=0;k<15;k++)if(missing[k]){
   uint32_t mask=k<10?(t->fertileLand?cropMasks[t->climate]:0u):(t->oreSlots?mineralMasks[t->climate]:0u);
   if(mask&wsEconBit[k]){
    score+=missing[k];
    if(k>=10&&missing[k]>priority){priority=missing[k];want=(int)wsEconBit[k];}
   }
  }
  uint32_t rank=wsResourceHash(s->mapSeed,count,i);
  if(score>best||(score&&score==best&&rank>tie)){best=score;climate=(int)t->climate;ore=want;tie=rank;}
 }
 if(climate>=0){
  int pick=wsChoose(s,0,climate,ore,0,1,0);
  if(pick>=0)return pick;
 }
 return wsChooseBalancedFill(s,count);
}
