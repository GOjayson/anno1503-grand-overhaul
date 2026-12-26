"""Stage local chart controls after Atlas and the per-profile sight adapters."""
from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def _names(files):
    key = PRIVATE + 'start_visibility_chart.h'
    ch = replace(files[key], b'typedef struct WSChartCore {', b'''#define WS_EXPLORE_LIMIT 255
#define WS_EXPLORE_CHARS 24
typedef struct WSChartCore {
 uint16_t (*aliases)[WS_EXPLORE_CHARS];
 uint32_t newVoyage,startAnchor;''', 'annotation storage')
    ch = replace(ch, b'free(c->bits);', b'free(c->aliases);free(c->bits);', 'annotation ownership')
    ch = replace(ch, b'#include "atlas_tiles.inc"',
                 b'#include "atlas_tiles.inc"\n#include "explore4_names.inc"', 'annotation codec')
    ch = replace(ch, b' uint64_t bound=128u+tiles+', b''' uint32_t names=wsExploreNameSize(c);
 if(names==UINT32_MAX)return wsChError(error,cap,"Invalid island name.");
 uint64_t bound=128u+tiles+names+''', 'bound chart annotations')
    ch = replace(ch, b' uint32_t index=0,runs=0;', b''' wsExploreNamesPut(c,blob,&cursor,names);
 uint32_t index=0,runs=0;''', 'write chart annotations')
    ch = replace(ch, b'tiles=wsCh32(p+112);', b'''tiles=wsCh32(p+112),names=wsCh32(p+120);
 if(names?memcmp(p+116,"NMS1",4)||wsCh32(p+124)||names>2u*WS_EXPLORE_LIMIT*WS_EXPLORE_CHARS:
    !wsChZero(p+116,12))return wsChError(error,cap,"Invalid chart annotation header.");''',
                 'fixed optional annotation tag')
    ch = replace(ch, b'bits+mc+mk+tiles>payload', b'bits+mc+mk+tiles+names>payload', 'read chart bounds')
    ch = replace(ch, b'cursor=128u+bits+mk+mc+tiles;', b'cursor=128u+bits+mk+mc+tiles+names;',
                 'skip validated annotation span', 2)
    files[key] = replace(ch, b' if(tiles)memcpy(next.tileBits,', b''' if(!wsExploreNamesGet(&next,p+128u+bits+mk+mc+tiles,names)){
  wsChartCoreFree(&next);return wsChError(error,cap,"Invalid saved island names.");
 }
 if(tiles)memcpy(next.tileBits,''', 'read local chart annotations')
    # The final 12 bytes are now checked by the chart codec directly.
    key = PRIVATE + 'atlas_tiles.inc'
    tiles = replace(files[key], b'wsChZero(p+108,20)', b'wsChZero(p+108,8)', 'tile tag span')
    files[key] = replace(tiles, b'&&wsChZero(p+116,12)', b'', 'disjoint tile and name tags')


