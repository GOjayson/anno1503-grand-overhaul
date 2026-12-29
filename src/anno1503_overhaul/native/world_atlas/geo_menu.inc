/* The same controls back Simple, Advanced, presets, history and the LAN host
 * chooser. Inactive layout preferences stay available when switching back. */
static HWND wsGeoCombo(DialogState*d,int id,int x,int y,int width,const char**names,int count){
 HWND box=control(d,"COMBOBOX","",CBS_DROPDOWNLIST|WS_TABSTOP|WS_VSCROLL,x,y,width,256,id);
 fillCombo(box,names,count,0);return box;
}
static void wsGeoRange(DialogState*d,int id,int x,int y,int width){
 HWND field=control(d,"EDIT","Any",WS_BORDER|ES_CENTER|WS_TABSTOP|ES_AUTOHSCROLL,x,y,width,27,id);
 SendMessageA(field,EM_SETLIMITTEXT,7,0);
}
static void wsGeoControls(DialogState*d){
 HWND w=d->window;
 int style=(int)SendDlgItemMessageA(w,ID_LAYOUT_STYLE,CB_GETCURSEL,0,0);
 int regional=SendDlgItemMessageA(w,ID_GEO_PLACE,CB_GETCURSEL,0,0)==6;
 for(int i=0;i<6;i++)EnableWindow(GetDlgItem(w,ID_GEO_REGION+i),regional);
 for(int i=0;i<4;i++)EnableWindow(GetDlgItem(w,ID_GEO_SHAPE+i),style==1||style==10);
 EnableWindow(GetDlgItem(w,ID_GEO_SHAPE+4),style==2||style==8);
}
static void wsGeoCreate(DialogState*d){
 const char*distribution[]={"Random","Realistic","Reversed","Equatorial","Regional","Scattered","Custom regions"};
 const char*regions[]={"Any","Northwest","North","Northeast","West","Centre","East","Southwest","South","Southeast"};
 const char*mountains[]={"Any terrain","Flatter islands","Moderate relief","Mountainous"};
 const char*rivers[]={"Any rivers","Few rivers","Moderate rivers","Many rivers"};
 const char*coast[]={"Any coast","Natural harbours","Long beaches","Irregular shores"};
 const char*shapes[]={"Groups (1-16)","Group gap (tiles)","Islands per group, min","Islands per group, max",
                       "Central sea (tiles)","Border (tiles)","Shipping lane (tiles)"};
 d->creatingPage=9;
 label(d,"Geography",24,108,620,26);
 label(d,"Climate distribution",24,144,296,22);
 wsGeoCombo(d,ID_GEO_PLACE,24,168,296,distribution,7);
 label(d,"Choose Custom regions to give each climate a preferred part of the map.",348,144,296,60);
 for(int i=0;i<6;i++){
  int x=24+(i%3)*210,y=217+(i/3)*63;
  label(d,wsRegion[i],x,y,198,21);
  wsGeoCombo(d,ID_GEO_REGION+i,x,y+22,198,regions,10);
 }
 label(d,"Archipelagos and sea routes",24,350,620,24);
 label(d,"Select a layout on Map. Zero uses automatic values.",24,380,620,23);
 for(int i=0;i<7;i++){
  int x=24+(i%2)*320,y=416+(i/2)*45;
  label(d,shapes[i],x,y+3,202,24);
  HWND f=control(d,"EDIT","0",WS_BORDER|ES_NUMBER|ES_CENTER|WS_TABSTOP,x+208,y,90,27,ID_GEO_SHAPE+i);
  SendMessageA(f,EM_SETLIMITTEXT,4,0);
 }
 label(d,"Group limits apply to Grouped and Remote archipelagos. The central sea applies to Central ocean and Inland sea. Shipping lanes reserve a clear passage through the centre.",24,598,620,75);
 d->creatingPage=10;
 label(d,"Terrain preferences",24,108,620,26);
 label(d,"Mountains",24,142,198,22);label(d,"Rivers",234,142,198,22);label(d,"Coastline",444,142,200,22);
 wsGeoCombo(d,ID_GEO_MOUNTAIN,24,166,198,mountains,4);
 wsGeoCombo(d,ID_GEO_RIVER,234,166,198,rivers,4);
 wsGeoCombo(d,ID_GEO_COAST,444,166,200,coast,4);
 label(d,"Volcanic islands",24,218,162,22);wsGeoRange(d,ID_GEO_VOLCANO,186,215,100);
 label(d,"Enter Any, a count or a range like 1-3.",300,217,344,43);
 label(d,"Uninhabited islands",24,267,620,26);
 label(d,"These limits count islands without native settlements, Pirates or Venetians. They must fit the overall limits on Islands.",24,299,620,50);
 label(d,"Climate",24,357,100,21);
 for(int c=0;c<4;c++)label(d,wsClass[c],134+c*93,357,87,21);
 label(d,"Map  S / M / L",515,357,129,21);
 for(int r=0;r<6;r++){
  int y=385+r*35;
  label(d,wsRegion[r],24,y+3,100,23);
  for(int c=0;c<4;c++)wsGeoRange(d,ID_GEO_EMPTY+r*4+c,132+c*93,y,85);
  control(d,"STATIC","-",SS_CENTER,510,y+3,134,23,ID_GEO_COUNTS+r);
 }
 label(d,"Use Any, an exact count or a minimum-maximum range. Terrain preferences favour matching shapes when available.",24,606,411,64);
 control(d,"BUTTON","Reset these limits",BS_PUSHBUTTON|WS_TABSTOP,444,615,200,32,ID_GEO_CLEAR);
 d->creatingPage=4;
 const char*actions[]={"Lock island","Rotate 90 deg.","Replace island","Unlock all"};
 for(int i=0;i<4;i++)control(d,"BUTTON",actions[i],BS_PUSHBUTTON|WS_TABSTOP,24+i*156,190,151,31,ID_GEO_LOCK+i);
 control(d,"BUTTON","Move by dragging",BS_AUTOCHECKBOX|WS_TABSTOP,24,233,200,29,ID_GEO_MOVE);
 control(d,"STATIC","Choose land on the chart.",SS_LEFT,234,235,410,43,ID_GEO_NOTE);
#if WS_GEO_NAVY
 d->creatingPage=2;
 const char*levels[]={"No captain","Level 1","Level 2","Level 3","Level 4","Level 5","Level 6","Level 7","Level 8","Level 9","Level 10"};
 label(d,"Captain of the lead ship",24,592,296,22);
 wsGeoCombo(d,ID_GEO_CAPTAIN,24,616,296,levels,11);
 label(d,"The captain starts on your first ship. Spend any earned points in the Navy panel.",348,592,296,72);
#endif
 d->creatingPage=-1;
 wsGeoControls(d);
}
static int wsGeoRead(DialogState*d,WSSettings*s){
 WSGeoOptions*g=&s->geo;
 memcpy(g->pins,d->geoPins,sizeof g->pins);
 HWND w=d->window;
 g->climatePlacement=(int)SendDlgItemMessageA(w,ID_GEO_PLACE,CB_GETCURSEL,0,0);
 for(int i=0;i<6;i++)g->climateRegion[i]=(int)SendDlgItemMessageA(w,ID_GEO_REGION+i,CB_GETCURSEL,0,0);
 g->mountain=(int)SendDlgItemMessageA(w,ID_GEO_MOUNTAIN,CB_GETCURSEL,0,0);
 g->river=(int)SendDlgItemMessageA(w,ID_GEO_RIVER,CB_GETCURSEL,0,0);
 g->coast=(int)SendDlgItemMessageA(w,ID_GEO_COAST,CB_GETCURSEL,0,0);
#if WS_GEO_NAVY
 g->captainLevel=(int)SendDlgItemMessageA(w,ID_GEO_CAPTAIN,CB_GETCURSEL,0,0);
#endif
 int32_t*fields[]={&g->groupCount,&g->groupDistance,&g->groupMin,&g->groupMax,&g->oceanSize,&g->border,&g->laneWidth};
 for(int i=0;i<7;i++){
  int v;if(!integer(w,ID_GEO_SHAPE+i,&v)){status(d,"Geography needs whole numbers. Use zero for automatic.");return 0;}
  *fields[i]=v;
 }
 for(int i=-1;i<24;i++){
  char text[24];int lo,hi,id=i<0?ID_GEO_VOLCANO:ID_GEO_EMPTY+i;
  GetDlgItemTextA(w,id,text,sizeof text);
  if(!strcmp(text,"-")||!wsGridParse(text,&lo,&hi)){
   wsGridError(d,id,"Terrain needs Any, an exact count or a range such as 0-3.");return 0;
  }
  if(i<0){g->volcanoMin=lo;g->volcanoMax=hi;}
  else if(i%4==3){g->emptyMin[i/4]=lo;g->emptyMax[i/4]=hi;}
  else{int k=i/4*3+i%4;g->emptySizeMin[k]=lo;g->emptySizeMax[k]=hi;}
 }
 return 1;
}
static void wsGeoSet(DialogState*d,const WSGeoOptions*g){
 HWND w=d->window;
 memcpy(d->geoPins,g->pins,sizeof d->geoPins);
 SendDlgItemMessageA(w,ID_GEO_PLACE,CB_SETCURSEL,g->climatePlacement,0);
 for(int i=0;i<6;i++)SendDlgItemMessageA(w,ID_GEO_REGION+i,CB_SETCURSEL,g->climateRegion[i],0);
 SendDlgItemMessageA(w,ID_GEO_MOUNTAIN,CB_SETCURSEL,g->mountain,0);
 SendDlgItemMessageA(w,ID_GEO_RIVER,CB_SETCURSEL,g->river,0);
 SendDlgItemMessageA(w,ID_GEO_COAST,CB_SETCURSEL,g->coast,0);
#if WS_GEO_NAVY
 SendDlgItemMessageA(w,ID_GEO_CAPTAIN,CB_SETCURSEL,g->captainLevel,0);
#endif
 int32_t fields[]={g->groupCount,g->groupDistance,g->groupMin,g->groupMax,g->oceanSize,g->border,g->laneWidth};
 for(int i=0;i<7;i++)wsMenuPutNumber(d,ID_GEO_SHAPE+i,fields[i]);
 for(int i=-1;i<24;i++){
  int lo,hi;char text[16];
  if(i<0){lo=g->volcanoMin;hi=g->volcanoMax;}
  else if(i%4==3){lo=g->emptyMin[i/4];hi=g->emptyMax[i/4];}
  else{int k=i/4*3+i%4;lo=g->emptySizeMin[k];hi=g->emptySizeMax[k];}
  wsRangeText(text,lo,hi);SetDlgItemTextA(w,i<0?ID_GEO_VOLCANO:ID_GEO_EMPTY+i,text);
 }
 wsGeoControls(d);
}
static int wsGeoNotify(int id,int code){
 if(id>=ID_GEO_PLACE&&id<=ID_GEO_CAPTAIN)return code==CBN_SELCHANGE;
 if((id>=ID_GEO_SHAPE&&id<ID_GEO_SHAPE+7)||id==ID_GEO_VOLCANO||
    (id>=ID_GEO_EMPTY&&id<ID_GEO_EMPTY+24))return code==EN_CHANGE;
 return 0;
}
