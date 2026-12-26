/* A forecast changes the simulation time equally for every player. The
 * notification is local, never part of that decision. A short-lived worker
 * owns the window and receives only a bit mask, no world objects. */
#ifndef WS_D4_TEST
static volatile LONG wsD4Showing,wsD4Names;
static LRESULT CALLBACK wsD4Paint(HWND hwnd,UINT msg,WPARAM wp,LPARAM lp){
 if(msg==WM_NCHITTEST)return HTTRANSPARENT;
 if(msg==WM_MOUSEACTIVATE)return MA_NOACTIVATE;
 if(msg!=WM_PAINT)return DefWindowProcW(hwnd,msg,wp,lp);
 PAINTSTRUCT paint;RECT rect;HDC dc=BeginPaint(hwnd,&paint);GetClientRect(hwnd,&rect);
 HBRUSH brush=GetStockObject(DC_BRUSH);
 SetDCBrushColor(dc,RGB(34,40,44));FillRect(dc,&rect,brush);
 SetDCBrushColor(dc,RGB(218,175,89));FrameRect(dc,&rect,brush);
 SetBkMode(dc,TRANSPARENT);SetTextColor(dc,RGB(255,235,185));
 HFONT font=CreateFontW(-20,0,0,0,FW_SEMIBOLD,0,0,0,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,
    CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,L"Georgia");
 HGDIOBJ old=font?SelectObject(dc,font):NULL;
 static const char*names[]={"Fire","Plague","Eruption","Earthquake","Drought"};
 LONG bits=InterlockedCompareExchange(&wsD4Names,0,0);
 char line[128]="Disaster forecast (30 game seconds)";
 for(int i=0;i<5;i++)if(bits&(1L<<i)){
  size_t end=strlen(line);
  snprintf(line+end,sizeof line-end,"   %s",names[i]);
 }
 DrawTextA(dc,line,-1,&rect,DT_CENTER|DT_VCENTER|DT_SINGLELINE|DT_NOPREFIX|DT_END_ELLIPSIS);
 if(font){SelectObject(dc,old);DeleteObject(font);}
 EndPaint(hwnd,&paint);return 0;
}
static DWORD WINAPI wsD4Show(void*self){
 HWND owner=GetForegroundWindow();DWORD pid=0;RECT rc;POINT at={0};
 WNDCLASSW cls={0};
 cls.hInstance=(HMODULE)self;cls.lpfnWndProc=wsD4Paint;cls.lpszClassName=L"Anno1503.WorldSettings.Forecast.4";
 if(owner&&GetWindowThreadProcessId(owner,&pid)&&pid==GetCurrentProcessId()&&
    GetClientRect(owner,&rc)&&rc.right>=340&&rc.bottom>=230&&ClientToScreen(owner,&at)&&RegisterClassW(&cls)){
  int width=rc.right<760?rc.right-20:730;
  HWND w=CreateWindowExW(WS_EX_TRANSPARENT|WS_EX_LAYERED|WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW,
    cls.lpszClassName,L"",WS_POPUP,at.x+(rc.right-width)/2,at.y+rc.bottom/4,width,44,owner,NULL,cls.hInstance,NULL);
  if(w&&SetLayeredWindowAttributes(w,0,243,LWA_ALPHA)&&GetForegroundWindow()==owner){
   ShowWindow(w,SW_SHOWNOACTIVATE);
   DWORD start=GetTickCount();LONG prior=0;
   while(GetTickCount()-start<5500&&GetForegroundWindow()==owner&&IsWindow(w)){
    MSG msg;while(PeekMessageW(&msg,w,0,0,PM_REMOVE))DispatchMessageW(&msg);
    LONG next=InterlockedCompareExchange(&wsD4Names,0,0);
    if(prior!=next){prior=next;InvalidateRect(w,NULL,0);}
    Sleep(80);
   }
  }
  if(w&&IsWindow(w))DestroyWindow(w);
  UnregisterClassW(cls.lpszClassName,cls.hInstance);
 }
 InterlockedExchange(&wsD4Names,0);InterlockedExchange(&wsD4Showing,0);
 FreeLibraryAndExitThread((HMODULE)self,0);return 0;
}
static void wsD4Warn(uint32_t type){
 HMODULE self=NULL;
 InterlockedOr(&wsD4Names,1L<<type);
 if(InterlockedCompareExchange(&wsD4Showing,1,0))return;
 if(GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,(LPCSTR)&wsD4Showing,&self)){
  HANDLE thread=CreateThread(NULL,0,wsD4Show,self,0,NULL);
  if(thread){CloseHandle(thread);return;}
  FreeLibrary(self);
 }
 InterlockedExchange(&wsD4Names,0);InterlockedExchange(&wsD4Showing,0);
}
#endif
