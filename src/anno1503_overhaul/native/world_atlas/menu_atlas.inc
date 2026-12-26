/* Preview coordinates are editor-local. The generator and the staged map use
 * their original tile coordinates even while the player is zooming. */
enum { WS_ATLAS_MAX_ZOOM = 3 };
static int wsAtlasClamp(int n,int maxValue){
 return n<0?0:n>maxValue?maxValue:n;
}
static RECT wsAtlasProjection(DialogState*d,const RECT*client){
 int width=client->right-client->left,height=client->bottom-client->top;
 int base=width<height?width:height;
 int size=base << (d->previewValid ? d->atlasLevel : 0);
 int left=client->left+(width>size?(width-size)/2:-wsAtlasClamp(d->atlasX,size-width));
 int top=client->top+(height>size?(height-size)/2:-wsAtlasClamp(d->atlasY,size-height));
 RECT map={left,top,left+size,top+size};
 return map;
}
static void wsAtlasZoom(DialogState*d,const RECT*client,int level,int x,int y){
 RECT map=wsAtlasProjection(d,client);
 int old=map.right-map.left;
 if(old<=0)return;
 d->atlasLevel=wsAtlasClamp(level,WS_ATLAS_MAX_ZOOM);
 int width=client->right-client->left,height=client->bottom-client->top;
 int side=(width<height?width:height)<<d->atlasLevel;
 /* Keep the same point under the cursor until the map meets an edge. */
 d->atlasX=wsAtlasClamp(MulDiv(x-map.left,side,old)-(x-client->left),side>width?side-width:0);
 d->atlasY=wsAtlasClamp(MulDiv(y-map.top,side,old)-(y-client->top),side>height?side-height:0);
 InvalidateRect(d->preview,NULL,FALSE);
}

/* WSTemplate ordering is pinned at build time. Landscape records distinguish
 * real rivers from the surf effects also stored under FLUESSE. */
enum { WS_RIVER=1, WS_VOLCANO=2, WS_WHALES=4, WS_FERTILE=8, WS_LEVEL=16, WS_COAST=32 };
static const unsigned char wsAtlasLandmarks[] = { /* reviewed catalogue flags */ };
_Static_assert(sizeof(wsAtlasLandmarks)==WS_PREVIEW_COAST_COUNT,"Atlas catalogue mismatch");
typedef struct WSAtlasLayer {
 const char*name;
 uint32_t crops,minerals,landmark;
 int faction;
} WSAtlasLayer;
enum { WS_NATIVE=3, WS_COASTAL_START=4 };
static const WSAtlasLayer wsAtlasLayers[]={
 {"All climates",0,0,0,0},
 {"Iron",0,1,0,0},{"Salt",0,4,0,0},{"Iron + Salt",0,5,0,0},
 {"Marble",0,32,0,0},{"Gold",0,2,0,0},{"Gems",0,8,0,0},
 {"Whales",0,0,WS_WHALES,0},
 {"Grain",1,0,0,0},{"Potatoes",4096,0,0,0},{"Flax",8,0,0,0},
 {"Cotton",32,0,0,0},{"Grapes",64,0,0,0},{"Spices",4,0,0,0},
 {"Sugar cane",16,0,0,0},{"Hops",256,0,0,0},{"Cocoa",128,0,0,0},
 {"Silk",512,0,0,0},{"Indigo",1024,0,0,0},{"Herbs",2048,0,0,0},
 {"Tobacco",2,0,0,0},
 {"Rivers",0,0,WS_RIVER,0},{"Volcanoes",0,0,WS_VOLCANO,0},
 {"5,000+ fertile tiles",0,0,WS_FERTILE,0},
 {"10,000+ level tiles",0,0,WS_LEVEL,0},
 {"Potential harbours",0,0,WS_COAST,0},
 {"Safe fleet starts",0,0,0,WS_COASTAL_START},
 {"Native settlements",0,0,0,WS_NATIVE},
 {"Pirates",0,0,0,1},{"Venetians",0,0,0,2}
};
#define WS_ATLAS_LAYERS (sizeof(wsAtlasLayers)/sizeof(wsAtlasLayers[0]))
static void wsAtlasFillOverlay(HWND combo){
 for(size_t i=0;i<WS_ATLAS_LAYERS;i++)
  SendMessageA(combo,CB_ADDSTRING,0,(LPARAM)wsAtlasLayers[i].name);
 SendMessageA(combo,CB_SETCURSEL,0,0);
}
static int wsAtlasMatch(const WSAtlasLayer*layer,const WSPlanIsland*p){
 if(p->templateIndex>=WS_PREVIEW_COAST_COUNT)return 0;
 if(layer->faction==WS_NATIVE)return p->cultures!=0;
 if(layer->faction==WS_COASTAL_START)return WorldSettingsStartingIslandEligible(p->id);
 if(layer->faction)return wsTemplateFactions[p->templateIndex]==(uint32_t)layer->faction;
 uint32_t ore=p->mineralMask;
 if(ore&64u)ore|=1u;
 return (p->cropMask&layer->crops)==layer->crops&&(ore&layer->minerals)==layer->minerals&&
        (wsAtlasLandmarks[p->templateIndex]&layer->landmark)==layer->landmark;
}
/* Cache the active layer for this preview only. In particular a coastal-start
 * query can scan every island, so do not repeat it for every drag frame. */
