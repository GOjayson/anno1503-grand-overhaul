/* HE AMD64 private faction controllers. The scheduler calls these slots with
 * (controller,task). Keep the native tick in charge of routes and orders.
 * No generated code, writes to instructions or persistent module edits. */
#define WS4_AT(T,o,n) (*(T*)((unsigned char*)(o)+(n)))
#include "factions4_policy.inc"
#include "factions4_ships.inc"
#include "factions4_trade.inc"

typedef void(*WS4Tick)(void*,void*);
typedef int(*WS4Create)(void*,int,int,uint32_t,uint32_t,uint32_t);
typedef struct WS4Family {
 uint32_t pirate,merchant,slot,pirateTick,merchantTick,create,step;
} WS4Family;
static const WS4Family ws4Families[2]={
 {0x88ba8,0x883c0,0x70,0x7f1f0,0x72b20,0x53e90,0x93768},
 {0x85aa0,0x85258,0x68,0x7c6c0,0x6fab0,0x513f0,0x90748}
};
static int ws4PirateFleetControl(const WSLiving*l){
 return l->pirateArrival||l->piratePatrol||l->pirateFleet||l->pirateRespawn;
}
static int ws4PirateControl(const WSLiving*l){
 return ws4PirateFleetControl(l)||l->pirateAggression||l->pirateTargets||l->pirateTerritory;
}
static void*ws4Owner(void*c,void*world,unsigned char*w,int pirate){
 uint32_t id=WS4_AT(uint16_t,c,0xa64);
 if(id>=32||WS4_AT(uint32_t,c,0xa4c)!=(pirate?15u:16u))return NULL;
 void*p=wsAIPointer(wsAIPointer(world,0x210),8+8*id);
 if(!ws4Player(p,world,w)||WS4_AT(uint32_t,p,8)!=id||wsAIPointer(p,0x18)!=c||
    !(pirate?ws4Pirate(p):ws4Venice(p)))return NULL;
 return p;
}
static void ws4PirateTick(unsigned char*c,void*task,const WSLiving*l,void*world,void*owner,
                          unsigned char*w,unsigned char*module,const WS4Family*f,WS4Tick original,
                          uint32_t frequency,uint32_t strength){
 uint32_t now=WS4_AT(uint32_t,task,0x2c),level=WS4_AT(uint32_t,c,0xa68);
 /* Preserve HE's no-pirates rule even if it is toggled by a script.
  * The native getter at d1910 resolves selectors 0 and 6 to these fields. */
 if(!WS4_AT(uint8_t,world,0x6e48)&&(WS4_AT(uint32_t,world,0x6eec)&0x20u)){
  original(c,task);return;
 }
 uint32_t*state=WorldSettingsLivingState()+32;
 WS4Census count={0};
 int manage=ws4PirateFleetControl(l);
 int census=ws4Census(&count,owner,world,l,w);
 int32_t ships=WS4_AT(int32_t,c,0xc88);
 if(!census||ships<0||ships>40){original(c,task);return;}
 uint32_t oldTime=WS4_AT(uint32_t,c,0x218c);
 if(manage)WS4_AT(uint32_t,c,0x218c)=now;
 /* The native controller rebuilds search areas when step-last>8. Change
  * the cadence only. A hostile player's priority remains nonpositive
  * unless HE itself has authorised the hostile relationship. */
 uint32_t oldStep=WS4_AT(uint32_t,c,0xb1c),step=WS4_AT(uint32_t,module,f->step);
 int due=(step-oldStep)>ws4AggressionDelay(l->pirateAggression);
 if(l->pirateAggression)WS4_AT(uint32_t,c,0xb1c)=due&&step>=9?step-9:step;
 int8_t old[32],temp[32];unsigned players=WS4_AT(uint32_t,c,0xa44);
 if(players>32)players=0;
 memcpy(old,c+0x2190,players);
 for(unsigned i=0;i<players;i++){
  int8_t value=old[i];
  if(value>0){
   if((l->pirateTerritory==1||l->pirateTerritory==2)&&!(count.nearby&(1u<<i)))value=0;
   else if(count.preferred&(1u<<i))value=120;
  }
  temp[i]=value;
 }
 memcpy(c+0x2190,temp,players);
 /* The addon has a patrol-centre/radius field. The independent Classic
  * routine only consumes the per-owner priorities above. Radius 1 means
  * unrestricted. Do not disturb HE's first-time area initialisation. */
 unsigned char area[5];
 int adjust=f==ws4Families&&(c[0x1eef]&1u)&&(l->pirateTerritory||count.preferred);
 if(adjust){
  memcpy(area,c+0x1eea,5);
  WS4_AT(uint16_t,c,0x1eea)=(uint16_t)(count.preferred?count.focusX:count.x);
  WS4_AT(uint16_t,c,0x1eec)=(uint16_t)(count.preferred?count.focusZ:count.z);
  c[0x1eee]=(uint8_t)(count.preferred?48:count.radius);
 }
 original(c,task);
 if(adjust)memcpy(c+0x1eea,area,5);
 if(l->pirateAggression&&(!due||WS4_AT(uint32_t,c,0xb1c)!=step))WS4_AT(uint32_t,c,0xb1c)=oldStep;
 for(unsigned i=0;i<players;i++)if(temp[i]!=old[i]){
  int8_t after=WS4_AT(int8_t,c,0x2190+i);
  if(after==temp[i])WS4_AT(int8_t,c,0x2190+i)=old[i];
  else if(temp[i]==120&&after>1)WS4_AT(int8_t,c,0x2190+i)=old[i]-1;
 }
 if(!manage)return;
 WS4_AT(uint32_t,c,0x218c)=oldTime;
 if(WS4_AT(uint32_t,c,0xc88)!=(uint32_t)ships)return;
 WS4FleetPlan plan=ws4FleetPlan(l,level,count.towns,count.ships,frequency,strength);
 if(!ws4Due(l,plan,state,now,count.towns,(uint32_t)ships))return;
 int x,z;
 state[2]=0;state[4]=1;
 if(!ws4SpawnPoint(&count,world,w,state[3],&x,&z))return;
 int id=((WS4Create)(module+f->create))(c+8,x,z,WS4_AT(uint16_t,c,0xa64),1508,plan.guns);
 if(id>=0){state[3]++;state[4]=0;WS4_AT(uint32_t,c,0x218c)=now;}
}
static void ws4MerchantTick(unsigned char*c,void*task,const WSLiving*l,void*world,void*owner,
                            unsigned char*w,unsigned char*module,const WS4Family*f,WS4Tick original,
                            uint32_t frequency){
 uint32_t goal=ws4MerchantGoal(l->merchantFleet,frequency),before=WS4_AT(uint32_t,c,0xc88);
 if(before>40){original(c,task);return;}
 if(l->merchantFleet==1&&before>=goal){
  /* The private controller's existing no-create branch still runs all
   * routes. The suppression bit is scoped to this synchronous dispatch.
   * Keep the native low flags, never retain that bit in the policy. */
  WS4_AT(uint32_t,c,0xab8)|=0x400u;
  original(c,task);
  WS4_AT(uint32_t,c,0xab8)&=~0x400u;
  return;
 }
 original(c,task);
 if(l->merchantFleet!=2||before>=goal||WS4_AT(uint32_t,c,0xc88)!=before||!before)return;
 /* Wait until normal settlement demand has admitted the first ship.
  * Extra vessels use the same hull, equipment and native owner binder. */
 WS4Census count={0};int x,z;
 if(ws4Census(&count,owner,world,l,w)&&ws4SpawnPoint(&count,world,w,before,&x,&z))
  ((WS4Create)(module+f->create))(c+8,x,z,WS4_AT(uint16_t,c,0xa64),1507,24);
}
static void ws4Tick(void*controller,void*task,unsigned kind,int pirate){
 const WS4Family*f=&ws4Families[kind];
 unsigned char*c=controller,*module=WS4_AT(unsigned char*,c,0)-(pirate?f->pirate:f->merchant);
 WS4Tick original=(WS4Tick)(module+(pirate?f->pirateTick:f->merchantTick));
 void*world=WS4_AT(void*,c,8);
 const WSLiving*l=WorldSettingsLivingFor(world);
 if(l&&task&&(pirate?ws4PirateControl(l):l->merchantFleet)){
  unsigned char*w=(unsigned char*)WS_AI_WORLD_MODULE();void*owner=w?ws4Owner(c,world,w,pirate):NULL;
  uint32_t flags=WS4_AT(uint32_t,c,0xab8),frequency=0,strength=0;
  if(owner&&(flags&0xffff0000u)&&wsFactionActivityDecode(flags,pirate?15:16,&frequency,&strength)){
   if(pirate)ws4PirateTick(c,task,l,world,owner,w,module,f,original,frequency,strength);
   else ws4MerchantTick(c,task,l,world,owner,w,module,f,original,frequency);
   return;
  }
 }
 original(controller,task);
}
static void ws4PirateAddon(void*c,void*t){ws4Tick(c,t,0,1);}
static void ws4MerchantAddon(void*c,void*t){ws4Tick(c,t,0,0);}
static void ws4PirateClassic(void*c,void*t){ws4Tick(c,t,1,1);}
static void ws4MerchantClassic(void*c,void*t){ws4Tick(c,t,1,0);}

#include "factions4_slots.inc"
