/* Presentation-only current sight for Terra Incognita and Geography. Owned by
 * the same chart read/write guard as the persistent bits. It has no pointers
 * and never enters WSCHART. The largest world has 256 x 256 chart cells. */
static unsigned char wsAtlasSight[8192];
enum { WS_ATLAS_UNCHARTED=0, WS_ATLAS_VISIBLE=1, WS_ATLAS_REMEMBERED=3 };
/* The existing summary uses 2 for a block with nonuniform children. */

static void wsAtlasResetSight(void){
 memset(wsAtlasSight,0,sizeof wsAtlasSight);
}

/* The scene mark pass starts empty, so it describes only this observation.
 * Commit it after all observers and remembered buildings passed validation.
 * Merge persistent knowledge back into the original chart transaction. */
static void wsAtlasMergeSight(const WSVisibilityWorld*v,unsigned char*marks,
                              const unsigned char*history,uint32_t bytes){
 if(v->map<=1&&!v->enemy)memcpy(wsAtlasSight,marks,bytes);
 for(uint32_t i=0;i<bytes;i++)marks[i]|=history[i];
}

static unsigned char wsAtlasFogCell(const WSVisibilityWorld*v,uint32_t side,uint32_t x,uint32_t z){
 if(!v->map&&!wsVisibilityChartPoint(v,(float)(x*8u+4u),(float)(z*8u+4u)))return WS_ATLAS_UNCHARTED;
 uint32_t index=z*side+x;
 if(v->map<=1&&!v->enemy&&!(wsAtlasSight[index>>3]&(1u<<(index&7u))))return WS_ATLAS_REMEMBERED;
 return WS_ATLAS_VISIBLE;
}

/* Keep about 60% of the original colour (154/256) at the same brightness.
 * The outer channels use independent 16-bit lanes. Even after rounding the
 * maximum numerator is 256 * 255 + 128. Red and blue are interchangeable. */
static void wsAtlasFogRun(unsigned char*row,uint32_t run){
 for(uint32_t i=0;i<run;i++){
  uint32_t pixel;
  memcpy(&pixel,row+(size_t)i*4u,4);
  uint32_t luma=((pixel&255u)+2u*((pixel>>8)&255u)+((pixel>>16)&255u)+2u)>>2;
  uint32_t bias=102u*luma+128u;
  uint32_t rb=(((pixel&0x00ff00ffu)*154u+bias*0x00010001u)>>8)&0x00ff00ffu;
  uint32_t g=(((pixel>>8)&255u)*154u+bias)>>8;
  uint32_t result=(pixel&0xff000000u)|rb|(g<<8);
  memcpy(row+(size_t)i*4u,&result,4);
 }
}
