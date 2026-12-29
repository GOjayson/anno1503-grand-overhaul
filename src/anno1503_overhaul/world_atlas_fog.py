"""Layer remembered terrain over the existing single-player chart viewport.

Run after profile-specific radius and discovery changes. The observer loop is
shared with persistent exploration so both layers honour the same ship range.
"""
from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_atlas_fog(files: dict[str, bytes]) -> None:
    chart_name = PRIVATE + 'start_visibility_chart.inc'
    viewport_name = PRIVATE + 'start_visibility_exploration.inc'
    chart = files[chart_name]
    viewport = files[viewport_name]
    active = b'static WSChartCore wsChartActive,wsChartStaged,wsChartFresh;'
    chart = replace(chart, active, b'#include "atlas_fog.inc"\n' + active, 'single-player sight cache')
    fresh = b' wsChartCoreFree(&wsChartActive);wsChartActive=next;'
    chart = replace(chart, fresh, b' wsAtlasResetSight();' + fresh, 'empty sight on first chart binding')
    # Only the three chart replacements hold the chart guard. The general
    # WorldSettingsVisibilityReset entry point also resets drawing memos,
    # but can run without this guard and must not clear the sight array.
    reset = b'wsVisibilityChartTransientReset();'
    chart = replace(chart, reset, b'wsAtlasResetSight();' + reset, 'discard sight on committed reload',
                    4 if b'wsChartMultiplayerGeneration' in chart else 3)
    chart = replace(chart,
        b' memcpy(o.bits,wsChartActive.bits,wsChartActive.bitBytes);WSChartCore marked=wsChartActive;',
        b' if(wsChartActive.bitBytes>sizeof wsAtlasSight){wsChartObservationFree(&o);return 0;}\n'
        b' memset(o.bits,0,wsChartActive.bitBytes);WSChartCore marked=wsChartActive;',
        'collect current scene sight separately from history')
    commit = b' if(memcmp(wsChartActive.bits,o.bits,wsChartActive.bitBytes))'
    chart = replace(chart, commit,
        b' wsAtlasMergeSight(&c->view,o.bits,wsChartActive.bits,wsChartActive.bitBytes);\n' + commit,
        'keep only current sight and restore the cumulative chart')
    viewport = replace(viewport,
        b'(unsigned char)!!wsVisibilityChartPoint(v,(float)(x*8u+4u),(float)(z*8u+4u));',
        b'wsAtlasFogCell(v,side,x,z);', 'three-state chart leaves')
    viewport = replace(viewport,
        b'int charted=inside&&summary.cells[(uint32_t)cz*(uint32_t)cellsX+(uint32_t)cx];',
        b'int charted=inside?summary.cells[(uint32_t)cz*(uint32_t)cellsX+(uint32_t)cx]:WS_ATLAS_UNCHARTED;',
        'retain remembered state on uniform spans')
    black = b'   if(!charted)for(uint32_t n=0;n<run;n++)memcpy(row+(size_t)(x+n)*4u,&black,4);'
    viewport = replace(viewport, black, black +
        b'\n   else if(charted==WS_ATLAS_REMEMBERED)wsAtlasFogRun(row+(size_t)x*4u,run);',
        'fade only remembered pixels of the certified world viewport')
    files[PRIVATE + 'atlas_fog.inc'] = atlas_source('atlas_fog.inc')
    files[chart_name] = chart
    files[viewport_name] = viewport
