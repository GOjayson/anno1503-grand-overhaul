/* Walk only the type-1 ship and type-2 town lists. A town's five tier
 * totals are rebuilt in memory by HE, not copied from an STST2 payload. */
typedef struct WS4Census {
 uint32_t towns,ships,side,x,z,radius,focusX,focusZ,focusDistance;
 uint32_t nearby,preferred,occupied;
} WS4Census;
static int ws4Player(void*p,void*world,unsigned char*w){
 return p&&wsAIPointer(p,0)==w+0xfabe0&&wsAIPointer(p,0x10)==world&&WS4_AT(uint32_t,p,8)<32;
}
static int ws4Venice(void*p){
 return WS4_AT(uint16_t,p,0x9c)==16&&WS4_AT(uint16_t,p,0x9e)==12&&
        !memcmp((unsigned char*)p+0x68,"VENEZIA01",10);
}
static int ws4Pirate(void*p){
 return WS4_AT(uint16_t,p,0x9c)==15&&WS4_AT(uint16_t,p,0x9e)==11&&
        !memcmp((unsigned char*)p+0x68,"PIRAT01",8);
}
static int ws4Ship(void*ship,void*player,void*world,unsigned char*w,uint32_t*type){
 void*fig;
 return wsAIPointer(ship,0)==w+0xee000&&wsAIPointer(ship,0x20)==world&&
        wsAIPointer(ship,0x270)==player&&(fig=wsAIPointer(ship,0x10))!=NULL&&
        wsAIRead((unsigned char*)fig+8,type,4);
}
/* Last 20 words of the per-world policy. Record only equipment that would
 * be lost by the native six-gun clamp. Never create or rearm a new hull. */
static void ws4Guns(void*world,uint32_t*dst,const uint32_t*src){
 unsigned char*w=(unsigned char*)WS_AI_WORLD_MODULE();void*table=wsAIPointer(world,0x210);
 if(dst)memset(dst,0,20*sizeof(uint32_t));
 if(!w||!table||wsAIPointer(table,0)!=w+0xfdbc0)return;
 uint32_t count=0;
 for(unsigned i=0;i<32;i++){
  void*p=wsAIPointer(table,8+8*i);
  if(!ws4Player(p,world,w)||WS4_AT(uint32_t,p,8)!=i||!ws4Pirate(p))continue;
  void*node=wsAIPointer(p,0x2e8);
  for(unsigned k=0;node&&k<40;k++,node=wsAIPointer(node,8)){
   void*s=wsAIPointer(node,16);uint32_t def=0;
   if(!ws4Ship(s,p,world,w,&def)||def!=1508||WS4_AT(int16_t,s,0xc0)<=0||(WS4_AT(uint16_t,s,0x54)&6))continue;
   uint32_t id=WS4_AT(uint32_t,s,8);unsigned guns=WS4_AT(uint8_t,s,0xce);
   if(id==UINT32_MAX)continue;
   if(dst&&guns>6&&guns<=18&&count<10){dst[2*count]=id;dst[2*count+1]=guns;count++;}
   if(src&&guns==6){
    unsigned extra=0;
    for(unsigned j=0;j<20;j+=2)if(src[j+1]&&src[j]==id){
     if(extra||src[j+1]<=6||src[j+1]>18){extra=0;break;}extra=src[j+1];
    }
    /* Method +118, selector 5, updates both the cannon byte and its
     * native combat flag. Never substitute a raw count for this setter. */
    if(extra&&wsAIPointer(w+0xee000,0x118)==w+0x19fb0&&wsAIWritable((unsigned char*)s+0x54,0x7b))
     ((void(*)(void*,uint32_t,uint32_t))(w+0x19fb0))(s,5,extra);
   }
  }
  return;
 }
}
void WorldSettingsCapturePirateFleet(void*world,uint32_t*state){
 if(state&&WorldSettingsLivingFor(world))ws4Guns(world,state+44,NULL);
}
void WorldSettingsRestorePirateFleet(void*world,const uint32_t*state){
 if(state&&WorldSettingsLivingFor(world))ws4Guns(world,NULL,state+44);
}

