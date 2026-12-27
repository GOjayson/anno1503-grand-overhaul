/* Only pass a placement and the owner HWND to the HUD worker. It never
 * touches engine memory. The renderer never waits on the window thread. */
typedef struct WSSoilNotice {HWND owner;WSSoilRow row;DWORD tick;} WSSoilNotice;
static SRWLOCK wsSoilLock=SRWLOCK_INIT;
static WSSoilNotice wsSoilNotice;
static LONG volatile wsSoilRunning;

static int wsSoilPaint(HWND w,const WSSoilRow*r,const uint32_t art[3][900],POINT at,int scale){
 int side=MulDiv(r->side,scale,r->bottom),stride=MulDiv(r->stride,scale,r->bottom);
 if(side<8||side>256||stride<side||stride>2*side)return 0;
 SIZE size={2*stride+side,side};
 BITMAPINFO info={0};
 info.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
 info.bmiHeader.biWidth=size.cx;info.bmiHeader.biHeight=-side;
 info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32;info.bmiHeader.biCompression=BI_RGB;
 HDC dc=CreateCompatibleDC(NULL);if(!dc)return 0;
 void*bits=NULL;
 HBITMAP image=CreateDIBSection(dc,&info,DIB_RGB_COLORS,&bits,NULL,0);
 HGDIOBJ old=image?SelectObject(dc,image):NULL;
 int ok=0;
 if(bits&&old&&old!=HGDI_ERROR){
  uint32_t*dst=bits;
  memset(dst,0,(size_t)size.cx*side*sizeof(*dst));
  for(int j=0;j<side;j++)for(int k=0;k<3;k++)for(int i=0;i<side;i++)
   dst[j*size.cx+k*stride+i]=wsSoilPixel(art,40*k+(2*i+1)*15/side,(2*j+1)*15/side);
  BLENDFUNCTION blend={AC_SRC_OVER,0,255,AC_SRC_ALPHA};
  POINT origin={0,0};
  ok=UpdateLayeredWindow(w,NULL,&at,&size,dc,&origin,0,&blend,ULW_ALPHA);
  SelectObject(dc,old);
 }
 DeleteDC(dc);
 if(image)DeleteObject(image);
 return ok;
}

static DWORD WINAPI wsSoilPresent(void*module){
 HWND window=NULL,owner=NULL;
 static uint32_t art[3][900];
 static int ready;
 if(!ready)ready=wsSoilArt(art)?1:-1;
 DWORD start=GetTickCount(),last=start;
 POINT previous={0,0};int previousHeight=0;WSSoilRow prior={0};
 while(ready>0){
  MSG msg;
  while(PeekMessageW(&msg,NULL,0,0,PM_REMOVE)){
   if(msg.message==WM_QUIT)goto done;
   DispatchMessageW(&msg);
  }
  AcquireSRWLockShared(&wsSoilLock);
  WSSoilNotice n=wsSoilNotice;
  ReleaseSRWLockShared(&wsSoilLock);
  DWORD now=GetTickCount(),pid=0;
  RECT rect;
  POINT at={0,0};
  if(n.owner&&now-n.tick<500&&GetForegroundWindow()==n.owner&&!IsIconic(n.owner)&&
     GetWindowThreadProcessId(n.owner,&pid)&&pid==GetCurrentProcessId()&&
     GetClientRect(n.owner,&rect)&&ClientToScreen(n.owner,&at)&&rect.bottom>=240&&rect.bottom<=16384&&
     rect.right>=MulDiv(n.row.right,rect.bottom,n.row.bottom)){
   if(!window||!IsWindow(window)||owner!=n.owner){
    if(window&&IsWindow(window))DestroyWindow(window);
    owner=n.owner;
    window=CreateWindowExW(WS_EX_LAYERED|WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW,
        L"STATIC",L"",WS_POPUP,0,0,0,0,owner,NULL,NULL,NULL);
    if(!window)break;
    previousHeight=0;
   }
   at.x+=MulDiv(n.row.x,rect.bottom,n.row.bottom);
   at.y+=MulDiv(n.row.y,rect.bottom,n.row.bottom);
   if(at.x!=previous.x||at.y!=previous.y||previousHeight!=rect.bottom||memcmp(&prior,&n.row,sizeof prior)){
    if(!wsSoilPaint(window,&n.row,art,at,rect.bottom))break;
    previous=at;prior=n.row;previousHeight=rect.bottom;
   }
   if(!IsWindowVisible(window)&&GetForegroundWindow()==owner)ShowWindow(window,SW_SHOWNOACTIVATE);
   last=now;
  }else{
   if(window&&IsWindowVisible(window))ShowWindow(window,SW_HIDE);
   if(now-last>2000)break;
  }
  MsgWaitForMultipleObjects(0,NULL,FALSE,32,QS_ALLINPUT);
 }
done:
 if(window&&IsWindow(window))DestroyWindow(window);
 InterlockedExchange(&wsSoilRunning,ready<0?-1:0);
 FreeLibraryAndExitThread((HMODULE)module,0);
 return 0;
}
static void wsSoilStatus(const WSVisibilityWorld*v,void*context){
 WSSoilNotice n={0};
 HWND owner=GetActiveWindow();
 if(owner&&v->marked==1&&wsSoilPlacement(v,context,(void*)GetWindowLongPtrW(owner,GWLP_USERDATA),
       (unsigned char*)WS_CERT_MODULE("AnnoFrame.dll"),&n.row))n.owner=owner;
 if(!n.owner&&!wsSoilRunning)return;
 n.tick=GetTickCount();
 if(!TryAcquireSRWLockExclusive(&wsSoilLock))return;
 wsSoilNotice=n;
 ReleaseSRWLockExclusive(&wsSoilLock);
 if(n.owner&&InterlockedCompareExchange(&wsSoilRunning,1,0)==0){
  HMODULE self=NULL;
  if(GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,(LPCSTR)&wsSoilRunning,&self)){
   HANDLE thread=CreateThread(NULL,0,wsSoilPresent,self,0,NULL);
   if(thread){CloseHandle(thread);return;}
   FreeLibrary(self);
  }
  InterlockedExchange(&wsSoilRunning,0);
 }
}
