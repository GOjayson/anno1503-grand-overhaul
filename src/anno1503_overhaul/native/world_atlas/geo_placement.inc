/* Native islands snap to eight-tile coordinates. Mark the exact forbidden
 * interval in a difference array per scan line. A candidate costs one
 * integer distance comparison after all rectangles have been considered. */
#include "geo_placement_zones.inc"
#include "geo_placement_targets.inc"
typedef struct WSGeoPack {
 WSGeoZones zones;
 uint32_t count,spacing,order[WS_LIMIT],group[WS_LIMIT],size[16],west[WS_LIMIT];
} WSGeoPack;
typedef struct WSGeoBest {
 uint32_t x,y,group;
 uint64_t score;
} WSGeoBest;
static void wsGeoBlock(int16_t*row,uint32_t y,const WSPlanIsland*q,const WSPlanIsland*b,uint32_t gap){
 if(y+q->height+gap<=b->y||b->y+b->height+gap<=y)return;
 uint32_t first=b->x<q->width+gap?0u:((b->x-q->width-gap)>>3)+1u;
 uint32_t last=(b->x+b->width+gap+7u)>>3;
 if(last>256u)last=256u;
 if(first<last){row[first]++;row[last]--;}
}
static uint64_t wsGeoSquare(int32_t n){return (uint64_t)((int64_t)n*n);}
static void wsGeoFind(const WSGeoPack*p,uint32_t at,WSGeoArea area,uint32_t group,
                      WSGeoPoint target,uint64_t bias,WSGeoBest*best){
 const WSPlanIsland*q=planned+p->order[at];
 uint32_t border=p->zones.border;
 if(q->width+2u*border>wsWorld||q->height+2u*border>wsWorld)return;
 uint32_t x0=border,y0=border,x1=wsWorld-border-q->width,y1=wsWorld-border-q->height;
 uint32_t dx=q->width/2u,dy=q->height/2u;
 if(area.x1<=dx||area.y1<=dy)return;
 if(x0+dx<area.x0)x0=area.x0-dx;
 if(y0+dy<area.y0)y0=area.y0-dy;
 if(x1+dx>=area.x1)x1=area.x1-dx-1u;
 if(y1+dy>=area.y1)y1=area.y1-dy-1u;
 x0=(x0+7u)&~7u;y0=(y0+7u)&~7u;
 if(x0>x1||y0>y1)return;
 for(uint32_t y=y0;y<=y1;y+=8u){
  uint64_t base=bias+wsGeoSquare((int32_t)(y+dy)-target.y);
  if(base>=best->score)continue;
  int16_t blocked[257]={0};
  for(uint32_t j=0;j<p->zones.waterCount;j++)wsGeoBlock(blocked,y,q,p->zones.water+j,0);
  for(uint32_t j=0;j<wsActiveShipReserveCount;j++)wsGeoBlock(blocked,y,q,wsActiveShipReserves+j,p->spacing);
  for(uint32_t j=0;j<at;j++){
   uint32_t i=p->order[j];
   wsGeoBlock(blocked,y,q,planned+i,p->group[i]==group?p->spacing:p->zones.groupGap);
  }
  int depth=0;
  for(uint32_t x=0;x<=x1;x+=8u){
   depth+=blocked[x>>3];
   if(x<x0||depth)continue;
   uint64_t score=base+wsGeoSquare((int32_t)(x+dx)-target.x);
   if(score<best->score)*best=(WSGeoBest){x,y,group,score};
  }
 }
}
static int wsGeoLockedPosition(WSGeoPack*p,uint32_t at,const WSGeoPin*pin){
 uint32_t i=p->order[at];WSPlanIsland*q=planned+i;
 q->x=pin->x;q->y=pin->y;q->id=i;
 if(!wsGeoNavigable(&p->zones,q))return 0;
 uint32_t member=wsGeoMembership(&p->zones,q);
 if(member>=p->zones.groups||p->size[member]>=p->zones.maximum)return 0;
 for(uint32_t j=0;j<wsActiveShipReserveCount;j++)if(!wsSeparated(q,wsActiveShipReserves+j,p->spacing))return 0;
 for(uint32_t j=0;j<at;j++){
  uint32_t k=p->order[j];
  if(!wsSeparated(q,planned+k,p->group[k]==member?p->spacing:p->zones.groupGap))return 0;
 }
 p->group[i]=member;p->size[member]++;
 return 1;
}
/* New World reserves a western home for the selected player and for each
 * active opponent. Fertile temperate islands are preferred at home. At
 * least one ordinary island remains available for an eastern expedition. */
