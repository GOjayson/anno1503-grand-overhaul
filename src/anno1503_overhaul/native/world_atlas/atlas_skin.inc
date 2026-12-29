/* Original GDI artwork. Reuse the game's dark recesses, weathered stone
 * edges, warm wood and gold accents without redistributing any game bitmap. */
#define WS_INK RGB(18,16,13)
#define WS_IVORY RGB(252,239,210)
#define WS_OCHRE RGB(247,195,100)
static HFONT wsSkinFont(int size,int bold){
 return CreateFontA(-size,0,0,0,bold?FW_BOLD:FW_NORMAL,FALSE,FALSE,FALSE,DEFAULT_CHARSET,
     OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,FF_ROMAN,"Georgia");
}
static void wsSkinFill(HDC dc,RECT r,COLORREF colour){
 SetDCBrushColor(dc,colour);FillRect(dc,&r,(HBRUSH)GetStockObject(DC_BRUSH));
}
static void wsSkinEdge(HDC dc,RECT r,COLORREF light,COLORREF dark){
 RECT t=r;t.bottom=t.top+1;wsSkinFill(dc,t,light);
 t=r;t.right=t.left+1;wsSkinFill(dc,t,light);
 t=r;t.left=t.right-1;wsSkinFill(dc,t,dark);
 t=r;t.top=t.bottom-1;wsSkinFill(dc,t,dark);
}
static uint32_t wsSpeckle(unsigned a,unsigned b){
 uint32_t x=a*73343u+b*91267u+917u;x^=x>>13;x*=0x5bd1e995u;return (x^(x>>15))&255u;
}
static int wsValue(int v){return v<0?0:v>255?255:v;}
static int wsGrain(int x,int y,int w,int h){
 int sx=x/w,sy=y/h,dx=x%w,dy=y%h;
 int top=(int)wsSpeckle(sx,sy)*(w-dx)+(int)wsSpeckle(sx+1,sy)*dx;
 int bottom=(int)wsSpeckle(sx,sy+1)*(w-dx)+(int)wsSpeckle(sx+1,sy+1)*dx;
 return (top*(h-dy)+bottom*dy)/(w*h)-128;
}
static void wsSkinTexture(HDC dc,RECT area,int wood,int brightness){
 int w=area.right-area.left,h=area.bottom-area.top;
 if(w<=0||h<=0||w>4096||h>4096)return;
 uint32_t*pixels=(uint32_t*)malloc((size_t)w*h*4);
 if(!pixels){wsSkinFill(dc,area,RGB(94,59,32));return;}
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  int noise=(int)wsSpeckle(x,y)-128;
  int ripple=wsGrain(x+221,y+80,84,12)/26;
  int v=wood?wsGrain(x,y+12+ripple,36,2)/4+wsGrain(x,y+12+ripple,72,5)/6+noise/10:
     wsGrain(x,y,23,17)/5+wsGrain(x,y,5,4)/5+noise/6;
  v+=brightness;
  if(wood){
   v+=16-33*y/h;
   int edge=y<h/2?y:h-1-y;
   if(edge<2)v+=y<h/2?27:-22;
   int split=wsGrain(x,44,55,1)/40;
   if(y==h/3+split||y==h*3/4+split)v-=22;
   if(y==h/3+split+1)v+=14;
  }
  int red=wood?109+v:101+v,green=wood?65+v*3/4:91+v,blue=wood?32+v/2:75+v;
  pixels[y*w+x]=((unsigned)wsValue(red)<<16)|((unsigned)wsValue(green)<<8)|(unsigned)wsValue(blue);
 }
 BITMAPINFO b={0};b.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);b.bmiHeader.biWidth=w;
 b.bmiHeader.biHeight=-h;b.bmiHeader.biPlanes=1;b.bmiHeader.biBitCount=32;b.bmiHeader.biCompression=BI_RGB;
 SetDIBitsToDevice(dc,area.left,area.top,w,h,0,0,0,h,pixels,&b,DIB_RGB_COLORS);
 free(pixels);
}
static void wsSkinStones(HDC dc,RECT r,int vertical){
 int at=vertical?r.top:r.left,end=vertical?r.bottom:r.right;
 while(at<end){
  int next=at+31+(int)wsSpeckle(at,end)%29;if(next>end||end-next<15)next=end;
  RECT block=r;
  if(vertical){block.top=at;block.bottom=next;}
  else{block.left=at;block.right=next;}
  wsSkinTexture(dc,block,0,(int)wsSpeckle(at,19)%33-12);
  wsSkinEdge(dc,block,RGB(186,159,118),RGB(31,25,20));InflateRect(&block,-1,-1);
  wsSkinEdge(dc,block,RGB(133,117,91),RGB(55,46,34));at=next;
 }
}
static void wsSkinFrame(HDC dc,RECT area,int divider){
 wsSkinFill(dc,area,WS_INK);
 int b=area.bottom/68;if(b<5)b=5;
 RECT t=area;t.bottom=b;wsSkinStones(dc,t,0);
 t=area;t.top=area.bottom-b;wsSkinStones(dc,t,0);
 t=area;t.bottom-=b;t.top+=b;t.right=b;wsSkinStones(dc,t,1);
 t.right=area.right;t.left=t.right-b;wsSkinStones(dc,t,1);
 if(divider){t.left=divider-b/2;t.right=t.left+b;wsSkinStones(dc,t,1);}
 InflateRect(&area,-b,-b);wsSkinEdge(dc,area,RGB(47,32,14),RGB(143,106,65));
}
static LRESULT wsSkinHit(HWND w,LPARAM lp){
 LRESULT hit=DefWindowProcA(w,WM_NCHITTEST,0,lp);
 POINT pt={(short)LOWORD(lp),(short)HIWORD(lp)};ScreenToClient(w,&pt);
 HWND child=ChildWindowFromPointEx(w,pt,CWP_SKIPINVISIBLE);
 if(child&&child!=w&&GetDlgCtrlID(child)!=ID_TITLE)return hit;
 return hit==HTCLIENT&&pt.y<48?HTCAPTION:hit;
}
static LRESULT wsSkinColour(UINT msg,HDC dc,HWND child,int error){
 int id=GetDlgCtrlID(child);
 COLORREF paper=msg==WM_CTLCOLOREDIT||msg==WM_CTLCOLORLISTBOX?RGB(53,42,29):WS_INK;
 if(id&&id==error)paper=RGB(113,37,22);
 COLORREF ink=(id==ID_GRID_TOTAL||id==ID_STATUS||id==ID_START_HINT||
     (id>=ID_RESULT&&id<ID_RESULT+6))?WS_OCHRE:WS_IVORY;
 if(!IsWindowEnabled(child))ink=RGB(158,147,126);
 SetBkColor(dc,paper);SetTextColor(dc,ink);SetDCBrushColor(dc,paper);
 return (LRESULT)GetStockObject(DC_BRUSH);
}
static void wsSkinRivet(HDC dc,int x,int y){
 RECT rivet={x-2,y-2,x+3,y+3};wsSkinFill(dc,rivet,RGB(56,34,10));
 InflateRect(&rivet,-1,-1);wsSkinFill(dc,rivet,RGB(167,125,62));
 SetPixelV(dc,x-1,y-1,RGB(253,223,135));
}
static void wsSkinFace(HWND w,HDC dc,RECT r){
 int id=GetDlgCtrlID(w),enabled=IsWindowEnabled(w);
 char kind[24],text[512]={0};GetClassNameA(w,kind,sizeof kind);GetWindowTextA(w,text,sizeof text);
 int combo=!_stricmp(kind,"COMBOBOX"),button=!_stricmp(kind,"BUTTON");
 int check=button&&(GetWindowLongPtrA(w,GWL_STYLE)&BS_TYPEMASK)==BS_AUTOCHECKBOX;
 int hot=GetPropA(w,"ws.hover")!=NULL,active=GetPropA(w,"ws.active")!=NULL;
 int down=button&&(SendMessageA(w,BM_GETSTATE,0,0)&BST_PUSHED);
 int focus=GetFocus()==w;
 HGDIOBJ font=SelectObject(dc,(HFONT)SendMessageA(w,WM_GETFONT,0,0));
 SetBkMode(dc,TRANSPARENT);
 int h=r.bottom,width=r.right;
 RECT label=r;
 UINT flags=DT_CENTER|DT_SINGLELINE|DT_VCENTER|DT_NOPREFIX|DT_END_ELLIPSIS;
 wsSkinFill(dc,r,WS_INK);
 if(check||combo){
  flags=DT_LEFT|DT_SINGLELINE|DT_VCENTER|DT_NOPREFIX|DT_END_ELLIPSIS;
  if(combo){
   wsSkinFill(dc,r,enabled?RGB(51,39,26):RGB(33,30,26));
   wsSkinEdge(dc,r,(hot||focus)&&enabled?WS_OCHRE:RGB(149,113,69),RGB(117,87,46));
   label.left=8;label.right-=h+1;
   int x=width-h/2-2,y=h/2+2;
   for(int a=0;a<6;a++){RECT row={x-a,y-a,x+a+1,y-a+1};wsSkinFill(dc,row,enabled?WS_OCHRE:RGB(125,112,86));}
  }else{
   int edge=h>22?18:h-4;RECT box={2,(h-edge)/2,edge+2,(h+edge)/2};
   wsSkinFill(dc,box,RGB(57,42,26));wsSkinEdge(dc,box,hot?WS_OCHRE:RGB(196,156,97),RGB(104,75,38));
   if(SendMessageA(w,BM_GETCHECK,0,0)==BST_CHECKED){
    HPEN pen=CreatePen(PS_SOLID,2,enabled?WS_OCHRE:RGB(153,137,104));
    HGDIOBJ orig=SelectObject(dc,pen);
    MoveToEx(dc,5,h/2,NULL);LineTo(dc,2+edge/3,box.bottom-4);LineTo(dc,box.right-3,box.top+3);
    SelectObject(dc,orig);DeleteObject(pen);
   }
   label.left=edge+10;
  }
 }else{
  int rim=(active||hot||focus||id==ID_START)&&enabled;
  InflateRect(&r,-1,-1);
  wsSkinTexture(dc,r,1,!enabled?-47:down?-20:active?42:hot?30:id==ID_START?19:0);
  wsSkinEdge(dc,r,rim?RGB(255,221,135):RGB(196,154,91),rim?RGB(183,125,48):RGB(61,38,20));
  InflateRect(&r,-1,-1);wsSkinEdge(dc,r,RGB(151,99,47),RGB(72,40,18));
  if(width>108){wsSkinRivet(dc,8,h/2);wsSkinRivet(dc,width-9,h/2);}
  if(down)OffsetRect(&label,1,1);
  OffsetRect(&label,1,1);SetTextColor(dc,RGB(24,12,4));DrawTextA(dc,text,-1,&label,flags);OffsetRect(&label,-1,-1);
 }
 SetTextColor(dc,!enabled?RGB(166,151,127):hot||active?RGB(255,225,129):WS_IVORY);
 DrawTextA(dc,text,-1,&label,flags);
 if(focus){RECT f={3,3,width-3,h-3};DrawFocusRect(dc,&f);}
 SelectObject(dc,font);
}
static LRESULT CALLBACK wsSkinProc(HWND w,UINT msg,WPARAM wp,LPARAM lp){
 WNDPROC base=(WNDPROC)GetPropA(w,"ws.proc");
 if(!base)return DefWindowProcA(w,msg,wp,lp);
 if(msg==WM_PAINT||msg==WM_PRINTCLIENT){
  PAINTSTRUCT ps;HDC dc=msg==WM_PAINT?BeginPaint(w,&ps):(HDC)wp;
  RECT r;GetClientRect(w,&r);HDC mem=CreateCompatibleDC(dc);
  HBITMAP image=mem?CreateCompatibleBitmap(dc,r.right,r.bottom):NULL;
  if(image){
   HGDIOBJ original=SelectObject(mem,image);wsSkinFace(w,mem,r);
   BitBlt(dc,0,0,r.right,r.bottom,mem,0,0,SRCCOPY);
   SelectObject(mem,original);DeleteObject(image);
  }else wsSkinFace(w,dc,r);
  if(mem)DeleteDC(mem);
  if(msg==WM_PAINT)EndPaint(w,&ps);return 0;
 }
 if(msg==WM_ERASEBKGND)return 1;
 if(msg==WM_NCDESTROY){
  RemovePropA(w,"ws.proc");RemovePropA(w,"ws.hover");RemovePropA(w,"ws.active");
  SetWindowLongPtrA(w,GWLP_WNDPROC,(LONG_PTR)base);
  return CallWindowProcA(base,w,msg,wp,lp);
 }
 if(msg==WM_MOUSEMOVE&&!GetPropA(w,"ws.hover")){
  TRACKMOUSEEVENT track={sizeof track,TME_LEAVE,w,0};
  if(TrackMouseEvent(&track))SetPropA(w,"ws.hover",(HANDLE)(UINT_PTR)1);
  InvalidateRect(w,NULL,FALSE);
 }
 if(msg==WM_MOUSELEAVE){RemovePropA(w,"ws.hover");InvalidateRect(w,NULL,FALSE);}
 LRESULT out=CallWindowProcA(base,w,msg,wp,lp);
 if(msg==WM_ENABLE||msg==WM_SETFOCUS||msg==WM_KILLFOCUS||msg==BM_SETCHECK||
    msg==BM_SETSTATE||msg==CB_SETCURSEL||msg==WM_SETTEXT||msg==WM_KEYUP||msg==WM_LBUTTONUP||
    msg==WM_LBUTTONDOWN||msg==WM_CAPTURECHANGED){
  if(IsWindow(w))InvalidateRect(w,NULL,FALSE);
 }
 return out;
}
static void wsSkinControl(HWND w){
 char kind[24];GetClassNameA(w,kind,sizeof kind);
 if(_stricmp(kind,"BUTTON")&&_stricmp(kind,"COMBOBOX")&&GetDlgCtrlID(w)!=ID_TITLE)return;
 WNDPROC base=(WNDPROC)GetWindowLongPtrA(w,GWLP_WNDPROC);
 if(base&&SetPropA(w,"ws.proc",(HANDLE)base)&&!SetWindowLongPtrA(w,GWLP_WNDPROC,(LONG_PTR)wsSkinProc))
  RemovePropA(w,"ws.proc");
}