def _sight(files, navy, unified):
    key = PRIVATE + 'start_visibility_vision.inc'
    if not navy:
        # Derive the identical variable-radius layout and memo transforms.
        # Remove the Navy provider before staging a non-Navy build.
        from .navy_world import _chart_sources
        _chart_sources(files)
        del files[PRIVATE + 'navy_observer.inc']
        files[key] = replace(files[key], b'#include "navy_observer.inc"\n', b'', 'stock observer')
        chart = PRIVATE + 'start_visibility_chart.inc'
        files[chart] = replace(files[chart], b'#define WS_ATLAS_SOURCE_RADIUS(s) WS_VISIBILITY_SIGHT_RADIUS',
                              b'#define WS_ATLAS_SOURCE_RADIUS(s) ((s)->radius)', 'variable scouting radius')
    data = replace(files[key], b'static int wsVisibilityObserverList(',
                   b'static float wsExploreSight(int);\nstatic int wsVisibilityObserverList(', 'sight function')
    data = replace(data, b' while(node){\n  if(count>=limit', b''' float reach=wsExploreSight(cities?2:0);
 while(node){
  if(count>=limit''', 'each settlement or ship list')
    data = replace(data, b'source={.radius=WS_VISIBILITY_SIGHT_RADIUS}', b'source={.radius=reach}', 'base sight')
    data = replace(data, b'if(c->view.map==0)source.radius=wsNavyChartRadius(object);',
                   b'if(c->view.map==0)source.radius+=(float)wsNavyChartRadius(object)-48.0f;' if navy else b'',
                   'add the Terra captain bonus once')
    data = replace(data, b'static int wsVisibilityUnitObserversRead(WSVisibilityDrawContext*c){',
                   b'static int wsVisibilityUnitObserversRead(WSVisibilityDrawContext*c){\n float reach=wsExploreSight(1);',
                   'land observer range')
    data = replace(data, b's->radius=WS_VISIBILITY_SIGHT_RADIUS;', b's->radius=reach;', 'military sight')
    data = replace(data, b'static int wsVisibilityObserversRead(WSVisibilityDrawContext*c){',
                   b'#include "explore4_sight.inc"\nstatic int wsVisibilityObserversRead(WSVisibilityDrawContext*c){',
                   'validated seat sharing')
    data = replace(data, b'for(uint32_t i=0;i<c->visionCount;i++){',
                   b'for(uint32_t i=0;i<c->visionCount-c->chartOnly;i++){', 'live actors need current observers')
    runtime = PRIVATE + 'start_visibility_runtime.inc'
    core = replace(files[runtime], b'unsigned char*human;uint32_t visionCount;',
                   b'unsigned char*human;uint32_t visionCount,chartOnly;', 'shared chart boundary')
    if unified:
        data = replace(data, b' return wsVisibilityObserverList(c,c->human,0x2e8,',
                       b' int valid=wsVisibilityObserverList(c,c->human,0x2e8,', 'local observers first')
        data = replace(data, b'&&wsVisibilityUnitObserversRead(c);',
                       b'&&wsVisibilityUnitObserversRead(c);\n if(valid)wsExploreShare(c,table);\n return valid;',
                       'extend current chart with consenting team')
        data = replace(data, b' if(!c->view.multiplayerPlayer)return 1;',
                       b' if(!c->view.multiplayerPlayer||wsExploreTeamChart(&c->view))return 1;',
                       'extended local fine tile gate')
        core = replace(core, b'if(v->multiplayerPlayer?!(island->discovered',
                       b'if(v->multiplayerPlayer&&!wsExploreTeamChart(v)?!(island->discovered',
                       'extended local terrain gate')
    files[key], files[runtime] = data, core


def _chart(files, unified):
    key = PRIVATE + 'start_visibility_chart.inc'
    data = replace(files[key], b'static WSChartCore wsChartActive,wsChartStaged,wsChartFresh;',
                   b'''static WSChartCore wsChartActive,wsChartStaged,wsChartFresh;
static volatile LONG wsExploreEpoch;
#include "explore4_chart.inc"''', 'start chart and remembered landmarks')
    data = replace(data, b'wsChartFresh=fresh;', b'''wsChartFresh=fresh;wsChartFresh.newVoyage=1;
 if(wsAssignedStartCount&&wsAssignedStartIsland[0]>=0)wsChartFresh.startAnchor=(uint32_t)wsAssignedStartIsland[0]+1u;''',
                   'only seed a fresh single-player game')
    if unified:
        data = replace(data, b'wsChartActive=next;wsChartWorldBinding=',
                       b'wsChartActive=next;wsChartActive.newVoyage=v->multiplayerPlayer!=NULL;wsChartWorldBinding=',
                       'seed just the local player chart')
    data = replace(data, b' unsigned char bits[8192];', b' wsExploreSeed(c);\n unsigned char bits[8192];',
                   'chart before minimap history')
    data = replace(data, b' WSChartObservation o={0};o.context=c;',
                   b' wsExploreSeed(c);\n WSChartObservation o={0};o.context=c;', 'chart before scene history')
    data = replace(data, b'for(uint32_t n=0;n<c->visionCount;n++){\n  const WSVisibilityVisionSource*s=c->vision+n;float dx=',
                   b'for(uint32_t n=0;n<c->visionCount-c->chartOnly;n++){\n  const WSVisibilityVisionSource*s=c->vision+n;float dx=',
                   'do not share live minimap activity in chart mode')
    data = replace(data, b' if(picking||mode==4u||mode==5u)return 1;',
                   b' if(picking||mode==4u||mode==5u)return 1;\n wsExploreResetPins();', 'reset remembered pins')
    files[key] = replace(data, b'  uint32_t anchor=figure.z*c->view.width+figure.x,group=0;',
                         b'''  if(x==figure.x&&z==figure.z)wsExplorePin(x,z);
  uint32_t anchor=figure.z*c->view.width+figure.x,group=0;''', 'only remembered anchors')
    key = PRIVATE + 'atlas_discovery.inc'
    data = replace(files[key], b' wsAtlasRepeatValid=0;wsAtlasLiveMatches=0;\n memset(wsAtlasLiveTiles,',
                   b' InterlockedIncrement(&wsExploreEpoch);wsExplorePins.count=0;\n'
                   b' wsAtlasRepeatValid=0;wsAtlasLiveMatches=0;\n memset(wsAtlasLiveTiles,', 'invalidate stale chart logs')
    if unified:
        data = replace(data, b'static uint32_t wsAtlasPreviousCount;',
                       b'static uint32_t wsAtlasPreviousCount,wsExplorePreviousOnly;\n'
                       b'static unsigned char wsExploreOwn[WS_ATLAS_MAX_BYTES];', 'separate live team visibility')
        data = replace(data, b'if(!wsAtlasRepeatValid||', b'if(!wsAtlasRepeatValid||wsExplorePreviousOnly!=c->chartOnly||',
                       'invalidate when sharing policy changes')
        data = replace(data, b'   const WSVisibilityVisionSource*s=c->vision+n;',
                       b'   if(c->chartOnly&&n==c->visionCount-c->chartOnly)memcpy(wsExploreOwn,wsAtlasNextTiles,core->tileBytes);\n'
                       b'   const WSVisibilityVisionSource*s=c->vision+n;', 'separate historical observations')
        data = replace(data, b'wsAtlasPreviousCount=c->visionCount;', b'wsExplorePreviousOnly=c->chartOnly;wsAtlasPreviousCount=c->visionCount;',
                       'remember team boundary')
        data = replace(data, b'memcpy(wsAtlasLiveTiles,wsAtlasNextTiles,core->tileBytes);',
                       b'memcpy(wsAtlasLiveTiles,c->chartOnly?wsExploreOwn:wsAtlasNextTiles,core->tileBytes);',
                       'chart-only observers never see live activity')
    files[key] = data


