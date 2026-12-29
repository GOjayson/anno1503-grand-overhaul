/* The chart guard owns these single-player buffers. Committed visibility
 * only changes on a complete scene observation. Map requests may add
 * knowledge, but cannot move the grey boundary before the scene is ready. */
#define WS_ATLAS_MAX_BYTES (2048u*2048u/8u)
static unsigned char wsAtlasLiveTiles[WS_ATLAS_MAX_BYTES],wsAtlasNextTiles[WS_ATLAS_MAX_BYTES];
static WSVisibilityVisionSource wsAtlasPreviousVision[WS_VISIBILITY_VISION_LIMIT];
static uint32_t wsAtlasPreviousCount;
static int wsAtlasRepeatValid,wsAtlasLiveMatches;

static void wsAtlasForgetTiles(void){
 wsAtlasRepeatValid=0;wsAtlasLiveMatches=0;
 memset(wsAtlasLiveTiles,0,sizeof wsAtlasLiveTiles);
 memset(wsAtlasMapDirty,0,sizeof wsAtlasMapDirty);
}

/* Scratch is independent of persistent and in-flight observer data. The
 * next write cannot fail once validation and marking have both finished. */
static int wsAtlasDiscover(const WSVisibilityDrawContext*c,int scene,int*changed){
 *changed=0;
 /* Geography already knows the entire coastline. Keep transient sight
  * separate from saved exploration and from the mineral discovery bits. */
 if(c->view.map!=0&&(c->view.map!=1||c->view.enemy||!scene))return 1;
 WSChartCore*core=&wsChartActive;
 if(wsVisibilityChartReadSnapshot(&c->view)!=core||!core->tileBits||
    !core->tileBytes||core->tileBytes>WS_ATLAS_MAX_BYTES||core->tileBytes!=core->width*core->height/8u||
    c->visionCount>WS_VISIBILITY_VISION_LIMIT)return 0;
 size_t count=(size_t)c->visionCount*sizeof(c->vision[0]);
 if(!wsAtlasRepeatValid||wsAtlasPreviousCount!=c->visionCount||memcmp(c->vision,wsAtlasPreviousVision,count)){
  wsAtlasRepeatValid=0;wsAtlasLiveMatches=0;
  memset(wsAtlasNextTiles,0,core->tileBytes);
  for(uint32_t n=0;n<c->visionCount;n++){
   const WSVisibilityVisionSource*s=c->vision+n;
   if(!wsAtlasMarkTiles(core,wsAtlasNextTiles,s->left,s->top,s->right,s->bottom,WS_ATLAS_SOURCE_RADIUS(s)))return 0;
  }
  /* A word never crosses a row. Only new bits need to redraw the minimap,
   * even when everything inside this 8x8 terrain block was already loaded. */
  if(!c->view.map)for(uint32_t at=0;at<core->tileBytes;at+=8u){
   uint64_t before,next;
   memcpy(&next,wsAtlasNextTiles+at,8);if(!next)continue;
   memcpy(&before,core->tileBits+at,8);
   uint64_t added=next&~before;if(!added)continue;
   next|=before;memcpy(core->tileBits+at,&next,8);*changed=1;
   uint32_t x=(at*8u)%core->width,z=(at*8u)/core->width;
   while(!(added&255u)){x+=8u;added>>=8;}
   uint32_t right=x+8u;while((added>>=8)!=0)right+=8u;
   wsVisibilityUnionRect(wsAtlasMapDirty,(int32_t)x,(int32_t)z,(int32_t)right,(int32_t)(z+1u));
  }
  memcpy(wsAtlasPreviousVision,c->vision,count);wsAtlasPreviousCount=c->visionCount;wsAtlasRepeatValid=1;
 }
 if(scene&&!c->view.enemy&&!wsAtlasLiveMatches){
  memcpy(wsAtlasLiveTiles,wsAtlasNextTiles,core->tileBytes);wsAtlasLiveMatches=1;
 }
 return 1;
}

static unsigned char wsAtlasTileFog(const WSVisibilityWorld*v,uint32_t x,uint32_t z){
 if(x>=v->width||z>=v->height||(!v->map&&!wsVisibilityChartPoint(v,(float)x,(float)z)))return WS_ATLAS_UNCHARTED;
 if(v->map==2)return WS_ATLAS_VISIBLE;
 uint32_t index=z*v->width+x;
 return v->enemy||(wsAtlasLiveTiles[index>>3]&(1u<<(index&7u)))?WS_ATLAS_VISIBLE:WS_ATLAS_REMEMBERED;
}

/* Return 2 for a mixed leaf so only boundary blocks require tile-sized
 * projected runs. Other rows can still be submitted in large uniform spans. */
static unsigned char wsAtlasBlockFog(const WSVisibilityWorld*v,uint32_t side,uint32_t x,uint32_t z){
 const WSChartCore*core=wsVisibilityChartReadSnapshot(v);
 if(!core||!core->tileBits||side!=(v->width>>3)||x>=side||z>=side||
    (!v->map&&!wsChartCoreCell(core,(int32_t)x,(int32_t)z)))
  return WS_ATLAS_UNCHARTED;
 uint32_t offset=z*8u*side+x;
 if(!v->map){
  unsigned char any=0,all=255u;
  for(uint32_t i=0;i<8;i++){
   unsigned char k=core->tileBits[offset+i*side];
   all&=k;any|=k;
  }
  if(!any)return WS_ATLAS_UNCHARTED;
  if(all!=255u)return 2;
 }
 /* A fully known block needs no per-row sight reads if it is well
  * outside every observer, or if activity is revealed everywhere. */
 unsigned char state=wsAtlasFogCell(v,side,x,z);
 if(v->enemy||v->map==2||state!=WS_ATLAS_VISIBLE)return state;
 unsigned char live=0,full=255u;
 for(uint32_t i=0;i<8;i++,offset+=side){
  unsigned char s=wsAtlasLiveTiles[offset];
  live|=s;full&=s;
 }
 return full==255u?WS_ATLAS_VISIBLE:(live?2:WS_ATLAS_REMEMBERED);
}
