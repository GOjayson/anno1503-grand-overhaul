"""Stage Living World inside the eight verified automatic disaster callbacks."""

from .world_atlas import atlas_source
from .world_options import PRIVATE, authored, replace


def apply_disasters4(files, *, food=False, navy=False, unified=False):
    # The stock implementation is retained for disabled policies, and dispatch
    # after a warning reuses the same guarded native drought and event code.
    name = PRIVATE + 'disaster_policy.inc'
    data = files[name]
    start = b'static uint32_t wsDisasterCityRandom('
    end = b'__declspec(dllexport) void WorldSettingsDisasterDroughtBegin('
    parent = authored('disaster_policy.inc')
    original = parent[parent.index(start):parent.index(end)]
    data = replace(data, original, b'', 'use Living World scheduler at the existing gates')
    data = replace(data, end, b'static void wsD4BeginDrought(', 'same native drought dispatcher')
    data = replace(data, b'__declspec(dllexport) void*WorldSettingsDisasterCreateEvent(',
                   b'static void*wsD4BeginEvent(', 'same native event dispatcher')
    for leaf in ('disasters4_census.inc', 'disasters4_warning.inc', 'disasters4.inc'):
        files[PRIVATE + leaf] = atlas_source(leaf)
    files[name] = data + b'\n#include "disasters4.inc"\n'
