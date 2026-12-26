/* These catalogue numbers describe immutable geometry. Fertility and
 * the availability of resources are still assigned by the usual passes. */
static const uint32_t wsGeoLandscape[]={
 /* verified terrain scores */
};
_Static_assert(sizeof wsGeoLandscape/sizeof wsGeoLandscape[0]==WS_COUNT,"Landscape count");
static int wsGeoVolcano(uint32_t index){
 return index<WS_COUNT&&!!(wsGeoLandscape[index]&(1u<<17));
}
static int wsGeoEmpty(uint32_t index){
 return !wsTemplates[index].cultures&&!wsTemplateFaction(&wsTemplates[index]);
}
static int wsGeoCompatible(uint32_t original,uint32_t index,const WSWorldSettings*s){
 if(original>=WS_COUNT||index>=WS_COUNT||wsTemplateShapeIds[original]==wsTemplateShapeIds[index])return 0;
 const WSTemplate*a=wsTemplates+original,*b=wsTemplates+index;
 return a->climate==b->climate&&a->width==b->width&&a->height==b->height&&
  a->cultures==b->cultures&&wsTemplateFaction(a)==wsTemplateFaction(b)&&
  wsAtlasEligible(b,s,(uint32_t)s->worldSize);
}
int wsGeoReplacementAvailable(uint32_t original,const WSWorldSettings*s){
 if(!s||original>=WS_COUNT||!wsAtlasEligible(wsTemplates+original,s,(uint32_t)s->worldSize))return 0;
 for(uint32_t i=0;i<WS_COUNT;i++)if(wsGeoCompatible(original,i,s))return 1;
 return 0;
}

/* Once cultures and special factions have been placed, every remaining
 * choice must be uninhabited. Keep both sets of constraints in one tree.
 * At each node track how many additional islands, volcanoes and ordinary
 * landforms its children can still supply. Before native selection ends
 * these intervals are conservative: another inhabited island may fit. */
