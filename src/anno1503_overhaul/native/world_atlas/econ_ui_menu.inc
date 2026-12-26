static int wsEconomyChoice(DialogState*d,int id){
 return (int)SendDlgItemMessageA(d->window,id,CB_GETCURSEL,0,0);
}
static int wsEconomyOn(DialogState*d,int id){
 return SendDlgItemMessageA(d->window,id,BM_GETCHECK,0,0)==BST_CHECKED;
}
static void wsEconomySelect(DialogState*d,int id,int value){
 SendDlgItemMessageA(d->window,id,CB_SETCURSEL,value,0);
}
static void wsEconomyCheck(DialogState*d,int id,int value){
 SendDlgItemMessageA(d->window,id,BM_SETCHECK,value?BST_CHECKED:BST_UNCHECKED,0);
}
static void wsEconomyButton(DialogState*d,int id,const char*caption,int x,int y,int width,int h,int check){
 control(d,"BUTTON",caption,(check?BS_AUTOCHECKBOX:BS_PUSHBUTTON)|WS_TABSTOP,x,y,width,h,id);
}
static void wsEconomyNumber(DialogState*d,int id,int x,int y,int width,int digits){
 HWND edit=control(d,"EDIT","0",WS_TABSTOP|WS_BORDER|ES_NUMBER|ES_CENTER,x,y,width,27,id);
 SendMessageA(edit,EM_SETLIMITTEXT,digits,0);
}
/* The system adds fixed pixels to each combo frame. Limit only its closed
 * height, since the native list must still have full-height selectable rows. */
static void wsEconomyFitCombo(DialogState*d,HWND combo){
 RECT r;
 if(!combo||!GetWindowRect(combo,&r))return;
 int excess=(int)(r.bottom-r.top)-scaled(d,28);
 if(excess>0){
  int height=(int)SendMessageA(combo,CB_GETITEMHEIGHT,(WPARAM)-1,0)-excess;
  if(height>0)SendMessageA(combo,CB_SETITEMHEIGHT,(WPARAM)-1,height);
 }
}
#include "econ_ui_resources.inc"
#include "econ_ui_fleet.inc"

static void wsEconomyCreate(DialogState*d){
 d->econDraft.resourceOverride=WS_ECON_BALANCED;
 d->creatingPage=0;
 wsEconomyButton(d,ID_ECON_MAP_LINK,"Resource options",366,103,278,31,0);
 d->creatingPage=2;
 wsEconomyButton(d,ID_ECON_START_LINK,"Fleet and cargo",366,103,278,31,0);
 wsEconomyResources(d);
 wsEconomyFleet(d);
 d->creatingPage=-1;
 /* Put an edit link over an overridden Simple or Start selector. The
  * original selection still belongs to the underlying preset. */
 for(int i=0;i<2;i++)wsEconomyButton(d,ID_ECON_MONEY_LINK+i,"",24,164,296,29,0);
}
static void wsEconomyPage(DialogState*d){
 HWND w=d->window;
 for(int i=0;i<2;i++){
  HWND tab=GetDlgItem(w,ID_ECON_CROPS+i);
  if(d->page==WS_ECON_CROPS+i)SetPropA(tab,"ws.active",(HANDLE)(UINT_PTR)1);
  else RemovePropA(tab,"ws.active");
 }
 int amount=0;
 integer(w,ID_ECON_MONEY,&amount);
 for(int i=0;i<2;i++){
  HWND link=GetDlgItem(w,ID_ECON_MONEY_LINK+i),original=GetDlgItem(w,i?ID_FLEET:ID_MONEY);
  if(d->page!=2&&d->page!=8){ShowWindow(link,SW_HIDE);continue;}
  int active=i?wsEconomyOn(d,ID_ECON_CUSTOM):amount>0;
  if(active){
   char text[64]="Edit custom fleet";
   if(!i)snprintf(text,sizeof text,"Edit amount (%d)",amount);
   SetWindowTextA(link,text);
   SetWindowPos(link,NULL,scaled(d,24+i*324),scaled(d,d->page==8?382:164),scaled(d,296),scaled(d,28),
                SWP_NOZORDER|SWP_NOACTIVATE);
  }
  ShowWindow(original,active?SW_HIDE:SW_SHOWNA);
  ShowWindow(link,active?SW_SHOWNA:SW_HIDE);
 }
}
static void wsEconomySync(DialogState*d){
 int old=d->creating;d->creating=1;
 wsEconomyResourceControls(d);
 wsEconomyFleetControls(d);
 d->creating=old;
}
static void wsEconomySet(DialogState*d,const WSEconomy*e){
 d->econDraft=*e;
 d->fleetEdited=e->customFleet||e->shipType[0];
 d->cargoEdited=e->individualCargo;
 for(int i=0;i<3;i++)if(e->shipTools[i]||e->shipWood[i]||e->shipFood[i]||e->shipBricks[i])d->cargoEdited=1;
 wsEconomySetResources(d,e);
#if WS_ECON_FOOD
 for(int i=0;i<6;i++)wsEconomyCheck(d,ID_ECON_FOOD+i,e->foodGuarantees&(1<<i));
#endif
 wsEconomyCheck(d,ID_ECON_CUSTOM,e->customFleet);
 wsEconomyCheck(d,ID_ECON_INDIVIDUAL,e->individualCargo);
 wsMenuPutNumber(d,ID_ECON_MONEY,e->customMoney);
 if(e->customFleet)wsEconomyRestoreShips(d);
 if(e->individualCargo)wsEconomyRestoreLoads(d);
 wsEconomySync(d);wsEconomyPage(d);
}
static int wsEconomyRead(DialogState*d,WSSettings*s){
 WSEconomy*e=&s->econ;
 *e=d->econDraft;
 e->foodGuarantees=0;
 if(!wsEconomyReadResources(d,e))return 0;
 e->customFleet=wsEconomyOn(d,ID_ECON_CUSTOM);
 e->individualCargo=wsEconomyOn(d,ID_ECON_INDIVIDUAL);
 if(!integer(d->window,ID_ECON_MONEY,&e->customMoney)||e->customMoney>100000){
  wsGridError(d,ID_ECON_MONEY,"Use 1 to 100,000 gold or 0 for the Start preset.");return 0;
 }
 if(e->customFleet)wsEconomyReadShips(d,e);
 if(e->individualCargo&&!wsEconomyReadLoads(d,e,1))return 0;
 return 1;
}
/* A minimum can select a different template in a formerly occupied slot.
 * Retain a selected island only when the player has locked its identity. */
