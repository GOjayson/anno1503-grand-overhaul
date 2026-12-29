/* Placement and the independent final scene certificate share only the
 * definitions of protected water, chart sectors and fixed positions. */
typedef struct WSGeoArea {uint32_t x0,y0,x1,y1;} WSGeoArea;
typedef struct WSGeoZones {
 uint32_t border,groupGap,groups,minimum,maximum,waterCount;
 WSPlanIsland water[3];
 WSGeoArea sector[16];
} WSGeoZones;

static int wsGeoLayoutActive(const WSWorldSettings*s,uint32_t count){
 const WSGeoOptions*g=wsGeoOptions(s);
 if(s->layoutStyle>2||g->climatePlacement||g->border||g->laneWidth)return 1;
 if(s->layoutStyle==1&&(g->groupCount||g->groupMin||g->groupMax||g->groupDistance))return 1;
 if(s->layoutStyle==2&&g->oceanSize)return 1;
 for(uint32_t i=0;i<count;i++)if(g->pins[i].flags&2u)return 1;
 return 0;
}
static uint32_t wsGeoCeilRoot(uint32_t count){
 uint32_t k=1;while(k*k<count)k++;return k;
}
/* Split the chart into almost square bands. The last row uses the whole
 * width, so any group count from one to sixteen has unambiguous membership.
 * Bounds are half-open in native tiles and refer to island centres. */
static WSGeoArea wsGeoSector(uint32_t total,uint32_t id){
 uint32_t cols=wsGeoCeilRoot(total),rows=(total+cols-1u)/cols,row=0;
 uint32_t length=(total+rows-1u)/rows;
 while(id>=length){
  id-=length;row++;
  length=total/rows+(row<total%rows);
 }
 return (WSGeoArea){id*wsWorld/length,row*wsWorld/rows,
                    (id+1u)*wsWorld/length,(row+1u)*wsWorld/rows};
}
static uint32_t wsGeoMembership(const WSGeoZones*z,const WSPlanIsland*p){
 uint32_t x=p->x+p->width/2u,y=p->y+p->height/2u;
 for(uint32_t i=0;i<z->groups;i++){
  const WSGeoArea*a=z->sector+i;
  if(x>=a->x0&&x<a->x1&&y>=a->y0&&y<a->y1)return i;
 }
 return z->groups;
}
static void wsGeoReserve(WSGeoZones*z,uint32_t w,uint32_t h){
 WSPlanIsland*p=z->water+z->waterCount++;
 p->width=w;p->height=h;p->x=(wsWorld-w)/2u;p->y=(wsWorld-h)/2u;
}
static int wsGeoZonesFor(const WSWorldSettings*s,uint32_t count,WSGeoZones*z){
 const WSGeoOptions*g=wsGeoOptions(s);
 *z=(WSGeoZones){0};
 if(!count||count>WS_LIMIT||s->layoutStyle<0||s->layoutStyle>12||
    (uint32_t)g->climatePlacement>6u||(uint32_t)g->groupCount>16u||
    (uint32_t)g->groupMin>128u||(uint32_t)g->groupMax>128u||
    (uint32_t)g->groupDistance>wsWorld||(uint32_t)g->oceanSize>=wsWorld||
    (uint32_t)g->border>=wsWorld/2u||(uint32_t)g->laneWidth>=wsWorld||
    (uint32_t)s->spacing>=wsWorld/2u)return 0;
 for(unsigned c=0;c<6;c++)if((uint32_t)g->climateRegion[c]>9u)return 0;
 z->border=(uint32_t)(g->border>s->spacing?g->border:s->spacing);
 z->groups=1;z->minimum=1;z->maximum=WS_LIMIT;
 if(s->layoutStyle==1||s->layoutStyle==10){
  z->minimum=g->groupMin?(uint32_t)g->groupMin:1u;
  z->maximum=g->groupMax?(uint32_t)g->groupMax:WS_LIMIT;
  uint32_t lo=(count+z->maximum-1u)/z->maximum,hi=count/z->minimum;
  if(hi>16u)hi=16u;
  if(lo>hi)return 0;
  uint32_t automatic=count<=10u?2u:(count<=20u?3u:4u);
  z->groups=g->groupCount?(uint32_t)g->groupCount:(automatic<lo?lo:automatic>hi?hi:automatic);
  if(z->groups<lo||z->groups>hi)return 0;
  z->groupGap=(uint32_t)g->groupDistance;
  if(!z->groupGap&&s->layoutStyle==10)z->groupGap=wsWorld/16u;
  if(z->groupGap<(uint32_t)s->spacing)z->groupGap=(uint32_t)s->spacing;
 }
 for(uint32_t i=0;i<z->groups;i++)z->sector[i]=wsGeoSector(z->groups,i);
 if(s->layoutStyle==2||s->layoutStyle==8){
  uint32_t ocean=(uint32_t)g->oceanSize;
  if(!ocean)ocean=s->layoutStyle==8?wsWorld/4u:wsWorld-2u*((wsWorld/3u+7u)&~7u);
  wsGeoReserve(z,ocean,ocean);
 }
 uint32_t lane=(uint32_t)g->laneWidth;
 if(!lane)lane=s->layoutStyle==5?wsWorld/5u:s->layoutStyle==6?wsWorld/10u:s->layoutStyle==9?wsWorld/12u:0u;
 if(lane)wsGeoReserve(z,lane,wsWorld);
 if(s->layoutStyle==9)wsGeoReserve(z,wsWorld,lane);
 return 1;
}
static int wsGeoNavigable(const WSGeoZones*z,const WSPlanIsland*p){
 if(!p->width||!p->height||p->width>wsWorld||p->height>wsWorld||((p->x|p->y)&7u)||
    p->x<z->border||p->y<z->border||p->x>wsWorld-p->width||p->y>wsWorld-p->height||
    p->x+p->width+z->border>wsWorld||p->y+p->height+z->border>wsWorld)return 0;
 for(uint32_t k=0;k<z->waterCount;k++)if(!wsSeparated(p,z->water+k,0))return 0;
 return 1;
}
static int wsAdvancedLayoutMatches(const WSWorldSettings*s,uint32_t count){
 if(!s||count>WS_LIMIT)return 0;
 if(!wsGeoLayoutActive(s,count))return wsLegacyLayoutMatches(s,count);
 WSGeoZones zones;if(!wsGeoZonesFor(s,count,&zones))return 0;
 const WSGeoOptions*g=wsGeoOptions(s);
 uint32_t sizes[16]={0},membership[WS_LIMIT],west=0,east=0;
 for(uint32_t i=0;i<count;i++){
  const WSPlanIsland*p=planned+i;
  if(!wsGeoNavigable(&zones,p))return 0;
  if((g->pins[i].flags&2u)&&(p->x!=g->pins[i].x||p->y!=g->pins[i].y))return 0;
  membership[i]=wsGeoMembership(&zones,p);
  if(membership[i]>=zones.groups)return 0;
  sizes[membership[i]]++;
  for(uint32_t j=0;j<i;j++)if(membership[i]!=membership[j]&&!wsSeparated(p,planned+j,zones.groupGap))return 0;
  if(p->x+p->width/2u<wsWorld/2u)west++;else east++;
 }
 for(uint32_t i=0;i<zones.groups;i++)if(sizes[i]<zones.minimum||sizes[i]>zones.maximum)return 0;
 if((s->layoutStyle==5||s->layoutStyle==6)&&(!west||!east))return 0;
 return 1;
}
