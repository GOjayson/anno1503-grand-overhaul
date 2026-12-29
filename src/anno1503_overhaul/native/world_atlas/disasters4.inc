/* HE World getter +f0, selector 7 (AnnoWelt d196e) returns elapsed game
 * seconds. e1742 saves the same sum and e0e7d restores the base on load.
 * No wall clock, display, observer or local AI state participates in a roll. */
#include "disasters4_census.inc"
#include "disasters4_warning.inc"

static uint32_t wsD4Clock(void*world){
 uint32_t ticks,base;
 memcpy(&ticks,(unsigned char*)world+0x1fc,4);
 memcpy(&base,(unsigned char*)world+0x6ef0,4);
 return base+ticks/500u;
}
static uint32_t wsD4Rate(const WSLiving*l,void*world,void*island,uint32_t type,uint32_t mode){
 int delta=0;
 if(l->disasterProgress){
  uint32_t elapsed=wsD4Clock(world),grace=(uint32_t)l->disasterGrace*60u;
  uint32_t period=3600u*(uint32_t)l->disasterProgress;
  uint32_t age=elapsed>grace?elapsed-grace:0;
  delta=age<period/2u?-1:age>=period?1:0;
 }
 if(l->disasterRegion&&island){
  /* Island +190 selector 7 reads its climate byte at +148. Only use
   * the live island at approved city and drought scheduler sites. */
  unsigned char climate=((const unsigned char*)island)[0x148];
  if(climate<=1)delta--;
  else if(type==1u)delta+=climate==4;
  else delta+=climate==3||climate==5;
 }
 int result=(int)mode+delta;
 return result<0?0u:result>2?2u:(uint32_t)result;
}
static int wsD4Enabled(const WSLiving*l,uint32_t type){
 return l->disasterGrace||l->disasterCooldown||l->disasterLimit||l->disasterWarning||
        (!type&&l->fireImpact)||(type==1&&l->plagueImpact);
}
static uint32_t wsD4Impact(const WSLiving*l,uint32_t type){
 return (uint32_t)(type==0?l->fireImpact:l->plagueImpact);
}
static int wsD4Outbreak(unsigned char*w,void*island,void*city,uint32_t type){
 uint32_t mask=0;
 return !wsD4CityStatus(w,island,city,&mask)||!!(mask&(1u<<type));
}
static int wsD4Window(const WSLiving*l,unsigned char*w,void*world,void*island,void*city,
                       uint32_t type,uint32_t now,uint32_t*state){
 if(now<(uint32_t)l->disasterGrace*60u)return 0;
 if(l->disasterCooldown&&state[0]>now&&state[0]-now<=(uint32_t)l->disasterCooldown*60u)return 0;
 if(type<2u&&wsD4Impact(l,type)==1u&&wsD4Outbreak(w,island,city,type))return 0;
 if(type==4u&&wsCertPointer(island,0x100))return 0;
 return wsD4Capacity(w,world,(uint32_t)l->disasterLimit);
}
static void wsD4Cooldown(const WSLiving*l,uint32_t now,uint32_t*state){
 if(l->disasterCooldown)state[0]=now+(uint32_t)l->disasterCooldown*60u;
}

/* The automatic city scheduler at b1c6b / b1d5f calls one native selector
 * on a successful roll. Severe adds a second attempt. Never edit a building
 * or implement ignition/infection by synthesising flags. */
static int wsD4Seed(unsigned char*w,void*island,void*city,uint32_t type){
 static const unsigned char call[2][5]={{0xe8,0xe0,0xf9,0xff,0xff},{0xe8,0xfc,0xfa,0xff,0xff}};
 static const unsigned char head[2][5]={{0x48,0x89,0x4c,0x24,0x08},{0x48,0x89,0x5c,0x24,0x18}};
 unsigned char*entry=w+(type?0xb1860u:0xb1650u);
 if(type>1u||wsCertPointer(city,0)!=w+0xfc678u||wsCertPointer(city,0x20)!=island||
    wsCertPointer(city,0x1b0)!=w+0xfc228u||
    !wsCertMemory(entry,5,1)||memcmp(entry,head[type],5)||
    memcmp(w+(type?0xb1d5fu:0xb1c6bu),call[type],5))return 0;
 ((void(*)(void*))entry)(city);return 1;
}

