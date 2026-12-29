"""Exercise economy controls in an isolated, hidden single-player editor."""

import os
import unittest

import test_world_atlas_editor as atlas
from anno1503_overhaul.world_update2 import apply_update2
from anno1503_overhaul.world_update3 import apply_update3
from anno1503_overhaul.world_options import PRIVATE
from anno1503_overhaul.world_menu3 import apply_menu3
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


def staged(food, navy):
    files = atlas.editor_inputs()
    atlas.world_atlas.apply_singleplayer_atlas(files)
    apply_update2(files, navy=navy)
    apply_update3(files, food=food, navy=navy)
    return files


LAYOUT = r"""
/* Use actual dimensions after native combo sizing. Child windows have a
 * visible style on the selected page, but the parent stays hidden. */
static int fits(DialogState*d){
 for(unsigned i=0;i<d->pageControlCount;i++){
  HWND a=d->pageControls[i];
  if(!(GetWindowLongPtrA(a,GWL_STYLE)&WS_VISIBLE))continue;
  RECT r;GetWindowRect(a,&r);MapWindowPoints(HWND_DESKTOP,d->window,(POINT*)&r,2);
  if(r.left<scaled(d,23)||r.top<scaled(d,95)||r.right>scaled(d,646)||r.bottom>scaled(d,678))return 0;
  for(unsigned j=i+1;j<d->pageControlCount;j++){
   HWND b=d->pageControls[j];
   if(!(GetWindowLongPtrA(b,GWL_STYLE)&WS_VISIBLE))continue;
   RECT s,common;GetWindowRect(b,&s);MapWindowPoints(HWND_DESKTOP,d->window,(POINT*)&s,2);
   if(IntersectRect(&common,&r,&s)){
    fprintf(stderr,"Overlapping fields %d and %d on page %d by %dx%d\n",GetDlgCtrlID(a),GetDlgCtrlID(b),
      d->page,(int)(common.right-common.left),(int)(common.bottom-common.top));return 0;
   }
  }
 }
 return 1;
}
#define PICK(id,value) do{SendDlgItemMessageA(w,id,CB_SETCURSEL,value,0); \
 SendMessageA(w,WM_COMMAND,MAKEWPARAM(id,CBN_SELCHANGE),0);}while(0)
#define EDIT(id,value) SetDlgItemTextA(w,id,value)
#define ENABLED(id) IsWindowEnabled(GetDlgItem(w,id))
"""

