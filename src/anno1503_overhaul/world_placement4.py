"""Choose intact settlements. Retain the native ownership checks and grid solver."""

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_placement4(files):
    files[PRIVATE+'living_towns.inc'] = atlas_source('living_towns.inc')
    key = PRIVATE+'island_choice.inc'
    data = b'#include "living_towns.inc"\n'+files[key]
    data = replace(data, b'if(first<0||(!wsGeoSel.preferences',
                   b'int town=requiredCulture?s->living.nativeSize:0;\n if(first<0||(!town&&!wsGeoSel.preferences',
                   'rank eligible towns only')
    files[key] = replace(data, b'score=wsGeoTerrainScore(s,i);',
                         b'score=wsGeoTerrainScore(s,i)+wsTownPreference(i,town);', 'native settlement density')
    key = PRIVATE+'island_selection.inc'
    marker = b' if(s->factions&~factions&1u)'
    files[key] = replace(files[key], marker, b''' if(s->living.nativeAbundance){
  for(unsigned c=0;c<8;c++)if(s->cultures&(1u<<c)){
   unsigned towns=0;
   for(unsigned j=0;j<n;j++)if(planned[j].cultures&(1u<<c))towns++;
   if(towns>=2)continue;
   int t=wsChoose(s,1u<<c,-1,0,0,0,0);
   if(t<0||n>=(uint32_t)s->islandCount||!wsAdd((uint32_t)t,&n)){
    if(message&&cap)snprintf(message,cap,"Two native towns per culture need more eligible islands. Adjust the island count or size limits.");
    return 0;
   }
  }
 }
''' + marker, 'second native town, including locked choices')
    key = PRIVATE+'geo_placement_zones.inc'
    files[key] = replace(files[key], b' if(s->layoutStyle>2||',
                         b' if(((s->factions&1u)&&s->living.pirateRegion)||((s->factions&2u)&&s->living.merchantRegion))return 1;\n'
                         b' if(s->layoutStyle>2||', 'route directed requests through constrained packing')
    key = PRIVATE+'geo_placement.inc'
    marker = b'static void wsGeoGroupTargets('
    data = replace(files[key], marker, b'''/* Prefer a region without overriding shipping lanes, pinned islands or quotas. */
static WSGeoPoint wsPortTarget(const WSWorldSettings*s,uint32_t index,WSGeoPoint target){
 uint32_t f=wsTemplateFaction(&wsTemplates[planned[index].templateIndex]);
 int mode=f==1?s->living.pirateRegion:f==2?s->living.merchantRegion:0;
 int32_t edge=(int32_t)wsWorld,mid=edge/2;
 if(mode==1)return (WSGeoPoint){mid,mid};
 if(mode==2){
  uint32_t corner=(s->mapSeed+(f==2?2u:0u))&3u;
  return (WSGeoPoint){((corner+1u)&2u)?edge:0,(corner&2u)?edge:0};
 }
 if(mode==3){
  target.x=mid+(f==1?-1:1)*(s->geo.laneWidth/2+(int32_t)planned[index].width/2);
  target.y=f==1?edge/3:edge*2/3;
 }
 return target;
}
''' + marker, 'special harbour targets')
    data = replace(data, b'  uint64_t bias=wsGeoSquare(target.x-centre.x)',
                   b'  target=wsPortTarget(s,index,target);\n  uint64_t bias=wsGeoSquare(target.x-centre.x)',
                   'direct archipelago ports')
    files[key] = replace(data, b'    wsGeoFind(&p,at,area,0,target,0,&best);',
                         b'    wsGeoFind(&p,at,area,0,wsPortTarget(s,i,target),0,&best);', 'direct open ports')
