/* Choose blind generation before creating a preview window. The Original
 * game result goes straight back to Anno's endless-game selection. */
typedef struct WSAtlasChoice {int result,done;HFONT font,heading;} WSAtlasChoice;
static LRESULT CALLBACK wsAtlasChooseProc(HWND w,UINT msg,WPARAM wp,LPARAM lp){
 WSAtlasChoice*d=(WSAtlasChoice*)GetWindowLongPtrA(w,GWLP_USERDATA);
 if(msg==WM_NCCREATE){
  d=(WSAtlasChoice*)((CREATESTRUCTA*)lp)->lpCreateParams;
  SetWindowLongPtrA(w,GWLP_USERDATA,(LONG_PTR)d);
 }
 if(!d)return DefWindowProcA(w,msg,wp,lp);
 switch(msg){
 case WM_CREATE:{
  const struct {int id,x,y,width,h;const char*text;} items[]={
   {ID_TITLE,28,21,540,42,"New endless game"},
   {501,28,87,195,40,"Original game"},{0,244,87,321,58,"Use Anno's original world generator. All World Settings choices are ignored."},
   {502,28,159,195,40,"Custom world"},{0,244,159,321,58,"Choose your islands and starting rules. Inspect the map before setting sail."},
   {503,28,231,195,40,"Terra Incognita"},{0,244,231,321,58,"Custom world with a covered chart from the start. Discover land and sea as you sail."},
   {504,196,303,204,36,"Back"}
  };
  for(unsigned i=0;i<sizeof items/sizeof *items;i++){
   int id=items[i].id,button=id>=501;
   HWND child=CreateWindowExA(0,button?"BUTTON":"STATIC",items[i].text,
       WS_CHILD|WS_VISIBLE|(button?WS_TABSTOP|BS_PUSHBUTTON:id?SS_CENTER:0),
       items[i].x,items[i].y,items[i].width,items[i].h,w,(HMENU)(INT_PTR)id,dllInstance,NULL);
   if(!child)return -1;
   SendMessageA(child,WM_SETFONT,(WPARAM)(id==ID_TITLE?d->heading:d->font),TRUE);
   wsSkinControl(child);
  }
  return 0;
 }
 case WM_PAINT:{
  PAINTSTRUCT ps;HDC dc=BeginPaint(w,&ps);RECT r;
  GetClientRect(w,&r);wsSkinFrame(dc,r,0);EndPaint(w,&ps);return 0;
 }
 case WM_ERASEBKGND:return 1;
 case WM_CTLCOLORSTATIC:case WM_CTLCOLORBTN:return wsSkinColour(msg,(HDC)wp,(HWND)lp,0);
 case WM_NCHITTEST:return wsSkinHit(w,lp);
 case WM_COMMAND:{
  int id=LOWORD(wp);
  if(id==IDCANCEL||id==504)id=500;
  if(id>=500&&id<=503){d->result=id-500;DestroyWindow(w);return 0;}
  break;
 }
 case WM_CLOSE:DestroyWindow(w);return 0;
 case WM_DESTROY:d->done=1;return 0;
 }
 return DefWindowProcA(w,msg,wp,lp);
}
static int wsAtlasChoose(HWND owner){
 WNDCLASSEXA cls={0};cls.cbSize=sizeof cls;cls.lpfnWndProc=wsAtlasChooseProc;
 cls.hInstance=dllInstance;cls.hCursor=LoadCursorA(NULL,IDC_ARROW);cls.lpszClassName="Anno1503AtlasChoice";
 if(!RegisterClassExA(&cls)&&GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)return 0;
 RECT work={0};if(!SystemParametersInfoA(SPI_GETWORKAREA,0,&work,0))return 0;
 int x=work.left+(work.right-work.left-596)/2,y=work.top+(work.bottom-work.top-360)/2;
 WSAtlasChoice d={0};d.font=wsSkinFont(17,0);d.heading=wsSkinFont(25,1);
 HWND w=CreateWindowExA(WS_EX_CONTROLPARENT,cls.lpszClassName,"Anno 1503 - New endless game",
   WS_POPUP|WS_CLIPCHILDREN,x,y,596,360,owner,NULL,dllInstance,&d);
 if(w){
  BOOL enabled=owner&&IsWindowEnabled(owner);if(enabled)EnableWindow(owner,FALSE);
  ShowWindow(w,SW_SHOW);SetFocus(GetDlgItem(w,502));UpdateWindow(w);
  MSG m;int run=1;
  while(!d.done&&(run=GetMessageA(&m,NULL,0,0))>0)
   if(!IsDialogMessageA(w,&m)){TranslateMessage(&m);DispatchMessageA(&m);}
  if(run==0)PostQuitMessage((int)m.wParam);
  if(IsWindow(w))DestroyWindow(w);
  if(enabled){EnableWindow(owner,TRUE);SetActiveWindow(owner);}
 }
 if(d.font)DeleteObject(d.font);if(d.heading)DeleteObject(d.heading);
 return d.result;
}
#define WS_MENU_GENERATION_CHOOSER(owner) wsAtlasChoose(owner)