static int ws4Island(void*p,void*world,unsigned char*w,uint16_t box[4]){
 void*vt=wsAIPointer(p,0);
 return (vt==w+0xf2da8||vt==w+0xf33e8||vt==w+0xf37a0)&&wsAIPointer(p,0x38)==world&&
        wsAIRead((unsigned char*)p+8,box,8)&&box[2]&&box[3];
}
static void ws4Point(uint32_t side,uint32_t slot,uint32_t*x,uint32_t*z){
 /* Same outer lanes as the native creation routine. On Huge maps spread
  * the secondary coordinates along the longer coast. */
 uint32_t lowEdge=8,highEdge=side-8,mid=side/3;
 switch(slot&7){
  case 0:*x=mid;*z=lowEdge;break;
  case 1:*x=highEdge;*z=mid;break;
  case 2:*x=side-mid;*z=highEdge;break;
  case 3:*x=lowEdge;*z=side-mid;break;
  case 4:*x=side-mid;*z=lowEdge;break;
  case 5:*x=highEdge;*z=side-mid;break;
  case 6:*x=mid;*z=highEdge;break;
  default:*x=lowEdge;*z=mid;
 }
}
static void ws4ShipObservation(WS4Census*c,void*s,uint32_t type,uint32_t seat,const WSLiving*l){
 float xf=WS4_AT(float,s,0x28),zf=WS4_AT(float,s,0x30);
 if(!(xf>=0&&zf>=0&&xf<c->side&&zf<c->side))return;
 uint32_t x=(uint32_t)xf,z=(uint32_t)zf;
 for(uint32_t i=0;i<8;i++){
  uint32_t a,b;ws4Point(c->side,i,&a,&b);
  if(ws4Distance(x,z,a,b)<8)c->occupied|=1u<<i;
 }
 if(type<1501||type>1506)return;
 uint32_t dist=ws4Distance(x,z,c->x,c->z);
 if(c->radius!=1&&dist>c->radius)return;
 c->nearby|=1u<<seat;
 int trade=type==1502||type==1503||type==1505;
 if(l->pirateTargets==(trade?1:2)){
  c->preferred|=1u<<seat;
  if(dist<c->focusDistance){c->focusX=x;c->focusZ=z;c->focusDistance=dist;}
 }
}
static int ws4Census(WS4Census*c,void*owner,void*world,const WSLiving*l,unsigned char*w){
 void*table=wsAIPointer(world,0x210);
 c->side=WS4_AT(uint32_t,world,0x1d8);
 if(!table||wsAIPointer(table,0)!=w+0xfdbc0||c->side!=WS4_AT(uint32_t,world,0x1dc)||
    (c->side!=256&&c->side!=512&&c->side!=1024&&c->side!=2048))return 0;
 c->focusDistance=UINT32_MAX;c->x=c->z=c->side/2;
 c->radius=l->pirateTerritory==1?80:l->pirateTerritory==2?224:1;
 if(c->radius!=1){
  void*t=wsAIPointer(wsAIPointer(owner,0x318),16);
  uint16_t box[4];
  if(t&&wsAIPointer(t,0)==w+0xfc678&&wsAIPointer(t,0x28)==owner&&
     ws4Island(wsAIPointer(t,0x20),world,w,box)){
   c->x=box[0]+box[2]/2;c->z=box[1]+box[3]/2;
  }
 }
 for(unsigned i=0;i<32;i++){
  void*p=wsAIPointer(table,8+i*8);if(!p)continue;
  if(!ws4Player(p,world,w)||WS4_AT(uint32_t,p,8)!=i)return 0;
  unsigned kind=WS4_AT(uint16_t,p,0x9c);
  void*node=wsAIPointer(p,0x318);
  for(unsigned j=0;node&&j<512;j++,node=wsAIPointer(node,8)){
   void*t=wsAIPointer(node,16);
   if(!t||wsAIPointer(t,0)!=w+0xfc678||wsAIPointer(t,0x28)!=p||wsAIPointer(t,0x420)!=w+0xfc8c8)return 0;
   uint64_t pop=0;for(int k=0;k<5;k++)pop+=WS4_AT(uint32_t,t,0x428+k*8);
   c->towns+=WS4_AT(uint32_t,t,0x438)>20||pop>280;
  }
  if(node)return 0;
  node=wsAIPointer(p,0x2e8);
  for(unsigned j=0;node&&j<512;j++,node=wsAIPointer(node,8)){
   void*s=wsAIPointer(node,16);uint32_t type=0;
   if(!ws4Ship(s,p,world,w,&type))return 0;
   if(p!=owner&&(kind==8||kind==11))c->ships++;
   ws4ShipObservation(c,s,type,i,l);
  }
  if(node)return 0;
 }
 return 1;
}
static int ws4SpawnPoint(WS4Census*c,void*world,unsigned char*w,uint32_t next,int*x,int*z){
 void*islands[128];if(!wsAIRead((unsigned char*)world+0x6640,islands,sizeof islands))return 0;
 for(uint32_t i=0;i<8;i++){
  uint32_t slot=(next+i)&7,a,b;if(c->occupied&(1u<<slot))continue;
  ws4Point(c->side,slot,&a,&b);int ok=1;
  for(unsigned k=0;k<128;k++)if(islands[k]){
   uint16_t box[4];if(!ws4Island(islands[k],world,w,box))return 0;
   if(a+5>=box[0]&&b+5>=box[1]&&a<box[0]+box[2]+5u&&b<box[1]+box[3]+5u){ok=0;break;}
  }
  if(ok){*x=(int)a;*z=(int)b;return 1;}
 }
 return 0;
}
