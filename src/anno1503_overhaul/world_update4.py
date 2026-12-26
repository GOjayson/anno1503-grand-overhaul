"""Living World schema, v8 imports and game-owned runtime policy."""
from hashlib import sha256

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace
from .world_options_snapshot import (ECON_SETTINGS_SIZE, ECON_SNAPSHOT_SIZE, LIVING_FIELDS,
                                     LIVING_LIMITS, LIVING_SETTINGS_SIZE, LIVING_SNAPSHOT_SIZE)


def _header():
    names = ','.join(LIVING_FIELDS)
    guards = '||\n    '.join(f'(uint32_t)l->{k}>{v}u' for k, v in LIVING_LIMITS.items())
    return f'''#ifndef WS_LIVING_SETTINGS
#define WS_LIVING_SETTINGS
typedef struct WSLiving {{int32_t {names};}} WSLiving;
_Static_assert(sizeof(WSLiving)=={len(LIVING_FIELDS)*4},"Living World ABI");
const WSLiving *WorldSettingsLiving(void);
const WSLiving *WorldSettingsLivingFor(void *world);
uint32_t *WorldSettingsLivingState(void);
uint32_t wsLivingTeamMask(uint32_t viewer);
static inline __attribute__((unused)) int wsLivingValid(const WSLiving*l){{
 if(!l||{guards})return 0;
 if((l->shipSight&&l->shipSight<8)||(l->militarySight&&l->militarySight<8)||
    (l->buildingSight&&l->buildingSight<8))return 0;
 const int places[8]={{{','.join(f'l->seatStart{i}' for i in range(8))}}};
 for(int i=0;i<8;i++)if(places[i])for(int j=0;j<i;j++)if(places[i]==places[j])return 0;
 return 1;
}}
#endif
'''.encode()


def apply_living_fields(files):
    files[PRIVATE+'living_settings.inc'] = _header()
    key = PRIVATE+'world_backend.h'
    data = replace(files[key], b'#include "econ_settings.inc"',
                   b'#include "econ_settings.inc"\n#include "living_settings.inc"', 'living definitions')
    files[key] = replace(data, b' WSEconomy econ;', b' WSEconomy econ;\n WSLiving living;', 'v9 controls')
    for name in ('advanced_settings.h', 'preview_state.inc'):
        key = PRIVATE+name
        files[key] = replace(files[key], f'sizeof(WSWorldSettings)=={ECON_SETTINGS_SIZE}'.encode(),
                             f'sizeof(WSWorldSettings)=={LIVING_SETTINGS_SIZE}'.encode(), 'v9 settings size')
    key = PRIVATE+'preview_state.inc'
    files[key] = replace(files[key], f'sizeof(WSPreviewSnapshot)=={ECON_SNAPSHOT_SIZE}'.encode(),
                         f'sizeof(WSPreviewSnapshot)=={LIVING_SNAPSHOT_SIZE}'.encode(), 'v9 preview size')
    key = PRIVATE+'advanced_settings.h'
    files[key] = replace(files[key], b' if(!reason)reason=wsEconValidate(s);',
                         b' if(!reason)reason=wsEconValidate(s);\n'
                         b' if(!reason&&!wsLivingValid(&s->living))reason="Check sight ranges and duplicate starting positions.";',
                         'living bounds')


def apply_living_codec(files):
    ident = sha256(b'Living World 1\0'+files[PRIVATE+'living_settings.inc'])
    for name in ('geo_placement.inc', 'island_choice.inc'):
        ident.update(files[PRIVATE+name])
    key = PRIVATE+'menu_presets_codec.inc'
    data = replace(files[key], b'static const char wsPresetHeader[]=',
                   b'#define WS_LIVING_ID "ws9-'+ident.hexdigest().encode()+b'"\n'
                   b'static const char wsPresetHeader[]="ANNO1503_WORLD_PRESET 9\\nGENERATOR=" WS_LIVING_ID "\\n";\n'
                   b'static const char wsPresetV8Header[]=', 'v9 presets')
    fields = ',\n'.join(' {"%s",offsetof(WSWorldSettings,living)+%du,0}' % (name, 4*i)
                        for i, name in enumerate(LIVING_FIELDS))
    end = b' {"shipBricks2",offsetof(WSWorldSettings,econ)+288u,0}'
    data = replace(data, end, end+b',\n'+fields.encode(), 'named living fields')
    files[key] = replace(data, b'  at=sizeof(wsPresetFirst)-1;',
                         b'  at=sizeof(wsPresetFirst)-1;fields=offsetof(WSWorldSettings,living)/4u-1;\n'
                         b' }else if(n>=sizeof(wsPresetV8Header)-1&&!memcmp(canonical,wsPresetV8Header,sizeof(wsPresetV8Header)-1)){\n'
                         b'  at=sizeof(wsPresetV8Header)-1;fields=offsetof(WSWorldSettings,living)/4u-1;',
                         'zero default v8 imports')
    key = PRIVATE+'menu_journal.inc'
    data = replace(files[key], b'static const char wsCodeHeader[] = ',
                   b'static const char wsCodeHeader[] = "A1503-4." WS_LIVING_ID ".";\n'
                   b'static const char wsCodeV8Header[] = ', 'v9 world codes')
    files[key] = replace(data, b'  at=sizeof wsCodeFirst-1;',
                         b'  at=sizeof wsCodeFirst-1;fields=offsetof(WSWorldSettings,living)/4u-1;\n'
                         b' }else if(length>=sizeof wsCodeV8Header-1&&!memcmp(text,wsCodeV8Header,sizeof wsCodeV8Header-1)){\n'
                         b'  at=sizeof wsCodeV8Header-1;fields=offsetof(WSWorldSettings,living)/4u-1;',
                         'read both v8 codes')


