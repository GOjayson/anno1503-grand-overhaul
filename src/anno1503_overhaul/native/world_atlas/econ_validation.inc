/* Same selection for the editor, scene writer, and loaded-fleet certificate. */
static inline int wsEconShip(const WSWorldSettings*s,int i){
 if((unsigned)i>=3)return 0;
 if(s->econ.customFleet)return s->econ.shipType[i];
 if(!s->startingFleet)return i?0:1502;
 return i?(s->startingFleet==1?1504:1502):1503;
}
static inline int wsEconTrader(int ship){return ship==1502||ship==1505||ship==1503;}
static inline int wsEconHoldCount(int ship){
 static const int holds[]={4,4,8,2,6,3};
 return ship>=1501&&ship<=1506?holds[ship-1501]:0;
}
static inline int wsEconGunLimit(int ship){
 static const int guns[]={12,0,6,6,4,8};
 return ship>=1501&&ship<=1506?guns[ship-1501]:0;
}
static inline const char *wsEconValidate(const WSWorldSettings*s){
 const WSEconomy*e=&s->econ;
 if((unsigned)e->resourceOverride>WS_ECON_BALANCED||((e->customFleet|e->individualCargo)&~1))
  return "Choose whether to use the resource, fleet and cargo overrides.";
 if(e->foodGuarantees&~63 || (!WS_ECON_FOOD&&e->foodGuarantees))
  return "The selected food guarantees require Food Overhaul.";
 if(e->cropCap<0||e->cropCap>10||e->mineralCap<0||e->mineralCap>5)
  return "Choose up to 10 crop bonuses and 5 minerals, or zero for automatic.";
 for(int i=0;i<15;i++){
  int lo=e->resourceMin[i],hi=e->resourceMax[i];
  if(e->resourceRate[i]<0||e->resourceRate[i]>4||lo<0||hi<0||lo>128||hi>128)
   return "Choose a resource rate and island counts from 0 to 128.";
  if(e->resourceOverride==WS_ECON_MANUAL && (lo>hi||lo>s->islandCount))
   return "A resource minimum exceeds its maximum or the total number of islands.";
 }
 if(e->customMoney<0||e->customMoney>100000)
  return "Starting gold must be between 1 and 100000, or zero for the preset.";
 if(e->customFleet&&!wsEconTrader(e->shipType[0]))
  return "Choose a trade ship to lead your fleet.";
 for(int i=0;i<3;i++){
  int type=e->shipType[i],ship=wsEconShip(s,i);
  if(type&&!wsEconHoldCount(type))
   return "A fleet slot contains an unsupported ship.";
  if(e->customFleet&&i&&type&&!e->shipType[i-1])
   return "Fill the second slot before choosing a third ship.";
  if(e->shipCannons[i]<0||e->shipCannons[i]>12||
     (e->customFleet&&type&&e->shipCannons[i]>wsEconGunLimit(type)))
   return "Choose fewer cannons for the selected ship.";
  if(e->shipLevel[i]<0||e->shipLevel[i]>10||(!WS_GEO_NAVY&&e->shipLevel[i]))
   return "Starting captains need Navy Overhaul and a level between 1 and 10.";
  int loads[]={e->shipTools[i],e->shipWood[i],e->shipFood[i],e->shipBricks[i]};
  int used=0;
  for(int j=0;j<4;j++){
   if(loads[j]<0||loads[j]>400)return "Use 0 to 400 whole tons per cargo type.";
   used+=(loads[j]+49)/50;
  }
  if(!ship)continue;
  if(!e->individualCargo){
   if(!s->cargoMode||!wsEconTrader(ship))continue;
   used=(s->cargoTools+49)/50+(s->cargoWood+49)/50+(s->cargoFood+49)/50;
  }
  if(used>wsEconHoldCount(ship))
   return i==0?"Ship 1 needs fewer 50-ton holds. Reduce its cargo.":
          i==1?"Ship 2 needs fewer 50-ton holds. Reduce its cargo.":
               "Ship 3 needs fewer 50-ton holds. Reduce its cargo.";
 }
 return NULL;
}