static void wsAtlasFilter(DialogState*d,int showCount){
 d->atlasLayer=0;
 if(wsMenuMapConcealed(d)||!d->previewValid||d->previewCount>128u)return;
 uint32_t selected=(uint32_t)SendDlgItemMessageA(d->window,ID_OVERLAY,CB_GETCURSEL,0,0);
 if(!selected||selected>=WS_ATLAS_LAYERS){
  if(showCount)status(d,"Climate colours restored. Click land to inspect an island.");
  return;
 }
 const WSAtlasLayer*layer=&wsAtlasLayers[selected];
 unsigned matches=0;
 for(uint32_t i=0;i<d->previewCount;i++){
  d->atlasMatch[i]=(unsigned char)!!wsAtlasMatch(layer,&d->previewIslands[i]);
  matches+=d->atlasMatch[i];
 }
 d->atlasLayer=selected;
 if(showCount){
  char info[192];
  const char*hint=layer->landmark==WS_COAST?"Gold marks broad shores beside deep water. Harbour access and construction are estimates.":
                  layer->landmark==WS_LEVEL?"Gold marks level terrain. Buildings and obstacles can reduce usable space.":
                  "Gold shows matches across the entire map.";
  snprintf(info,sizeof info,"%s: %u matching island%s. %s",layer->name,matches,matches==1u?"":"s",hint);
  status(d,info);
 }
}
static void wsAtlasCommand(DialogState*d,int id){
 if(wsMenuMapConcealed(d)||d->previewBusy||!d->previewValid)return;
 if(id==ID_OVERLAY){
  wsAtlasFilter(d,1);
  InvalidateRect(d->preview,NULL,FALSE);
  return;
 }
 RECT r;
 if(!GetClientRect(d->preview,&r))return;
 int level=id==ID_ZOOM_FIT?0:d->atlasLevel+(id==ID_ZOOM_IN?1:-1);
 wsAtlasZoom(d,&r,level,(r.left+r.right)/2,(r.top+r.bottom)/2);
}
static int wsAtlasWheel(DialogState*d,WPARAM wp,LPARAM lp){
 if(!d->preview||!d->previewValid||d->previewBusy||wsMenuMapConcealed(d))return 0;
 RECT client;
 POINT cursor={(short)LOWORD(lp),(short)HIWORD(lp)};
 if(!GetClientRect(d->preview,&client)||!ScreenToClient(d->preview,&cursor)||!PtInRect(&client,cursor))return 0;
 if(!d->atlasDrag){
  d->atlasWheel+=(short)HIWORD(wp);
  int steps=d->atlasWheel/WHEEL_DELTA;
  d->atlasWheel%=WHEEL_DELTA;
  if(steps)wsAtlasZoom(d,&client,d->atlasLevel+steps,cursor.x,cursor.y);
 }
 return 1;
}
static void wsAtlasStopDrag(DialogState*d){
 d->atlasDrag=0;
 if(d->preview&&GetCapture()==d->preview)ReleaseCapture();
}
static int wsAtlasMouse(DialogState*d,HWND w,UINT msg,WPARAM wp,LPARAM lp){
 if(msg==WM_MOUSEWHEEL)return wsAtlasWheel(d,wp,lp);
 if(msg==WM_CAPTURECHANGED){d->atlasDrag=0;return 0;}
 if(msg==WM_CANCELMODE){wsAtlasStopDrag(d);return 0;}
 if(msg!=WM_LBUTTONDOWN&&msg!=WM_LBUTTONUP&&msg!=WM_MOUSEMOVE)return 0;
 int x=(short)LOWORD(lp),y=(short)HIWORD(lp);
 if(msg==WM_LBUTTONDOWN){
  if(!d->previewValid||d->previewBusy||wsMenuMapConcealed(d))return 1;
  SetFocus(w);SetCapture(w);
  d->atlasDrag=1;
  d->atlasDownX=x;d->atlasDownY=y;d->atlasFromX=d->atlasX;d->atlasFromY=d->atlasY;
  return 1;
 }
 if(!d->atlasDrag)return 0;
 if(!d->previewValid||d->previewBusy||wsMenuMapConcealed(d)){
  wsAtlasStopDrag(d);return 1;
 }
 int dx=x-d->atlasDownX,dy=y-d->atlasDownY;
 if(abs(dx)>3||abs(dy)>3)d->atlasDrag=2;
 if(msg==WM_LBUTTONUP){
  int click=d->atlasDrag==1;
  wsAtlasStopDrag(d);
  if(click)wsMenuPreviewClick(d,w,lp);
 }else if(d->atlasDrag==2&&d->atlasLevel){
  RECT r;
  if(GetClientRect(w,&r)){
   RECT map=wsAtlasProjection(d,&r);
   int side=map.right-map.left;
   int maxX=side-(r.right-r.left),maxY=side-(r.bottom-r.top);
   d->atlasX=wsAtlasClamp(d->atlasFromX-dx,maxX>0?maxX:0);
   d->atlasY=wsAtlasClamp(d->atlasFromY-dy,maxY>0?maxY:0);
   InvalidateRect(w,NULL,FALSE);
  }
 }
 return 1;
}
