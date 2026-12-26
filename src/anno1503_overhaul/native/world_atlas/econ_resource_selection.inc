/* Custom resources count ordinary islands. Count the same islands when
 * selecting the terrain that will host them. A native town can supply a
 * world essential but cannot satisfy an ordinary-island quota. */
static int wsEconFill(const WSWorldSettings*s,uint32_t count){
 const WSEconomy*e=&s->econ;
 if(!e->resourceOverride)return wsChooseBalancedFill(s,count);
 int missing[15],empty[6]={0},ore[6]={0},total=0,withOre=0;
 for(int k=0;k<15;k++)missing[k]=e->resourceOverride==WS_ECON_MANUAL?e->resourceMin[k]:0;
 for(uint32_t i=0;i<count;i++){
  const WSTemplate*t=&wsTemplates[planned[i].templateIndex];
  if(t->cultures||wsTemplateFaction(t))continue;
  unsigned c=t->climate;
  empty[c]++;total++;
  if(t->oreSlots&&mineralMasks[c]){ore[c]++;withOre++;}
  for(int k=0;k<15;k++)if(missing[k]>0){
   uint32_t mask=k<10?(t->fertileLand?cropMasks[c]:0u):(t->oreSlots?mineralMasks[c]:0u);
   missing[k]-=!!(mask&wsEconBit[k]);
  }
 }
 /* Keep explicit size minima ahead of weighted filling. The quota predicate
  * still reserves room for every other climate, size and terrain minimum. */
 int sizeDue=0;
 for(int j=0;j<18;j++)if(wsSelectedSizes[j]<(uint32_t)s->islandSizeMin[j])sizeDue=1;
 int goal=total+s->islandCount-(int)count;
 int best=-1,climate=-1,oreBit=0,cell=-1;
 uint32_t tie=0;
 for(uint32_t i=0;i<WS_COUNT;i++){
  const WSTemplate*t=&wsTemplates[i];
  int c=t->climate,j=(int)wsIslandQuotaCell(t);
  if(sizeDue?wsSelectedSizes[j]>=(uint32_t)s->islandSizeMin[j]:!wsClimateQuotaFiller(s,c))continue;
  if(!wsSelectionMatch(i,s,0,-1,0,0,1,0))continue;
  int priority=0,want=0,score=0;
  for(int k=0;k<15;k++)if(missing[k]){
   uint32_t mask=k<10?(t->fertileLand?cropMasks[c]:0u):(t->oreSlots?mineralMasks[c]:0u);
   if(mask&wsEconBit[k]){
    score+=missing[k]*16;
    if(k>=10&&missing[k]>priority){priority=missing[k];want=(int)wsEconBit[k];}
   }
  }
  /* Northern, Jungle and Steppe cover all five minerals. Prairie adds
   * tobacco. Seek a second mineral host where possible, then follow
   * climate weights. Pins and hard quotas always take precedence. */
  int regional=c==2||c==4||c==5;
  int host=t->oreSlots&&mineralMasks[c];
  if(regional&&!empty[c])score+=10;
  else if(regional&&host&&!ore[c])score+=8;
  else if(c==3&&!empty[c])score+=6;
  else if(regional&&goal>=9&&host&&ore[c]<2)score+=4;
  if(host&&(withOre*3<goal*2||!ore[c]||(regional&&goal>=9&&ore[c]<2))){
   if(!want)want=1; /* All ore-bearing climates support iron. */
   score++;
  }
  /* Compare ordinary counts divided by climate weights without rounding.
   * Randomise ties by climate, not by how many templates it happens to own. */
  uint32_t rank=wsResourceHash(s->mapSeed,count,(uint32_t)c);
  if(score<best)continue;
  if(score==best){
   uint32_t left=(uint32_t)empty[c]*wsClimateWeight(s,climate);
   uint32_t right=(uint32_t)empty[climate]*wsClimateWeight(s,c);
   if(left>right||(left==right&&rank<=tie))continue;
  }
  best=score;climate=c;oreBit=want;cell=sizeDue?j:-1;tie=rank;
 }
 if(climate<0)return wsChooseBalancedFill(s,count);
 wsQuotaFillCell=cell;
 int pick=wsChoose(s,0,climate,oreBit,0,1,0);
 wsQuotaFillCell=-1;
 return pick>=0?pick:wsChooseBalancedFill(s,count);
}