static void wsEconomyReselect(DialogState*d){
 wsGeoRelease(d,0);
 if((unsigned)d->preferredIsland>=128||!wsGeoLocked(&d->geoPins[d->preferredIsland]))
  d->preferredIsland=-1;
 if((unsigned)d->inspectedIsland>=128||!wsGeoLocked(&d->geoPins[d->inspectedIsland]))
  d->inspectedIsland=-1;
}
static int wsEconomyCommand(DialogState*d,int id,int notice){
 if(d->creating||notice!=BN_CLICKED||id<ID_ECON_FIRST)return 0;
 switch(id){
 case ID_ECON_MAP_LINK:case ID_ECON_CROPS:wsMenuPage(d,WS_ECON_CROPS);return 1;
 case ID_ECON_ORES:wsMenuPage(d,WS_ECON_ORES);return 1;
 case ID_ECON_FLEET_LINK:case ID_ECON_MONEY_LINK:case ID_ECON_START_LINK:
  d->advanced=1;wsMenuPage(d,WS_ECON_FLEET);return 1;
 case ID_ECON_MAP_BACK:wsMenuPage(d,0);return 1;
 case ID_ECON_START_BACK:wsMenuPage(d,2);return 1;
 case ID_ECON_RESET:case ID_ECON_RESTOCK:case ID_ECON_STOCK:break;
 default:return 0;
 }
 d->creating=1;
 if(id==ID_ECON_RESET){
  wsEconomyReselect(d);
  d->econDraft.resourceOverride=WS_ECON_BALANCED;
  WSEconomy defaults;wsEconDefaults(&defaults);wsEconomySetResources(d,&defaults);
 }else if(id==ID_ECON_STOCK)wsEconomyPresetShips(d);
 else wsEconomyPresetLoads(d);
 wsEconomySync(d);d->creating=0;
 invalidatePreview(d);SetTimer(d->window,WS_PREVIEW_TIMER,100,NULL);return 1;
}
static int wsEconomyNotify(int id,int code){
 if(id==ID_ECON_OVERRIDE||(id>=ID_ECON_FOOD&&id<ID_ECON_FOOD+6)||
    id==ID_ECON_CUSTOM||id==ID_ECON_INDIVIDUAL)return code==BN_CLICKED;
 if(id==ID_ECON_MONEY||(id>=ID_ECON_TONS&&id<ID_ECON_TONS+12)||
    (id>=ID_ECON_RANGE&&id<ID_ECON_RANGE+15))return code==EN_CHANGE;
 if(id==ID_ECON_CROP_CAP||id==ID_ECON_ORE_CAP||(id>=ID_ECON_RATE&&id<ID_ECON_RATE+15)||
    (id>=ID_ECON_TYPE&&id<ID_ECON_RANK+3))return code==CBN_SELCHANGE;
 return 0;
}
static void wsEconomyChanged(DialogState*d,int id){
 int old=d->creating;d->creating=1;
 if(id==ID_ECON_OVERRIDE)d->econDraft.resourceOverride=WS_ECON_BALANCED;
 if(id==ID_ECON_OVERRIDE||(id>=ID_ECON_RANGE&&id<ID_ECON_RANGE+15))wsEconomyReselect(d);
 if(id==ID_ECON_CUSTOM){
  if(!wsEconomyOn(d,id)){wsEconomyReadShips(d,&d->econDraft);d->fleetEdited=1;}
  else if(d->fleetEdited)wsEconomyRestoreShips(d);
 }else if(id==ID_ECON_INDIVIDUAL){
  if(!wsEconomyOn(d,id)){wsEconomyReadLoads(d,&d->econDraft,0);d->cargoEdited=1;}
  else if(d->cargoEdited)wsEconomyRestoreLoads(d);
 }
 if(id>=ID_ECON_FIRST||id==ID_DIFFICULTY||id==ID_FLEET||id==ID_GEO_CAPTAIN||
    (id>=ID_CARGO_MODE&&id<=ID_CARGO_FOOD))wsEconomySync(d);
 d->creating=old;
}
