/* Ground-plane sample, like the discovery chart. Keep native discovery and
 * the finer chart gate independent. Never query a hidden island's crops. */
typedef struct WSSoilSample {uint32_t soil,bonuses;} WSSoilSample;
static int wsSoilSample(const WSVisibilityWorld*v,double wx,double wz,WSSoilSample*out){
 if(!v||v->marked!=1||v->viewer>=16||!(wx>=0&&wz>=0&&wx<v->width&&wz<v->height))return 0;
 uint32_t tx=(uint32_t)wx,tz=(uint32_t)wz;
 if(v->map==0&&!wsVisibilityChartPoint(v,(float)tx+0.5f,(float)tz+0.5f))return 0;
 void*objects[WS_VISIBILITY_ISLAND_LIMIT];
 if(!wsCertRead(v->world+0x6640u,objects,sizeof objects))return 0;
 for(uint32_t i=0;i<WS_VISIBILITY_ISLAND_LIMIT;i++){
  WSVisibilityIsland p;
  if(!objects[i]||!wsVisibilityIslandRead(v,i,&p)||p.object!=objects[i]||
     tx<p.x||tz<p.y||tx-p.x>=p.width||tz-p.y>=p.height)continue;
  if(!(p.discovered&(1u<<v->viewer)))continue;
  uint32_t x=tx-p.x,y=tz-p.y;
  unsigned char *h=wsCertPointer(p.object,0x20),*f=wsCertPointer(p.object,0x28),height=0,fertility=0;
  if(!h||!f||!wsCertRead(h+y*(p.width+1)+x,&height,1)||height<48||
     !wsCertRead(f+y*p.width+x,&fertility,1))continue;
  uintptr_t climate=0,mask=0;
  if(!wsCertCall(p.object,0x190,7,0,0,&climate)||climate>=6||
     !wsCertCall(p.object,0x190,11,0,0,&mask))return 0;
  out->soil=climate?(fertility&15u):0u;
  out->bonuses=(uint32_t)mask&cropMasks[climate]&WS_OPTIONAL_CROPS;
  return 1;
 }
 return 0;
}
static void wsSoilText(const WSSoilSample*q,char title[96],char crops[144]){
 static const char*const names[]={NULL,"Tobacco","Spices",NULL,"Sugar cane","Cotton","Grapes",
                                 "Cocoa","Hops","Silk","Indigo","Herbs"};
 if(q->soil)snprintf(title,96,"Soil   %u / 15      Grain    Potatoes    Hemp (flax)",q->soil);
 else snprintf(title,96,"No fertile soil at this point");
 size_t n=(size_t)snprintf(crops,144,"Island bonuses    ");
 for(unsigned i=0;i<12;i++)if(names[i]&&(q->bonuses&(1u<<i))){
  int len=snprintf(crops+n,144-n,"%s%s",n>18?", ":"",names[i]);
  if(len<0||(size_t)len>=144-n)return;
  n+=(size_t)len;
 }
 if(!q->bonuses)snprintf(crops+n,144-n,"None");
}
static int wsSoilHeld(void){
 return (GetKeyState(VK_CONTROL)&0x8000)&&(GetKeyState(VK_SHIFT)&0x8000);
}
/* Blend only the label's own bounded rectangle. The native viewport has an
 * independent pitch. Its alpha byte and every pixel outside the label survive. */
static void wsSoilBlit(unsigned char*pixels,int width,int height,int pitch,
                       const uint32_t*label,int w,int h,int x,int y){
 if(w<=0||h<=0||pitch<width||x<0||y<0||w>width||h>height||x>width-w||y>height-h)return;
 for(int j=0;j<h;j++){
  unsigned char*row=pixels+4u*((size_t)(y+j)*pitch+x);
  for(int i=0;i<w;i++)memcpy(row+4*i,label+j*w+i,3);
 }
}
#include "soil_art.inc"
#include "soil_row.inc"
#include "soil_status.inc"
static void wsSoilDraw(WSVisibilityExplorationSurface*s){
 HWND owner=GetActiveWindow();
 POINT pt;
 if(!owner||owner!=GetForegroundWindow()||!GetCursorPos(&pt)||!ScreenToClient(owner,&pt))return;
 int width=s->viewport[2]-s->viewport[0],height=s->viewport[3]-s->viewport[1];
 int x=pt.x-s->viewport[0],y=pt.y-s->viewport[1];
 if(x<0||y<0||x>=width||y>=height||width<480||height<200)return;
 double wx,wz;wsVisibilityExplorationWorldAt(s,(uint32_t)x,(uint32_t)y,&wx,&wz);
 WSSoilSample sample;
 if(!wsSoilSample(&s->view,wx,wz,&sample))return;
 char title[96],crops[144];wsSoilText(&sample,title,crops);
 int scale=width>=2200?2:1,w=476*scale,h=66*scale;
 int left=x+18*scale,top=y+20*scale;
 if(left+w>width)left=width-w;
 if(top+h>height)top=y-h-12*scale;
 BITMAPINFO info={0};
 info.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
 info.bmiHeader.biWidth=w;info.bmiHeader.biHeight=-h;
 info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32;info.bmiHeader.biCompression=BI_RGB;
 HDC dc=CreateCompatibleDC(NULL);if(!dc)return;
 void*bits=NULL;
 HBITMAP image=CreateDIBSection(dc,&info,DIB_RGB_COLORS,&bits,NULL,0);
 HFONT face=CreateFontA(-16*scale,0,0,0,FW_BOLD,0,0,0,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,
                         CLIP_DEFAULT_PRECIS,ANTIALIASED_QUALITY,FF_ROMAN,"Georgia");
 if(image&&bits&&face&&SelectObject(dc,image)&&SelectObject(dc,face)){
  uint32_t*label=bits;
  for(int j=0;j<h;j++)for(int i=0;i<w;i++){
   int edge=i<2*scale||i>=w-2*scale||j<2*scale||j>=h-2*scale;
   int trim=i<4*scale||i>=w-4*scale||j<4*scale||j>=h-4*scale;
   label[j*w+i]=edge?0x412614u:trim?0xc99c4du:0xf4e4bdu;
  }
  RECT a={12*scale,6*scale,w-12*scale,33*scale},b={12*scale,33*scale,w-12*scale,h-6*scale};
  UINT flags=DT_SINGLELINE|DT_VCENTER|DT_NOPREFIX|DT_END_ELLIPSIS;
  SetBkMode(dc,TRANSPARENT);
  SetTextColor(dc,sample.soil?RGB(46,83,39):RGB(127,52,24));
  DrawTextA(dc,title,-1,&a,flags);
  SetTextColor(dc,RGB(68,44,22));DrawTextA(dc,crops,-1,&b,flags);
  if(GdiFlush()&&wsVisibilityExplorationSurfaceSame(s))
   wsSoilBlit(s->pixels,width,height,(int)s->rowPixels,label,w,h,left,top);
 }
 DeleteDC(dc);
 if(face)DeleteObject(face);
 if(image)DeleteObject(image);
}
