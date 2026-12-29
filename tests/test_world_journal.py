"""Exercise the native single-player history and world codes without OS clipboard access."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_world_options_menu import DRIVER, FIELDS, NATIVE, native_compiler


FIXTURE = r'''
#include <wchar.h>
#include "advanced_settings.h"
#undef WS_WORLD_OPTIONS_GENERATOR
#define WS_WORLD_OPTIONS_GENERATOR "ws6-0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
#include "menu_presets_codec.inc"

typedef WSWorldSettings WSSettings;
typedef int HWND;
typedef void *HGLOBAL;
enum {ID_COPY_WORLD=1,ID_PASTE_WORLD,ID_HISTORY_PREV,ID_HISTORY_NEXT,GMEM_MOVEABLE,
      CF_UNICODETEXT,WS_PREVIEW_TIMER,MB_YESNO=1,MB_ICONQUESTION=2,MB_DEFBUTTON2=4,IDYES=6};
typedef struct DialogState {
 HWND window;
 int previewValid,previewBusy,creating,done;
 WSSettings settings,previewSettings;
 WSSettings journal[10];
 int journalCount,journalAt,journalReplay;
} DialogState;

static wchar_t clipboard[1024];
static size_t bytes;
static int enabled[5],allow,prompts,applications,busy,locked,opened,allocated;
static unsigned badSeed=9000;
static void *GlobalAlloc(int flags,size_t count){
 (void)flags;
 if(count>sizeof clipboard)return NULL;
 ++allocated;
 bytes=count;
 return malloc(bytes);
}
static void GlobalFree(void *p){--allocated;free(p);}
static void *GlobalLock(void *p){++locked;return p;}
static void GlobalUnlock(void *p){(void)p;--locked;}
static int OpenClipboard(HWND w){(void)w;if(busy)return 0;++opened;return 1;}
static int EmptyClipboard(void){clipboard[0]=0;return 1;}
static void *SetClipboardData(int format,void *data){
 if(format!=CF_UNICODETEXT)return NULL;
 memcpy(clipboard,data,bytes);GlobalFree(data);return clipboard;
}
static void *GetClipboardData(int format){(void)format;return clipboard;}
static size_t GlobalSize(void *p){(void)p;return bytes;}
static void CloseClipboard(void){--opened;}
static int MessageBoxA(HWND w,const char *a,const char *b,int flags){
 (void)w;(void)a;(void)b;
 if(!(flags&MB_DEFBUTTON2))abort();
 ++prompts;
 return allow?IDYES:0;
}
static void KillTimer(HWND w,int timer){(void)w;(void)timer;}
static HWND GetDlgItem(HWND w,int id){(void)w;return id;}
static void EnableWindow(HWND w,int value){enabled[w]=value;}
static void status(DialogState *d,const char *text){(void)d;(void)text;}
static int collect(DialogState *d){(void)d;return 1;}
static int wsMenuMapConcealed(DialogState *d){return !d->settings.mapVisibility;}
static int WorldSettingsValidateSettings(const WSSettings *s,char *error,uint32_t cap){
 return wsAdvancedValidateSettings(s,error,cap);
}
static void wsMenuApplySettings(DialogState *d,const WSSettings *s){
 if(d->previewValid)abort();
 ++applications;
 d->settings=*s;
}
static int generatePreview(DialogState *d,int regenerate);
static void invalidatePreview(DialogState *d);
#include "menu_journal.inc"
static void invalidatePreview(DialogState *d){
 d->previewValid=0;
 wsJournalButtons(d);
}
static int generatePreview(DialogState *d,int regenerate){
 invalidatePreview(d);
 if(d->settings.mapSeed==badSeed)return 0;
 d->previewSettings=d->settings;
 d->previewValid=1;
 wsJournalRecord(d,regenerate);
 return 1;
}
static WSSettings options(uint32_t seed,int visible){
 WSSettings s={.size=sizeof s,.mapSeed=seed,.mapVisibility=visible,.startClimate=-1,.startIsland=-1,
  .islandCount=24,.worldSize=2048,.maxPolar=128,.maxTemperate=128,.maxTropical=128,.disasterSeverity=341};
 for(int i=0;i<6;++i)s.climateMax[i]=128;
 for(int i=0;i<18;++i)s.islandSizeMax[i]=128;
 return s;
}
#define CHECK(expr) do{ if(!(expr)){fprintf(stderr,"%d: %s\n",__LINE__,#expr);return 1;} }while(0)
int main(int argc,char **argv){
 if(argc!=2)return 2;
 DialogState d={.window=1};
 if(!strcmp(argv[1],"fields")){
  WSSettings s=options(UINT32_MAX,1),decoded;
  for(size_t i=0;i<WS_CODE_FIELDS;++i){
   uint32_t v=i==13u?UINT32_MAX:(uint32_t)(i*11u);
   if(i==14u||i==15u)v=UINT32_MAX;
   memcpy((char*)&s+wsPresetFields[i].offset,&v,sizeof v);
  }
  char code[WS_CODE_CAP];
  CHECK(wsCodeEncode(&s,code));
  CHECK(wsCodeDecode(code,strlen(code),&decoded));
  CHECK(!memcmp(&s,&decoded,sizeof s));
  puts(code);
  /* The maximum-length representation must include the final NUL. */
  for(size_t i=0;i<WS_CODE_FIELDS;++i){
   uint32_t v=wsPresetFields[i].unsignedValue?UINT32_MAX:0x80000000u;
   memcpy((char*)&s+wsPresetFields[i].offset,&v,sizeof v);
  }
  CHECK(wsCodeEncode(&s,code) && strlen(code)==WS_CODE_CAP-1u);
  CHECK(wsCodeDecode(code,strlen(code),&decoded) && !memcmp(&s,&decoded,sizeof s));
 }else if(!strcmp(argv[1],"malformed")){
  char text[1024];
  WSSettings s=options(17u,2),original=s;
  while(fgets(text,sizeof text,stdin)){
   CHECK(!wsCodeDecode(text,strcspn(text,"\r\n"),&s));
   CHECK(!memcmp(&original,&s,sizeof s));
  }
 }else if(!strcmp(argv[1],"history")){
  wsJournalButtons(&d);
  CHECK(!enabled[ID_HISTORY_PREV] && !enabled[ID_HISTORY_NEXT] && !enabled[ID_COPY_WORLD]);
  for(unsigned i=0;i<15;++i){
   d.settings=options(i,1);
   d.settings.cargoWood=(int)i;
   d.settings.islandSizeMax[17]=128-(int)i;
   CHECK(generatePreview(&d,1));
  }
  CHECK(d.journalCount==10 && d.journalAt==9 && enabled[ID_COPY_WORLD]);
  d.settings.cargoWood=55;
  CHECK(generatePreview(&d,0));
  for(int i=13;i>=5;--i){
   CHECK(enabled[ID_HISTORY_PREV]);
   wsJournalCommand(&d,ID_HISTORY_PREV);
   CHECK(d.previewSettings.mapSeed==(unsigned)i && d.previewSettings.cargoWood==i);
   CHECK(d.previewSettings.islandSizeMax[17]==128-i);
  }
  CHECK(!enabled[ID_HISTORY_PREV] && enabled[ID_HISTORY_NEXT]);
  for(int i=6;i<=14;++i)wsJournalCommand(&d,ID_HISTORY_NEXT);
  CHECK(d.previewSettings.cargoWood==55 && !enabled[ID_HISTORY_NEXT]);
  wsJournalCommand(&d,ID_HISTORY_PREV);
  d.settings=options(badSeed,0);
  CHECK(!generatePreview(&d,1) && d.journalCount==10 && !enabled[ID_COPY_WORLD]);
  allow=1;
  wsJournalCommand(&d,ID_HISTORY_PREV);
  CHECK(d.previewSettings.mapSeed==13u);
  d.settings.mapSeed=99;
  CHECK(generatePreview(&d,1));
  CHECK(!enabled[ID_HISTORY_NEXT] && d.journal[9].mapSeed==99u);
 }else if(!strcmp(argv[1],"clipboard")){
  d.settings=options(UINT32_MAX,1);
  CHECK(generatePreview(&d,0));
  wsJournalCommand(&d,ID_COPY_WORLD);
  CHECK(bytes>0 && wcslen(clipboard)<256u);
  d.settings=options(0u,0);
  CHECK(generatePreview(&d,1));
  wsJournalCommand(&d,ID_HISTORY_PREV);
  wsJournalCommand(&d,ID_PASTE_WORLD);
  CHECK(prompts==2 && !applications && d.previewSettings.mapSeed==0u);
  allow=1;
  wsJournalCommand(&d,ID_PASTE_WORLD);
  CHECK(prompts==3 && applications==1 && d.previewSettings.mapSeed==UINT32_MAX);
  CHECK(d.journalCount==3);
  wsJournalCommand(&d,ID_HISTORY_PREV);
  CHECK(!d.previewSettings.mapVisibility);
  wsJournalCommand(&d,ID_HISTORY_NEXT);
  CHECK(prompts==4 && d.previewSettings.mapVisibility);
  d.settings.mapSeed=50;
  wsJournalCommand(&d,ID_COPY_WORLD);
  d.settings=d.previewSettings;
  WSSettings target;
  CHECK(wsCodePaste(1,&target) && target.mapSeed==UINT32_MAX);
  --bytes;
  CHECK(!wsCodePaste(1,&target));
  ++bytes;
  clipboard[0]=0x100u;
  CHECK(!wsCodePaste(1,&target));
  busy=1;
  CHECK(!wsCodeCopy(1,&target) && !wsCodePaste(1,&target));
 }else if(!strcmp(argv[1],"rollback")){
  d.settings=options(0u,0);
  CHECK(generatePreview(&d,0));
  WSSettings invalid=options(100,0);
  invalid.startIsland=3;
  CHECK(wsCodeCopy(1,&invalid));
  wsJournalCommand(&d,ID_PASTE_WORLD);
  CHECK(!applications && d.previewValid && d.previewSettings.mapSeed==0u);
  invalid=options(badSeed,0);
  CHECK(wsCodeCopy(1,&invalid));
  wsJournalCommand(&d,ID_PASTE_WORLD);
  CHECK(applications==2 && d.previewValid && d.previewSettings.mapSeed==0u);
  CHECK(d.journalCount==1 && !enabled[ID_HISTORY_PREV] && !enabled[ID_HISTORY_NEXT]);
 }else return 2;
 CHECK(!opened && !locked && !allocated);
 return 0;
}
'''


class WorldJournalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        source = Path(temp.name) / 'journal.c'
        cls.exe = source.with_suffix('.exe' if os.name == 'nt' else '')
        types = DRIVER.split('#define WS_WORLD_OPTIONS_GENERATOR', 1)[0]
        source.write_text(types + FIXTURE, encoding='utf-8')
        command = [*native_compiler(), '-std=c11', '-O2', '-Werror', '-Wall', '-Wextra',
                   '-Wno-unused-function', '-Wno-misleading-indentation', '-I', str(NATIVE),
                   '-I', str(NATIVE.parent / 'world_atlas'), str(source), '-o', str(cls.exe)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise AssertionError(result.stderr)

    def check_native(self, case, data=''):
        result = subprocess.run([str(self.exe), case], input=data, capture_output=True,
                                text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_roundtrip_fields_and_unsigned_boundary_values(self):
        code = self.check_native('fields')
        header, generator, payload, check = code.split('.')
        self.assertEqual((header, generator), ('A1503-1', 'ws6-' + '0123456789abcdef' * 4))
        self.assertEqual(check, f"{zlib.crc32(code[:-9].encode()):08X}")
        values = []
        value = shift = 0
        for letter in payload:
            n = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'.index(letter)
            value |= (n & 31) << shift
            shift += 5
            if n < 32:
                field = FIELDS[len(values)]
                if field not in {'cultures', 'factions', 'mapSeed', 'disasterMask',
                                 'disasterFrequency', 'disasterSeverity'}:
                    value = (value >> 1) ^ -(value & 1)
                values.append(value)
                value = shift = 0
        expected = [i * 11 for i in range(len(FIELDS))]
        expected[13:16] = [4294967295, -1, -1]
        self.assertEqual(values, expected)

    def test_bad_checksums_generator_and_noncanonical_digits(self):
        valid = self.check_native('fields')
        prefix, payload, _ = valid.rsplit('.', 2)
        invalid = [valid[:-1], valid + 'A', valid[::-1], valid[:-2] + '??']
        for body in (prefix.replace('ws6', 'ws7') + '.' + payload,
                     prefix.replace('A1503-1', 'A1503-2') + '.' + payload,
                     *(prefix + '.' + p for p in (payload[1:], payload + 'A', 'gA' + payload[1:],
                                                  'ggggggE' + payload[1:], '!' + payload[1:]))):
            invalid.append(body + f'.{zlib.crc32(body.encode()):08X}')
        self.check_native('malformed', '\n'.join(invalid) + '\n')

    def test_history_eviction_edit_branch_and_failed_regeneration(self):
        self.check_native('history')

    def test_clipboard_limits_stale_copy_and_concealed_restore(self):
        self.check_native('clipboard')

    def test_invalid_start_and_failed_build_keep_last_valid_preview(self):
        self.check_native('rollback')
