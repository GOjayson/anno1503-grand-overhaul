/* Read at the simulation gate only, never on a frame or map refresh.
 * The HE automatic fire and plague selectors at b1650 and b1860 use the
 * city's 0x61 building vector (+1b0, vt fc228, slots +30 and +48) and
 * the 0x10 and 0x20 incident flags on each entry. Count the affected town
 * once per incident type, not every secondary building. */
static int wsD4CityStatus(unsigned char*w,void*island,void*city,uint32_t*mask){
 uintptr_t edges[2];uint32_t result=0;
 if(!city||wsCertPointer(city,0)!=w+0xfc678u||wsCertPointer(city,0x20)!=island||
    wsCertPointer(city,0x1b0)!=w+0xfc228u||
    !wsCertRead((unsigned char*)city+0x2b0,edges,sizeof edges)||
    edges[1]<edges[0]||(edges[1]-edges[0])%8u||edges[1]-edges[0]>65536u*8u)return 0;
 if(edges[1]!=edges[0]&&!wsCertMemory((void*)edges[0],edges[1]-edges[0],0))return 0;
 for(uintptr_t at=edges[0];at<edges[1]&&result!=3u;at+=8u){
  unsigned char*building;unsigned char flags;
  memcpy(&building,(void*)at,8);
  if(!building)continue;
  if(!wsCertRead(building+0x10,&flags,1))return 0;
  result|=(flags>>4)&3u;
 }
 *mask=result;return 1;
}
static int wsD4Island(unsigned char*w,void*world,void*island){
 void*vt=wsCertPointer(island,0);
 return (vt==w+0xf2da8u||vt==w+0xf33e8u||vt==w+0xf37a0u)&&
  wsCertPointer(island,0x38)==world;
}

/* The HE event list tick at 37820 traverses +18/+20. +40 holds the
 * separate removal queue, which must not be double-counted. Only the two
 * certified disaster event classes are counted. */
static int wsD4Capacity(unsigned char*w,void*world,uint32_t limit){
 if(!limit)return 1;
 void*islands[WS_VISIBILITY_ISLAND_LIMIT];uint32_t total=0;
 if(!wsCertRead((unsigned char*)world+0x6640,islands,sizeof islands))return 0;
 for(uint32_t i=0;i<WS_VISIBILITY_ISLAND_LIMIT;i++)if(islands[i]){
  void*cities[15];void*island=islands[i];
  if(!wsD4Island(w,world,island)||!wsCertRead((unsigned char*)island+0x68,cities,sizeof cities))return 0;
  if(wsCertPointer(island,0x100)&&++total>=limit)return 0;
  for(int j=0;j<15;j++)if(cities[j]){
   uint32_t mask=0;
   if(!wsD4CityStatus(w,island,cities[j],&mask))return 0;
   total+=(mask&1u)+(mask>>1);
   if(total>=limit)return 0;
  }
  void*table=wsCertPointer(island,0x58);
  if(!table)continue;
  uintptr_t edges[2];
  if(wsCertPointer(table,0)!=w+0xf2588u||wsCertPointer(table,0x38)!=island||
     !wsCertRead((unsigned char*)table+0x18,edges,sizeof edges)||
     edges[1]<edges[0]||(edges[1]-edges[0])%8u||edges[1]-edges[0]>65536u*8u)return 0;
  if(edges[1]!=edges[0]&&!wsCertMemory((void*)edges[0],edges[1]-edges[0],0))return 0;
  for(uintptr_t at=edges[0];at<edges[1];at+=8u){
   void*event;memcpy(&event,(void*)at,8);
   if(!event)continue;
   void*vt=wsCertPointer(event,0);
   if((vt==w+0xf2130u||vt==w+0xf2230u)&&wsCertPointer(event,8)==island&&++total>=limit)return 0;
  }
 }
 return 1;
}
