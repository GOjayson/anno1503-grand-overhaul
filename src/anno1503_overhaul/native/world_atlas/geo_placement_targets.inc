/* Integer targets ensure identical placement for the preview and replay.
 * No floating point trigonometry and no draws from the template RNG. */
typedef struct WSGeoPoint {int32_t x,y;} WSGeoPoint;
static WSGeoPoint wsGeoCentre(WSGeoArea a){
 return (WSGeoPoint){(int32_t)((a.x0+a.x1)/2u),(int32_t)((a.y0+a.y1)/2u)};
}
static WSGeoPoint wsGeoRing(uint32_t n,uint32_t count,int32_t radius,uint32_t phase){
 static const int8_t v[16][2]={
  {0,-64},{24,-59},{45,-45},{59,-24},{64,0},{59,24},{45,45},{24,59},
  {0,64},{-24,59},{-45,45},{-59,24},{-64,0},{-59,-24},{-45,-45},{-24,-59}
 };
 uint32_t angle=(n*4096u/count+phase)%4096u;
 const int8_t*a=v[angle/256u],*b=v[((angle/256u)+1u)%16u];int32_t mix=(int32_t)(angle%256u);
 int32_t centre=(int32_t)wsWorld/2;
 return (WSGeoPoint){centre+((256-mix)*a[0]+mix*b[0])*radius/16384,
                     centre+((256-mix)*a[1]+mix*b[1])*radius/16384};
}
static uint32_t wsGeoScatter(uint32_t occurrence,uint32_t climate,uint32_t phase){
 /* Every climate cycles through all nine sectors independently. */
 return (occurrence*5u+climate*7u+phase)%9u;
}
static WSGeoPoint wsGeoClimate(const WSGeoOptions*g,WSGeoPoint target,uint32_t climate,
                              uint32_t occurrence,uint32_t phase,int grouped){
 int32_t side=(int32_t)wsWorld;WSGeoPoint p=target;
 switch(g->climatePlacement){
 case 1:case 2:{
  uint32_t band=g->climatePlacement==1?climate:5u-climate;
  p.y=(int32_t)(2u*band+1u)*side/12;break;
 }
 case 3:{
  int32_t offset=(int32_t)(5u-climate)*side/11;
  p.y=side/2+((occurrence+climate+phase)&1u?offset:-offset);break;
 }
 case 4:p=wsGeoRing(climate,6,side/3,phase);break;
 case 5:p=wsGeoCentre(wsGeoSector(9,wsGeoScatter(occurrence,climate,phase)));break;
 case 6:
  if(g->climateRegion[climate])p=wsGeoCentre(wsGeoSector(9,(uint32_t)g->climateRegion[climate]-1u));
  break;
 }
 /* Climates are preferences. Keep groups together, preserve protected
  * waters and never discard a pinned island to reach a target. */
 int32_t weight=grouped?2:3;
 return (WSGeoPoint){(p.x*weight+target.x*(4-weight))/4,(p.y*weight+target.y*(4-weight))/4};
}
static WSGeoPoint wsGeoTarget(const WSWorldSettings*s,uint32_t index,uint32_t rank,uint32_t count,
                             uint32_t phase,uint32_t occurrence,uint32_t prev,uint32_t volcanoRank,
                             uint32_t volcanoes,uint32_t west,uint32_t*state){
 int32_t side=(int32_t)wsWorld;
 WSGeoPoint t=wsGeoCentre(wsGeoSector(count,rank));
 uint32_t band=rank&1u;
 switch(s->layoutStyle){
 case 2:t=wsGeoRing(rank,count,side*7/16,phase);break;
 case 3:{
  uint32_t main=count<16?2u:count<33?3u:4u;
  t=wsGeoCentre(wsGeoSector(main,rank%main));
  if(rank>=main){
   WSGeoPoint satellite=wsGeoRing(rank/main,(count+main-1u)/main,side/8,phase+rank%main*256u);
   t.x+=satellite.x-side/2;t.y+=satellite.y-side/2;
  }
  break;
 }
 case 4:{
  /* Two meandering chains with staggered gaps and narrow passages. */
  int32_t along=(int32_t)((rank/2u+1u)*wsWorld/((count+1u)/2u+1u));
  static const int8_t sway[8]={0,1,2,1,0,-1,-2,-1};
  int32_t across=(band?3:1)*side/4+sway[(rank/2u+phase)%8u]*side/20;
  t=(WSGeoPoint){along,across};break;
 }
 case 5:case 6:{
  int left=s->layoutStyle==5?!band:(int)west;
  t.x=(left?1:4)*side/5;
  t.y=(int32_t)(((rank*7u+phase)%count+1u)*wsWorld/(count+1u));break;
 }
 case 7:{
  uint32_t main=count<12?1u:count<28?3u:5u;
  if(rank<main)t=wsGeoRing(rank,main,main==1?0:side/10,phase);
  else t=wsGeoRing(rank-main,count-main,side*3/8,phase);
  break;
 }
 case 8:t=wsGeoRing(rank,count,side*9/32,phase);break;
 case 9:t=wsGeoCentre(wsGeoSector(4,rank%4u));break;
 case 11:
  if(band&&prev<WS_LIMIT){
   const WSPlanIsland*q=planned+prev;
   return (WSGeoPoint){side-(int32_t)(q->x+q->width/2u),side-(int32_t)(q->y+q->height/2u)};
  }
  if(rank+1u==count)t=(WSGeoPoint){side/2,side/2};
  else{
   t=wsGeoCentre(wsGeoSector(count/2u,rank/2u));t.x/=2;
  }
  break;
 case 12:
  if(wsGeoVolcano(planned[index].templateIndex))return wsGeoRing(volcanoRank,volcanoes,side*11/32,phase);
  t=wsGeoRing(rank,count,band?side/6:side*7/16,phase);break;
 default:break;
 }
 int32_t jitter=side/(s->layoutStyle==0?22:32);
 t.x+=(int32_t)(wsLayoutRandom(state)%(uint32_t)(2*jitter+1))-jitter;
 t.y+=(int32_t)(wsLayoutRandom(state)%(uint32_t)(2*jitter+1))-jitter;
 return wsGeoClimate(wsGeoOptions(s),t,planned[index].climate,occurrence,phase,0);
}