def apply_living_memory(files, unified):
    key = PRIVATE+'disaster_policy.inc'
    data = replace(files[key], b'active,provisional;} WSDisasterContext;',
                   b'active,provisional;WSLiving living;uint32_t state[64];} WSDisasterContext;', 'per-world policy')
    data = replace(data, b'void WorldSettingsExpectDisasterOptions(',
                   b'#include "living_runtime.inc"\nvoid WorldSettingsExpectDisasterOptions(', 'world policy functions')
    data = replace(data, b' wsDisasterPending[0]=1;', b' wsLivingPending=s->living;\n wsDisasterPending[0]=1;',
                   'remember fresh generation options')
    files[key] = replace(data, b' c.master=p[1];', b' c.living=wsLivingPending;c.master=p[1];', 'consume once')
    files[PRIVATE+'living_runtime.inc'] = atlas_source('living_runtime.inc')
    key = PRIVATE+'start_visibility_memory_io.inc'
    data = replace(files[key], b'*blob,*disaster;', b'*blob,*disaster,*living;', 'optional living chunk')
    data = replace(data, b'WSDisasterContext disasterSnapshot={0};wsDisasterSnapshot(worldObject,&disasterSnapshot);',
                   b'''WSDisasterContext disasterSnapshot={0};
 if(!wsDisasterSnapshot(worldObject,&disasterSnapshot)){
  AcquireSRWLockShared(&wsDisasterLock);
  int missing=wsDisasterCurrent.active&&wsDisasterCurrent.world==worldObject;
  ReleaseSRWLockShared(&wsDisasterLock);
  if(missing){
   wsMemoryError(wsMemoryIOError,sizeof wsMemoryIOError,"Could not verify the active world rules. Save again after loading finishes.");
   InterlockedExchange(&wsMemorySaveBusy,0);return 0;
  }
 }''', 'do not overwrite an active checkpoint without its rules')
    data = replace(data, b'  if(wsMemoryExactTag(data+at,"WSDISAST")){',
                   b'  if(wsMemoryExactTag(data+at,"WSLIVING")){\n'
                   b'   if(f.living||n!=WS_LIVING_SIZE)return wsMemoryError(error,cap,"Duplicate or invalid Living World rules.");\n'
                   b'   f.living=p;\n  }else if(wsMemoryExactTag(data+at,"WSDISAST")){', 'bounded rules')
    files[key] = replace(data, b' if(f.disaster){const unsigned char*p=f.disaster;',
                         b' if(f.living&&(!f.disaster||!wsLivingCheck(f.living,f.guid)))return wsMemoryError(error,cap,"The Living World rules do not match this save.");\n'
                         b' if(f.disaster){const unsigned char*p=f.disaster;', 'validate saved settings')
    key = PRIVATE+'disaster_memory.inc'
    data = replace(files[key], b' c.active=1;*out=c;', b' if(f->living)wsLivingRestore(&c,f->living);\n c.active=1;*out=c;',
                   'read new rules or retain legacy defaults')
    data = replace(data, b' WSDisasterContext current={0};',
                   b' WSDisasterContext current={0};uint32_t extra=wsLivingSize(c);', 'save only active changes')
    data = replace(data, b'size>WS_MEMORY_NATIVE_LIMIT-80u', b'base->living||size>WS_MEMORY_NATIVE_LIMIT-80u-extra',
                   'reserve bounded checkpoint')
    data = replace(data, b'total=size+80u;', b'total=size+80u+extra;', 'extend checkpoint')
    files[key] = replace(data, b' WSMemoryFile next=*base;',
                         b' if(extra)wsLivingSave(extended+size+80u,c);\n WSMemoryFile next=*base;', 'serialize before chart hash')


def apply_update4(files, *, food=False, navy=False, unified=False):
    from .world_menu4 import apply_menu4
    from .world_factions4 import apply_factions4
    from .world_explore4 import apply_explore4
    from .world_disasters4 import apply_disasters4
    from .world_placement4 import apply_placement4
    apply_living_fields(files)
    apply_living_memory(files, unified)
    apply_placement4(files)
    apply_living_codec(files)
    for stage in (apply_menu4, apply_factions4, apply_disasters4, apply_explore4):
        stage(files, food=food, navy=navy, unified=unified)
