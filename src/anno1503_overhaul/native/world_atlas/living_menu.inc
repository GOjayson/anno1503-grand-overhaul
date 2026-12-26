/* Additional leaves of the Anno-style editor. Numeric IDs are offsets in
 * the bounded wire schema. Every control participates in a single draft. */
#define LIVING_ID(name) (900+(int)(offsetof(WSLiving,name)/4))
#if WS_ECON_UNIFIED
extern int WorldSettingsMultiplayerPreviewActive(void);
#define WS_MATCH() WorldSettingsMultiplayerPreviewActive()
#else
#define WS_MATCH() 0
#endif
static void wsLifeChoice(DialogState*d,int id,int x,int y,int width,const char*const*items,int n){
 HWND h=control(d,"COMBOBOX","",CBS_DROPDOWNLIST|WS_TABSTOP|WS_VSCROLL,x,y,width,225,id);
 for(int j=0;j<n;j++)SendMessageA(h,CB_ADDSTRING,0,(LPARAM)items[j]);
 SendMessageA(h,CB_SETCURSEL,0,0);wsEconomyFitCombo(d,h);
}
static void wsLifeEdit(DialogState*d,int id,int x,int y,int width){
 HWND h=control(d,"EDIT","0",WS_BORDER|WS_TABSTOP|ES_NUMBER,x,y,width,27,id);
 SendMessageA(h,EM_SETLIMITTEXT,6,0);
}
static void wsLifeField(DialogState*d,int index,int id,const char*title,const char*const*options,int n){
 int x=24+(index%2)*324,y=160+(index/2)*63;
 label(d,title,x,y,298,20);
 if(n)wsLifeChoice(d,id,x,y+23,296,options,n);
 else wsLifeEdit(d,id,x,y+23,296);
}
#define LIFE(i,k,msg,...) do{const char*const choices[]={__VA_ARGS__};wsLifeField(d,i,LIVING_ID(k),msg,choices,(int)(sizeof choices/sizeof *choices));}while(0)
#define LIFE_NUM(i,k,msg) wsLifeField(d,i,LIVING_ID(k),msg,NULL,0)

