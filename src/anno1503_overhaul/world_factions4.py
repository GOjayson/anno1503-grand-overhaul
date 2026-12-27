"""Bind the living-world rules to the authenticated private controllers."""
from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_factions4(files, *, food=False, navy=False, unified=False):
    """The combined build uses these rules only in its single-player scene."""
    for name in ('factions4.inc', 'factions4_policy.inc', 'factions4_ships.inc', 'factions4_trade.inc',
                 'factions4_slots.inc'):
        files[PRIVATE + name] = atlas_source(name)
    key = PRIVATE + 'living_settings.inc'
    files[key] = replace(files[key], b'#endif\n', b'''int WorldSettingsPrepareFactions(void*,const WSLiving*,char*,uint32_t);
void WorldSettingsCapturePirateFleet(void*,uint32_t*);
void WorldSettingsRestorePirateFleet(void*,const uint32_t*);
#endif
''', 'faction checkpoint declarations')
    key = PRIVATE + 'world_ai.c'
    files[key] = replace(files[key], b'#include "faction_activity.inc"',
                         b'#include "faction_activity.inc"\n#ifndef WS_AI_FIXTURE\n'
                         + f'#define WS_FACTIONS_NAVY {int(navy)}\n'.encode()
                         + b'#include "living_settings.inc"\n#include "factions4.inc"\n#endif',
                         'private controller updates')
    key = PRIVATE + 'disaster_policy.inc'
    files[key] = replace(files[key], b' after=(before&~0x8eu)',
                         b' if(!WorldSettingsPrepareFactions(world,&wsLivingPending,error,cap))return 0;\n'
                         b' after=(before&~0x8eu)', 'bind only the validated fresh selection')
    key = PRIVATE + 'disaster_memory.inc'
    data = replace(files[key], b'ReleaseSRWLockShared(&wsDisasterLock);return found;',
                   b'ReleaseSRWLockShared(&wsDisasterLock);\n'
                   b' if(found)WorldSettingsCapturePirateFleet(world,out->state);\n return found;',
                   'observe existing pirate equipment at save time')
    files[key] = replace(data, b' if(f->living)wsLivingRestore(&c,f->living);',
                         b' if(f->living)wsLivingRestore(&c,f->living);\n'
                         b' if(!WorldSettingsPrepareFactions(world,&c.living,error,cap))return 0;',
                         'bind only the selected save rules')
    key = PRIVATE + 'start_visibility_memory_io.inc'
    files[key] = replace(files[key], b' if(ok)wsDisasterPublish(&disasterLoaded);',
                         b' if(ok)wsDisasterPublish(&disasterLoaded);\n'
                         b' if(ok&&disasterLoaded.active&&f->living)'
                         b'WorldSettingsRestorePirateFleet(v.world,disasterLoaded.state);',
                         'restore surviving ship identities after a committed load')
