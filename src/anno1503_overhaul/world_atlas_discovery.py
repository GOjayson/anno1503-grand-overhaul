"""Bind single-tile charting to the guarded single-player scene and minimap."""
from .world_atlas import atlas_source
from .world_atlas_tiles import apply_atlas_tiles
from .world_atlas_view import apply_atlas_view
from .world_options import PRIVATE, replace


def apply_atlas_discovery(files: dict[str, bytes]) -> None:
    staged = dict(files)
    apply_atlas_tiles(staged)
    apply_atlas_view(staged)
    chart = files[PRIVATE + 'start_visibility_chart.inc']
    runtime = files[PRIVATE + 'start_visibility_runtime.inc']
    refresh = files[PRIVATE + 'start_visibility_map_refresh.inc']

    # Anno still submits entire terrain quadrants. A known tile at a corner
    # requires the quadrant even if the centre is still completely unknown.
    runtime = replace(runtime,
        b'!wsVisibilityChartPoint(v,(float)qx+4.0f,(float)qy+4.0f)',
        b'!wsChartCoreCell(wsVisibilityChartReadSnapshot(v),(int32_t)(qx>>3),(int32_t)(qy>>3))',
        'coarse submission for partially charted quadrants')
    # Native drawing has already populated the bitmap. If masking fails,
    # cover it until the next successful draw, after rechecking ownership.
    mask = (b' if((v.map==0||!v.enemy)&&!wsVisibilityMaskMapView(&after,context)){'
            if b'wsChartMultiplayerGeneration' in chart else b' if(!wsVisibilityMaskMapView(&after,context)){')
    runtime = replace(runtime, mask, mask + b'\n'
        b'  if(v.map==0&&wsVisibilityMapRead(map,&v,&after))wsVisibilityClearMap(&after);',
        'keep unknown terrain covered on a rejected minimap frame')
    chart = replace(chart, b'&&wsChartCorePoint(r->core,x,z);',
        b'&&(v->map==0?wsAtlasTilePoint(r->core,x,z):wsChartCorePoint(r->core,x,z));',
        'individual chart tiles for actors, symbols and minimap')
    refresh = replace(refresh, b'static WSVisibilityMapMemo wsVisibilityMapMemo;',
        b'static WSVisibilityMapMemo wsVisibilityMapMemo;\nstatic int32_t wsAtlasMapDirty[4];',
        'fine minimap changes under the chart guard')
    refresh = replace(refresh, b'  if(!matching||wsVisibilityMapMemo.chartGeneration!=chart->generation)',
        b'''  if(wsAtlasMapDirty[2]>wsAtlasMapDirty[0]){
   wsVisibilityUnionRect(out,wsAtlasMapDirty[0],wsAtlasMapDirty[1],wsAtlasMapDirty[2],wsAtlasMapDirty[3]);
   *flags|=3u;
  }
  if(!matching||wsVisibilityMapMemo.chartGeneration!=chart->generation)''',
        'redraw new tiles inside old minimap blocks')
    refresh = replace(refresh, b' p->valid=1;', b' memset(wsAtlasMapDirty,0,sizeof wsAtlasMapDirty);\n p->valid=1;',
        'clear changes only on minimap publication')

    radius = b'((s)->radius)' if b'float left,top,right,bottom,radius;' in runtime else b'WS_VISIBILITY_SIGHT_RADIUS'
    anchor = b'static WSChartCore wsChartActive,wsChartStaged,wsChartFresh;'
    chart = replace(chart, anchor, anchor + b'\n#define WS_ATLAS_SOURCE_RADIUS(s) ' + radius +
        b'\n#include "atlas_discovery.inc"\n#undef WS_ATLAS_SOURCE_RADIUS', 'discovery and sight helpers')
    chart = replace(chart, b'wsAtlasResetSight();', b'wsAtlasResetSight();wsAtlasForgetTiles();',
        'reset precise sight on initial binding, load and new world',
        5 if b'wsChartMultiplayerGeneration' in chart else 4)
    for operands, scene, failure in ((b'bits,wsChartActive.bits,', b'0', b'return 0;'),
                                     (b'wsChartActive.bits,o.bits,', b'1', b'goto invalid;')):
        chart = replace(chart, b' if(memcmp(' + operands,
            b' int discovered=0;if(!wsAtlasDiscover(c,' + scene + b',&discovered))' + failure +
            b'\n if(discovered||memcmp(' + operands,
            'merge fine tiles before publishing the coarse chart')
    # Observe commits the coarse sight layer only once the precise pass
    # succeeds. On failure both layers retain their previous state.
    merge = b' wsAtlasMergeSight(&c->view,o.bits,wsChartActive.bits,wsChartActive.bitBytes);'
    commit = b' int discovered=0;if(!wsAtlasDiscover(c,1,&discovered))goto invalid;'
    chart = replace(chart, merge + b'\n' + commit, commit + b'\n' + merge, 'atomic scene publication')

    box = b'static int wsChartSeenBox(const WSVisibilityDrawContext*c,float left,float top,float right,float bottom){'
    chart = replace(chart, box, box + b'''
 if(c->view.map==0||(c->view.map==1&&!c->view.enemy)){
  if(right-left>=1.0f){left+=0.5f;right-=0.5f;}
  if(bottom-top>=1.0f){top+=0.5f;bottom-=0.5f;}
 }''', 'test building footprints at their outer tile centres')
    chart = replace(chart, b'  int seen=wsChartSeenBox(c,wx,wz,wx,wz);',
        b'  if(c->view.map==0||(c->view.map==1&&!c->view.enemy)){wx=(float)(uint32_t)wx+0.5f;wz=(float)(uint32_t)wz+0.5f;}\n'
        b'  int seen=wsChartSeenBox(c,wx,wz,wx,wz);', 'same minimap sample centres as the explored chart')

    staged[PRIVATE + 'atlas_discovery.inc'] = atlas_source('atlas_discovery.inc')
    staged[PRIVATE + 'start_visibility_runtime.inc'] = runtime
    staged[PRIVATE + 'start_visibility_map_refresh.inc'] = refresh
    staged[PRIVATE + 'start_visibility_chart.inc'] = chart
    files.update(staged)