CHECKS = r"""
  char text[64];
  CHECK(d.pageControlCount<640);
  if(d.scale<800){
   CLICK(ID_MODE);CLICK(ID_ECON_MAP_LINK);CHECK(fits(&d));
   CLICK(ID_ECON_ORES);CHECK(fits(&d));
   CLICK(ID_TAB_START);CLICK(ID_ECON_START_LINK);CHECK(fits(&d));
   DestroyWindow(w);DeleteObject(d.font);continue;
  }
  CHECK(!displayed(w,ID_ECON_MAP_LINK)&&!displayed(w,ID_ECON_RANGE));
  CHECK(d.settings.econ.resourceOverride==2&&!d.settings.econ.customFleet&&!d.settings.econ.individualCargo);
  WSSettings base=d.previewSettings;
  CLICK(ID_MODE);CLICK(ID_ECON_MAP_LINK);
  CHECK(d.page==WS_ECON_CROPS&&displayed(w,ID_ECON_RANGE)&&!displayed(w,ID_ECON_RANGE+10));
  CHECK(!ENABLED(ID_ECON_RATE)&&!ENABLED(ID_ECON_RANGE)&&!ENABLED(ID_ECON_CROP_CAP));
  CHECK((GetDlgItem(w,ID_ECON_FOOD)!=NULL)==WS_ECON_FOOD);
  CHECK(fits(&d));
  GetDlgItemTextA(w,ID_ECON_COUNT,text,sizeof text);CHECK((!strcmp(text,"-"))==k);
  d.preferredIsland=d.inspectedIsland=2;
  CLICK(ID_ECON_OVERRIDE);
  CHECK(d.preferredIsland==-1&&d.inspectedIsland==-1);
  d.preferredIsland=2;d.inspectedIsland=3;
  d.geoPins[2].flags=3;d.geoPins[3].flags=11;
  EDIT(ID_ECON_RANGE,"2-3");
  CHECK(d.preferredIsland==2&&d.inspectedIsland==-1&&!d.geoPins[3].flags);
  d.preferredIsland=-1;d.geoPins[2].flags=0;
  CHECK(!d.previewValid&&ENABLED(ID_ECON_RATE)&&ENABLED(ID_ECON_CROP_CAP));
  EDIT(ID_ECON_RANGE,"8-2");CHECK(!collect(&d)&&d.gridError==ID_ECON_RANGE);
  CLICK(ID_ECON_OVERRIDE);CHECK(collect(&d)&&d.settings.econ.resourceOverride==2);
  CLICK(ID_ECON_OVERRIDE);
  EDIT(ID_ECON_RANGE,"1-8");PICK(ID_ECON_RATE,3);PICK(ID_ECON_CROP_CAP,6);
  CLICK(ID_ECON_ORES);CHECK(d.page==WS_ECON_ORES&&fits(&d));
  CHECK(displayed(w,ID_ECON_RANGE+10)&&!displayed(w,ID_ECON_RANGE));
  CHECK(ENABLED(ID_ECON_RANGE+14)&&ENABLED(ID_ECON_ORE_CAP));
  PICK(ID_ECON_RATE+14,2);EDIT(ID_ECON_RANGE+10,"2-9");PICK(ID_ECON_ORE_CAP,4);
  CHECK(collect(&d)&&d.settings.econ.resourceOverride==1&&d.settings.econ.resourceMin[0]==1);
  CHECK(d.settings.econ.resourceMax[10]==9&&d.settings.econ.resourceRate[0]==3&&d.settings.econ.resourceRate[14]==2);
  CHECK(d.settings.econ.cropCap==6&&d.settings.econ.mineralCap==4);
  WSSettings resources=d.settings;
  wsMenuApplySettings(&d,&base);CHECK(collect(&d)&&!memcmp(&base,&d.settings,sizeof base));
  wsMenuApplySettings(&d,&resources);CHECK(collect(&d)&&!memcmp(&resources,&d.settings,sizeof resources));
#if WS_ECON_FOOD
  CLICK(ID_ECON_FOOD);CLICK(ID_ECON_FOOD+5);
  CHECK(collect(&d)&&d.settings.econ.foodGuarantees==33);
#endif
  CLICK(ID_ECON_RESET);
  CHECK(collect(&d)&&d.settings.econ.resourceOverride==2&&d.settings.econ.resourceMax[10]==128);
#if WS_ECON_FOOD
  CHECK(d.settings.econ.foodGuarantees==33);
  CLICK(ID_ECON_FOOD);CLICK(ID_ECON_FOOD+5);
#endif
  CLICK(ID_ECON_MAP_BACK);CHECK(d.page==0&&generatePreview(&d,0));
  CHECK(!memcmp(&base,&d.settings,sizeof base));
  CLICK(ID_TAB_START);PICK(ID_FLEET,1);
#if WS_GEO_NAVY
  PICK(ID_GEO_CAPTAIN,7);
#endif
  CLICK(ID_ECON_START_LINK);CHECK(d.page==WS_ECON_FLEET&&fits(&d));
  CHECK((GetDlgItem(w,ID_ECON_RANK)!=NULL)==WS_GEO_NAVY);
  CHECK(!ENABLED(ID_ECON_TYPE)&&!ENABLED(ID_ECON_TONS));
  CHECK(wsEconomyType(&d,0)==1503&&wsEconomyType(&d,1)==1504);
  CLICK(ID_ECON_INDIVIDUAL);
  EDIT(ID_ECON_TONS+7,"100");CHECK(collect(&d)&&!d.settings.econ.customFleet);
  CHECK(d.settings.econ.shipBricks[1]==100&&wsEconShip(&d.settings,1)==1504);
  CLICK(ID_ECON_RESTOCK);CHECK(collect(&d)&&!d.settings.econ.shipBricks[1]);
  CLICK(ID_ECON_INDIVIDUAL);
  CLICK(ID_ECON_CUSTOM);
  CHECK(ENABLED(ID_ECON_TYPE)&&ENABLED(ID_ECON_GUNS+1));
  CHECK(wsEconomyChoice(&d,ID_ECON_GUNS)==6&&wsEconomyChoice(&d,ID_ECON_GUNS+1)==6);
#if WS_GEO_NAVY
  CHECK(wsEconomyChoice(&d,ID_ECON_RANK)==7&&!ENABLED(ID_GEO_CAPTAIN));
  PICK(ID_ECON_RANK+1,2);PICK(ID_ECON_RANK+2,9);
#endif
  PICK(ID_ECON_TYPE,1);CHECK(wsEconomyType(&d,0)==1505&&wsEconomyChoice(&d,ID_ECON_GUNS)==4);
  PICK(ID_ECON_TYPE+1,6);PICK(ID_ECON_GUNS+1,12);
  PICK(ID_ECON_TYPE+2,5);PICK(ID_ECON_GUNS+2,8);
  CHECK(collect(&d)&&d.settings.econ.shipType[1]==1501&&d.settings.econ.shipType[2]==1506);
  CHECK(d.settings.econ.shipCannons[1]==12&&d.settings.econ.shipCannons[2]==8);
  CLICK(ID_ECON_STOCK);
#if WS_GEO_NAVY
  PICK(ID_ECON_RANK+1,2);PICK(ID_ECON_RANK+2,9);
#endif
  PICK(ID_ECON_TYPE+1,0);CHECK(!collect(&d));
  PICK(ID_ECON_TYPE+1,1);CHECK(!ENABLED(ID_ECON_GUNS+1)&&wsEconomyChoice(&d,ID_ECON_GUNS+1)==0);
  PICK(ID_ECON_GUNS+2,3);
  EDIT(ID_ECON_MONEY,"100001");CHECK(!collect(&d));
  EDIT(ID_ECON_MONEY,"72500");
  CLICK(ID_ECON_INDIVIDUAL);CHECK(ENABLED(ID_ECON_TONS+11)&&!ENABLED(ID_CARGO_MODE));
  EDIT(ID_ECON_TONS,"100");EDIT(ID_ECON_TONS+1,"100");EDIT(ID_ECON_TONS+2,"50");EDIT(ID_ECON_TONS+3,"50");
  EDIT(ID_ECON_TONS+4,"25");EDIT(ID_ECON_TONS+5,"75");EDIT(ID_ECON_TONS+6,"40");
  EDIT(ID_ECON_TONS+11,"101");CHECK(!collect(&d));
  GetDlgItemTextA(w,ID_ECON_HOLDS+2,text,sizeof text);CHECK(strstr(text,"Over limit"));
  EDIT(ID_ECON_TONS+11,"100");
  CHECK(generatePreview(&d,0));WSSettings saved=d.previewSettings;
  CHECK(saved.econ.individualCargo&&saved.econ.customFleet&&saved.econ.customMoney==72500);
  CHECK(saved.econ.shipType[1]==1502&&saved.econ.shipType[2]==1504&&saved.econ.shipCannons[2]==3);
  CHECK(saved.econ.shipTools[0]==100&&saved.econ.shipWood[1]==75&&saved.econ.shipFood[1]==40&&saved.econ.shipBricks[2]==100);
#if WS_GEO_NAVY
  CHECK(saved.econ.shipLevel[0]==7&&saved.econ.shipLevel[1]==2&&saved.econ.shipLevel[2]==9);
#endif
  CLICK(ID_ECON_INDIVIDUAL);CHECK(!ENABLED(ID_ECON_TONS)&&ENABLED(ID_CARGO_MODE));
  CLICK(ID_ECON_CUSTOM);CHECK(!ENABLED(ID_ECON_GUNS));
  CLICK(ID_ECON_INDIVIDUAL);CLICK(ID_ECON_CUSTOM);CHECK(collect(&d)&&!memcmp(&d.settings,&saved,sizeof saved));
  CLICK(ID_ECON_START_BACK);CHECK(d.page==2&&!displayed(w,ID_MONEY)&&!displayed(w,ID_FLEET));
  CHECK(displayed(w,ID_ECON_MONEY_LINK)&&displayed(w,ID_ECON_FLEET_LINK));
  CLICK(ID_MODE);CHECK(d.page==8&&displayed(w,ID_ECON_FLEET_LINK)&&!displayed(w,ID_FLEET));
  CLICK(ID_ECON_FLEET_LINK);CHECK(d.page==WS_ECON_FLEET&&d.advanced);
  wsMenuApplySettings(&d,&base);CHECK(collect(&d)&&!memcmp(&d.settings,&base,sizeof base));
  wsMenuApplySettings(&d,&saved);CHECK(generatePreview(&d,0)&&!memcmp(&d.settings,&saved,sizeof saved));
  CLICK(ID_ECON_INDIVIDUAL);CLICK(ID_CARGO_MODE);
  EDIT(ID_CARGO_TOOLS,"200");CHECK(!collect(&d));
  PICK(ID_ECON_TYPE+1,2);CHECK(collect(&d)); /* six holds fit the medium trader */
  EDIT(ID_CARGO_TOOLS,"250");CHECK(!collect(&d));
  PICK(ID_ECON_TYPE+1,3);CHECK(collect(&d)); /* both traders now have 8 holds */
  EDIT(ID_CARGO_TOOLS,"");CHECK(!collect(&d));CLICK(ID_ECON_INDIVIDUAL);
  CHECK(collect(&d)); /* invalid hidden shared cargo cannot block per-ship loads */
  DestroyWindow(w);DeleteObject(d.font);
 }
 return 0;
}
"""


