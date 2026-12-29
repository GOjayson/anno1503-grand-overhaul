"""Single-player preset, code, history and preview compatibility without OS clipboard access."""
from pathlib import Path
import os
import struct
import subprocess
import tempfile
import unittest
import zlib

from test_world_journal import FIXTURE as JOURNAL
from test_world_options_menu import FIELDS, native_compiler
from test_world_options_snapshot import fixture as legacy_snapshot
from anno1503_overhaul import navy_world, world_options_snapshot as snap
from anno1503_overhaul.world_atlas import apply_atlas_editor
from anno1503_overhaul.world_geography import apply_geography
from anno1503_overhaul.world_options import PRIVATE, apply_options, generator_id
from anno1503_overhaul.world_selection2 import apply_selection2
from anno1503_overhaul.world_update2 import apply_geo_codec, apply_geo_fields
from anno1503_overhaul.world_update3 import apply_econ_fields, apply_econ_codec
from anno1503_overhaul.world_fleet3 import apply_fleet3
from anno1503_overhaul.world_resources3 import apply_resources3
from anno1503_overhaul.world_captain import apply_captain


# The old and new builds run in separate processes with their actual generator IDs.
# Share the clipboard and dialog spies from the existing journal fixture.
DRIVER = r'''
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#else
#define __stdcall
#endif
#undef __declspec
#define __declspec(x)
#include "world_backend.h"
#include "menu_presets_codec.inc"
''' + JOURNAL[JOURNAL.index('typedef WSWorldSettings'):JOURNAL.index('static WSSettings options(')].replace(
    'clipboard[1024]', 'clipboard[8192]') + r'''
#define WS_LIMIT 128
typedef int32_t LONG;
#define InterlockedIncrement(p) (++*(p))
#define InterlockedCompareExchange(p,a,b) (*(p))
#define MemoryBarrier() ((void)0)
static uint32_t planCount;
static WSPlanIsland planned[WS_LIMIT];
#include "preview_state.inc"
#define CHECK(e) do{if(!(e)){fprintf(stderr,"%d %s\n",__LINE__,#e);return 1;}}while(0)
int main(int argc,char **argv){
#ifdef _WIN32
 _setmode(_fileno(stdin),_O_BINARY);
 _setmode(_fileno(stdout),_O_BINARY);
#endif
 CHECK(argc==2);
 const char*op=argv[1];
 WSSettings s;
 char text[WS_PRESET_MAX_BYTES+1];
 if(!strcmp(op,"preset-read")||!strcmp(op,"code-read")){
  size_t n=fread(text,1,sizeof text,stdin);
  memset(&s,0xa5,sizeof s);WSSettings before=s;
  int ok=!strcmp(op,"preset-read")?wsPresetDecode(text,(uint32_t)n,&s):wsCodeDecode(text,n,&s);
  if(!ok){CHECK(!memcmp(&s,&before,sizeof s));return 2;}
  CHECK(fwrite(&s,1,sizeof s,stdout)==sizeof s);
  return 0;
 }
 CHECK(fread(&s,1,sizeof s,stdin)==sizeof s && s.size==sizeof s);
 if(!strcmp(op,"code")){
  char code[WS_CODE_CAP];WSSettings pasted;
  CHECK(wsCodeEncode(&s,code));
  CHECK(wsCodeCopy(1,&s)&&wsCodePaste(1,&pasted)&&!memcmp(&s,&pasted,sizeof s));
  CHECK(!locked&&!opened&&!allocated);
  fputs(code,stdout);return 0;
 }
 if(!strcmp(op,"preset")){
  uint32_t n=0;
  CHECK(wsPresetEncode(&s,text,WS_PRESET_MAX_BYTES,&n));
  CHECK(n<WS_PRESET_MAX_BYTES && text[n]==0);
  CHECK(!wsPresetEncode(&s,text,n,&n));
  CHECK(wsPresetEncode(&s,text,WS_PRESET_MAX_BYTES,&n));
  CHECK(fwrite(text,1,n,stdout)==n);return 0;
 }
 if(!strcmp(op,"validate"))return wsAdvancedValidateSettings(&s,NULL,0)?0:2;
 if(!strcmp(op,"snapshot")){
  planCount=(uint32_t)s.islandCount;CHECK(planCount>0&&planCount<=WS_LIMIT);
  CHECK(fread(planned,sizeof planned[0],planCount,stdin)==planCount);
  wsPreviewRemember(&s,s.mapSeed);
  CHECK(wsPreviewMatches(&s,s.mapSeed,planned,planCount));
#ifdef WS_GEO_ID
  s.geo.pins[127].rotation^=1u;
  CHECK(!wsPreviewMatches(&s,s.mapSeed,planned,planCount));
#endif
  WSPreviewSnapshot out;
  CHECK(WorldSettingsPreviewSnapshotSize()==sizeof out && WorldSettingsCopyPreviewSnapshot(&out)==sizeof out);
  CHECK(fwrite(&out,1,sizeof out,stdout)==sizeof out);return 0;
 }
#ifdef WS_GEO_ID
 if(!strcmp(op,"history")){
  DialogState d={.window=1,.settings=s};
  CHECK(generatePreview(&d,0));
  WSSettings edit=s;edit.mapSeed=2;
  edit.geo.pins[0]=(WSGeoPin){11,10,88,96,3};
  d.settings=edit;CHECK(generatePreview(&d,1));
  d.settings.geo.pins[0].x=104;CHECK(generatePreview(&d,0));
  edit.geo.pins[0].x=104;
  CHECK(d.journalCount==2 && wsCodeCopy(1,&edit));
  d.settings=s;d.settings.mapVisibility=0;CHECK(generatePreview(&d,1));
  wsJournalCommand(&d,ID_PASTE_WORLD);
  CHECK(prompts==1 && !applications && !d.previewSettings.mapVisibility);
  allow=1;wsJournalCommand(&d,ID_PASTE_WORLD);
  CHECK(prompts==2 && applications==1 && !memcmp(&edit,&d.previewSettings,sizeof edit));
  wsJournalCommand(&d,ID_HISTORY_PREV);
  CHECK(!d.previewSettings.mapVisibility && !d.previewSettings.geo.pins[0].flags);
  wsJournalCommand(&d,ID_HISTORY_PREV);
  CHECK(!memcmp(&edit,&d.previewSettings,sizeof edit));
  WSSettings hidden=edit;hidden.mapVisibility=0;
  CHECK(wsCodeCopy(1,&hidden));wsJournalCommand(&d,ID_PASTE_WORLD);
  CHECK(!memcmp(&edit,&d.previewSettings,sizeof edit));
  CHECK(!locked&&!opened&&!allocated);return 0;
 }
#endif
 return 3;
}
'''


