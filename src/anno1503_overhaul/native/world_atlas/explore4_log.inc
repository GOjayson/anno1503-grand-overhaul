/* A chart log owned by the game. The window thread receives a snapshot.
 * It cannot read a World or take the chart lock. The render thread applies
 * an accepted name to the same chart generation on its next frame. */
typedef struct WSExploreLog {
 HWND owner;HMODULE self;HFONT font;HBRUSH paper;
 LONG epoch;uint32_t count,tenths;
 unsigned char ids[WS_VISIBILITY_ISLAND_LIMIT];
 uint16_t names[WS_EXPLORE_LIMIT][WS_EXPLORE_CHARS],x[WS_EXPLORE_LIMIT],z[WS_EXPLORE_LIMIT];
 int selected,ok,focus;
} WSExploreLog;
static WSExploreLog wsExploreBook;
static volatile LONG wsExploreLogState;
static HWND wsExploreControl(HWND dlg,const wchar_t*kind,const wchar_t*text,
                             int id,DWORD style,int x,int y,int w,int h){
 HWND item=CreateWindowExW(0,kind,text,WS_CHILD|WS_VISIBLE|style,x,y,w,h,dlg,
         (HMENU)(uintptr_t)id,wsExploreBook.self,NULL);
 if(item)SendMessageW(item,WM_SETFONT,(WPARAM)wsExploreBook.font,TRUE);
 return item;
}
static void wsExploreClose(HWND dlg){DestroyWindow(dlg);}
static INT_PTR CALLBACK wsExploreLogProc(HWND dlg,UINT msg,WPARAM wp,LPARAM lp){
 (void)lp;
 WSExploreLog*b=&wsExploreBook;
 switch(msg){
 case WM_INITDIALOG:{
  RECT r;
  if(!GetWindowRect(b->owner,&r)){wsExploreClose(dlg);return TRUE;}
  RECT bounds={0,0,410,228};
  AdjustWindowRectEx(&bounds,(DWORD)GetWindowLongPtrW(dlg,GWL_STYLE),FALSE,(DWORD)GetWindowLongPtrW(dlg,GWL_EXSTYLE));
  int w=bounds.right-bounds.left,h=bounds.bottom-bounds.top;
  SetWindowPos(dlg,HWND_TOP,r.left+(r.right-r.left-w)/2,r.top+(r.bottom-r.top-h)/2,w,h,0);
  SetWindowTextW(dlg,L"Exploration log");
  wchar_t line[128];
  swprintf(line,128,L"%u.%u%% charted     %u islands discovered",b->tenths/10,b->tenths%10,b->count);
  if(!wsExploreControl(dlg,L"STATIC",line,0,SS_LEFT,16,14,380,23)||
     !wsExploreControl(dlg,L"STATIC",L"Discovered islands",0,SS_LEFT,16,44,378,21)||
     !wsExploreControl(dlg,L"STATIC",L"Chart name (clear to remove)",0,SS_LEFT,16,110,378,21)||
     !wsExploreControl(dlg,L"EDIT",L"",302,WS_BORDER|WS_TABSTOP|ES_AUTOHSCROLL,16,134,378,25)||
     !wsExploreControl(dlg,L"BUTTON",L"Record name",IDOK,WS_TABSTOP|BS_DEFPUSHBUTTON,116,181,146,31)||
     !wsExploreControl(dlg,L"BUTTON",L"Close",IDCANCEL,WS_TABSTOP,276,181,118,31)){
   wsExploreClose(dlg);return TRUE;
  }
  HWND list=wsExploreControl(dlg,L"COMBOBOX",L"",301,WS_TABSTOP|WS_VSCROLL|CBS_DROPDOWNLIST,16,68,378,190);
  if(!list||!SetTimer(dlg,1,400,NULL)){wsExploreClose(dlg);return TRUE;}
  SendDlgItemMessageW(dlg,302,EM_SETLIMITTEXT,WS_EXPLORE_CHARS-1,0);
  for(unsigned i=0;i<b->count;i++){
   unsigned id=b->ids[i];
   swprintf(line,128,L"%ls    (%u, %u)",b->names[id][0]?(wchar_t*)b->names[id]:L"Unnamed island",
            (unsigned)b->x[id],(unsigned)b->z[id]);
   if(SendMessageW(list,CB_ADDSTRING,0,(LPARAM)line)!=(LRESULT)i){wsExploreClose(dlg);return TRUE;}
  }
  if(b->count){
   SendMessageW(list,CB_SETCURSEL,b->focus,0);
   SetDlgItemTextW(dlg,302,(wchar_t*)b->names[b->ids[b->focus]]);
  }else{
   EnableWindow(list,FALSE);EnableWindow(GetDlgItem(dlg,302),FALSE);EnableWindow(GetDlgItem(dlg,IDOK),FALSE);
  }
  return TRUE;}
 case WM_CTLCOLORDLG:case WM_CTLCOLORSTATIC:
  SetBkColor((HDC)wp,RGB(244,228,189));SetTextColor((HDC)wp,RGB(68,44,22));return (INT_PTR)b->paper;
 case WM_TIMER:
  if(!IsWindow(b->owner)||b->epoch!=InterlockedCompareExchange(&wsExploreEpoch,0,0))wsExploreClose(dlg);
  return TRUE;
 case WM_COMMAND:{
  if(LOWORD(wp)==IDCANCEL){wsExploreClose(dlg);return TRUE;}
  LRESULT n=SendDlgItemMessageW(dlg,301,CB_GETCURSEL,0,0);
  if(n<0||(unsigned)n>=b->count)return FALSE;
  unsigned id=b->ids[n];
  if(LOWORD(wp)==301&&HIWORD(wp)==CBN_SELCHANGE){
   SetDlgItemTextW(dlg,302,(wchar_t*)b->names[id]);return TRUE;
  }
  if(LOWORD(wp)==IDOK){
   wchar_t text[WS_EXPLORE_CHARS]={0};
   unsigned len=GetDlgItemTextW(dlg,302,text,WS_EXPLORE_CHARS);
   while(len&&text[len-1]==' ')text[--len]=0;
   unsigned start=0;while(start<len&&text[start]==' ')start++;
   if(len>start&&!wsExploreNameValid((const uint16_t*)text+start,len-start)){
    SetWindowTextW(dlg,L"Use a short name without special controls");return TRUE;
   }
   memset(b->names[id],0,sizeof b->names[id]);
   memcpy(b->names[id],text+start,(len-start)*sizeof(wchar_t));
   b->selected=(int)id;b->ok=1;wsExploreClose(dlg);return TRUE;
  }
  break;}
 case WM_CLOSE:wsExploreClose(dlg);return TRUE;
 case WM_DESTROY:PostQuitMessage(0);return TRUE;
 }
 return FALSE;
}
static DWORD WINAPI wsExploreLogMain(void*module){
 WSExploreLog*b=&wsExploreBook;
 b->font=CreateFontW(-17,0,0,0,FW_NORMAL,0,0,0,DEFAULT_CHARSET,0,0,0,0,L"Georgia");
 b->paper=CreateSolidBrush(RGB(244,228,189));
 struct {DLGTEMPLATE dlg;WORD menu,klass,title;} layout={0};
 layout.dlg.style=WS_POPUP|WS_CAPTION|WS_SYSMENU|DS_MODALFRAME;
 layout.dlg.cx=220;layout.dlg.cy=130;
 if(b->font&&b->paper&&IsWindow(b->owner)){
  HWND dlg=CreateDialogIndirectParamW(b->self,&layout.dlg,b->owner,wsExploreLogProc,0);
  if(dlg&&IsWindow(dlg)){
   ShowWindow(dlg,SW_SHOW);MSG msg;
   while(GetMessageW(&msg,NULL,0,0)>0)if(!IsDialogMessageW(dlg,&msg)){TranslateMessage(&msg);DispatchMessageW(&msg);}
   if(IsWindow(dlg))DestroyWindow(dlg);
  }
 }
 if(b->font)DeleteObject(b->font);
 if(b->paper)DeleteObject(b->paper);
 InterlockedExchange(&wsExploreLogState,b->ok?2:0);
 FreeLibraryAndExitThread((HMODULE)module,0);return 0;
}
static void wsExplorePoll(const WSVisibilityWorld*v){
 static int held;
 int down=wsSoilHeld()&&(GetKeyState('L')&0x8000);
 int open=down&&!held;held=down;
 LONG state=InterlockedCompareExchange(&wsExploreLogState,0,0);
 if(!open&&state!=2)return;
 HWND owner=GetActiveWindow();
 WSVisibilityChartReadView read;
 if(v->marked!=1||v->viewer>=16||!owner||owner!=GetForegroundWindow()||!wsVisibilityChartReadBegin(v,&read))return;
 WSExploreLog*b=&wsExploreBook;WSChartCore*c=&wsChartActive;
 LONG epoch=InterlockedCompareExchange(&wsExploreEpoch,0,0);
 if(state==2){
  if(epoch==b->epoch&&b->ok&&b->selected>=0&&b->selected<WS_EXPLORE_LIMIT){
   if(!c->aliases)c->aliases=calloc(WS_EXPLORE_LIMIT,sizeof(*c->aliases));
   if(c->aliases)memcpy(c->aliases[b->selected],b->names[b->selected],sizeof(*c->aliases));
  }
  InterlockedExchange(&wsExploreLogState,0);
 }else if(!state&&open&&InterlockedCompareExchange(&wsExploreLogState,1,0)==0){
  memset(b,0,sizeof(*b));b->owner=owner;b->epoch=epoch;b->tenths=1000;
  if(!v->map){
   uint32_t known=0;
   for(uint32_t i=0;i<c->tileBytes;i++){
    unsigned n=c->tileBits[i];while(n){n&=n-1;known++;}
   }
   b->tenths=(uint32_t)((uint64_t)known*1000u/c->count);
  }
  unsigned char hover=255;
  unsigned char*frame=(unsigned char*)WS_CERT_MODULE("AnnoFrame.dll");
  unsigned char*root=(unsigned char*)GetWindowLongPtrW(owner,GWLP_USERDATA);
  if(frame&&root&&wsCertPointer(root,0)==frame+0xa1788&&wsCertPointer(root,0x28)==v->world){
   unsigned char*city=wsCertPointer(root,0xc03e8);
   if(city&&wsCertPointer(city,0)==frame+0xa19c0&&wsCertPointer(city,0x18)==v->world)
    wsCertRead(city+8,&hover,1);
  }
  for(unsigned id=0;id<WS_EXPLORE_LIMIT;id++){
   WSVisibilityIsland p;
   if(!wsCertPointer(v->world,0x6640u+8u*id)||!wsVisibilityIslandRead(v,id,&p)||
      !(p.discovered&(1u<<v->viewer)))continue;
   /* Show only a charted coordinate of the island. An editor or stale
    * native discovery flag must never reveal an unseen shoreline. */
   unsigned char row[2048],*heights=wsCertPointer(p.object,0x20);
   if(!heights||p.width>sizeof row)continue;
   int found=0;
   for(unsigned z=p.y;z<p.y+p.height&&!found;z++){
    if(!wsCertRead(heights+(z-p.y)*(p.width+1),row,p.width))break;
    for(unsigned x=p.x;x<p.x+p.width;x++){
     if(row[x-p.x]<48||(!v->map&&!wsAtlasTilePoint(c,(float)x,(float)z)))continue;
     if(id==hover)b->focus=(int)b->count;
     b->ids[b->count++]=(unsigned char)id;b->x[id]=(uint16_t)x;b->z[id]=(uint16_t)z;
     if(c->aliases)memcpy(b->names[id],c->aliases[id],sizeof(*c->aliases));
     found=1;break;
    }
   }
  }
  HANDLE worker=NULL;
  if(GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,(LPCSTR)&wsExploreLogState,&b->self)){
   worker=CreateThread(NULL,0,wsExploreLogMain,b->self,0,NULL);
   if(worker)CloseHandle(worker);else FreeLibrary(b->self);
  }
  if(!worker)InterlockedExchange(&wsExploreLogState,0);
 }
 wsVisibilityChartReadEnd(&read);
}
