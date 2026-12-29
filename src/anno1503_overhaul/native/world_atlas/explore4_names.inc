/* Sparse little-endian records within the existing authenticated chart.
 * Names are local chart annotations. They never enter native island data. */
static inline int wsExploreNameValid(const uint16_t *text,unsigned n){
 if(!n||n>=WS_EXPLORE_CHARS||text[0]==' '||text[n-1]==' ')return 0;
 for(unsigned i=0;i<n;i++){
  unsigned ch=text[i];
  if(ch<32||(ch>=127&&ch<160)||(ch>=0xd800&&ch<=0xdfff)||ch>=0xfffe||
     (ch>=0x2028&&ch<=0x202e)||(ch>=0x2066&&ch<=0x2069))return 0;
 }
 return 1;
}
static inline uint32_t wsExploreNameSize(const WSChartCore*c){
 uint32_t bytes=0;
 if(c->aliases)for(unsigned i=0;i<WS_EXPLORE_LIMIT;i++){
  unsigned n=0;
  while(n<WS_EXPLORE_CHARS&&c->aliases[i][n])n++;
  if(n&&!wsExploreNameValid(c->aliases[i],n))return UINT32_MAX;
  if(n)bytes+=2+2*n;
 }
 return bytes;
}
static inline void wsExploreNamesPut(const WSChartCore*c,unsigned char*buf,size_t*cursor,uint32_t names){
 if(!names)return;
 memcpy(buf+116,"NMS1",4);wsChPut32(buf+120,names);
 for(unsigned i=0;i<WS_EXPLORE_LIMIT;i++)if(c->aliases[i][0]){
  unsigned n=0;
  while(n<WS_EXPLORE_CHARS&&c->aliases[i][n])n++;
  buf[(*cursor)++]=(unsigned char)i;
  buf[(*cursor)++]=(unsigned char)n;
  for(unsigned j=0;j<n;j++){
   uint16_t ch=c->aliases[i][j];
   buf[(*cursor)++]=(unsigned char)ch;buf[(*cursor)++]=(unsigned char)(ch>>8);
  }
 }
}
static inline int wsExploreNamesGet(WSChartCore*c,const unsigned char*p,uint32_t bytes){
 if(!bytes)return 1;
 if(bytes>2u*WS_EXPLORE_LIMIT*WS_EXPLORE_CHARS)return 0;
 c->aliases=calloc(WS_EXPLORE_LIMIT,sizeof(*c->aliases));if(!c->aliases)return 0;
 int previous=-1;
 while(bytes){
  if(bytes<4)return 0;
  unsigned id=p[0],n=p[1];
  if(id>=WS_EXPLORE_LIMIT||(int)id<=previous||!n||n>=WS_EXPLORE_CHARS||2+2*n>bytes)return 0;
  for(unsigned i=0;i<n;i++)c->aliases[id][i]=(uint16_t)(p[2+2*i]|(p[3+2*i]<<8));
  if(!wsExploreNameValid(c->aliases[id],n))return 0;
  p+=2+2*n;bytes-=2+2*n;previous=(int)id;
 }
 return 1;
}