class EconomyEditor(unittest.TestCase):
    def test_isolated_staging(self):
        for food, navy in ((False, True), (True, False)):
            with self.subTest(food=food, navy=navy):
                files = staged(food, navy)
                header = files[PRIVATE + 'world_backend.h']
                self.assertIn(f'#define WS_ECON_FOOD {int(food)}'.encode(), header)
                self.assertIn(f'#define WS_GEO_NAVY {int(navy)}'.encode(), header)
                self.assertIn(b'wsEconomyRead(d,s)', files[PRIVATE + 'menu_values.inc'])
                self.assertIn(b'wsEconomyNotify', files[PRIVATE + 'world_menu_preview.inc'])
                with self.assertRaises(RuntimeBuildError):
                    apply_menu3(files, food=food, navy=navy)

    @unittest.skipUnless(os.name == 'nt', 'Win32 controls require Windows')
    def test_native_editor(self):
        for food, navy in ((False, False), (True, True)):
            with self.subTest(food=food, navy=navy):
                files = staged(food, navy)
                body = atlas.EDITOR.split('  char text[64];')[0] + CHECKS
                body = body.replace('for(int k=0;k<2;k++){',
                                    'for(int n=0;n<4;n++){int k=n%2;')
                body = body.replace('d.scale=k?800:1000;', 'd.scale=n==2?600:n==3?500:k?800:1000;')
                body = body.replace('int main(void){', LAYOUT + '\nint main(void){')
                atlas.EditorNative().run_hidden(files, body)
