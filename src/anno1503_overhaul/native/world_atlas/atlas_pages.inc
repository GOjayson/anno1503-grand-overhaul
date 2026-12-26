/* Simple and Advanced share every field. Move the same HWNDs to the
 * overview, so switching pages can never introduce a second set of values. */
static const struct {int id;const char*label;} wsOverviewFields[]={
 {ID_WORLD_SIZE,"World size"},{ID_COUNT,"Island count"},
 {ID_SIZE,"Island size"},{ID_LAYOUT_STYLE,"Layout"},
 {ID_DIFFICULTY,"Game difficulty"},{ID_AI,"AI opponents"},
 {ID_MONEY,"Starting money"},{ID_FLEET,"Starting fleet"},
 {ID_MAP_VISIBILITY,"Map visibility"},{ID_ENEMY_VISIBILITY,"Enemy activity"},
 {ID_DISASTERS,NULL},{ID_ISLAND_ROTATION,NULL}
};
static void wsAtlasOverview(DialogState*d){
 d->creatingPage=8;
 label(d,"A new endless game",24,112,620,26);
 for(int j=0;j<10;j++)
  label(d,wsOverviewFields[j].label,24+(j%2)*324,155+(j/2)*68,296,22);
 label(d,"Choose Unexplored for a hidden chart. With strict sight, explored land and sea turn grey when your ships, towns and troops leave.",24,551,620,56);
 label(d,"Advanced opens the island table, resources, cultures, cargo and disasters. Switching modes keeps all your choices.",24,614,620,57);
 d->creatingPage=-1;
 for(uint32_t i=0;i<d->pageControlCount;i++){
  HWND field=d->pageControls[i];RECT*position=&d->original[i];
  GetWindowRect(field,position);MapWindowPoints(HWND_DESKTOP,d->window,(POINT*)position,2);
  for(unsigned j=0;j<sizeof wsOverviewFields/sizeof *wsOverviewFields;j++)
   if(GetDlgCtrlID(field)==wsOverviewFields[j].id)d->simple[i]=(int)j+1;
 }
}
static void wsMenuPage(DialogState*d,int page){
 if(page<0||page>8)return;
 if(!d->advanced&&page!=3&&page!=4&&page!=8)page=8;
 if(d->advanced&&page==8)page=0;
 d->page=page;
 BOOL visible=IsWindowVisible(d->window);
 if(visible)SendMessageA(d->window,WM_SETREDRAW,FALSE,0);
 for(uint32_t i=0;i<d->pageControlCount;i++){
  HWND c=d->pageControls[i];int simple=d->simple[i];
  int show=d->controlPages[i]==page||(page==8&&simple);
  if(show&&simple){
   int j=simple-1;RECT r=d->original[i];
   int x=page==8?scaled(d,24+324*(j%2)):r.left;
   int y=page==8?scaled(d,178+68*(j/2)-(j>=10?14:0)):r.top;
   int width=page==8?scaled(d,296):r.right-r.left;
   int height=r.bottom-r.top;
   char cls[32];GetClassNameA(c,cls,sizeof cls);
   if(!_stricmp(cls,"COMBOBOX"))height=scaled(d,220);
   SetWindowPos(c,NULL,x,y,width,height,SWP_NOZORDER|SWP_NOACTIVATE);
  }
  ShowWindow(c,show?SW_SHOWNA:SW_HIDE);
 }
 HWND home=GetDlgItem(d->window,ID_OVERVIEW);
 ShowWindow(home,d->advanced?SW_HIDE:SW_SHOWNA);
 for(int i=0;i<8;i++){
  HWND tab=GetDlgItem(d->window,ID_TAB_WORLD+i);
  int quick=i==3||i==4;
  if(quick)SetWindowPos(tab,NULL,scaled(d,d->advanced?24+i*79:24+210*(i==3?1:2)),scaled(d,62),
                        scaled(d,d->advanced?75:200),scaled(d,32),SWP_NOZORDER|SWP_NOACTIVATE);
  ShowWindow(tab,d->advanced||quick?SW_SHOWNA:SW_HIDE);
  if(i==page)SetPropA(tab,"ws.active",(HANDLE)(UINT_PTR)1);else RemovePropA(tab,"ws.active");
 }
 if(page==8)SetPropA(home,"ws.active",(HANDLE)(UINT_PTR)1);else RemovePropA(home,"ws.active");
 SetDlgItemTextA(d->window,ID_MODE,d->advanced?"Simple mode":"Advanced mode");
 if(visible)SendMessageA(d->window,WM_SETREDRAW,TRUE,0);
 RedrawWindow(d->window,NULL,NULL,RDW_INVALIDATE|RDW_ALLCHILDREN|RDW_ERASE);
}
static void wsAtlasVisibility(DialogState*d){
 int revealed=!wsMenuMapConcealed(d);
 EnableWindow(GetDlgItem(d->window,ID_OVERLAY),revealed);
 for(int id=ID_ZOOM_IN;id<=ID_ZOOM_FIT;id++)EnableWindow(GetDlgItem(d->window,id),revealed);
 if(!revealed)SendDlgItemMessageA(d->window,ID_OVERLAY,CB_SETCURSEL,0,0);
}
static int wsAtlasAction(DialogState*d,int id,int notice){
 if(d->creating)return 0;
 if(id==ID_OVERLAY&&notice==CBN_SELCHANGE){wsAtlasCommand(d,id);return 1;}
 if(notice!=BN_CLICKED)return 0;
 if(id==ID_MODE){d->advanced=!d->advanced;wsMenuPage(d,d->advanced?0:8);return 1;}
 if(id==ID_OVERVIEW){wsMenuPage(d,8);return 1;}
 if(id>=ID_COPY_WORLD&&id<=ID_HISTORY_NEXT){wsJournalCommand(d,id);return 1;}
 if(id>=ID_ZOOM_IN&&id<=ID_ZOOM_FIT){wsAtlasCommand(d,id);return 1;}
 return wsGridAction(d,id);
}
