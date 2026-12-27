static inline const char *wsGeoValidate(const WSWorldSettings*s){
 const WSGeoOptions*g=wsGeoOptions(s);
 if(s->worldSize!=256&&s->worldSize!=512&&s->worldSize!=1024&&s->worldSize!=2048)
  return "Choose a supported world size.";
 if(g->captainLevel<0||g->captainLevel>10||(!WS_GEO_NAVY&&g->captainLevel))
  return "Starting captains need Navy Overhaul. Choose a level from 1 to 10 or no captain.";
 if(g->climatePlacement<0||g->climatePlacement>6)return "Choose a climate distribution.";
 if(g->mountain<0||g->mountain>3||g->river<0||g->river>3||g->coast<0||g->coast>3)
  return "Choose a terrain preference from each list.";
 if(g->volcanoMin<0||g->volcanoMax>128||g->volcanoMin>g->volcanoMax||g->volcanoMin>s->islandCount)
  return "The volcanic island range must fit the island count.";
 if(g->groupCount<0||g->groupCount>16||g->groupMin<0||g->groupMax<0||g->groupMin>128||g->groupMax>128)
  return "Choose up to 16 groups and up to 128 islands per group.";
 if(g->border<0||g->border>=s->worldSize/2||g->laneWidth<0||g->laneWidth>=s->worldSize||
    g->groupDistance<0||g->groupDistance>s->worldSize||g->oceanSize<0||g->oceanSize>=s->worldSize)
  return "Use smaller border, central sea, group distance or shipping lanes. Zero uses automatic spacing.";
 if(s->layoutStyle==1||s->layoutStyle==10){
  int ok=0,lo=g->groupMin?g->groupMin:1,hi=g->groupMax?g->groupMax:128;
  for(int n=1;n<=16;n++)if((!g->groupCount||n==g->groupCount)&&
      lo*n<=s->islandCount&&hi*n>=s->islandCount)ok=1;
  if(!ok)return "Group count and islands per group cannot fit the requested total.";
 }
 int needed=0;
 for(int c=0;c<6;c++){
  if(g->climateRegion[c]<0||g->climateRegion[c]>9)return "Choose a valid climate region.";
  int low=g->emptyMin[c],high=g->emptyMax[c],sumLow=0,sumHigh=0;
  if(low<0||high>128||low>high)return "Check the uninhabited climate ranges.";
  for(int j=3*c;j<3*c+3;j++){
   int a=g->emptySizeMin[j],b=g->emptySizeMax[j];
   if(a<0||b>128||a>b||a>s->islandSizeMax[j])return "Uninhabited size limits conflict with the island table.";
   sumLow+=a;sumHigh+=b<s->islandSizeMax[j]?b:s->islandSizeMax[j];
  }
  if(low<sumLow)low=sumLow;
  if(low>high||low>sumHigh||low>s->climateMax[c])return "Uninhabited ranges conflict with climate totals or sizes.";
  needed+=low;
 }
 if(needed>s->islandCount)return "Increase the island count or reduce the uninhabited island minimums.";
 for(int i=0;i<128;i++){
  const WSGeoPin*p=g->pins+i;
  if(!p->flags){
   if(p->templateIndex|p->x|p->y|p->rotation)return "Inactive island edit contains data.";
   continue;
  }
  if(s->mapVisibility==0)return "Unlock all islands before choosing an unexplored map.";
  if(i>=s->islandCount)return "Unlock islands outside the new island count first.";
  if((p->flags!=1u&&p->flags!=3u&&p->flags!=4u&&p->flags!=6u&&p->flags!=11u)||p->rotation>3||p->templateIndex>=444u)
   return "Invalid island lock or replacement.";
  if((p->x|p->y)&7u||p->x>=(uint32_t)s->worldSize||p->y>=(uint32_t)s->worldSize)
   return "A locked island is outside the world. Move or unlock it first.";
 }
 return NULL;
}