/* Save words 1..30 are five optional forecasts. Positions are copied as
 * IEEE-754 words. Every value is revalidated against live game identities.
 * No save data supplies an address, callback, vtable or unchecked index. */
typedef struct WSD4Forecast {uint32_t due,id,slot,owner;float x,z;} WSD4Forecast;
_Static_assert(sizeof(WSD4Forecast)==24,"disaster forecast ABI");
static int wsD4Location(void*island,float x,float z){
 uint16_t box[4];
 return wsCertRead((unsigned char*)island+8,box,sizeof box)&&
    x>=box[0]&&z>=box[1]&&x<box[0]+box[2]&&z<box[1]+box[3]&&x<2048&&z<2048;
}
static int wsD4Identity(unsigned char*w,void*world,void*island,void*city,uint32_t*owner){
 void*who=wsCertPointer(city,0x28);
 return wsCertPointer(city,0)==w+0xfc678u&&wsCertPointer(city,0x20)==island&&
   wsCertPointer(who,0)==w+0xfabe0u&&wsCertPointer(who,0x10)==world&&
   wsCertRead((unsigned char*)who+8,owner,4)&&*owner<16;
}
static int wsD4Prepare(void*world,void*island,void*city,uint32_t type,const float*position,int32_t owner){
 const WSLiving*l=WorldSettingsLiving();
 if(!wsD4Enabled(l,type))return 1;
 unsigned char*w=(unsigned char*)WS_CERT_MODULE("AnnoWelt.dll");
 uint32_t*state=WorldSettingsLivingState(),now=wsD4Clock(world);
 if(!w||!wsD4Window(l,w,world,island,city,type,now,state))return 0;
 if(l->disasterWarning){
  uint32_t*record=state+1u+6u*type;
  if(*record)return 0;
  WSD4Forecast f={0};void*objects[WS_VISIBILITY_ISLAND_LIMIT];
  if(!wsD4Island(w,world,island)||!wsCertRead((unsigned char*)world+0x6640,objects,sizeof objects))return 0;
  while(f.id<WS_VISIBILITY_ISLAND_LIMIT&&objects[f.id]!=island)f.id++;
  if(f.id>=WS_VISIBILITY_ISLAND_LIMIT)return 0;
  if(type<2u){
   if(!wsD4Identity(w,world,island,city,&f.owner)||
      !wsCertRead((unsigned char*)island+0x68,objects,15u*sizeof(void*)))return 0;
   while(f.slot<15u&&objects[f.slot]!=city)f.slot++;
   if(f.slot>=15u)return 0;
  }else if(type<4u){
   if(!position||!wsD4Location(island,position[0],position[2])||owner< -1||owner>15)return 0;
   f.x=position[0];f.z=position[2];f.owner=(uint32_t)owner;
  }
  f.due=now+30u;
  memcpy(record,&f,sizeof f);
  /* No town names, coordinates or foreign building details in the alert. */
  uint32_t viewer=0;
  if(type>=2u||(wsCertRead((unsigned char*)world+0x1e4,&viewer,4)&&viewer==f.owner))wsD4Warn(type);
  return 0;
 }
 wsD4Cooldown(l,now,state);
 if(type<2u&&wsD4Impact(l,type)==2u)wsD4Seed(w,island,city,type);
 return 1;
}
static void wsD4Advance(void*world,const WSLiving*l){
 uint32_t*state=WorldSettingsLivingState();
 if(!(state[1]|state[7]|state[13]|state[19]|state[25]))return;
 uint32_t now=wsD4Clock(world);
 unsigned char*w=(unsigned char*)WS_CERT_MODULE("AnnoWelt.dll");
 if(!w)return;
 for(uint32_t type=0;type<5u;type++){
  uint32_t*record=state+1u+6u*type;
  if(!*record)continue;
  if(*record>now&&*record-now<=30u)continue;
  WSD4Forecast f;memcpy(&f,record,sizeof f);memset(record,0,sizeof f);
  if(f.due>now||now-f.due>30u||f.id>=WS_VISIBILITY_ISLAND_LIMIT||wsDisasterFast(world,type,NULL,NULL)!=1)continue;
  void*island=wsCertPointer(world,0x6640u+8u*f.id),*city=NULL;
  if(!wsD4Island(w,world,island))continue;
  if(type<2u){
   if(f.slot>=15u)continue;
   city=wsCertPointer(island,0x68u+8u*f.slot);
   uint32_t owner=0;
   if(!wsD4Identity(w,world,island,city,&owner)||owner!=f.owner)continue;
  }
  if(!wsD4Window(l,w,world,island,city,type,now,state))continue;
  if(type<2u){
   if(!wsD4Seed(w,island,city,type))continue;
   if(wsD4Impact(l,type)==2u)wsD4Seed(w,island,city,type);
  }else if(type==4u){
   wsD4BeginDrought(island);
   if(!wsCertPointer(island,0x100))continue;
  }else{
   if(!wsD4Location(island,f.x,f.z)||(f.owner!=UINT32_MAX&&f.owner>15u))continue;
   float pos[4]={f.x,0.f,f.z,0.f};
   void*table=wsCertPointer(island,0x58);
   if(!table||wsCertPointer(table,0x38)!=island||
      !wsD4BeginEvent(table,type==2u?0x1du:0x15au,0,pos,(int32_t)f.owner))continue;
  }
  wsD4Cooldown(l,now,state);
 }
}

