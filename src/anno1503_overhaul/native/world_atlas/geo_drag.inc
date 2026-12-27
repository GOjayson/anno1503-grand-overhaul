/* Capture is shared with Atlas panning. A drag on water still pans. */
static void wsGeoBeginDrag(DialogState*d,HWND w,LPARAM lp){
 if(d->page!=4||SendDlgItemMessageA(d->window,ID_GEO_MOVE,BM_GETCHECK,0,0)!=BST_CHECKED)return;
 int last=d->inspectedIsland;d->inspectedIsland=-1;
 wsMenuPreviewClick(d,w,lp);
 if(d->inspectedIsland<0){d->inspectedIsland=last;return;}
 d->geoMoving=1;d->geoDX=d->geoDY=0;
}
static void wsGeoDrag(DialogState*d,HWND w,UINT msg,int dx,int dy){
 RECT area;
 if(!GetClientRect(w,&area)){wsAtlasStopDrag(d);return;}
 RECT map=wsAtlasProjection(d,&area);
 int side=map.right-map.left,extent=d->previewSettings.worldSize;
 if(side<1||extent<1){wsAtlasStopDrag(d);return;}
 int x=MulDiv(dx,extent,8*side)*8,y=MulDiv(dy,extent,8*side)*8;
 d->geoDX=MulDiv(x,side,extent);d->geoDY=MulDiv(y,side,extent);
 if(msg==WM_LBUTTONUP){
  int moved=d->atlasDrag==2&&(x||y);
  wsAtlasStopDrag(d);
  if(moved)wsGeoEdit(d,ID_GEO_MOVE,x,y);
 }
 InvalidateRect(w,NULL,FALSE);
}
static void wsGeoDrawLocks(DialogState*d,HDC dc,const RECT*map){
 if(!wsGeoVisible(d))return;
 int extent=d->previewSettings.worldSize,side=map->right-map->left;
 HBRUSH gold=CreateSolidBrush(RGB(245,198,92));
 for(uint32_t j=0;j<d->previewCount;j++)if(wsGeoLocked(&d->geoPins[j])){
  const WSPlanIsland*p=&d->previewIslands[j];
  RECT box={map->left+MulDiv(p->x,side,extent),map->top+MulDiv(p->y,side,extent),
   map->left+MulDiv(p->x+p->width,side,extent),map->top+MulDiv(p->y+p->height,side,extent)};
  FrameRect(dc,&box,gold);
 }
 DeleteObject(gold);
}
