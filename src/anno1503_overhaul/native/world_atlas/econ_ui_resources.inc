static const char*const wsEconomyNames[15]={
 "Tobacco","Spices","Sugar cane","Cotton","Grapes","Cocoa","Hops","Silk","Indigo","Herbs",
 "Iron ore","Gold","Salt","Gems","Marble"
};
static void wsEconomyResources(DialogState*d){
 const char*rate[]={"Automatic","Rare","Uncommon","Common","Abundant"};
 const char*limits[]={"Auto","1","2","3","4","5","6","7","8","9","10"};
 d->creatingPage=WS_ECON_SHARED;
 wsEconomyButton(d,ID_ECON_OVERRIDE,"Custom resource limits",24,105,278,30,1);
 wsEconomyButton(d,ID_ECON_RESET,"Reset limits",324,104,144,31,0);
 wsEconomyButton(d,ID_ECON_MAP_BACK,"Back to Map",480,104,164,31,0);
 wsEconomyButton(d,ID_ECON_CROPS,"Crops",24,146,116,31,0);
 wsEconomyButton(d,ID_ECON_ORES,"Minerals",148,146,116,31,0);
 label(d,"Per island, up to",290,151,154,22);
 label(d,"Resource",24,181,154,21);
 label(d,"Availability",196,181,158,21);
 label(d,"Island limits",370,181,150,21);
 label(d,"On map",538,181,103,21);
 for(int kind=0;kind<2;kind++){
  d->creatingPage=kind?WS_ECON_ORES:WS_ECON_CROPS;
  wsEconomyFitCombo(d,wsGeoCombo(d,kind?ID_ECON_ORE_CAP:ID_ECON_CROP_CAP,444,148,94,limits,kind?6:11));
  label(d,kind?"minerals":"bonuses",550,152,94,21);
  for(int j=0;j<(kind?5:10);j++){
   int i=j+kind*10,y=205+j*31;
   label(d,wsEconomyNames[i],24,y+3,156,22);
   wsEconomyFitCombo(d,wsGeoCombo(d,ID_ECON_RATE+i,196,y,159,rate,5));
   wsGeoRange(d,ID_ECON_RANGE+i,370,y,144);
   control(d,"STATIC","-",SS_CENTER,526,y+3,88,22,ID_ECON_COUNT+i);
  }
  if(kind)label(d,"Minerals need a suitable climate and space in a mountain. "
    "Limits count islands, not deposits. A deposit still follows the game's depletion rules.\r\n\r\n"
    "Whale grounds belong to the island's terrain.",24,377,620,114);
 }
 d->creatingPage=WS_ECON_SHARED;
 label(d,"Only uninhabited islands count. Use Any, a number or a range like 2-5. "
         "With limits off, fertility controls the supply on these islands.",24,516,620,46);
#if WS_ECON_FOOD
 const char*food[]={"Potatoes at start","Coast at start","Grain nearby","Hops nearby","Sugar cane nearby","All players"};
 label(d,"Food Overhaul    /    Starting needs",24,564,620,22);
 for(int i=0;i<6;i++)wsEconomyButton(d,ID_ECON_FOOD+i,food[i],24+i%3*210,588+i/3*27,200,26,1);
 label(d,"These checks work separately. Coast estimates access for fishing.",24,647,620,24);
#else
 label(d,"Basic crops such as grain and potatoes follow the island's growing conditions. "
         "Select an island on a revealed chart and open Details to check its land.",24,578,620,76);
#endif
}
static void wsEconomyCounts(DialogState*d){
 /* Never cache counts behind the cover, including between changing the
  * visibility control and receiving a new generation result. */
 int count[15]={0},visible=wsGeoVisible(d);
 static const unsigned bits[]={1,2,4,5,6,7,8,9,10,11,0,1,2,3,5};
 if(visible)for(uint32_t j=0;j<d->previewCount;j++){
  const WSPlanIsland*p=&d->previewIslands[j];
  if(p->cultures)continue;
  WSIslandDetails info={0};info.size=sizeof info;
  if(!WorldSettingsIslandDetails(j,&info)){visible=0;break;}
  if(info.faction)continue;
  uint32_t minerals=p->mineralMask|((p->mineralMask&64u)?1u:0u);
  for(int i=0;i<15;i++)count[i]+=((i<10?p->cropMask:minerals)>>bits[i])&1u;
 }
 for(int i=0;i<15;i++){
  char number[16]="-";
  if(visible)snprintf(number,sizeof number,"%d",count[i]);
  SetDlgItemTextA(d->window,ID_ECON_COUNT+i,number);
 }
}
static void wsEconomyResourceControls(DialogState*d){
 int enabled=wsEconomyOn(d,ID_ECON_OVERRIDE);
 for(int i=0;i<15;i++){
  EnableWindow(GetDlgItem(d->window,ID_ECON_RATE+i),enabled);
  EnableWindow(GetDlgItem(d->window,ID_ECON_RANGE+i),enabled);
 }
 EnableWindow(GetDlgItem(d->window,ID_ECON_CROP_CAP),enabled);
 EnableWindow(GetDlgItem(d->window,ID_ECON_ORE_CAP),enabled);
#if WS_ECON_FOOD
 for(int i=0;i<6;i++)enabled|=wsEconomyOn(d,ID_ECON_FOOD+i);
#endif
 SetDlgItemTextA(d->window,ID_ECON_MAP_LINK,enabled?"Resource options (custom)":"Resource options");
}
static int wsEconomyReadResources(DialogState*d,WSEconomy*e){
 e->resourceOverride=wsEconomyOn(d,ID_ECON_OVERRIDE)?WS_ECON_MANUAL:
                     (d->econDraft.resourceOverride==WS_ECON_LEGACY?WS_ECON_LEGACY:WS_ECON_BALANCED);
 e->cropCap=wsEconomyChoice(d,ID_ECON_CROP_CAP);
 e->mineralCap=wsEconomyChoice(d,ID_ECON_ORE_CAP);
 for(int i=0;i<15;i++){
  int id=ID_ECON_RANGE+i;
  char text[24];
  e->resourceRate[i]=wsEconomyChoice(d,ID_ECON_RATE+i);
  GetDlgItemTextA(d->window,id,text,sizeof text);
  if(!strcmp(text,"-")||!wsGridParse(text,&e->resourceMin[i],&e->resourceMax[i])){
   if(e->resourceOverride==WS_ECON_MANUAL){
    char message[164];
    snprintf(message,sizeof message,"%s needs Any, a count or a range like 2-5. Use numbers from 0 to 128.",wsEconomyNames[i]);
    wsGridError(d,id,message);return 0;
   }
   e->resourceMin[i]=0;e->resourceMax[i]=128;
  }
 }
#if WS_ECON_FOOD
 for(int i=0;i<6;i++)if(wsEconomyOn(d,ID_ECON_FOOD+i))e->foodGuarantees|=1<<i;
#endif
 return 1;
}
static void wsEconomySetResources(DialogState*d,const WSEconomy*e){
 wsEconomyCheck(d,ID_ECON_OVERRIDE,e->resourceOverride==WS_ECON_MANUAL);
 wsEconomySelect(d,ID_ECON_CROP_CAP,e->cropCap);
 wsEconomySelect(d,ID_ECON_ORE_CAP,e->mineralCap);
 for(int i=0;i<15;i++){
  char text[16];wsRangeText(text,e->resourceMin[i],e->resourceMax[i]);
  wsEconomySelect(d,ID_ECON_RATE+i,e->resourceRate[i]);
  SetDlgItemTextA(d->window,ID_ECON_RANGE+i,text);
 }
}