static int wsGeoDivideWorld(const WSWorldSettings*s,WSGeoPack*p,uint32_t fixed){
 uint32_t west=0,east=0,westHomes=0,eastHomes=0,ids[WS_LIMIT],ranks[WS_LIMIT],n=0;
 int preferred=s->startIsland<0&&s->startClimate<0;
 for(uint32_t at=0;at<p->count;at++){
  uint32_t i=p->order[at];const WSPlanIsland*q=planned+i;
  const WSTemplate*t=wsTemplates+q->templateIndex;
  int ordinary=!q->cultures&&!wsTemplateFaction(t);
  int home=ordinary&&q->climate&&t->fertileLand;
  int requested=home&&(s->startIsland<0||s->startIsland==(int32_t)i)&&
                      (s->startClimate<0||s->startClimate==(int32_t)q->climate);
  if(at<fixed){
   if(q->x+q->width<=wsWorld/2u){
    p->west[i]=1;west++;westHomes+=(uint32_t)home;
    if(requested)preferred=1;
   }else{east++;eastHomes+=(uint32_t)ordinary;}
   continue;
  }
  if(!ordinary)continue;
  uint32_t rank=home?1000000u+t->fertileLand:0;
  if(q->climate==2||q->climate==3)rank+=200000u;
  if(!preferred&&requested){rank+=2000000u;preferred=1;}
  uint32_t j=n++;
  while(j&&ranks[j-1]<rank){ids[j]=ids[j-1];ranks[j]=ranks[j-1];j--;}
  ids[j]=i;ranks[j]=rank;
 }
 if(!preferred)return 0;
 /* Prefer an unclaimed eastern coast with ore and fertile land. Respect
  * explicit western starts and enough homes for the entire active fleet. */
 uint32_t prize=WS_LIMIT,value=0,homes=westHomes;
 for(uint32_t j=0;j<n;j++)if(ranks[j]>=1000000u)homes++;
 for(uint32_t j=0;j<n;j++){
  const WSTemplate*t=wsTemplates+planned[ids[j]].templateIndex;
  if(ranks[j]>=2000000u||(ranks[j]>=1000000u&&homes<=(uint32_t)s->aiCount+1u))continue;
  uint32_t score=(t->fertileLand?1000000u:0u)+(uint32_t)t->oreSlots*65536u+t->fertileLand;
  if(prize==WS_LIMIT||score>value){prize=j;value=score;}
 }
 for(uint32_t j=0;j<n;j++){
  uint32_t i=ids[j];
  if((!eastHomes&&j==prize)||(west>=p->count/2u&&westHomes>(uint32_t)s->aiCount&&ranks[j]<2000000u)){
   east++;eastHomes++;continue;
  }
  p->west[i]=1;west++;westHomes+=(ranks[j]>=1000000u);
 }
 /* Split special settlements between hemispheres once the human and AI
  * homes are accounted for. The eastern side favours distant resources. */
 for(uint32_t at=fixed;at<p->count;at++){
  uint32_t i=p->order[at];const WSPlanIsland*q=planned+i;
  if(!q->cultures&&!wsTemplateFaction(wsTemplates+q->templateIndex))continue;
  if(west<east){p->west[i]=1;west++;}else east++;
 }
 return westHomes>(uint32_t)s->aiCount&&eastHomes;
}
static void wsGeoGroupTargets(const WSWorldSettings*s,const WSGeoPack*p,uint32_t at,uint32_t phase,
                              uint32_t occurrence,WSGeoBest*best){
 uint32_t need=0,index=p->order[at];
 for(uint32_t j=0;j<p->zones.groups;j++)if(p->size[j]<p->zones.minimum)need+=p->zones.minimum-p->size[j];
 if(need>p->count-at)return;
 for(uint32_t j=0;j<p->zones.groups;j++){
  uint32_t member=(j+phase)%p->zones.groups,used=p->size[member];
  if(used>=p->zones.maximum||(need==p->count-at&&used>=p->zones.minimum))continue;
  WSGeoArea area=p->zones.sector[member];WSGeoPoint centre=wsGeoCentre(area);
  if(s->layoutStyle==10){
   centre.x+=(centre.x-(int32_t)wsWorld/2)/3;centre.y+=(centre.y-(int32_t)wsWorld/2)/3;
  }
  WSGeoPoint target=wsGeoClimate(wsGeoOptions(s),centre,planned[index].climate,occurrence,phase,1);
  uint64_t bias=wsGeoSquare(target.x-centre.x)+wsGeoSquare(target.y-centre.y);
  bias+=(uint64_t)used*wsWorld*wsWorld/64u;
  wsGeoFind(p,at,area,member,target,bias,best);
 }
}
static int wsGeoPack(const WSWorldSettings*s,uint32_t count,uint32_t spacing){
 WSGeoPack p={0};
 if(!wsGeoZonesFor(s,count,&p.zones))return 0;
 const WSGeoOptions*g=wsGeoOptions(s);
 p.count=count;p.spacing=spacing;
 uint32_t fixed=0,volcanoes=0,state=rngState^0x67454f32u;
 if(!state)state=0x15032026u;
 for(uint32_t i=0;i<count;i++){
  if(planned[i].templateIndex>=WS_COUNT||planned[i].climate>=6u)return 0;
  if(g->pins[i].flags&2u)p.order[fixed++]=i;
  if(wsGeoVolcano(planned[i].templateIndex))volcanoes++;
 }
 for(uint32_t at=0;at<fixed;at++)if(!wsGeoLockedPosition(&p,at,g->pins+p.order[at]))return 0;
 if(fixed<count){
  uint32_t next=fixed;
  for(uint32_t i=0;i<count;i++)if(!(g->pins[i].flags&2u))p.order[next++]=i;
 }
 if(s->layoutStyle==6&&!wsGeoDivideWorld(s,&p,fixed))return 0;
 uint32_t lockedSizes[16];memcpy(lockedSizes,p.size,sizeof lockedSizes);
 for(unsigned attempt=0;attempt<3;attempt++){
  uint32_t phase=wsLayoutRandom(&state)%4096u,orderKey[WS_LIMIT];
  /* Largest first. A bounded retry can interleave similarly sized islands
   * to escape packing dead ends without consuming the selection RNG. */
  for(uint32_t at=fixed;at<count;at++){
   uint32_t i=p.order[at],key=planned[i].width*planned[i].height;
   if(attempt)key+=wsLayoutRandom(&state)%(attempt*4096u);
   if(s->layoutStyle==12&&wsGeoVolcano(planned[i].templateIndex))key+=131072u;
   uint32_t j=at;
   while(j>fixed&&orderKey[j-1u]<key){p.order[j]=p.order[j-1u];orderKey[j]=orderKey[j-1u];j--;}
   orderKey[j]=key;p.order[j]=i;
  }
  memcpy(p.size,lockedSizes,sizeof lockedSizes);
  uint32_t seen[6]={0},volcanoRank=0,at=fixed;
  for(;at<count;at++){
   uint32_t i=p.order[at],rank=at-fixed;
   WSPlanIsland*q=planned+i;
   uint32_t occurrence=seen[q->climate]++;
   WSGeoBest best={0,0,0,UINT64_MAX};
   if(s->layoutStyle==1||s->layoutStyle==10)wsGeoGroupTargets(s,&p,at,phase,occurrence,&best);
   else{
    WSGeoArea area=p.zones.sector[0];
    WSGeoPoint target=wsGeoTarget(s,i,rank,count-fixed,phase,occurrence,at?p.order[at-1u]:WS_LIMIT,
                                  volcanoRank,volcanoes,p.west[i],&state);
    if(wsGeoVolcano(q->templateIndex))volcanoRank++;
    if(s->layoutStyle==6){
     if(p.west[i])area.x1=wsWorld/2u;else area.x0=wsWorld/2u;
    }
    wsGeoFind(&p,at,area,0,target,0,&best);
   }
   if(best.score==UINT64_MAX)break;
   q->x=best.x;q->y=best.y;q->id=i;p.group[i]=best.group;p.size[best.group]++;
  }
  if(at==count&&wsAdvancedLayoutMatches(s,count))return 1;
 }
 return 0;
}
