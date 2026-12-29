"""Versioned Atlas geography extensions for the current editor builds.

The imported v6 files are read-only. Derive a v7 preview on staged sources,
keeping the exact field order of the v6 prefix for older preset imports.
"""
from hashlib import sha256

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace
from .world_options_snapshot import GEO_FIELDS, GEO_SNAPSHOT_SIZE, GEO_SETTINGS_SIZE


def apply_update2(files, *, navy=False, unified=False):
    from .world_geography import apply_geography
    from .world_selection2 import apply_selection2
    from .world_captain import apply_captain
    from .world_geo_menu import apply_geo_menu
    apply_geo_fields(files, navy)
    apply_selection2(files)
    apply_geography(files)
    if navy:
        apply_captain(files)
    apply_geo_codec(files)
    apply_geo_menu(files, unified)


def apply_geo_fields(files, navy=False):
    for name in ('geo_settings.inc', 'geo_validation.inc'):
        files[PRIVATE + name] = atlas_source(name)
    key = PRIVATE + 'world_backend.h'
    data = replace(files[key], b'typedef struct WSWorldSettings {',
                   b'#define WS_GEO_NAVY ' + (b'1' if navy else b'0') +
                   b'\n#include "geo_settings.inc"\ntypedef struct WSWorldSettings {', 'geography types')
    files[key] = replace(data, b'} WSWorldSettings;', b' WSGeoOptions geo;\n} WSWorldSettings;\n'
                         b'int wsGeoRotationEligible(uint32_t);\n'
                         b'int wsGeoReplacementAvailable(uint32_t,const WSWorldSettings*);',
                         'geography settings tail')
    for name in ('advanced_settings.h', 'preview_state.inc'):
        key = PRIVATE + name
        files[key] = replace(files[key], b'sizeof(WSWorldSettings)==368',
                             f'sizeof(WSWorldSettings)=={GEO_SETTINGS_SIZE}'.encode(), 'current settings size')
    key = PRIVATE + 'preview_state.inc'
    files[key] = replace(files[key], b'sizeof(WSPreviewSnapshot)==6016',
                         f'sizeof(WSPreviewSnapshot)=={GEO_SNAPSHOT_SIZE}'.encode(), 'current preview size')
    key = PRIVATE + 'advanced_settings.h'
    data = replace(files[key], b'#include "island_quotas.h"',
                   b'#include "island_quotas.h"\n#include "geo_validation.inc"', 'geography validators')
    files[key] = replace(data, b' if(!reason)reason=wsIslandQuotaSettingsError(s);',
                         b' if(!reason)reason=wsIslandQuotaSettingsError(s);\n'
                         b' if(!reason)reason=wsGeoValidate(s);', 'validate new controls before generation')


def apply_geo_codec(files):
    """The generator ID tracks placement and island selection, not the host DLL."""
    identity = sha256(b'Atlas geography 1')
    for key in sorted(files):
        if key.startswith(PRIVATE + 'geo_') and not key.startswith(PRIVATE + 'geo_menu'):
            identity.update(key.encode() + b'\0' + files[key])
    version = b'ws7-' + identity.hexdigest().encode()
    key = PRIVATE + 'menu_presets_codec.inc'
    data = replace(files[key], b'#define WS_PRESET_MAX_BYTES 4096u',
                   b'#define WS_PRESET_MAX_BYTES 32768u\n#define WS_GEO_ID "' + version + b'"',
                   'extended preset capacity')
    data = replace(data, b'static const char wsPresetHeader[]=',
                   b'static const char wsPresetHeader[]="ANNO1503_WORLD_PRESET 7\\nGENERATOR=" WS_GEO_ID "\\n";\n'
                   b'static const char wsPresetV6Header[]=', 'identity of v7 and v6 presets')
    fields = ',\n'.join(' {"%s",offsetof(WSWorldSettings,geo)+%du,0}' % (name, 4*i)
                        for i, name in enumerate(GEO_FIELDS))
    data = replace(data, b'WS_PRESET_ARRAY(islandSizeMax,17)\n};',
                   b'WS_PRESET_ARRAY(islandSizeMax,17),\n' + fields.encode() + b'\n};', 'named geographic fields')
    data = replace(data, b' if(at>n||memcmp(canonical,wsPresetHeader,at)){',
                   b' if(n>=sizeof(wsPresetV6Header)-1&&!memcmp(canonical,wsPresetV6Header,sizeof(wsPresetV6Header)-1)){\n'
                   b'  at=sizeof(wsPresetV6Header)-1;fields=91u;\n'
                   b' }else if(at>n||memcmp(canonical,wsPresetHeader,at)){', 'read exact v6 preset header')
    files[key] = replace(data, b'result.size=sizeof result;', b'result.size=sizeof result;wsGeoDefaults(&result.geo);',
                         'default geography for older worlds')
    key = PRIVATE + 'menu_journal.inc'
    data = replace(files[key], b'static const char wsCodeHeader[] = ',
                   b'static const char wsCodeHeader[] = "A1503-2." WS_GEO_ID ".";\n'
                   b'static const char wsCodeV6Header[] = ', 'versioned v7 codes')
    data = replace(data, b' if(length<at+WS_CODE_FIELDS+9u || length>=WS_CODE_CAP || memcmp(text,wsCodeHeader,at))return 0;',
                   b''' size_t fields=WS_CODE_FIELDS;
 if(length>=sizeof wsCodeV6Header-1 && !memcmp(text,wsCodeV6Header,sizeof wsCodeV6Header-1)){
  fields=91u;at=sizeof wsCodeV6Header-1;
 }else if(length<at||memcmp(text,wsCodeHeader,at))return 0;
 if(length<at+fields+9u||length>=WS_CODE_CAP)return 0;''', 'v6 or current code envelope')
    files[key] = replace(data, b' s.size=sizeof s;\n for(size_t i=0; i<WS_CODE_FIELDS; ++i){',
                         b' s.size=sizeof s;wsGeoDefaults(&s.geo);\n for(size_t i=0; i<fields; ++i){',
                         'decode older world codes without hidden geography constraints')
