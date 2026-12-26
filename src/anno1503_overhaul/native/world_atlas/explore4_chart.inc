/* Called only with the render chart guard held. A fresh chart is consumed
 * once. Loaded single-player records are never seeded from a moved ship. */
static void wsExploreCell(WSChartCore*core,unsigned x,unsigned z){
 unsigned stride=core->width>>3,bit=z*stride+x;
 core->bits[bit>>3]|=(unsigned char)(1u<<(bit&7));
 for(unsigned row=0;row<8;row++)core->tileBits[(z*8+row)*stride+x]=255;
}
static void wsExploreRegion(WSChartCore*c,int sx,int sz,unsigned percent){
 /* Chart successive square rings around the fleet. Only whole 8x8 cells
  * belong to this initial chart. Sailing still charts individual tiles. */
 int side=(int)(c->width>>3);
 unsigned left=(percent*(unsigned)(side*side)+50)/100;
 for(int r=0;r<side&&left;r++)for(int z=sz-r;z<=sz+r&&left;z++){
  if(z<0||z>=side)continue;
  int step=(r&&z!=sz-r&&z!=sz+r)?r*2:1;
  for(int x=sx-r;x<=sx+r&&left;x+=step)if(x>=0&&x<side){
   wsExploreCell(c,(unsigned)x,(unsigned)z);left--;
  }
 }
}
static void wsExploreSeed(const WSVisibilityDrawContext*c){
 WSChartCore*core=&wsChartActive;
 if(!core->newVoyage||c->view.map!=0||!c->visionCount||c->visionCount<=c->chartOnly)return;
 const WSLiving*o=WorldSettingsLiving();
 if(!o)return;
 core->newVoyage=0;
 if(!o->startCharts)return;
 float x=c->vision[0].left,z=c->vision[0].top;
 if(o->startCharts==2){
  unsigned percent=o->chartPercent>0&&o->chartPercent<=90?(unsigned)o->chartPercent:10u;
  wsExploreRegion(core,(int)x>>3,(int)z>>3,percent);
 }else{
  /* Prefer the generator's chosen starting island. A local seat whose
   * anchor is unknown uses the rectangle closest to its first ship. */
  const WSVisibilityIsland*nearest=NULL;float best=1e12f;
  for(unsigned i=0;i<WS_VISIBILITY_ISLAND_LIMIT;i++)if(c->present[i]){
   const WSVisibilityIsland*p=c->islands+i;
   if(i+1u==core->startAnchor){nearest=p;break;}
   float dx=x<p->x?p->x-x:x>p->x+p->width?x-p->x-p->width:0;
   float dz=z<p->y?p->y-z:z>p->y+p->height?z-p->y-p->height:0;
   float d=dx*dx+dz*dz;
   if(d<best){best=d;nearest=p;}
  }
  if(!nearest)return;
  int max=(int)core->width>>3;
  for(int j=((int)nearest->y>>3)-2;j<(int)((nearest->y+nearest->height+7)>>3)+2;j++)
   for(int i=((int)nearest->x>>3)-2;i<(int)((nearest->x+nearest->width+7)>>3)+2;i++)
    if(i>=0&&i<max&&j>=0&&j<max)wsExploreCell(core,(unsigned)i,(unsigned)j);
 }
 wsVisibilityUnionRect(wsAtlasMapDirty,0,0,(int32_t)core->width,(int32_t)core->height);
 wsChartCoreChanged(core);wsVisibilityRenderMemo.valid=0;
}

/* Ghost capture has already rejected unseen or currently visible structures.
 * Collect only remembered anchors for this draw, never live building status. */
static struct {unsigned count;uint16_t x[1024],z[1024];int enabled;} wsExplorePins;
static void wsExploreResetPins(void){
 const WSLiving*o=WorldSettingsLiving();
 wsExplorePins.count=0;wsExplorePins.enabled=o&&o->rememberedTowns;
}
static void wsExplorePin(unsigned x,unsigned z){
 if(!wsExplorePins.enabled||wsExplorePins.count>=1024)return;
 unsigned n=wsExplorePins.count++;
 wsExplorePins.x[n]=(uint16_t)x;wsExplorePins.z[n]=(uint16_t)z;
}
