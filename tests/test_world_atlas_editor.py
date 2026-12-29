"""Editor integration checks. No game, active window, user clipboard or save IO."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from anno1503_overhaul import navy_world, world_options_build as build, world_atlas
from anno1503_overhaul.world_options import PRIVATE, apply_options, generator_id


def editor_inputs():
    return apply_options(navy_world._original_sources())


class EditorStaging(unittest.TestCase):
    def test_isolated_view_leaves_planning_identity_and_preset_files_unchanged(self):
        files = editor_inputs()
        before = dict(files)
        world_atlas.apply_singleplayer_atlas(files)
        self.assertEqual(generator_id(), build.PINNED_GENERATOR)
        for name in ('menu_presets_codec.inc', 'island_rotation_plan.h', 'advanced_settings.h',
                     'island_selection.inc', 'world_backend.h', 'world_catalogue.h'):
            self.assertEqual(files[PRIVATE + name], before[PRIVATE + name])
        self.assertIn(b'd->blind?0:1', files[PRIVATE + 'menu_create.inc'])
        self.assertIn(b'CB_GETDROPPEDSTATE', files[PRIVATE + 'WorldSettings.c'])
        self.assertIn(b'wsJournalAllowReveal(d,&value)', files[PRIVATE + 'menu_values.inc'])
        self.assertIn(b'wsAtlasFogRun', files[PRIVATE + 'start_visibility_exploration.inc'])
        self.assertIn(b'ID_SIZE_CLIMATE', before[PRIVATE + 'menu_create.inc'])
        self.assertNotIn(b'ID_SIZE_CLIMATE', files[PRIVATE + 'menu_create.inc'])

    def test_staging_rejects_changed_eligibility_filter(self):
        files = editor_inputs()
        key = PRIVATE + 'selection_policy.inc'
        files[key] = files[key].replace(b'gap<=wsWorld', b'gap<wsWorld')
        with self.assertRaises(build.old.RuntimeBuildError):
            world_atlas.apply_atlas_editor(files)


# Link the staged menu to the actual planner. The test only creates hidden
# child controls, without selecting a game root or activating any game hook.
EDITOR = r"""
#include "WorldSettings.c"
#define CHECK(expr) do{if(!(expr)){char error[512]={0};GetDlgItemTextA(w,ID_STATUS,error,sizeof error); \
 fprintf(stderr,"Line %d: %s (%s)\n",__LINE__,#expr,error);return 1;}}while(0)
#define CLICK(id) SendDlgItemMessageA(w,id,BM_CLICK,0,0)
static int displayed(HWND w,int id){
 return !!(GetWindowLongPtrA(GetDlgItem(w,id),GWL_STYLE)&WS_VISIBLE);
}
int main(void){
 dllInstance=GetModuleHandleA(NULL);
 WNDCLASSEXA c={0};c.cbSize=sizeof c;c.lpfnWndProc=windowProc;c.hInstance=dllInstance;c.lpszClassName=className;
 if(!RegisterClassExA(&c)||!registerPreviewClass())return 2;
 for(int k=0;k<2;k++){
  DialogState d={0};d.creating=1;d.blind=k;d.scale=k?800:1000;d.font=wsSkinFont(scaled(&d,16),0);
  HWND w=CreateWindowExA(WS_EX_CONTROLPARENT,className,"World Settings",WS_POPUP|WS_CLIPCHILDREN,
        0,0,scaled(&d,1120),scaled(&d,810),NULL,NULL,dllInstance,&d);
  CHECK(w&&d.page==8&&!d.advanced&&wsMenuMapConcealed(&d)==k);
  CHECK(displayed(w,ID_COUNT)&&!displayed(w,ID_GRID)&&!displayed(w,ID_TAB_WORLD));
  CHECK(IsWindowEnabled(GetDlgItem(w,ID_OVERLAY))==!k);
  SetDlgItemTextA(w,ID_SEED,"123456789");SetDlgItemTextA(w,ID_SPACING,"0");
  CHECK(generatePreview(&d,0));
  CHECK(d.previewCount==24&&d.journalCount==1&&d.previewSettings.mapVisibility==!k);
  char text[64];GetDlgItemTextA(w,ID_RESULT,text,sizeof text);
  CHECK((strcmp(text,"-")==0)==k);
  CHECK(!IsWindowEnabled(GetDlgItem(w,ID_GRID+2))&&!IsWindowEnabled(GetDlgItem(w,ID_GRID+14)));
  CLICK(ID_MODE);CHECK(d.advanced&&d.page==0&&displayed(w,ID_TAB_CLIMATE));
  for(int i=0;i<8;i++){CLICK(ID_TAB_WORLD+i);CHECK(d.page==i);}
  CLICK(ID_TAB_CLIMATE);CHECK(displayed(w,ID_GRID)&&!displayed(w,ID_COUNT));
  SetDlgItemTextA(w,ID_GRID+3,"0");CHECK(!generatePreview(&d,0)&&d.gridError==ID_GRID+3);
  SetDlgItemTextA(w,ID_GRID+3,"3-2");CHECK(!generatePreview(&d,0));
  CLICK(ID_RESET_ROW);CHECK(generatePreview(&d,0));
  SetDlgItemTextA(w,ID_COUNT,"");CLICK(ID_GRID_AUTO);CHECK(generatePreview(&d,0)&&d.previewCount==24);
  SetDlgItemTextA(w,ID_GRID+11,"3-6");CLICK(ID_GRID_APPLY);
  CHECK(generatePreview(&d,0));
  for(int i=0;i<6;i++)CHECK(d.settings.climateMin[i]==3&&d.settings.climateMax[i]==6);
  SetDlgItemTextA(w,ID_GRID+11,"4");CLICK(ID_GRID_APPLY);
  SetDlgItemTextA(w,ID_COUNT,"28");CHECK(!generatePreview(&d,0));
  CLICK(ID_GRID_AUTO);CHECK(generatePreview(&d,0)&&d.settings.islandCount==24);
  WSSettings saved=d.previewSettings;
  CLICK(ID_MODE);CHECK(!d.advanced&&d.page==8&&collect(&d));
  CHECK(!memcmp(&saved,&d.settings,sizeof saved));
  CLICK(ID_ZOOM_IN);CHECK(d.atlasLevel==!k);
  if(!k){
   SendDlgItemMessageA(w,ID_OVERLAY,CB_SETCURSEL,3,0);
   SendMessageA(w,WM_COMMAND,MAKEWPARAM(ID_OVERLAY,CBN_SELCHANGE),0);
   CHECK(d.atlasLayer==3);
  }
  CLICK(ID_REGENERATE);CHECK(d.journalCount==2&&d.previewValid);
  CLICK(ID_HISTORY_PREV);CHECK(d.previewValid&&!memcmp(&saved,&d.previewSettings,sizeof saved));
  CLICK(ID_HISTORY_NEXT);CHECK(d.journalAt==1&&d.previewValid);
  CHECK(wsMenuMapConcealed(&d)==k);
  DestroyWindow(w);DeleteObject(d.font);
 }
 return 0;
}
"""


class EditorNative(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Win32 controls require Windows')
    def test_hidden_editor_against_native_planner(self):
        files = editor_inputs()
        world_atlas.apply_singleplayer_atlas(files)
        self.run_hidden(files, EDITOR)

    def run_hidden(self, files, source):
        compiler = ROOT / '.local/toolchain/ziglang/zig.exe'
        if not compiler.is_file():
            self.skipTest('The native editor check requires the local Zig toolchain')
        # Match the stock host's read-only interface declarations. No module
        # is opened by this test, which does not configure a game root.
        hashes = {**build.old.STOCK_SHA256, 'AnnoDisplay.dll': build.DISPLAY_SHA256}
        names = ('AnnoWelt.dll', 'AnnoFrame.dll', 'AnnoScene.dll', 'AnnoGame.dll', 'View.dll', 'AnnoDisplay.dll')
        pins = ['typedef struct {const wchar_t*name;unsigned char sha256[32];} WSVisibilityModulePin;',
                'static const WSVisibilityModulePin wsVisibilityModulePins[]={']
        for name in names:
            pins.append('{L"%s",{%s}},' % (name, ','.join(map(str, bytes.fromhex(hashes[name])))))
        files['developer/source/engine_resume/ai_loader/visibility_native_pins.h'] = (
            '\n'.join(pins) + '\n};\n').encode()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for name, value in files.items():
                if name.endswith(('.c', '.inc', '.h')):
                    target = path / name
                    target.parent.mkdir(exist_ok=True, parents=True)
                    target.write_bytes(value)
            (path / 'test.c').write_text(source, encoding='ascii')
            command = [str(compiler), 'cc', '-target', 'x86_64-windows-gnu', '-O1', '-g0',
                       '-I', str(path / 'developer/source/runtime_dev3'), '-I', str(path / PRIVATE),
                       '-o', 'test.exe', 'test.c', *build.UNITS[1:], '-lbcrypt', '-luser32', '-lgdi32', '-lkernel32']
            subprocess.run(command, cwd=path, check=True, timeout=180)
            subprocess.run([str(path / 'test.exe')], cwd=path, check=True, timeout=60)
