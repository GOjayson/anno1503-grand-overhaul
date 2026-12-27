/* One bit per terrain tile, in row-major order. The original quadrant
 * bitmap still bounds native terrain work. It may include a sliver of land
 * whose nearest tile centre remains outside the observer's range. */
#include <math.h>

static inline int wsAtlasTilePoint(const WSChartCore*c,float x,float z){
 if(!c||!c->tileBits||!wsChFinite(x)||!wsChFinite(z)||x<0||z<0||
    x>=(float)c->width||z>=(float)c->height)return 0;
 uint32_t i=(uint32_t)z*c->width+(uint32_t)x;
 return (i>>3)<c->tileBytes&&!!(c->tileBits[i>>3]&(1u<<(i&7u)));
}

static inline int wsAtlasTileInside(int32_t x,float left,float right,float dz2,float r2){
 float centre=(float)x+0.5f;
 float dx=centre<left?left-centre:(centre>right?centre-right:0.0f);
 return dx*dx+dz2<=r2;
}

/* OR a rounded rectangle into a temporary observation, without publishing
 * or allocating. The square root proposes a conservative span. Test the
 * endpoints with the same squared-distance comparison as actor sight. */
static inline int wsAtlasMarkTiles(const WSChartCore*c,unsigned char*dest,
                                  float left,float top,float right,float bottom,float radius){
 if(!c||!dest||!wsChShape(c->width,c->height,c->viewer,c->policy)||
    c->tileBytes!=(c->width*c->height>>3)||!wsChFinite(radius)||radius<0||radius>2048.0f||
    !wsChFinite(left)||!wsChFinite(top)||!wsChFinite(right)||!wsChFinite(bottom)||
    left<0||top<0||right<left||bottom<top||right>=(float)c->width||bottom>=(float)c->height)return 0;
 int32_t first=(int32_t)(top-radius)-1,last=(int32_t)(bottom+radius)+1;
 if(first<0)first=0;
 if(last>=(int32_t)c->height)last=(int32_t)c->height-1;
 const float r2=radius*radius;
 for(int32_t z=first;z<=last;z++){
  float centre=(float)z+0.5f,dz=centre<top?top-centre:(centre>bottom?centre-bottom:0.0f);
  float dz2=dz*dz;
  if(dz2>r2)continue;
  float span=sqrtf(r2-dz2);
  int32_t lo=(int32_t)(left-span)-1,hi=(int32_t)(right+span)+1;
  if(lo<0)lo=0;
  if(hi>=(int32_t)c->width)hi=(int32_t)c->width-1;
  while(lo<=hi&&!wsAtlasTileInside(lo,left,right,dz2,r2))lo++;
  while(lo<=hi&&!wsAtlasTileInside(hi,left,right,dz2,r2))hi--;
  if(lo>hi)continue;
  unsigned char*row=dest+(size_t)z*(c->width>>3);
  unsigned char a=(unsigned char)(255u<<(lo&7)),b=(unsigned char)(255u>>(7-(hi&7)));
  lo>>=3;hi>>=3;
  if(lo==hi)row[lo]|=(unsigned char)(a&b);
  else{
   row[lo]|=a;row[hi]|=b;
   if(hi>lo+1)memset(row+lo+1,255,(size_t)(hi-lo-1));
  }
 }
 return 1;
}

/* The outer save identity is unchanged. The reserved TIL1 tag and length
 * extend the checksummed inner chart only when old 8x8 blocks cannot
 * represent the map. All old reserved bytes must otherwise remain zero. */
static inline int wsAtlasTileHeader(const unsigned char*p,uint32_t policy,uint32_t count,uint32_t bytes){
 if(!bytes)return wsChZero(p+108,20);
 return (policy==0x1000u||policy==0x4000u)&&bytes==(count>>3)&&
        !memcmp(p+108,"TIL1",4)&&wsChZero(p+116,12);
}

/* On import, expand each previously discovered block in full. When saving
 * or reading a fine chart, reject any tile without a known parent block. */
static inline int wsAtlasTileFormat(const WSChartCore*c,int expand,uint32_t*bytes){
 if(!c->tileBits||c->tileBytes!=(c->count>>3))return 0;
 *bytes=0;
 if(c->policy!=0x1000u&&c->policy!=0x4000u)return 1;
 uint32_t stride=c->width>>3;
 for(uint32_t z=0;z<c->height;z++){
  unsigned char*row=c->tileBits+(size_t)z*stride;
  for(uint32_t x=0;x<stride;x++){
   uint32_t i=(z>>3)*stride+x;
   unsigned char block=c->bits[i>>3]&(1u<<(i&7u))?255u:0u;
   if(expand)row[x]=block;
   else if(row[x]!=block){
    if(!block)return 0;
    *bytes=c->tileBytes;
   }
  }
 }
 return 1;
}
