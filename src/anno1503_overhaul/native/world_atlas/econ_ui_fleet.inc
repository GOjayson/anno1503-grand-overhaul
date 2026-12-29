static const int wsEconomyShipIds[]={0,1502,1505,1503,1504,1506,1501};
static void wsEconomyFleet(DialogState*d){
 const char*types[]={"No ship","Small trade","Medium trade","Large trade","Small warship","Medium warship","Large warship"};
 const char*shortTypes[]={"No ship","Small trade","Med. trade","Large trade","S. warship","M. warship","L. warship"};
 const char**list=d->scale<900?shortTypes:types;
#if WS_GEO_NAVY
 const char*levels[]={"No captain","Level 1","Level 2","Level 3","Level 4","Level 5","Level 6",
                       "Level 7","Level 8","Level 9","Level 10"};
#endif
 const char*goods[]={"Tools","Wood",WS_ECON_FOOD?"Fish":"Food","Bricks"};
 d->creatingPage=WS_ECON_FLEET;
 label(d,"Fleet and cargo",24,110,294,23);
 wsEconomyButton(d,ID_ECON_START_BACK,"Back to Start",480,104,164,31,0);
 label(d,"Starting money",24,151,146,23);
 wsEconomyNumber(d,ID_ECON_MONEY,177,147,143,6);
 label(d,"1 to 100,000 or 0 for the preset",337,151,307,23);
 wsEconomyButton(d,ID_ECON_CUSTOM,"Custom fleet",24,191,261,28,1);
 wsEconomyButton(d,ID_ECON_STOCK,"Copy starting fleet",420,187,224,31,0);
 label(d,"Ship type",24,262,106,22);
 label(d,"Cannons",24,297,106,22);
#if WS_GEO_NAVY
 label(d,"Captain",24,332,106,22);
#else
 label(d,"Your lead ship must be a trade ship. Fill the second slot before the third.",24,332,620,42);
#endif
 wsEconomyButton(d,ID_ECON_INDIVIDUAL,"Individual cargo (tons)",24,378,350,28,1);
 wsEconomyButton(d,ID_ECON_RESTOCK,"Copy starting cargo",420,375,224,31,0);
 for(int j=0;j<4;j++)label(d,goods[j],24,424+j*35,106,22);
 label(d,"Holds used",24,569,106,23);
 label(d,"Each good uses a separate hold for every 50 tons or part thereof. "
         "Individual cargo replaces shared supplies. Grey fields follow your starting options.",24,606,620,66);
 for(int i=0;i<3;i++){
  int x=136+i*172,width=164;
  control(d,"STATIC",i==0?"Lead ship":i==1?"Ship 2":"Ship 3",SS_CENTER,x,233,width,22,ID_ECON_TITLE+i);
  wsEconomyFitCombo(d,wsGeoCombo(d,ID_ECON_TYPE+i,x,259,width,i?list:list+1,i?7:3));
  wsEconomyFitCombo(d,control(d,"COMBOBOX","",CBS_DROPDOWNLIST|WS_TABSTOP|WS_VSCROLL,x,294,width,285,ID_ECON_GUNS+i));
#if WS_GEO_NAVY
  wsEconomyFitCombo(d,wsGeoCombo(d,ID_ECON_RANK+i,x,329,width,levels,11));
#endif
  for(int j=0;j<4;j++)wsEconomyNumber(d,ID_ECON_TONS+i*4+j,x,420+j*35,width,3);
  control(d,"STATIC","-",SS_CENTER,x,569,width,23,ID_ECON_HOLDS+i);
 }
}
/* The greyed fields display the actual preset and its supplies. Keep any
 * inactive manual choices in the dialog draft for switching back or saving. */
