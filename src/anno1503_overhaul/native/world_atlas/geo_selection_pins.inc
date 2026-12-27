/* Add edited islands before choosing cultures and resources. Preserve the
 * order within those two sets, then put every edit back into its original
 * plan slot before packing and assigning starts. */
static int wsGeoAddPins(const WSWorldSettings*s,uint32_t*count,uint32_t*seen,uint32_t*factions,char*error,uint32_t cap){
 const WSGeoOptions*g=wsGeoOptions(s);
 if(!wsGeoSel.pins)return 1;
 for(uint32_t slot=0;slot<(uint32_t)s->islandCount;slot++){
  const WSGeoPin*p=g->pins+slot;
  if(!p->flags)continue;
  uint32_t t=p->templateIndex;
  if(t>=WS_COUNT||!wsEligible(&wsTemplates[t],s)){
   snprintf(error,cap,"Island %u no longer fits these settings. Unlock it or restore its size, climate or faction.",slot+1u);return 0;
  }
  if(p->flags&4u){
   uint32_t selected=0,available=0;
   for(uint32_t i=0;i<WS_COUNT;i++)if(wsGeoCompatible(t,i,s)&&wsGeoCandidate(s,i)){
    if(++available==1||wsRandom()%available==0)selected=i;
   }
   if(!available){snprintf(error,cap,"No different shape fits island %u with this climate, footprint, occupants and terrain limits.",slot+1u);return 0;}
   t=selected;
  }else if(p->rotation&&!wsIslandRotationEligible(t)){
   snprintf(error,cap,"Island %u has no certified rotation. Restore its original orientation.",slot+1u);return 0;
  }
  uint32_t faction=wsTemplateFaction(&wsTemplates[t]);
  if((*factions&faction)||!wsAdd(t,count)){
   snprintf(error,cap,"Island %u would duplicate a special faction. Unlock it first.",slot+1u);return 0;
  }
  *seen|=wsTemplates[t].cultures;*factions|=faction;
 }
 return 1;
}
static void wsGeoRestoreSlots(const WSWorldSettings*s,uint32_t count){
 if(!wsGeoSel.pins)return;
 const WSGeoOptions*g=wsGeoOptions(s);
 WSPlanIsland copy[WS_LIMIT];uint32_t first=0,rest=0;
 memcpy(copy,planned,sizeof(*copy)*count);
 for(uint32_t i=0;i<count;i++)if(g->pins[i].flags)rest++;
 for(uint32_t i=0;i<count;i++)planned[i]=copy[g->pins[i].flags?first++:rest++];
}
static int wsGeoSelectionReady(const WSWorldSettings*s,char*message,uint32_t cap){
 wsGeoSel.filling=1;memset(wsGeoSel.cache,0,sizeof wsGeoSel.cache);
 if(wsGeoSel.constrained&&!wsGeoFits(s,-1,0,0)){
  snprintf(message,cap,"Uninhabited or volcanic island limits cannot fit the remaining slots. Check native islands, locks, island sizes and climate totals.");
  return 0;
 }
 if(wsGeoSel.pins&&!wsIslandQuotaTotalsFit(s,wsSelectedSizes,NULL)){
  snprintf(message,cap,"The locked islands conflict with the climate or island-size limits.");
  return 0;
 }
 return 1;
}
/* Final verification derives everything from the generated rows again.
 * This never trusts quota counters, cached availability or the preview. */
static int wsGeoSelectionCertificate(const WSWorldSettings*s,const WSPlanIsland*rows,uint32_t count){
 const WSGeoOptions*g=wsGeoOptions(s);
 int empty[6]={0},sizes[18]={0},volcanoes=0;
 for(uint32_t i=0;i<count;i++){
  const WSGeoPin*p=g->pins+i;
  const WSPlanIsland*r=rows+i;
  uint32_t t=r->templateIndex;
  if(t>=WS_COUNT||r->climate>=6||r->climate!=wsTemplates[t].climate||r->cultures!=wsTemplates[t].cultures)return 0;
  if((p->flags&1u)&&(p->templateIndex!=t||p->rotation!=r->rotation))return 0;
  if((p->flags&4u)&&!wsGeoCompatible(p->templateIndex,t,s))return 0;
  if((p->flags&2u)&&(p->x!=r->x||p->y!=r->y))return 0;
  if(wsGeoEmpty(t)){empty[r->climate]++;sizes[wsIslandQuotaCell(&wsTemplates[t])]++;}
  volcanoes+=wsGeoVolcano(t);
 }
 for(int c=0;c<6;c++)if(empty[c]<g->emptyMin[c]||empty[c]>g->emptyMax[c])return 0;
 for(int z=0;z<18;z++)if(sizes[z]<g->emptySizeMin[z]||sizes[z]>g->emptySizeMax[z])return 0;
 return volcanoes>=g->volcanoMin&&volcanoes<=g->volcanoMax;
}
