"""Stage the voluntary economy editor after the exact v7 geography recipe."""
from hashlib import sha256

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace
from .world_options_snapshot import (ECON_FIELDS, ECON_SETTINGS_SIZE, ECON_SNAPSHOT_SIZE,
                                     GEO_SETTINGS_SIZE, GEO_SNAPSHOT_SIZE)


def apply_econ_fields(files, *, food=False, unified=False):
    for name in ('econ_settings.inc', 'econ_validation.inc'):
        files[PRIVATE + name] = atlas_source(name)
    key = PRIVATE + 'world_backend.h'
    flags = f'#define WS_ECON_FOOD {int(food)}\n#define WS_ECON_UNIFIED {int(unified)}\n'.encode()
    data = replace(files[key], b'#include "geo_settings.inc"', flags +
                   b'#include "geo_settings.inc"\n#include "econ_settings.inc"', 'economy definitions')
    files[key] = replace(data, b' WSGeoOptions geo;', b' WSGeoOptions geo;\n WSEconomy econ;', 'v8 settings')
    for name in ('advanced_settings.h', 'preview_state.inc'):
        key = PRIVATE + name
        files[key] = replace(files[key], f'sizeof(WSWorldSettings)=={GEO_SETTINGS_SIZE}'.encode(),
                             f'sizeof(WSWorldSettings)=={ECON_SETTINGS_SIZE}'.encode(), 'v8 settings size')
    key = PRIVATE + 'preview_state.inc'
    files[key] = replace(files[key], f'sizeof(WSPreviewSnapshot)=={GEO_SNAPSHOT_SIZE}'.encode(),
                         f'sizeof(WSPreviewSnapshot)=={ECON_SNAPSHOT_SIZE}'.encode(), 'v8 preview size')
    key = PRIVATE + 'advanced_settings.h'
    data = replace(files[key], b'#include "geo_validation.inc"',
                   b'#include "geo_validation.inc"\n#include "econ_validation.inc"', 'economy validators')
    data = replace(data, b' else if(s->cargoMode){',
                   b' else if(s->cargoMode&&!s->econ.individualCargo&&!s->econ.customFleet){',
                   'validate the active cargo capacity')
    files[key] = replace(data, b' if(!reason)reason=wsGeoValidate(s);',
                         b' if(!reason)reason=wsGeoValidate(s);\n if(!reason)reason=wsEconValidate(s);',
                         'economy rules before generation')


def apply_econ_codec(files):
    """Preserve v7's exact ID and envelope for automatic imports across profiles."""
    identity = sha256(b'Atlas economy 1')
    for key in sorted(files):
        if key.startswith(PRIVATE + 'econ_') and not key.startswith(PRIVATE + 'econ_ui'):
            identity.update(key.encode() + b'\0' + files[key])
    version = b'ws8-' + identity.hexdigest().encode()
    key = PRIVATE + 'menu_presets_codec.inc'
    data = replace(files[key], b'static const char wsPresetHeader[]=',
                   b'#define WS_ECON_ID "' + version + b'"\n'
                   b'#define WS_ECON_FIRST "ws8-def2183e493778cdebf24c40b4ce6acb6b2af7fb117732b377e483ba28267738"\n'
                   b'static const char wsPresetFirst[]="ANNO1503_WORLD_PRESET 8\\nGENERATOR=" WS_ECON_FIRST "\\n";\n'
                   b'static const char wsPresetHeader[]="ANNO1503_WORLD_PRESET 8\\nGENERATOR=" WS_ECON_ID "\\n";\n'
                   b'static const char wsPresetV7Header[]=', 'v8 header')
    fields = ',\n'.join(' {"%s",offsetof(WSWorldSettings,econ)+%du,0}' % (name, 4*i)
                        for i, name in enumerate(ECON_FIELDS))
    end = b' {"pin127_rotation",offsetof(WSWorldSettings,geo)+2828u,0}'
    data = replace(data, end, end + b',\n' + fields.encode(), 'named economy fields')
    data = replace(data, b' if(n>=sizeof(wsPresetV6Header)-1',
                   b' if(n>=sizeof(wsPresetFirst)-1&&!memcmp(canonical,wsPresetFirst,sizeof(wsPresetFirst)-1)){\n'
                   b'  at=sizeof(wsPresetFirst)-1;\n'
                   b' }else if(n>=sizeof(wsPresetV7Header)-1&&!memcmp(canonical,wsPresetV7Header,sizeof(wsPresetV7Header)-1)){\n'
                   b'  at=sizeof(wsPresetV7Header)-1;fields=offsetof(WSWorldSettings,econ)/4u-1;\n'
                   b' }else if(n>=sizeof(wsPresetV6Header)-1', 'read exact v7 preset header')
    files[key] = replace(data, b'wsGeoDefaults(&result.geo);',
                         b'wsGeoDefaults(&result.geo);wsEconDefaults(&result.econ);', 'legacy economy defaults')
    key = PRIVATE + 'menu_journal.inc'
    data = replace(files[key], b'static const char wsCodeHeader[] = ',
                   b'static const char wsCodeHeader[] = "A1503-3." WS_ECON_ID ".";\n'
                   b'static const char wsCodeFirst[] = "A1503-3." WS_ECON_FIRST ".";\n'
                   b'static const char wsCodeV7Header[] = ', 'versioned v8 codes')
    data = replace(data, b' if(length>=sizeof wsCodeV6Header-1',
                   b' if(length>=sizeof wsCodeFirst-1&&!memcmp(text,wsCodeFirst,sizeof wsCodeFirst-1)){\n'
                   b'  at=sizeof wsCodeFirst-1;\n'
                   b' }else if(length>=sizeof wsCodeV7Header-1&&!memcmp(text,wsCodeV7Header,sizeof wsCodeV7Header-1)){\n'
                   b'  fields=offsetof(WSWorldSettings,econ)/4u-1;at=sizeof wsCodeV7Header-1;\n'
                   b' }else if(length>=sizeof wsCodeV6Header-1', 'v7 codes')
    files[key] = replace(data, b'wsGeoDefaults(&s.geo);',
                         b'wsGeoDefaults(&s.geo);wsEconDefaults(&s.econ);', 'legacy code defaults')


def apply_update3(files, *, food=False, navy=False, unified=False):
    from .world_fleet3 import apply_fleet3
    from .world_resources3 import apply_resources3
    from .world_menu3 import apply_menu3
    from .world_soil import apply_soil_guide
    apply_econ_fields(files, food=food, unified=unified)
    apply_resources3(files, food=food, unified=unified)
    apply_fleet3(files, navy=navy, unified=unified)
    apply_econ_codec(files)
    apply_menu3(files, food=food, navy=navy, unified=unified)
    apply_soil_guide(files)