def expanded(data=None, **changes):
    """Expand a known v6 fixture independently of the staged C defaults."""
    legacy = bytearray(data if data is not None else legacy_snapshot())
    struct.pack_into('<I', legacy, 0, snap.GEO_SNAPSHOT_SIZE)
    struct.pack_into('<I', legacy, 16, snap.GEO_SETTINGS_SIZE)
    defaults = {k: 128 if k.startswith(('emptyMax', 'emptySizeMax', 'volcanoMax')) else 0 for k in snap.GEO_FIELDS}
    for key, value in changes.items():
        defaults[key] = value
    tail = struct.pack(f'<{len(snap.GEO_FIELDS)}i', *defaults.values())
    return legacy[:snap.ROWS_OFFSET] + tail + legacy[snap.ROWS_OFFSET:]


def settings(**changes):
    original = {key: changes.pop(key) for key in list(changes) if key in FIELDS}
    return expanded(legacy_snapshot(**original), **changes)[16:16+snap.GEO_SETTINGS_SIZE]


def economy(data=None, **changes):
    base = bytearray(expanded() if data is None else data)
    fields = {k: 128 if k.startswith('resourceMax') else 0 for k in snap.ECON_FIELDS}
    fields.update(changes)
    base[3216:3216] = struct.pack('<73i', *fields.values())
    struct.pack_into('<I', base, 16, 3492)
    struct.pack_into('<I', base, 0, 9140)
    return base


class GeoFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.executables = {}
        sources = apply_options(navy_world._original_sources())
        apply_atlas_editor(sources)
        for build in ('v6', 'v7', 'navy', 'v8', 'v8full'):
            files = dict(sources)
            if build != 'v6':
                apply_geo_fields(files, navy=build in ('navy', 'v8full'))
                apply_selection2(files)
                apply_geography(files)
                apply_geo_codec(files)
            if build.startswith('v8'):
                full = build == 'v8full'
                if full:
                    apply_captain(files)
                apply_econ_fields(files, food=full)
                apply_resources3(files, food=full)
                apply_fleet3(files, navy=full)
                apply_econ_codec(files)
            work = Path(temp.name) / build
            work.mkdir()
            for name in ('world_backend.h', 'advanced_settings.h', 'island_quotas.h', 'menu_presets_codec.inc',
                         'menu_journal.inc', 'preview_state.inc', 'geo_settings.inc', 'geo_validation.inc',
                         'econ_settings.inc', 'econ_validation.inc'):
                if PRIVATE + name in files:
                    (work / name).write_bytes(files[PRIVATE + name])
            (work / 'fixture.c').write_text(DRIVER, encoding='ascii')
            exe = work / ('formats.exe' if os.name == 'nt' else 'formats')
            cls.executables[build] = exe
            cmd = [*native_compiler(), '-std=c11', '-O2', '-Werror', '-Wall', '-Wextra',
                   '-Wno-unused-function', '-Wno-misleading-indentation', 'fixture.c', '-o', str(exe)]
            result = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=90)
            if result.returncode:
                raise AssertionError(result.stderr)

    def invoke(self, action, data, build='v7', reject=False):
        result = subprocess.run([str(self.executables[build]), action], input=data, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2 if reject else 0, (build, action, result.stderr))
        return result.stdout

    def test_v6_presets_and_codes_keep_all_91_choices_and_default_the_extension(self):
        old = legacy_snapshot(climateMin0=1, islandSizeMax17=2, mapVisibility=0, layoutStyle=2)
        expected = expanded(old)[16:16+snap.GEO_SETTINGS_SIZE]
        for kind in ('preset', 'code'):
            data = self.invoke(kind, old[16:snap.ROWS_OFFSET], 'v6')
            self.assertIn(generator_id().encode(), data)
            for build in ('v7', 'navy'):
                restored = self.invoke(kind+'-read', data, build)
                self.assertEqual(restored, expected)
                self.invoke('validate', restored, build)
                updated = self.invoke(kind, restored, build)
                self.assertIn(b'ws7-', updated)
                self.assertEqual(self.invoke(kind+'-read', updated, build), expected)
                self.invoke(kind+'-read', updated, 'v6', reject=True)

    def test_edited_history_and_hidden_reveal_consent(self):
        self.invoke('history', settings())

    def test_economy_migrates_both_earlier_editor_generations(self):
        old = legacy_snapshot(climateMin0=1, mapVisibility=0)
        for build, data in [('v6', old), ('v7', expanded(old, laneWidth=32, climatePlacement=1))]:
            expected = economy(expanded(old) if build == 'v6' else data)[16:3508]
            for kind in ('preset', 'code'):
                raw = self.invoke(kind, data[16:384 if build == 'v6' else 3216], build)
                for target in ('v8', 'v8full'):
                    restored = self.invoke(kind+'-read', raw, target)
                    self.assertEqual(restored, expected)
                    self.invoke('validate', restored, target)

    def test_first_v8_presets_and_codes_keep_automatic_and_manual_resources(self):
        first = b'ws8-def2183e493778cdebf24c40b4ce6acb6b2af7fb117732b377e483ba28267738'
        unknown = first[:-1] + b'9'

        def with_crc(body):
            return body + f'.{zlib.crc32(body):08X}'.encode()

        for mode in (0, 1):
            options = economy(resourceOverride=mode, resourceMin10=1, resourceMax10=3, resourceRate14=3,
                              foodGuarantees=5, customFleet=1, customMoney=88245, individualCargo=1,
                              shipType0=1505, shipLevel0=8, shipType1=1501, shipLevel1=3,
                              shipFood0=25, shipFood1=40, shipBricks2=50)[16:16+snap.ECON_SETTINGS_SIZE]
            preset = self.invoke('preset', options, 'v8full')
            code = self.invoke('code', options, 'v8full')
            current = preset.splitlines()[1].removeprefix(b'GENERATOR=')
            self.assertNotEqual(current, first)
            self.assertTrue(code.startswith(b'A1503-3.' + current + b'.'))
            # Both v8 writers use the same fields. The checksum covers the original header too.
            old_preset = preset.replace(current, first, 1)
            old_body = code[:-9].replace(current, first, 1)
            for kind, raw, expected in (('preset', old_preset, preset), ('code', with_crc(old_body), code)):
                for target in ('v8', 'v8full'):
                    with self.subTest(mode=mode, format=kind, target=target):
                        restored = self.invoke(kind+'-read', raw, target)
                        self.assertEqual(restored, options)
                        self.invoke('validate', restored, target, reject=target == 'v8')
                        self.assertEqual(self.invoke(kind, restored, target), expected)
            self.invoke('code-read', old_body+code[-9:], 'v8full', reject=True)
            self.invoke('code-read', with_crc(old_body.replace(first, unknown)), 'v8full', reject=True)
            self.invoke('code-read', with_crc(old_body[:-1]), 'v8full', reject=True)
            self.invoke('preset-read', old_preset.replace(first, unknown), 'v8full', reject=True)
            self.invoke('preset-read', old_preset.replace(b'shipBricks2=50\n', b''), 'v8full', reject=True)

    def test_economy_preserves_active_and_inactive_choices(self):
        data = economy(resourceOverride=1, resourceMin3=1, resourceMax3=2, resourceRate14=4,
                       mineralCap=2, cropCap=3, foodGuarantees=37, customFleet=1, customMoney=99999,
                       shipType0=1505, shipType1=1501, shipLevel1=10, shipCannons1=12,
                       individualCargo=1, shipBricks1=150, shipTools0=275, shipWood2=300)
        self.assertEqual(self.invoke('snapshot', data[16:], 'v8full'), data)
        self.assertEqual(snap.decode(data)['settings']['customMoney'], 99999)
        options = data[16:3508]
        self.invoke('history', options, 'v8full')
        self.invoke('validate', options, 'v8full')
        self.invoke('validate', options, 'v8', reject=True)
        for kind in ('preset', 'code'):
            encoded = self.invoke(kind, options, 'v8full')
            self.assertIn(b'ws8-', encoded)
            self.assertEqual(self.invoke(kind+'-read', encoded, 'v8'), options)
            self.invoke(kind+'-read', encoded[:-1], 'v8', reject=True)
            self.invoke(kind+'-read', encoded, 'v7', reject=True)

    def test_economy_rejects_bad_inputs_before_preview(self):
        for change in (dict(customMoney=100001),dict(customFleet=1, shipType0=1501),
                       dict(customFleet=1, shipType0=1502, shipType2=1506),
                       dict(customFleet=1, shipType0=1505, shipCannons0=5),
                       dict(shipLevel1=11), dict(cropCap=11), dict(mineralCap=6),
                       dict(resourceOverride=1, resourceMax9=1, resourceMin9=2),
                       dict(resourceRate1=5), dict(foodGuarantees=64),
                       dict(individualCargo=1, shipWood0=151, shipTools0=1)):
            with self.subTest(change=change):
                data = economy(**change)
                self.invoke('validate', data[16:3508], 'v8full', reject=True)
                with self.assertRaises(ValueError):
                    snap.decode(data)

    def test_capacity_all_words_caps_crc_and_field_order(self):
        names = [*FIELDS, *snap.GEO_FIELDS]
        extreme = struct.pack('<800I', 3200, *([0xFFFFFFFF if k in ('cultures', 'factions', 'mapSeed',
            'disasterMask', 'disasterFrequency', 'disasterSeverity') else 0x80000000 for k in names]))
        code = self.invoke('code', extreme)
        prefix, payload, checksum = code.rsplit(b'.', 2)
        self.assertTrue(prefix.startswith(b'A1503-2.ws7-'))
        self.assertEqual(len(payload), 7*len(names))
        self.assertEqual(checksum, f'{zlib.crc32(code[:-9]):08X}'.encode())
        self.assertEqual(self.invoke('code-read', code), extreme)
        preset = self.invoke('preset', extreme)
        self.assertTrue(preset.startswith(b'ANNO1503_WORLD_PRESET 7\nGENERATOR=ws7-'))
        self.assertLess(len(preset), 32768)
        self.assertEqual([line.split('=')[0] for line in preset.decode().splitlines()[2:-1]], names)
        self.assertEqual(self.invoke('preset-read', preset.replace(b'\n', b'\r\n')), extreme)
        self.invoke('validate', extreme, reject=True)

    def test_bad_envelopes_do_not_partly_apply_new_values(self):
        data = settings(layoutStyle=10, groupMax=4, pin5_flags=11, pin5_templateIndex=443, pin5_rotation=3)
        code, preset = (self.invoke(op, data) for op in ('code', 'preset'))
        self.assertEqual(self.invoke('code-read', code), data)
        self.assertEqual(self.invoke('preset-read', preset), data)
        body = code[:-9]
        for damaged in (body[:-1], body+b'A', body.replace(b'ws7-', b'ws6-'),
                        body.replace(b'A1503-2', b'A1503-1'), body+b'A'*5600):
            self.invoke('code-read', damaged+f'.{zlib.crc32(damaged):08X}'.encode(), reject=True)
        self.invoke('code-read', code[:-1]+b'!', reject=True)
        for damaged in (preset[:-5], preset.replace(b'ws7-', b'ws6-'), preset.replace(b'pin5_flags', b'pin4_flags'),
                        preset.replace(b'pin5_rotation=3\n', b''), preset+b'END\n', b'X'*32769):
            self.invoke('preset-read', damaged, reject=True)

    def test_hidden_pins_invalid_controls_and_captain_gating(self):
        for changes in (dict(pin5_flags=11, mapVisibility=0), dict(pin6_flags=3),
                        dict(pin1_flags=2), dict(pin1_flags=3, pin1_x=15),
                        dict(pin1_templateIndex=3), dict(pin1_flags=4, pin1_rotation=4),
                        dict(climatePlacement=7), dict(climateRegion3=10),
                        dict(groupCount=17), dict(layoutStyle=10, groupMin=3, groupCount=4),
                        dict(emptyMin0=3, emptyMax0=2), dict(volcanoMin=7),
                        dict(captainLevel=11), dict(captainLevel=-1)):
            with self.subTest(changes=changes):
                self.invoke('validate', settings(**changes), reject=True)
        for level in (1, 10):
            data = settings(captainLevel=level)
            self.invoke('validate', data, 'navy')
            for kind in ('code', 'preset'):
                packed = self.invoke(kind, data, 'navy')
                self.assertEqual(self.invoke(kind+'-read', packed), data)
                self.invoke('validate', data, reject=True)

    def test_native_snapshot_relocation_and_legacy_diagnostics(self):
        legacy = legacy_snapshot()
        self.assertEqual(self.invoke('snapshot', legacy[16:], 'v6'), legacy)
        original = snap.decode(legacy)
        self.assertNotIn('climatePlacement', original['settings'])
        current = expanded(legacy_snapshot(layoutStyle=12), climatePlacement=6, climateRegion3=9,
                           pin5_flags=11, pin5_templateIndex=5, pin5_x=640, captainLevel=10)
        self.assertEqual(self.invoke('snapshot', current[16:], 'navy'), current)
        new = snap.decode(current)
        self.assertEqual(original['islands'], new['islands'])
        self.assertEqual(original['plan_sha256'], new['plan_sha256'])
        self.assertEqual((len(legacy), len(current)), (6016, 8848))
        self.assertEqual([new['settings'][k] for k in ('captainLevel','climateRegion3','pin5_x')], [10,9,640])

    def test_snapshot_rejects_stale_locks_hidden_edits_and_bad_lengths(self):
        for changes in (dict(pin1_flags=1, pin1_templateIndex=2), dict(pin1_flags=3, pin1_templateIndex=1),
                        dict(pin1_flags=1, pin1_templateIndex=1, pin1_rotation=3),
                        dict(pin6_flags=1), dict(pin127_rotation=1), dict(volcanoMax=129),
                        dict(captainLevel=11), dict(emptySizeMin17=3, emptySizeMax17=2)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                snap.decode(expanded(**changes))
        with self.assertRaises(ValueError):
            snap.decode(expanded(legacy_snapshot(mapVisibility=0), pin0_flags=1))
        empty = bytearray(snap.GEO_SNAPSHOT_SIZE)
        struct.pack_into('<I', empty, 0, len(empty))
        self.assertEqual(snap.decode(empty)['state_name'], 'absent')
        empty[-1] = 1
        for data in (empty, expanded()[:-1], expanded()[:6016], expanded()+b'\0'):
            with self.assertRaises(ValueError):
                snap.decode(data)