typedef struct WSGeoRange { int lo,hi,vMin,vMax,nMin,nMax; } WSGeoRange;
typedef struct WSGeoSelection {
 int constrained,preferences,filling,pins;
 int empty[18],vCount;
 uint8_t open[18],occupied[18],cache[72];
} WSGeoSelection;
static WSGeoSelection wsGeoSel;
static int wsGeoLarger(int a,int b){return a>b?a:b;}
static int wsGeoSmaller(int a,int b){return a<b?a:b;}
static void wsGeoSum(WSGeoRange*parent,const WSGeoRange*r){
 parent->lo+=r->lo;parent->hi+=r->hi;
 parent->vMin+=r->vMin;parent->vMax+=r->vMax;
 parent->nMin+=r->nMin;parent->nMax+=r->nMax;
}
static int wsGeoIntersect(WSGeoRange*r,int lo,int hi){
 r->lo=wsGeoLarger(lo,r->lo);r->hi=wsGeoSmaller(hi,r->hi);
 if(r->lo>r->hi)return 0;
 r->vMin=wsGeoLarger(r->vMin,r->lo-r->nMax);
 r->nMin=wsGeoLarger(r->nMin,r->lo-r->vMax);
 r->vMax=wsGeoSmaller(r->vMax,r->hi-r->nMin);
 r->nMax=wsGeoSmaller(r->nMax,r->hi-r->vMin);
 return r->vMin<=r->vMax&&r->nMin<=r->nMax;
}
static int wsGeoFits(const WSWorldSettings*s,int addCell,int addEmpty,int addVolcano){
 const WSGeoOptions*g=wsGeoOptions(s);
 WSGeoRange total={0};
 int remaining=s->islandCount-(int)wsSelectedTotal-(addCell>=0);
 int volcanic=wsGeoSel.vCount+addVolcano;
 if(remaining<0||volcanic>g->volcanoMax||volcanic+remaining<g->volcanoMin)return 0;
 for(int group=0;group<3;group++){
  WSGeoRange pair={0};int inPair=0;
  for(int c=2*group;c<2*group+2;c++){
   WSGeoRange climate={0};int inClimate=0,uninhabited=0,moreNative=0,capacity=0;
   for(int z=3*c;z<3*c+3;z++){
    int current=(int)wsSelectedSizes[z]+(z==addCell);
    int open=wsGeoSel.empty[z]+(z==addCell&&addEmpty);
    int space=wsGeoSel.open[z]?g->emptySizeMax[z]-open:0;
    int need=g->emptySizeMin[z]-open;
    int native=!wsGeoSel.filling?wsGeoSel.occupied[z]:0;
    int kinds=(space>0?wsGeoSel.open[z]:0)|native;
    if(open>g->emptySizeMax[z]||need>space)return 0;
    int lo=wsGeoLarger(0,wsGeoLarger(need,s->islandSizeMin[z]-current));
    int hi=s->islandSizeMax[z]-current;
    if(!native)hi=wsGeoSmaller(space,hi);
    if(lo>hi)return 0;
    WSGeoRange cell={lo,hi,kinds&1?0:lo,kinds&2?hi:0,kinds&2?0:lo,kinds&1?hi:0};
    wsGeoSum(&climate,&cell);
    moreNative|=native;capacity+=wsGeoSmaller(hi,space);uninhabited+=open;inClimate+=current;
   }
   if(uninhabited>g->emptyMax[c]||uninhabited+capacity<g->emptyMin[c])return 0;
   int low=wsGeoLarger(1,s->climateMin[c])-inClimate,high=s->climateMax[c]-inClimate;
   low=wsGeoLarger(low,g->emptyMin[c]-uninhabited);
   if(!moreNative)high=wsGeoSmaller(high,g->emptyMax[c]-uninhabited);
   if(!wsGeoIntersect(&climate,low,high))return 0;
   wsGeoSum(&pair,&climate);inPair+=inClimate;
  }
  uint32_t lower,upper;wsClimateRange(s,(uint32_t)group,&lower,&upper);
  if(!wsGeoIntersect(&pair,(int)lower-inPair,(int)upper-inPair))return 0;
  wsGeoSum(&total,&pair);
 }
 return wsGeoIntersect(&total,remaining,remaining)&&
        volcanic+total.vMin<=g->volcanoMax&&volcanic+total.vMax>=g->volcanoMin;
}
static int wsGeoCandidate(const WSWorldSettings*s,uint32_t i){
 if(!wsGeoSel.constrained)return 1;
 int cell=(int)wsIslandQuotaCell(&wsTemplates[i]),empty=wsGeoEmpty(i),v=wsGeoVolcano(i);
 uint8_t*result=&wsGeoSel.cache[4*cell+2*empty+v];
 if(!*result)*result=(uint8_t)(1+wsGeoFits(s,cell,empty,v));
 return *result==2;
}
static void wsGeoAdded(uint32_t i){
 wsGeoSel.empty[wsIslandQuotaCell(wsTemplates+i)]+=wsGeoEmpty(i);
 wsGeoSel.vCount+=wsGeoVolcano(i);
 memset(wsGeoSel.cache,0,sizeof wsGeoSel.cache);
}
static void wsGeoSelectionBegin(const WSWorldSettings*s,int attempt){
 const WSGeoOptions*g=wsGeoOptions(s);
 memset(&wsGeoSel,0,sizeof wsGeoSel);
 wsGeoSel.preferences=(g->mountain||g->river||g->coast||s->layoutStyle==12)&&(attempt%32<28);
 wsGeoSel.constrained=g->volcanoMin||g->volcanoMax!=128;
 for(int i=0;i<6;i++)wsGeoSel.constrained|=g->emptyMin[i]||g->emptyMax[i]!=128;
 for(int i=0;i<18;i++)wsGeoSel.constrained|=g->emptySizeMin[i]||g->emptySizeMax[i]!=128;
 for(int i=0;i<128;i++)wsGeoSel.pins|=g->pins[i].flags!=0;
 if(!wsGeoSel.constrained)return;
 for(uint32_t i=0;i<WS_COUNT;i++)if(wsEligible(&wsTemplates[i],s)){
  uint8_t*types=wsGeoEmpty(i)?wsGeoSel.open:wsGeoSel.occupied;
  types[wsIslandQuotaCell(wsTemplates+i)]|=(uint8_t)(1u<<wsGeoVolcano(i));
 }
}
/* Preferences rank real templates within an eligible size and faction.
 * Last attempts may relax preferences, but never quotas, pins or faction
 * and resource requirements. No extra RNG is consumed by default. */
static uint32_t wsGeoTerrainScore(const WSWorldSettings*s,uint32_t i){
 if(!wsGeoSel.preferences)return wsIslandVarietyScore(s,i);
 const WSGeoOptions*g=wsGeoOptions(s);
 const int target[4]={0,0,7,15};
 uint32_t a=wsGeoLandscape[i],penalty=0;
 if(g->mountain)penalty+=(uint32_t)abs((int)(a&15u)-target[g->mountain]);
 if(g->river)penalty+=(uint32_t)abs((int)((a>>4)&15u)-target[g->river]);
 if(g->coast==1)penalty+=(a&(1u<<16))?0u:16u-((a>>8)&15u)/2u;
 if(g->coast==2)penalty+=15u-((a>>8)&15u);
 if(g->coast==3)penalty+=15u-((a>>12)&15u);
 if(s->islandVariety&&!wsVarietyRelaxed){
  penalty+=6u*wsSelectedTemplates[i];
  if(s->islandVariety==2)penalty+=24u*wsSelectedShapes[wsTemplateShapeIds[i]];
 }
 if(s->layoutStyle==12&&wsGeoSel.vCount<3&&!wsGeoVolcano(i))penalty+=4096u;
 return penalty;
}
