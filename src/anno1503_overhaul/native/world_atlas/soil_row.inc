/* The four retained crop widgets end at 0x278. Read their placement and
 * append three click-through tiles in the same strip. Never extend the
 * engine arrays or keep a reference to an island, widget or render surface. */
typedef struct WSSoilRow {int x,y,stride,side,bottom,right;} WSSoilRow;
static int wsSoilPlacement(const WSVisibilityWorld*v,void*context,void*ownerData,
                           unsigned char*frame,WSSoilRow*out){
 if(!v||v->marked!=1||v->viewer>=16||!ownerData||!frame||
    wsCertPointer(ownerData,0)!=frame+0xa1788||wsCertPointer(ownerData,0x28)!=v->world||
    context!=(unsigned char*)ownerData+0x78||wsCertPointer(context,0)!=frame+0xa0c98||
    wsCertPointer(context,0x18)!=v->world)return 0;
 unsigned char*city=wsCertPointer(ownerData,0xc03e8);
 if(!city||wsCertPointer(city,0)!=frame+0xa19c0||wsCertPointer(city,0x18)!=v->world)return 0;
 unsigned char*bar=wsCertPointer(city,0x28);
 if(!bar||wsCertPointer(bar,0)!=frame+0xaa140||wsCertPointer(bar,0x10)!=ownerData||
    wsCertPointer(bar,0x20)!=v->world)return 0;
 unsigned char id;
 uint16_t pos[2],slots[4];
 WSVisibilityIsland p;
 if(!wsCertRead(city+8,&id,1)||id==255||!wsVisibilityIslandRead(v,id,&p)||
    !(p.discovered&(1u<<v->viewer))||!wsCertRead(city+0x52,pos,sizeof pos)||
    pos[0]<p.x||pos[1]<p.y||pos[0]-p.x>=p.width||pos[1]-p.y>=p.height||
    (!v->map&&!wsVisibilityChartPoint(v,pos[0]+0.5f,pos[1]+0.5f)))return 0;
 uintptr_t climate=0;
 if(!wsCertCall(p.object,0x190,7,0,0,&climate)||!climate||climate>=6||
    !wsCertRead(bar+0x2e0,slots,sizeof slots))return 0;
 /* Native status omits cocoa and displays both the 50 and 100 percent
  * variants of its other climate bonuses. Use the actual slot order. */
 uint32_t mask=cropMasks[climate]&WS_OPTIONAL_CROPS&~(1u<<7);
 int used=0;
 for(int i=0;i<12;i++)if(mask&(1u<<i)){
  if(used==4||slots[used]!=(uint16_t)(0x38+i))return 0;
  used++;
 }
 for(int i=used;i<4;i++)if(slots[i]!=0xffffu)return 0;
 int32_t rect[4],item[2][4];
 if(!wsCertRead(bar+0x190,rect,sizeof rect)||rect[0]!=0||rect[1]<0||
    rect[2]<480||rect[2]>16384||rect[3]<240||rect[3]>16384||rect[1]>=rect[3])return 0;
 for(int i=0;i<2;i++){
  unsigned char*w=wsCertPointer(bar,0x258+8*i);
  if(!w||wsCertPointer(w,0x40)!=bar||!wsCertRead(w+0x18,item[i],sizeof item[i]))return 0;
  if(item[i][0]<0||item[i][0]>=rect[2]||item[i][1]<rect[1]||item[i][1]>=rect[3]||
     item[i][2]<12||item[i][2]>128||item[i][2]!=item[i][3])return 0;
 }
 int x=item[0][0],y=item[0][1],side=item[0][2],stride=item[1][0]-x;
 if(stride<side||stride>2*side||item[1][1]!=y||item[1][2]!=side||y+side>rect[3])return 0;
 /* Leave room for the help button. On narrow displays use the space just
  * before the native group if there is room beyond the supply counters. */
 int left=x+used*stride;
 if(left+2*stride+side>rect[2]-2*stride)left=x-3*stride;
 if(left<9*stride||left+2*stride+side>rect[2])return 0;
 *out=(WSSoilRow){left,y,stride,side,rect[3],rect[2]};
 return 1;
}

/* Frame 55 of statusbaraddon.tex is a 5 by 29 gauge, inset 25 pixels.
 * The three staples have the full climate bonus on every nonpolar island.
 * Soil at the pointer belongs only in the detailed Ctrl + Shift inspector. */
static uint32_t wsSoilPixel(const uint32_t art[3][900],int x,int y){
 int col=x/40,local=x%40;
 if(local>=30)return 0;
 uint32_t rgb=art[col][y*30+local];
 if(local>=25&&local<=28&&y>0&&y<29)rgb=0x21e900;
 if((local==29&&y>=2)||(y==29&&local>=26))rgb=0;
 return 0xff000000u|rgb;
}
