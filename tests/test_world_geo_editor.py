"""Exercise the actual staged editor through hidden Win32 controls, in isolation."""
import os
import unittest

import test_world_atlas_editor as atlas
from anno1503_overhaul.world_update2 import apply_update2


CHECKS = r"""
  CHECK(!displayed(w,ID_GEO_NAV)&&!displayed(w,ID_GEO_TERRAIN));
  CHECK(SendDlgItemMessageA(w,ID_LAYOUT_STYLE,CB_GETCOUNT,0,0)==13);
  CHECK((GetDlgItem(w,ID_GEO_CAPTAIN)!=NULL)==WS_GEO_NAVY);
#if WS_GEO_NAVY
  SendDlgItemMessageA(w,ID_GEO_CAPTAIN,CB_SETCURSEL,10,0);
  CHECK(generatePreview(&d,0)&&d.previewSettings.geo.captainLevel==10);
#endif
  CLICK(ID_MODE);CLICK(ID_GEO_NAV);
  CHECK(d.page==9&&displayed(w,ID_GEO_PLACE)&&!displayed(w,ID_GEO_EMPTY));
  SendDlgItemMessageA(w,ID_GEO_PLACE,CB_SETCURSEL,6,0);
  SendMessageA(w,WM_COMMAND,MAKEWPARAM(ID_GEO_PLACE,CBN_SELCHANGE),0);
  CHECK(IsWindowEnabled(GetDlgItem(w,ID_GEO_REGION)));
  SendDlgItemMessageA(w,ID_GEO_REGION,CB_SETCURSEL,1,0);
  SetDlgItemTextA(w,ID_GEO_SHAPE+5,"16");
  CHECK(generatePreview(&d,0)&&d.settings.geo.climateRegion[0]==1);
  CLICK(ID_GEO_TERRAIN);
  CHECK(d.page==10&&displayed(w,ID_GEO_EMPTY)&&!displayed(w,ID_GEO_PLACE));
  SetDlgItemTextA(w,ID_GEO_EMPTY,"5-1");CHECK(!generatePreview(&d,0));
  CLICK(ID_GEO_CLEAR);CHECK(d.previewValid);
  SetDlgItemTextA(w,ID_GEO_VOLCANO,"1-3");
  CHECK(generatePreview(&d,0)&&d.settings.geo.volcanoMin==1&&d.settings.geo.volcanoMax==3);
  char results[32];GetDlgItemTextA(w,ID_GEO_COUNTS,results,sizeof results);
  CHECK((!strcmp(results,"-"))==k);
  CLICK(ID_TAB_WORLD+4);
  CHECK(displayed(w,ID_GEO_LOCK)&&displayed(w,ID_GEO_MOVE));
  if(k){
   CHECK(!IsWindowEnabled(GetDlgItem(w,ID_GEO_MOVE)));
   CHECK(!IsWindowEnabled(GetDlgItem(w,ID_GEO_REPLACE)));
  }else{
   int j=0;
   while(j<24&&(!wsGeoRotationEligible(d.previewIslands[j].templateIndex)||
          !wsGeoReplacementAvailable(d.previewIslands[j].templateIndex,&d.previewSettings)))j++;
   CHECK(j<24);d.inspectedIsland=j;wsMenuIslandInfo(&d);
   WSPlanIsland initial[24];memcpy(initial,d.previewIslands,sizeof initial);
   CLICK(ID_GEO_LOCK);CHECK(d.previewValid&&d.geoPins[j].flags==3u);
   CHECK(!memcmp(initial,d.previewIslands,sizeof initial));
   CLICK(ID_GEO_ROTATE);CHECK(d.previewValid&&d.previewIslands[j].rotation==(initial[j].rotation+1)%4);
   CHECK(d.geoPins[j].rotation==d.previewIslands[j].rotation);
   for(int a=0;a<24;a++)if(a!=j)CHECK(!memcmp(initial+a,d.previewIslands+a,sizeof initial[a]));
   WSSettings locked=d.previewSettings;
   wsGeoEdit(&d,ID_GEO_MOVE,-4096,0);
   CHECK(d.previewValid&&!memcmp(&locked,&d.previewSettings,sizeof locked));
   int other=j?0:1;
   wsGeoEdit(&d,ID_GEO_MOVE,(int)initial[other].x-initial[j].x,(int)initial[other].y-initial[j].y);
   CHECK(d.previewValid&&!memcmp(&locked,&d.previewSettings,sizeof locked));
   CLICK(ID_GEO_REPLACE);
   CHECK(d.previewValid&&d.previewIslands[j].templateIndex!=initial[j].templateIndex);
   CHECK(d.geoPins[j].flags==3&&d.geoPins[j].templateIndex==d.previewIslands[j].templateIndex);
   CLICK(ID_HISTORY_PREV);CHECK(!memcmp(&locked,&d.previewSettings,sizeof locked));
   CLICK(ID_HISTORY_NEXT);CHECK(d.previewIslands[j].templateIndex!=initial[j].templateIndex);
   /* Use the actual land hit mask, pointer capture handlers and projection.
    * No real pointer input or visible window is involved. */
   RECT client;CHECK(GetClientRect(d.preview,&client));
   RECT map=wsAtlasProjection(&d,&client);
   int side=map.right-map.left,world=d.settings.worldSize;
   WSPlanIsland island=d.previewIslands[j];
   int left=island.x*side/world,top=island.y*side/world;
   int width=(island.x+island.width)*side/world-left;
   int height=(island.y+island.height)*side/world-top;
   int px=0,py=0;
   for(int y=0;y<height&&!px;y++)for(int x=0;x<width;x++)
    if(wsRotationPreviewSolid(&island,wsPreviewCoasts[island.templateIndex],x,y,width,height)){
     px=map.left+left+x;py=map.top+top+y;break;
    }
   CHECK(px>0&&py>0);
   CLICK(ID_GEO_MOVE);
   int moved=0;
   for(int dir=0;dir<4&&!moved;dir++){
    int step=MulDiv(24,side,world);
    int dx=dir==0?step:dir==1?-step:0,dy=dir==2?step:dir==3?-step:0;
    CHECK(wsAtlasMouse(&d,d.preview,WM_LBUTTONDOWN,0,MAKELPARAM(px,py)));
    CHECK(d.geoMoving&&d.inspectedIsland==j);
    CHECK(wsAtlasMouse(&d,d.preview,WM_MOUSEMOVE,0,MAKELPARAM(px+dx,py+dy)));
    CHECK(d.previewIslands[j].x==island.x&&d.previewIslands[j].y==island.y);
    CHECK(wsAtlasMouse(&d,d.preview,WM_LBUTTONUP,0,MAKELPARAM(px+dx,py+dy)));
    CHECK(d.previewValid&&!d.geoMoving&&!d.atlasDrag);
    moved=d.previewIslands[j].x!=island.x||d.previewIslands[j].y!=island.y;
    if(moved)CHECK((int)d.previewIslands[j].x==(int)island.x+MulDiv(dx,world,side*8)*8&&
                   (int)d.previewIslands[j].y==(int)island.y+MulDiv(dy,world,side*8)*8);
   }
   CHECK(moved&&d.geoPins[j].flags==3);
   WSPlanIsland after=d.previewIslands[j];
   CLICK(ID_REGENERATE);CHECK(d.previewValid&&d.geoPins[j].flags==3);
   CHECK(d.previewIslands[j].templateIndex==after.templateIndex&&d.previewIslands[j].x==after.x&&
         d.previewIslands[j].y==after.y&&d.previewIslands[j].rotation==after.rotation);
   CLICK(ID_GEO_UNLOCK);CHECK(d.previewValid&&d.geoPins[j].flags==11u);
   CLICK(ID_REGENERATE);CHECK(d.previewValid&&d.geoPins[j].flags==0u);
  }
  DestroyWindow(w);DeleteObject(d.font);
 }
 return 0;
}
"""


class GeographyEditor(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Win32 controls require Windows')
    def test_native_editor(self):
        for navy in (False, True):
            with self.subTest(navy=navy):
                files = atlas.editor_inputs()
                atlas.world_atlas.apply_singleplayer_atlas(files)
                apply_update2(files, navy=navy)
                source = atlas.EDITOR.split('  char text[64];')[0] + CHECKS
                atlas.EditorNative().run_hidden(files, source)
