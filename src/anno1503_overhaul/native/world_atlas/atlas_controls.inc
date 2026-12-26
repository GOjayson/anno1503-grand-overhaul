static HWND wsAtlasButton(DialogState*d,int id,const char*caption,int x,int y,int width,int h){
 return control(d,"BUTTON",caption,BS_PUSHBUTTON|WS_TABSTOP,x,y,width,h,id);
}
static void wsAtlasHeader(DialogState*d){
 static const char*const tabs[]={"Map","Players","Start","Presets","Details","Explore","Islands","Events"};
 d->heading=wsSkinFont(scaled(d,25),1);
 HWND title=control(d,"STATIC","World Settings",SS_CENTER,24,16,422,36,ID_TITLE);
 if(d->heading)SendMessageA(title,WM_SETFONT,(WPARAM)d->heading,TRUE);
 wsAtlasButton(d,ID_MODE,"Advanced mode",468,17,176,34);
 wsAtlasButton(d,ID_OVERVIEW,"Overview",24,62,200,32);
 for(int i=0;i<8;i++)wsAtlasButton(d,ID_TAB_WORLD+i,tabs[i],24+i*79,62,75,32);
}
static void wsAtlasShare(DialogState*d){
 label(d,"Share this world",24,494,620,26);
 wsAtlasButton(d,ID_COPY_WORLD,"Copy world code",24,532,296,34);
 wsAtlasButton(d,ID_PASTE_WORLD,"Paste world code",348,532,296,34);
 label(d,"A world code includes the seed, all settings and the generator version. You can paste it into a compatible installation without copying any game files.",24,585,620,76);
}
static int wsAtlasFooter(DialogState*d,HWND w){
 d->creatingPage=-1;
 label(d,"Map seed",688,25,94,23);
 control(d,"EDIT","",WS_BORDER|ES_NUMBER|WS_TABSTOP,782,21,181,27,ID_SEED);
 SendDlgItemMessageA(w,ID_SEED,EM_SETLIMITTEXT,10,0);
 wsAtlasButton(d,ID_COPY_SEED,"Copy seed",972,18,124,32);
 HWND overlay=control(d,"COMBOBOX","",CBS_DROPDOWNLIST|WS_TABSTOP|WS_VSCROLL,688,66,231,342,ID_OVERLAY);
 wsAtlasFillOverlay(overlay);
 wsAtlasButton(d,ID_ZOOM_OUT,"-",928,62,44,32);
 wsAtlasButton(d,ID_ZOOM_IN,"+",977,62,44,32);
 wsAtlasButton(d,ID_ZOOM_FIT,"Fit",1026,62,70,32);
 d->preview=CreateWindowExA(0,previewClassName,"",WS_CHILD|WS_VISIBLE,scaled(d,688),scaled(d,114),
   scaled(d,408),scaled(d,408),w,(HMENU)(INT_PTR)ID_PREVIEW,dllInstance,d);
 if(!d->preview)return 0;
 wsAtlasButton(d,ID_HISTORY_PREV,"Previous",688,536,110,32);
 wsAtlasButton(d,ID_REGENERATE,"Regenerate map",806,536,172,32);
 wsAtlasButton(d,ID_HISTORY_NEXT,"Next",986,536,110,32);
 control(d,"STATIC","",SS_LEFT,688,584,408,44,ID_START_HINT);
 for(int i=0;i<6;i++)label(d,previewClimateNames[i],710+(i%2)*212,636+(i/2)*24,174,20);
 label(d,"P: Pirates   V: Venetians   S: You   1-3: AI",688,716,408,22);
 label(d,"Scroll to zoom. Drag to pan. Choose a layer above the chart to highlight matching islands.",688,750,408,46);
 control(d,"STATIC",developmentConfigured&&prepareBackend?configuredStatus:noBackend,SS_LEFT,24,688,620,60,ID_STATUS);
 wsAtlasButton(d,ID_BACK,"Back",24,752,206,40);
 control(d,"BUTTON","Start custom world",BS_DEFPUSHBUTTON|WS_TABSTOP,242,752,402,40,ID_START);
 return 1;
}
static void wsAtlasPaint(DialogState*d){
 PAINTSTRUCT ps;HDC dc=BeginPaint(d->window,&ps);RECT r;
 GetClientRect(d->window,&r);
 wsSkinFrame(dc,r,scaled(d,666));
 RECT chart={scaled(d,685),scaled(d,111),scaled(d,1099),scaled(d,525)};
 wsSkinEdge(dc,chart,RGB(194,146,69),RGB(93,61,24));
 for(int i=0;i<6;i++){
  RECT square={scaled(d,688+(i%2)*212),scaled(d,639+(i/2)*24),
               scaled(d,702+(i%2)*212),scaled(d,653+(i/2)*24)};
  wsSkinFill(dc,square,previewClimateColors[i]);
 }
 RECT rule={scaled(d,24),scaled(d,679),scaled(d,644),scaled(d,680)};
 wsSkinFill(dc,rule,RGB(138,102,57));
 EndPaint(d->window,&ps);
}
