/* Only compiled on the verified Navy host. NAVY is the first child of the
 * existing PRIVAT field. That lets the ordinary Navy reader assign exactly
 * one career when constructing the lead ship. No per-frame or reload hook. */
#if !WS_GEO_NAVY
#error Starting captains require Navy Overhaul
#endif
static const unsigned char wsCaptainRecords[10][76]={
/* WS_CAPTAIN_RECORDS */
};

static int wsStartingCaptain(WSBuffer*b,uint32_t offset,int32_t level){
 if(level<1||level>10||!b||!b->data||b->size>b->capacity||offset>b->size)return 0;
 const uint32_t add=sizeof wsCaptainRecords[0];
 if(add>b->capacity-b->size)return 0;
 uint32_t cursor=offset;
 WSStartField ship,f,priv={0};
 if(!wsStartField(b->data,b->size,&cursor,&ship)||cursor!=b->size||ship.header!=8||
    !wsStartTag(b->data+offset,"SCHIFF")||ship.size<16||ship.size+add>=0xff00u||
    wsU32(ship.data+4)!=0||(wsU16(ship.data+2)!=1502&&wsU16(ship.data+2)!=1503))return 0;
 cursor=16;
 while(cursor<ship.size){
  if(!wsStartField(ship.data,ship.size,&cursor,&f))return 0;
  if(wsStartTag(ship.data+f.at,"PRIVAT")){
   if(priv.data||f.header!=8||!f.size)return 0;
   priv=f;
  }
 }
 if(!priv.data)return 0;
 cursor=0;
 while(cursor<priv.size){
  if(!wsStartField(priv.data,priv.size,&cursor,&f)||wsStartTag(priv.data+f.at,"NAVY"))return 0;
 }
 /* All lengths and capacity are checked before the first write. This
  * buffer is still private to wsStartingScenePlayer. */
 uint32_t position=offset+ship.header+priv.at+priv.header;
 memmove(b->data+position+add,b->data+position,b->size-position);
 memcpy(b->data+position,wsCaptainRecords[level-1],add);
 wsPut16(b->data+position-2,(uint16_t)(priv.size+add));
 wsPut16(b->data+offset+6,(uint16_t)(ship.size+add));
 b->size+=add;
 return 1;
}