static int wsEconomyType(DialogState*d,int i){
 int choice=wsEconomyChoice(d,ID_ECON_TYPE+i);
 if(choice<0)return 0;
 choice+=!i;
 return choice<7?wsEconomyShipIds[choice]:0;
}
static void wsEconomyGuns(DialogState*d,int i,int type,int selected){
 HWND field=GetDlgItem(d->window,ID_ECON_GUNS+i);
 int maxGuns=wsEconGunLimit(type);
 if(SendMessageA(field,CB_GETCOUNT,0,0)!=maxGuns+1){
  SendMessageA(field,CB_RESETCONTENT,0,0);
  const char*guns[]={"None","1","2","3","4","5","6","7","8","9","10","11","12"};
  fillCombo(field,guns,maxGuns+1,0);
 }
 int valid=selected<0?0:selected>maxGuns?maxGuns:selected;
 if(wsEconomyChoice(d,ID_ECON_GUNS+i)!=valid)wsEconomySelect(d,ID_ECON_GUNS+i,valid);
}
static void wsEconomySetType(DialogState*d,int i,int type,int guns,int level){
 for(int j=!i;j<7;j++)if(type==wsEconomyShipIds[j])wsEconomySelect(d,ID_ECON_TYPE+i,j-!i);
 wsEconomyGuns(d,i,type,guns);
#if WS_GEO_NAVY
 wsEconomySelect(d,ID_ECON_RANK+i,level);
#else
 (void)level;
#endif
}
static void wsEconomyPresetShips(DialogState*d){
 WSSettings s={0};s.startingFleet=wsEconomyChoice(d,ID_FLEET);
 int lead=0;
#if WS_GEO_NAVY
 lead=wsEconomyChoice(d,ID_GEO_CAPTAIN);
#endif
 for(int i=0;i<3;i++)wsEconomySetType(d,i,wsEconShip(&s,i),s.startingFleet==1?6:0,i?0:lead);
}
static void wsEconomyRestoreShips(DialogState*d){
 const WSEconomy*e=&d->econDraft;
 for(int i=0;i<3;i++)wsEconomySetType(d,i,e->shipType[i],e->shipCannons[i],e->shipLevel[i]);
}
static void wsEconomyReadShips(DialogState*d,WSEconomy*e){
 for(int i=0;i<3;i++){
  e->shipType[i]=wsEconomyType(d,i);
  e->shipCannons[i]=wsEconomyChoice(d,ID_ECON_GUNS+i);
#if WS_GEO_NAVY
  e->shipLevel[i]=wsEconomyChoice(d,ID_ECON_RANK+i);
#endif
 }
}
static int wsEconomyReadShared(DialogState*d,WSSettings*s){
 int active=s->cargoMode&&!wsEconomyOn(d,ID_ECON_INDIVIDUAL);
 int32_t*tons[]={&s->cargoTools,&s->cargoWood,&s->cargoFood};
 for(int g=0;g<3;g++)if(!integer(d->window,ID_CARGO_TOOLS+g,tons[g])||*tons[g]>400){
  if(active)return 0;
  *tons[g]=0;
 }
 return 1;
}
static void wsEconomyPresetLoads(DialogState*d){
 WSSettings s={0};s.cargoMode=wsEconomyOn(d,ID_CARGO_MODE);
 wsEconomyReadShared(d,&s);
 int merchant=!wsEconomyOn(d,ID_ECON_CUSTOM)&&wsEconomyChoice(d,ID_FLEET)==2;
 for(int i=0;i<3;i++){
  int type=wsEconomyType(d,i),tons[4]={0};
  if(wsEconTrader(type)){
   if(s.cargoMode){tons[0]=s.cargoTools;tons[1]=s.cargoWood;tons[2]=s.cargoFood;}
   else if(i||merchant){tons[0]=tons[1]=40;}
   else{tons[0]=wsEconomyChoice(d,ID_DIFFICULTY)?80:100;tons[1]=50;tons[2]=10;}
  }
  for(int j=0;j<4;j++)wsMenuPutNumber(d,ID_ECON_TONS+4*i+j,tons[j]);
 }
}
static void wsEconomyRestoreLoads(DialogState*d){
 const WSEconomy*e=&d->econDraft;
 for(int i=0;i<3;i++){
  const int tons[]={e->shipTools[i],e->shipWood[i],e->shipFood[i],e->shipBricks[i]};
  for(int j=0;j<4;j++)wsMenuPutNumber(d,ID_ECON_TONS+4*i+j,tons[j]);
 }
}
static int wsEconomyReadLoads(DialogState*d,WSEconomy*e,int strict){
 int32_t*loads[]={e->shipTools,e->shipWood,e->shipFood,e->shipBricks};
 for(int i=0;i<3;i++)for(int j=0;j<4;j++){
  int id=ID_ECON_TONS+4*i+j;
  int32_t*v=&loads[j][i];
  if(!integer(d->window,id,v)||*v>400){
   if(strict&&wsEconomyType(d,i)){wsGridError(d,id,"Enter whole tons from 0 to 400 for each ship.");return 0;}
   *v=0;
  }
 }
 return 1;
}
static void wsEconomyFleetControls(DialogState*d){
 HWND w=d->window;
 int custom=wsEconomyOn(d,ID_ECON_CUSTOM),individual=wsEconomyOn(d,ID_ECON_INDIVIDUAL);
 int shared=!individual&&wsEconomyOn(d,ID_CARGO_MODE);
 EnableWindow(GetDlgItem(w,ID_ECON_RESTOCK),individual);
 EnableWindow(GetDlgItem(w,ID_ECON_STOCK),custom);
 EnableWindow(GetDlgItem(w,ID_CARGO_MODE),!individual);
 for(int j=0;j<3;j++)EnableWindow(GetDlgItem(w,ID_CARGO_TOOLS+j),shared);
#if WS_GEO_NAVY
 EnableWindow(GetDlgItem(w,ID_GEO_CAPTAIN),!custom);
#endif
 if(!custom)wsEconomyPresetShips(d);
 if(!individual)wsEconomyPresetLoads(d);
 for(int i=0;i<3;i++){
  int type=wsEconomyType(d,i),armed=wsEconGunLimit(type)>0;
  if(custom)wsEconomyGuns(d,i,type,wsEconomyChoice(d,ID_ECON_GUNS+i));
  EnableWindow(GetDlgItem(w,ID_ECON_TYPE+i),custom&&(i<2||type||wsEconomyType(d,1)));
  EnableWindow(GetDlgItem(w,ID_ECON_GUNS+i),custom&&armed);
#if WS_GEO_NAVY
  EnableWindow(GetDlgItem(w,ID_ECON_RANK+i),custom&&type);
#endif
  int used=0,limit=wsEconHoldCount(type),valid=1;
  for(int j=0;j<4;j++){
   int id=ID_ECON_TONS+4*i+j,n;
   EnableWindow(GetDlgItem(w,id),individual&&type);
   if(!integer(w,id,&n)||n>400)valid=0;else used+=(n+49)/50;
  }
  char caption[48]="-";
  if(type){
   if(!valid)strcpy(caption,"Check cargo");
   else snprintf(caption,sizeof caption,"%d / %d%s",used,limit,used>limit?"   Over limit":"");
  }
  SetDlgItemTextA(w,ID_ECON_HOLDS+i,caption);
 }
 int gold=0;
 integer(w,ID_ECON_MONEY,&gold);
 SetDlgItemTextA(w,ID_ECON_START_LINK,(custom||individual||gold)?"Fleet and cargo (custom)":"Fleet and cargo");
}
