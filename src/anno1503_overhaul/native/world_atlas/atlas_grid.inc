/* One edit per range. Keep presentation metadata separate from the 368-byte
 * settings record: even a setting hidden by a catalogue restriction must
 * survive the trip through a v6 preset. */
static const char*const wsRegion[]={"Polar","Tundra","Northern","Prairie","Jungle","Steppe"};
static const char*const wsClass[]={"Small","Medium","Large","Total"};
extern void wsAtlasAvailability(const WSSettings*,uint32_t out[18]);
static int wsGridUnavailable(DialogState*d,int row,int column){
 return column<3&&!d->available[row*3+column];
}
static void wsRangeText(char text[16],int low,int high){
 if(low==0&&high==128)snprintf(text,16,"Any");
 else if(low==high)snprintf(text,16,"%d",low);
 else snprintf(text,16,"%d-%d",low,high);
}
static int wsGridDigits(const char**cursor,int*value){
 const char*p=*cursor;
 if(*p<'0'||*p>'9')return 0;
 int n=0;
 while(*p>='0'&&*p<='9'){n=n*10+(*p++-'0');if(n>128)return 0;}
 *cursor=p;*value=n;return 1;
}
static int wsGridParse(const char*text,int*low,int*high){
 if(!strcmp(text,"-")||!_stricmp(text,"Any")||!strcmp(text,"*")){*low=0;*high=128;return 1;}
 int a,b;
 if(!wsGridDigits(&text,&a))return 0;
 b=a;
 if(*text=='-'){text++;if(!wsGridDigits(&text,&b))return 0;}
 if(*text||a>b)return 0;
 *low=a;*high=b;return 1;
}
static void wsGridError(DialogState*d,int error,const char*reason){
 int old=d->gridError;d->gridError=error;
 if(old)InvalidateRect(GetDlgItem(d->window,old),NULL,TRUE);
 if(error)InvalidateRect(GetDlgItem(d->window,error),NULL,TRUE);
 if(reason){status(d,reason);SetDlgItemTextA(d->window,ID_GRID_TOTAL,reason);}
}
static int wsGridRead(DialogState*d,WSSettings*s,int*minimum,int*maximum){
 int lower=0,upper=0;
 int groupMin[3]={d->settings.minPolar,d->settings.minTemperate,d->settings.minTropical};
 int groupMax[3]={d->settings.maxPolar,d->settings.maxTemperate,d->settings.maxTropical};
 int pairMin=0,pairMax=0;
 wsGridError(d,0,NULL);
 for(int r=0;r<6;r++){
  int min=0,max=0;
  for(int c=0;c<4;c++){
   int id=ID_GRID+4*r+c;char text[24],why[220];int lo=0,hi=128;
   GetDlgItemTextA(d->window,id,text,sizeof text);
   if((!strcmp(text,"-")&&!wsGridUnavailable(d,r,c))||!wsGridParse(text,&lo,&hi)){
    snprintf(why,sizeof why,"%s / %s needs Any, an exact count or a range like 2-5 (0 to 128).",wsRegion[r],wsClass[c]);
    wsGridError(d,id,why);return 0;
   }
   if(c==3){
    s->climateMin[r]=lo;s->climateMax[r]=hi;
    if(lo>min)min=lo;if(min==0)min=1;
    if(hi<max)max=hi;
    if(min>max){
     snprintf(why,sizeof why,"%s needs at least %d island%s, but its limits allow %d. Check sizes and total.",wsRegion[r],min,min==1?"":"s",max);
     wsGridError(d,id,why);return 0;
    }
   }else{
    s->islandSizeMin[3*r+c]=lo;s->islandSizeMax[3*r+c]=hi;
    if(!wsGridUnavailable(d,r,c)){min+=lo;max+=hi;}
    else if(lo){snprintf(why,sizeof why,"%s has no eligible %s island. Check Map size, spacing and factions, or reset the row.",wsRegion[r],wsClass[c]);wsGridError(d,id,why);return 0;}
   }
  }
  pairMin+=min;pairMax+=max;
  if(r%2){
   if(groupMin[r/2]>pairMin)pairMin=groupMin[r/2];
   if(groupMax[r/2]<pairMax)pairMax=groupMax[r/2];
   if(pairMin>pairMax){
    char why[180];
    snprintf(why,sizeof why,"%s and %s conflict with the imported paired limits. Adjust the totals or clear old paired limits.",wsRegion[r-1],wsRegion[r]);
    wsGridError(d,ID_GRID+4*r+3,why);return 0;
   }
   lower+=pairMin;upper+=pairMax;pairMin=pairMax=0;
  }
 }
 *minimum=lower;*maximum=upper>128?128:upper;return 1;
}
static int wsGridCollect(DialogState*d,WSSettings*s){
 int min,max;char text[240];
 wsAtlasAvailability(s,d->available);
 for(int i=0;i<18;i++){
  HWND field=GetDlgItem(d->window,ID_GRID+4*(i/3)+i%3);
  char value[24];GetWindowTextA(field,value,sizeof value);
  int lo=0,hi=0;
  int edit=d->available[i]||!wsGridParse(value,&lo,&hi)||lo||hi!=128;
  int disabled=!IsWindowEnabled(field);EnableWindow(field,edit);
  if((!edit&&strcmp(value,"-"))||(edit&&!strcmp(value,"-")&&disabled)){
   int creating=d->creating;d->creating=1;
   SetWindowTextA(field,edit?"Any":"-");
   d->creating=creating;
  }
 }
 if(!wsGridRead(d,s,&min,&max))return 0;
 if(s->islandCount<min||s->islandCount>max){
  if(min>max)snprintf(text,sizeof text,"Your minimum is %d islands. Reduce the row limits to fit the 128-island maximum.",min);
  else snprintf(text,sizeof text,"Map requests %d islands. These rows allow %d to %d. Adjust the island count or the limits.",s->islandCount,min,max);
  wsGridError(d,ID_COUNT,text);return 0;
 }
 snprintf(text,sizeof text,"Map   %d islands       Minimum   %d       Maximum   %d       Unassigned   %d",s->islandCount,min,max,s->islandCount-min);
 SetDlgItemTextA(d->window,ID_GRID_TOTAL,text);
 return 1;
}
static void wsGridApply(DialogState*d,const WSSettings*s){
 for(int r=0;r<6;r++)for(int c=0;c<4;c++){
  char text[16];int i=r*3+c;
  wsRangeText(text,c==3?s->climateMin[r]:s->islandSizeMin[i],c==3?s->climateMax[r]:s->islandSizeMax[i]);
  SetDlgItemTextA(d->window,ID_GRID+r*4+c,text);
 }
}
static void wsGridResults(DialogState*d){
 int counts[6][4]={{0}};int reveal=d->previewValid&&!wsMenuMapConcealed(d)&&d->previewCount<=128;
 if(reveal)for(uint32_t i=0;i<d->previewCount;i++){
  const WSPlanIsland*p=&d->previewIslands[i];if(p->climate>5)continue;
  unsigned size=p->width>p->height?p->width:p->height;
  counts[p->climate][size<128?0:size==128?1:2]++;counts[p->climate][3]++;
 }
 for(int r=0;r<6;r++){
  char text[32]="-";
  if(reveal)snprintf(text,sizeof text,"%d / %d / %d",counts[r][0],counts[r][1],counts[r][2]);
  SetDlgItemTextA(d->window,ID_RESULT+r,text);
 }
}
static int wsGridAction(DialogState*d,int id){
 if(id!=ID_GRID_RESET&&id!=ID_GRID_APPLY&&id!=ID_GRID_AUTO&&(id<ID_RESET_ROW||id>=ID_RESET_ROW+6))return 0;
 if(id==ID_GRID_AUTO){
  /* Push pending filter edits through the catalogue before using its
   * availability mask. A missing count does not affect that mask. */
  int enteredValue=0;
  if(integer(d->window,ID_COUNT,&enteredValue))collect(d);
  WSSettings s={0};int min,max;
  if(!wsGridRead(d,&s,&min,&max))return 1;
  if(min>max){status(d,"Reduce your island minimums to 128 or fewer.");return 1;}
  int count=0;int entered=integer(d->window,ID_COUNT,&count);if(!entered)count=24;
  if(entered&&count>=min&&count<=max&&min!=max){status(d,"Your island count already fits the ranges. Use exact totals to calculate an exact count.");return 1;}
  char number[16];snprintf(number,sizeof number,"%d",count<min?min:count>max?max:count);
  SetDlgItemTextA(d->window,ID_COUNT,number);return 1;
 }
 int source=(int)SendDlgItemMessageA(d->window,ID_GRID_COPY,CB_GETCURSEL,0,0);
 if(id==ID_GRID_APPLY&&(source<0||source>=6))return 1;
 char entries[4][24]={"Any","Any","Any","Any"};
 if(id==ID_GRID_APPLY){
  for(int c=0;c<4;c++){
   int a,b;GetDlgItemTextA(d->window,ID_GRID+source*4+c,entries[c],sizeof entries[c]);
   if(!wsGridParse(entries[c],&a,&b)||(!strcmp(entries[c],"-")&&!wsGridUnavailable(d,source,c))){status(d,"Correct the source row before copying.");return 1;}
  }
 }
 d->creating=1;
 for(int r=0;r<6;r++)if(id==ID_GRID_APPLY||id==ID_GRID_RESET||id==ID_RESET_ROW+r)
  for(int c=0;c<4;c++)if(id!=ID_GRID_APPLY||(!wsGridUnavailable(d,r,c)&&!wsGridUnavailable(d,source,c)))
   SetDlgItemTextA(d->window,ID_GRID+4*r+c,entries[c]);
 d->creating=0;d->preferredIsland=d->inspectedIsland=-1;
 invalidatePreview(d);SetTimer(d->window,WS_PREVIEW_TIMER,100,NULL);return 1;
}
static void wsGridCreate(DialogState*d){
 label(d,"Use Any, an exact count or a range like 2-5. Keep every climate.",24,278,620,20);
 label(d,"Climate",24,306,96,20);
 for(int i=0;i<4;i++)label(d,wsClass[i],126+83*i,306,79,20);
 label(d,"Map  S / M / L",466,306,115,22);
 for(int r=0;r<6;r++){
  int y=330+r*33;label(d,wsRegion[r],24,y+3,94,23);
  for(int c=0;c<4;c++){
   HWND field=control(d,"EDIT","Any",WS_BORDER|ES_CENTER|WS_TABSTOP|ES_AUTOHSCROLL,
                      124+83*c,y,76,26,ID_GRID+r*4+c);
   SendMessageA(field,EM_SETLIMITTEXT,7,0);

  }
  control(d,"STATIC","-",SS_CENTER,462,y+3,108,23,ID_RESULT+r);
  control(d,"BUTTON","Reset",BS_PUSHBUTTON|WS_TABSTOP,576,y,68,26,ID_RESET_ROW+r);
 }
 control(d,"STATIC","",0,24,532,620,40,ID_GRID_TOTAL);
 HWND combo=control(d,"COMBOBOX","",CBS_DROPDOWNLIST|WS_TABSTOP,24,574,140,196,ID_GRID_COPY);
 for(int r=0;r<6;r++)SendMessageA(combo,CB_ADDSTRING,0,(LPARAM)wsRegion[r]);
 SendMessageA(combo,CB_SETCURSEL,2,0);
 control(d,"BUTTON","Copy to all rows",BS_PUSHBUTTON|WS_TABSTOP,172,572,164,29,ID_GRID_APPLY);
 control(d,"BUTTON","Fit island count",BS_PUSHBUTTON|WS_TABSTOP,344,572,158,29,ID_GRID_AUTO);
 control(d,"BUTTON","Reset rows",BS_PUSHBUTTON|WS_TABSTOP,510,572,134,29,ID_GRID_RESET);
 control(d,"STATIC","",0,24,610,408,52,ID_LEGACY_LIMITS);
 control(d,"BUTTON","Clear old paired limits",BS_PUSHBUTTON|WS_TABSTOP,440,612,204,30,ID_CLEAR_LEGACY_LIMITS);
 control(d,"STATIC","",0,24,650,620,24,ID_CLIMATE_SUMMARY);
}

static int wsAtlasCargo(DialogState*d,const WSSettings*s){
 if(!s->cargoMode)return 1;
 int amounts[]={s->cargoTools,s->cargoWood,s->cargoFood};
 int used=0,limit=s->startingFleet==1?8:4;
 for(int i=0;i<3;i++){
  if(amounts[i]<0||amounts[i]>400){status(d,"Start: each trade good must be between 0 and 400 tons.");return 0;}
  used+=(amounts[i]+49)/50;
 }
 if(used<=limit)return 1;
 char text[220];
 snprintf(text,sizeof text,"Start: cargo needs %d holds. The smallest trade ship has %d. Each good needs a separate hold per 50 tons.",used,limit);
 status(d,text);return 0;
}