static void wsLifeHeader(DialogState*d,int page,const char*name,int dest){
 d->creatingPage=page;
 label(d,name,24,108,385,29);
 wsEconomyButton(d,page==19?819:810+dest,"Back",482,103,162,31,0);
}
static void wsLifeCreate(DialogState*d){
 d->creatingPage=1;
 wsEconomyButton(d,800,"Pirates and trade",WS_MATCH()?252:365,103,WS_MATCH()?208:279,31,0);
 if(WS_MATCH())wsEconomyButton(d,804,"Match rules",467,103,177,31,0);
 d->creatingPage=5;
 wsEconomyButton(d,802,"Charts and sight",365,103,279,31,0);
 d->creatingPage=7;
 wsEconomyButton(d,803,"Timing and warnings",365,103,279,31,0);

 wsLifeHeader(d,15,"Pirates and trade",1);
 LIFE(0,pirateArrival,"Pirate appearance","Normal","Immediately","Early","Late");
 LIFE(1,piratePatrol,"Starting patrol","Normal","Small patrol","Established fleet");
 LIFE(2,pirateFleet,"Pirate fleet size","Normal","Small","Large");
 LIFE(3,pirateRespawn,"Pirate reinforcements","Normal","Disabled","Limited","Unlimited");
 LIFE(4,pirateAggression,"Pirate aggression","Normal","Defensive","Aggressive","Relentless");
 LIFE(5,pirateTerritory,"Patrol area","Normal","Local waters","Regional","Entire world");
 LIFE(6,pirateTargets,"Preferred targets","All ships","Trade ships","Warships");
 LIFE(7,pirateRegion,"Pirate settlement","Automatic","Central","Remote","Near the trade lane");
 LIFE(8,merchantFleet,"Venetian fleet size","Normal","Small","Large");
 LIFE(9,merchantPrices,"Venetian prices","Normal","Generous","Expensive");
 LIFE(10,merchantRegion,"Venetian settlement","Automatic","Central","Remote","Near the trade lane");
 LIFE(11,nativeAbundance,"Towns per selected culture","One","Two");
 LIFE(12,nativeSize,"Native settlement size","Any","Prefer small","Prefer large");
 label(d,WS_MATCH()?"Network fleets use the Players rules.":"Venetian prices adjust the final payment. Quotes stay at base prices.",348,538,296,73);
 label(d,"Town size and location are preferences. Each extra town needs a suitable island.",24,618,620,50);

 wsLifeHeader(d,17,"Charts and sight",5);
 LIFE_NUM(0,shipSight,"Ship sight in tiles");
 LIFE_NUM(1,militarySight,"Troop and scout sight in tiles");
 LIFE_NUM(2,buildingSight,"Building sight in tiles");
 LIFE(3,fogPalette,"Unexplored waters","Black","Dark blue","Parchment");
 LIFE(4,startCharts,"Initial chart","Unexplored","Starting region","Partial chart");
 LIFE_NUM(5,chartPercent,"Charted % (0 uses 10)");
 LIFE(6,rememberedTowns,"Last known towns","Normal","Highlight");
 if(WS_MATCH()){
  LIFE(7,sharedCharts,"Group exploration","Private","Share charts");
  LIFE(8,sharedSight,"Group sight","Private","Share live sight");
 }
 label(d,"Use 0 for standard sight or 8 to 128 tiles for a custom range. Partial charts accept 1 to 90 percent. Initial charts and fog colours apply to Unexplored worlds.",24,485,620,82);
 label(d,WS_MATCH()?"Choose groups in Players > Match rules. Live sight includes charts.":"During play, press Ctrl + Shift + L for the chart log, exploration progress and island names.",24,579,620,85);

 wsLifeHeader(d,18,"Disaster progression",7);
 LIFE_NUM(0,disasterGrace,"Grace period in minutes");
 LIFE_NUM(1,disasterCooldown,"Recovery time in minutes");
 LIFE(2,disasterProgress,"Frequency progression","Fixed","Ramp over 60 minutes","Ramp over 120 minutes");
 LIFE(3,disasterLimit,"Simultaneous disasters","Unlimited","1","2","3","4","5");
 LIFE(4,disasterRegion,"Regional risk","Standard","Climate dependent");
 LIFE(5,disasterWarning,"Advance warning","Off","30 game seconds");
 LIFE(6,fireImpact,"Fire outbreak severity","Normal","Mild","Severe");
 LIFE(7,plagueImpact,"Plague outbreak severity","Normal","Mild","Severe");
 label(d,"Use 0 to 120 game minutes. Grace protects a new settlement. Recovery time separates new events. The original switches and frequency choices still apply.",24,431,620,91);
 label(d,"Mild limits new outbreaks in affected towns. Severe allows a second ignition or infection attempt. The game controls damage and recovery.",24,541,620,110);

 if(WS_MATCH()){
  wsLifeHeader(d,19,"Match rules",1);
  label(d,"Seat",24,151,53,22);label(d,"Gold",83,151,96,22);label(d,"Fleet",193,151,156,22);
  label(d,"Start",360,151,125,22);label(d,"Group",504,151,137,22);
  const char*const fleets[]={"World","Single","War","Merchant"};
  const char*const places[]={"Auto","1","2","3","4","5","6","7","8"};
  const char*const groups[]={"None","A","B","C","D"};
  for(int j=0;j<8;j++){
   int y=176+j*38;char number[8];snprintf(number,sizeof number,"%d",j+1);
   label(d,number,33,y+4,42,22);
   wsLifeEdit(d,LIVING_ID(seatGold0)+j,83,y,94);
   wsLifeChoice(d,LIVING_ID(seatFleet0)+j,193,y,152,fleets,4);
   wsLifeChoice(d,LIVING_ID(seatStart0)+j,360,y,125,places,9);
   wsLifeChoice(d,LIVING_ID(seatTeam0)+j,504,y,138,groups,5);
  }
  LIFE(11,groupStarts,"Group placement","Independent","Keep groups close");
  LIFE(10,reviewMap,"Map approval","Automatic","Everyone must accept");
  LIFE_NUM(12,protectedStart,"Pirate clearance in tiles (0-128)");
  label(d,"0 gold uses the world amount. Choose a start once per seat. Groups affect placement and shared sight, not diplomacy.",348,540,296,121);
 }
 d->creatingPage=-1;
}
#undef LIFE
#undef LIFE_NUM
static void wsLifeEnable(DialogState*d,int low,int high,int on){
 for(int i=low;i<=high;i++)EnableWindow(GetDlgItem(d->window,i),on);
}
static void wsLifeSync(DialogState*d){
 int pirates=wsEconomyOn(d,ID_FACTION),merchants=wsEconomyOn(d,ID_FACTION+1);
 wsLifeEnable(d,LIVING_ID(pirateArrival),LIVING_ID(pirateTargets),pirates&&!WS_MATCH());
 wsLifeEnable(d,LIVING_ID(merchantFleet),LIVING_ID(merchantPrices),merchants&&!WS_MATCH());
 EnableWindow(GetDlgItem(d->window,LIVING_ID(pirateRegion)),pirates);
 EnableWindow(GetDlgItem(d->window,LIVING_ID(merchantRegion)),merchants);
 int disasters=wsEconomyOn(d,ID_DISASTERS);
 wsLifeEnable(d,LIVING_ID(disasterGrace),LIVING_ID(plagueImpact),disasters);
 EnableWindow(GetDlgItem(d->window,LIVING_ID(fireImpact)),disasters&&wsEconomyOn(d,ID_DISASTER_ENABLE));
 EnableWindow(GetDlgItem(d->window,LIVING_ID(plagueImpact)),disasters&&wsEconomyOn(d,ID_DISASTER_ENABLE+1));
 int terra=wsEconomyChoice(d,ID_MAP_VISIBILITY)==0;
 wsLifeEnable(d,LIVING_ID(startCharts),LIVING_ID(fogPalette),terra);
 EnableWindow(GetDlgItem(d->window,LIVING_ID(chartPercent)),terra&&wsEconomyChoice(d,LIVING_ID(startCharts))==2);
}
static int wsLifeCommand(DialogState*d,int id,int code){
 if(d->creating||code!=BN_CLICKED)return 0;
 int page=id-800;
 if(page==0||page==2||page==3||(page==4&&WS_MATCH())){wsLifeSync(d);wsMenuPage(d,15+page);return 1;}
 if(id==811||id==815||id==817||id==819){wsMenuPage(d,id==819?1:id-810);return 1;}
 return 0;
}
static int wsLifeNumber(int id){
 return (id>=LIVING_ID(shipSight)&&id<=LIVING_ID(buildingSight))||id==LIVING_ID(chartPercent)||
        id==LIVING_ID(disasterGrace)||id==LIVING_ID(disasterCooldown)||id==LIVING_ID(protectedStart)||
        (id>=LIVING_ID(seatGold0)&&id<=LIVING_ID(seatGold7));
}
static int wsLifeNotify(int id,int code){
 return id>=900&&id<900+(int)(sizeof(WSLiving)/4)&&code==(wsLifeNumber(id)?EN_CHANGE:CBN_SELCHANGE);
}
static int wsLifeRead(DialogState*d,WSLiving*l){
 int32_t words[sizeof(WSLiving)/4]={0};
 for(int i=0;i<(int)(sizeof words/4);i++){
  int id=i+900,v=0;
  if(!GetDlgItem(d->window,id))continue;
  if(WS_MATCH()&&id<=LIVING_ID(merchantPrices))continue;
  if(wsLifeNumber(id)){
   if(!integer(d->window,id,&v)){
    if(!IsWindowEnabled(GetDlgItem(d->window,id)))continue;
    wsGridError(d,id,"Enter a whole number for this setting.");return 0;
   }
   if(!IsWindowEnabled(GetDlgItem(d->window,id))&&v>(id==LIVING_ID(chartPercent)?90:120))continue;
  }else v=wsEconomyChoice(d,id);
  words[i]=v;
 }
 memcpy(l,words,sizeof *l);
 if(!wsLivingValid(l)){
  wsGridError(d,0,"Check sight (0 or 8-128), minutes (0-120), chart (0-90%), gold (0-100000) and unique starts.");return 0;
 }
 return 1;
}
static void wsLifeSet(DialogState*d,const WSLiving*l){
 int32_t words[sizeof(WSLiving)/4];memcpy(words,l,sizeof words);
 for(int i=0;i<(int)(sizeof words/4);i++){
  int id=i+900;
  if(!GetDlgItem(d->window,id))continue;
  if(wsLifeNumber(id))wsMenuPutNumber(d,id,words[i]);else wsEconomySelect(d,id,words[i]);
 }
 wsLifeSync(d);
}