static uint32_t wsDisasterCityRandom(uint32_t random,uint32_t denominator,void*city,uint32_t type){
 void*island=wsCertPointer(city,0x20),*world=wsDisasterIslandWorld(island);
 uint32_t mode=1;int policy=wsDisasterFast(world,type,&mode,NULL);
 if(policy<0)return denominator>=5u?4u:random;
 if(!policy||denominator<5u)return random;
 mode=wsD4Rate(WorldSettingsLiving(),world,island,type,mode);
 uint32_t result=wsDisasterChance(random,denominator,mode);
 return result%denominator<=3u&&!wsD4Prepare(world,island,city,type,NULL,-1)?4u:result;
}
__declspec(dllexport) uint32_t WorldSettingsDisasterFireRandom(uint32_t random,uint32_t denominator,void*city){return wsDisasterCityRandom(random,denominator,city,0);}
__declspec(dllexport) uint32_t WorldSettingsDisasterPlagueRandom(uint32_t random,uint32_t denominator,void*city){return wsDisasterCityRandom(random,denominator,city,1);}
__declspec(dllexport) uint32_t WorldSettingsDisasterEarthquakeThreshold(void*world){
 uint32_t mode=1;
 if(!wsDisasterFast(world,3,&mode,NULL))return 450000u;
 const WSLiving*l=WorldSettingsLiving();
 /* This site is visited on every simulation step, before HE tests the
  * earthquake timer, including when earthquakes are disabled individually. */
 if(l->disasterWarning)wsD4Advance(world,l);
 return wsDisasterInterval(450000u,wsD4Rate(l,world,NULL,3,mode));
}
__declspec(dllexport) uint32_t WorldSettingsDisasterDroughtThreshold(void*island){
 void*world=wsDisasterIslandWorld(island);uint32_t mode=1;
 if(!wsDisasterFast(world,4,&mode,NULL))return 300u;
 return wsDisasterInterval(300u,wsD4Rate(WorldSettingsLiving(),world,island,4,mode));
}
__declspec(dllexport) uint32_t WorldSettingsDisasterVolcanoInterval(uint32_t interval,void*world){
 uint32_t mode=1;
 if(!wsDisasterFast(world,2,&mode,NULL))return interval;
 return wsDisasterInterval(interval,wsD4Rate(WorldSettingsLiving(),world,NULL,2,mode));
}
__declspec(dllexport) void WorldSettingsDisasterDroughtBegin(void*island){
 void*world=wsDisasterIslandWorld(island);
 if(wsDisasterFast(world,4,NULL,NULL)==1&&!wsD4Prepare(world,island,NULL,4,NULL,-1))return;
 wsD4BeginDrought(island);
}
__declspec(dllexport) void*WorldSettingsDisasterCreateEvent(void*table,uint32_t type,uint32_t unused,const float*position,int32_t owner){
 uint32_t index=type==0x1du?2u:type==0x15au?3u:WS_DISASTER_COUNT;
 if(index<WS_DISASTER_COUNT){
  void*island=wsCertPointer(table,0x38),*world=wsDisasterIslandWorld(island);
  if(wsDisasterFast(world,index,NULL,NULL)==1&&!wsD4Prepare(world,island,NULL,index,position,owner))return NULL;
 }
 return wsD4BeginEvent(table,type,unused,position,owner);
}