def _label(files):
    key = PRIVATE + 'soil_guide.inc'
    data = replace(files[key], b'uint32_t soil,bonuses;', b'uint32_t soil,bonuses,island;',
                   'remember the sampled island')
    data = replace(data, b'  out->soil=climate?', b'  out->island=i;out->soil=climate?', 'verified island only')
    data = replace(data, b' int scale=width>=2200?2:1,w=476*scale,h=66*scale;', b''' wchar_t alias[WS_EXPLORE_CHARS]={0};
 WSVisibilityChartReadView read;
 if(sample.island<WS_EXPLORE_LIMIT&&wsVisibilityChartReadBegin(&s->view,&read)){
  if(read.core->aliases)memcpy(alias,read.core->aliases[sample.island],sizeof alias);
  wsVisibilityChartReadEnd(&read);
 }
 int scale=width>=2200?2:1,w=476*scale,h=(alias[0]?92:66)*scale;''', 'read chart name in soil inspector')
    data = replace(data, b'b={12*scale,33*scale,w-12*scale,h-6*scale};',
                   b'b={12*scale,33*scale,w-12*scale,60*scale};', 'keep the original crop baseline')
    files[key] = replace(data, b'  if(GdiFlush()&&wsVisibilityExplorationSurfaceSame(s))', b'''  if(alias[0]){
   RECT third={12*scale,60*scale,w-12*scale,86*scale};
   SetTextColor(dc,RGB(34,66,95));DrawTextW(dc,alias,-1,&third,flags);
  }
  if(GdiFlush()&&wsVisibilityExplorationSurfaceSame(s))''', 'show the local label')


def apply_explore4(files, *, food=False, navy=False, unified=False):
    for name in ('names', 'sight', 'chart', 'palette', 'log'):
        leaf = f'explore4_{name}.inc'
        files[PRIVATE + leaf] = atlas_source(leaf)
    _sight(files, navy, unified)
    _names(files)
    _chart(files, unified)
    _label(files)
    key = PRIVATE + 'start_visibility_exploration.inc'
    data = replace(files[key], b'#include "soil_guide.inc"', b'''#include "soil_guide.inc"
#include "explore4_palette.inc"
#include "explore4_log.inc"''', 'local chart display')
    data = replace(data, b' if(status==2){\n  wsSoilStatus(', b' wsExplorePoll(&surface.view);\n if(status==2){\n  wsSoilStatus(',
                   'chart log hotkey')
    data = replace(data, b'const uint32_t black=0xff000000u;int32_t cellsX=',
                   b'const uint32_t black=wsExploreCover();int32_t cellsX=', 'opaque uncharted colour')
    files[key] = replace(data, b' wsSoilStatus(&surface.view,liveFrameContext);\n if(wsSoilHeld())',
                         b' wsExploreDrawPins(&surface);\n wsSoilStatus(&surface.view,liveFrameContext);\n if(wsSoilHeld())',
                         'last-seen building indicators')
