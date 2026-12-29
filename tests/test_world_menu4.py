"""Living World presets, history and real hidden Win32 solo editor controls."""
import os
import unittest

import test_world_atlas_editor as atlas
from test_world_menu3 import LAYOUT, staged
from anno1503_overhaul.world_update4 import apply_living_fields, apply_living_codec
from anno1503_overhaul.world_menu4 import apply_menu4
from anno1503_overhaul.world_placement4 import apply_placement4
from anno1503_overhaul.world_options import PRIVATE
from anno1503_overhaul import world_options_snapshot as layout


def inputs(food=False, navy=False):
    files = staged(food, navy)
    apply_living_fields(files)
    apply_placement4(files)
    apply_living_codec(files)
    apply_menu4(files, food=food, navy=navy)
    return files


CHECKS = r"""
  CHECK(d.pageControlCount<800);
  CLICK(ID_MODE);CLICK(ID_TAB_WORLD+1);CLICK(800);
  CHECK(d.page==15&&fits(&d)&&displayed(w,LIVING_ID(pirateArrival)));
  PICK(LIVING_ID(pirateArrival),1);PICK(LIVING_ID(pirateTargets),2);
  PICK(LIVING_ID(merchantPrices),2);PICK(LIVING_ID(pirateRegion),3);
  CLICK(811);CHECK(d.page==1);
  CLICK(ID_TAB_WORLD+5);CLICK(802);CHECK(d.page==17&&fits(&d));
  CHECK(!GetDlgItem(w,LIVING_ID(reserved27)));
  CHECK(!GetDlgItem(w,LIVING_ID(seatGold0))&&!GetDlgItem(w,LIVING_ID(sharedCharts)));
  CHECK(ENABLED(LIVING_ID(startCharts))==k);
  EDIT(LIVING_ID(shipSight),"7");CHECK(!collect(&d));
  EDIT(LIVING_ID(shipSight),"64");EDIT(LIVING_ID(buildingSight),"38");
  if(k){
   PICK(LIVING_ID(startCharts),2);CHECK(ENABLED(LIVING_ID(chartPercent)));
   EDIT(LIVING_ID(chartPercent),"");CHECK(!collect(&d));
   PICK(LIVING_ID(startCharts),0);CHECK(collect(&d));
   PICK(LIVING_ID(startCharts),2);EDIT(LIVING_ID(chartPercent),"35");
  }
  CLICK(815);CLICK(ID_TAB_WORLD+7);CLICK(803);CHECK(d.page==18&&fits(&d));
  EDIT(LIVING_ID(disasterGrace),"121");CHECK(!collect(&d));
  EDIT(LIVING_ID(disasterGrace),"45");PICK(LIVING_ID(disasterLimit),2);PICK(LIVING_ID(disasterWarning),1);
  CHECK(collect(&d)&&d.settings.living.shipSight==64&&d.settings.living.buildingSight==38);
  CHECK(d.settings.living.pirateArrival==1&&d.settings.living.pirateTargets==2&&d.settings.living.merchantPrices==2);
  CHECK(d.settings.living.disasterLimit==2&&d.settings.living.disasterGrace==45&&d.settings.living.chartPercent==35*k);
  char code[WS_CODE_CAP],preset[WS_PRESET_MAX_BYTES];WSSettings read={0};uint32_t count;
  CHECK(wsPresetEncode(&d.settings,preset,sizeof preset,&count)&&wsPresetDecode(preset,count,&read));
  CHECK(!memcmp(&read.living,&d.settings.living,sizeof read.living));
  CHECK(wsCodeEncode(&d.settings,code)&&wsCodeDecode(code,strlen(code),&read));
  CHECK(!memcmp(&read.living,&d.settings.living,sizeof read.living));
  CHECK(!strstr(preset,"rememberedTowns=")&&!strstr(preset,"reserved27="));
  /* Reproduce the first v9 layout with an enabled, now retired flag. */
  char*next=strstr(preset,"sharedCharts=");CHECK(next!=NULL);
  const char retired[]="rememberedTowns=1\n";
  memmove(next+sizeof(retired)-1,next,strlen(next)+1);
  memcpy(next,retired,sizeof(retired)-1);
  CHECK(!wsPresetDecode(preset,(uint32_t)strlen(preset),&read));
  memcpy(preset,wsPresetV9First,sizeof wsPresetV9First-1);
  CHECK(wsPresetDecode(preset,(uint32_t)strlen(preset),&read));
  CHECK(!memcmp(&read.living,&d.settings.living,sizeof read.living));
  next[sizeof(retired)-3]='2';
  CHECK(!wsPresetDecode(preset,(uint32_t)strlen(preset),&read));
  size_t insert=sizeof wsCodeHeader-1;
  for(size_t j=0;j<WS_V9_UNUSED/4-1;j++){
   while(strchr(wsCodeDigits,code[insert++])-wsCodeDigits>=32){}
  }
  memcpy(code,wsCodeV9First,sizeof wsCodeV9First-1);
  memmove(code+insert+1,code+insert,strlen(code+insert)+1);
  code[insert]=wsCodeDigits[2]; /* signed 1 */
  size_t crc=strlen(code)-9;
  CHECK(snprintf(code+crc,10,".%08X",wsCodeChecksum(code,crc))==9);
  CHECK(wsCodeDecode(code,strlen(code),&read)&&!memcmp(&read.living,&d.settings.living,sizeof read.living));
  char*end=strstr(preset,"pirateArrival=");CHECK(end!=NULL);
  memcpy(preset,wsPresetV8Header,sizeof wsPresetV8Header-1);strcpy(end,"END\n");
  CHECK(wsPresetDecode(preset,(uint32_t)strlen(preset),&read));
  WSLiving empty={0};CHECK(!memcmp(&empty,&read.living,sizeof empty));
  CHECK(read.mapSeed==d.settings.mapSeed);
  DestroyWindow(w);DeleteObject(d.font);
 }
 return 0;
}
"""


class LivingEditor(unittest.TestCase):
    def test_bounds_and_staging(self):
        for food, navy in ((False, True),(True, False)):
            files = inputs(food, navy)
            self.assertNotIn(b'Last known towns', files[PRIVATE+'living_menu.inc'])
            self.assertIn(b'WS_LIVING_ID', files[PRIVATE+'menu_presets_codec.inc'])
            self.assertIn(b'A1503-4.', files[PRIVATE+'menu_journal.inc'])
        defaults = dict.fromkeys(layout.LIVING_FIELDS, 0)
        layout._living_limits(defaults)
        for key, maximum in layout.LIVING_LIMITS.items():
            with self.assertRaises(ValueError):
                layout._living_limits(defaults | {key: maximum + 1})
        for bad in (dict(shipSight=1), dict(buildingSight=7), dict(disasterGrace=-1)):
            with self.assertRaises(ValueError):
                layout._living_limits(defaults | bad)

    @unittest.skipUnless(os.name == 'nt', 'Win32 controls require Windows')
    def test_in_game_solo_editor(self):
        for food, navy in ((False, False), (True, True)):
            with self.subTest(food=food, navy=navy):
                body = atlas.EDITOR.split('  char text[64];')[0] + CHECKS
                body = body.replace('for(int k=0;k<2;k++){', 'for(int n=0;n<4;n++){int k=n%2;')
                body = body.replace('d.scale=k?800:1000;', 'd.scale=n==2?600:n==3?500:k?800:1000;')
                body = body.replace('int main(void){', LAYOUT + '\nint main(void){')
                atlas.EditorNative().run_hidden(inputs(food, navy), body)
