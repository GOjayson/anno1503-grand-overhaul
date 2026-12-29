/* The same three placements are used by both the ship reserve pass and
 * the human scene writer. Crew and cargo stay local to their own ship. */
static uint8_t wsEconGuns[3],wsEconRank[3];

static int wsEconLoadHold(uint32_t i,uint32_t holds,uint32_t *slot,uint16_t good,int32_t tons){
 if(tons<0||tons>400)return 0;
 while(tons){
  if(*slot>=holds)return 0;
  uint16_t load=(uint16_t)(tons>50?50:tons);
  wsExpectedCargoGoods[i][*slot]=good;
  wsExpectedCargoTons[i][(*slot)++]=load;
  tons-=load;
 }
 return 1;
}

static int wsEconLoadShip(const WSWorldSettings*s,uint32_t i,int def){
 const WSEconomy*e=&s->econ;
 uint32_t slot=0,holds=(uint32_t)wsEconHoldCount(def);
 int individual=e->individualCargo;
 /* Native names in the HE ware table are WERKZEUG, HOLZ, NAHRUNG and
  * ZIEGEL. NAHRUNG is Fish when the optional Food module is installed. */
 if(individual||(s->cargoMode&&wsEconTrader(def))){
  return wsEconLoadHold(i,holds,&slot,41,individual?e->shipTools[i]:s->cargoTools)
      && wsEconLoadHold(i,holds,&slot,42,individual?e->shipWood[i]:s->cargoWood)
      && wsEconLoadHold(i,holds,&slot,26,individual?e->shipFood[i]:s->cargoFood)
      && wsEconLoadHold(i,holds,&slot,43,individual?e->shipBricks[i]:0);
 }
 if(!wsEconTrader(def))return 1;
 if(i)return wsEconLoadHold(i,holds,&slot,41,40)&&wsEconLoadHold(i,holds,&slot,42,40);
 return wsEconLoadHold(i,holds,&slot,42,50)&&wsEconLoadHold(i,holds,&slot,26,10)
     && wsEconLoadHold(i,holds,&slot,41,s->difficulty?80:100);
}

static int wsEconPrepareFleet(const WSWorldSettings*s,float x,float y){
 const WSEconomy*e=&s->econ;
 if(!wsAdvancedValidateSettings(s,NULL,0)||e->customMoney<0||e->customMoney>100000)return 0;
 memset(wsExpectedCargoGoods,0,sizeof wsExpectedCargoGoods);
 memset(wsExpectedCargoTons,0,sizeof wsExpectedCargoTons);
 uint32_t count=0;
 for(uint32_t i=0;i<3;i++){
  int def=wsEconShip(s,(int)i);
  if(!def)continue;
  if(count!=i||!wsEconHoldCount(def)||(!i&&!wsEconTrader(def)))return 0;
  int guns=e->customFleet?e->shipCannons[i]:s->startingFleet==1?6:0;
  int level=e->customFleet?e->shipLevel[i]:i?0:s->geo.captainLevel;
  if(guns<0||guns>wsEconGunLimit(def)||level<0||level>(WS_GEO_NAVY?10:0))return 0;
  wsEconGuns[i]=(uint8_t)guns;
  wsEconRank[i]=(uint8_t)level;
  wsExpectedStartShips[i]=(WSStartShip){(uint32_t)def,x+(i==1?-6:i==2?6:0),y+(i?6:0)};
  if((e->customFleet||e->individualCargo)&&!wsEconLoadShip(s,i,def))return 0;
  count++;
 }
 if(!count)return 0;
 if(e->customMoney)wsExpectedStartingMoney=(uint32_t)e->customMoney;
 wsExpectedStartShipCount=count;
 /* Use the original writer, including its stock supplies and their exact
  * order, whenever both new fleet and individual cargo controls are off. */
 return e->customFleet||e->individualCargo||wsStartingCargoSelection(s);
}

static int wsEconEscortCaptain(WSBuffer*priv,uint32_t index){
#if WS_GEO_NAVY
 static const unsigned char records[2][10][76]={
/* WS_ESCORT_RECORDS */
 };
 if(index<1||index>2||wsEconRank[index]>10)return 0;
 return !wsEconRank[index]||wsAppend(priv,records[index-1][wsEconRank[index]-1],sizeof records[0][0]);
#else
 (void)priv;
 return index>=1&&index<=2&&!wsEconRank[index];
#endif
}
