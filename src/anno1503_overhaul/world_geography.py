"""Stage Update 2 placement after the v6 planner and the geography selector."""
from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def _western_starts(fair: bytes) -> bytes:
    """Use the verified fleet overrides for all participating New World owners."""
    fair = replace(fair, b' if(!landA||!landB||',
                   b' if(s->fairStarts&&(!landA||!landB||', 'optional New World quality limits')
    fair = replace(fair, b'qualityB>2u*qualityA)return 0;',
                   b'qualityB>2u*qualityA))return 0;', 'optional quality ratio')
    fair = replace(fair, b' if(distance<(uint64_t)minimum*minimum||distance>(uint64_t)maximum*maximum)return 0;',
                   b' if(s->fairStarts&&(distance<(uint64_t)minimum*minimum||distance>(uint64_t)maximum*maximum))return 0;',
                   'keep water reservations even without a distance preference')
    fair = replace(fair, b'  float x,y;if(!wsPreferredWater(i,&x,&y))continue;',
                   b'  float x,y;if(!wsPreferredWater(i,&x,&y))continue;\n'
                   b'  if(s->layoutStyle==6&&(planned[i].x+planned[i].width>wsWorld/2u||x+24.0f>=wsWorld/2u))continue;',
                   'western home coasts in New World')
    fair = replace(fair, b'  if(!wsStartingIslandOrdinary(island)||!wsPreferredWaterFits((int)x,(int)y)){',
                   b'  if(!wsStartingIslandOrdinary(island)||!wsPreferredWaterFits((int)x,(int)y)||\n'
                   b'     (s->layoutStyle==6&&(planned[island].x+planned[island].width>wsWorld/2u||x+24.0f>=wsWorld/2u))){',
                   'recheck the western settlements before committing cached starts')
    fair = replace(fair, b' if(s->fairStarts){', b' if(s->fairStarts||s->layoutStyle==6){',
                   'use the selected western settlements as resource anchors')
    fair = replace(fair, b' if(!s->fairStarts)return 1;', b' if(!s->fairStarts&&s->layoutStyle!=6)return 1;',
                   'check committed western fleet assignments')
    fair = replace(fair, b' if(!wsFairOwnerMask&&wsAssignedStartCount<=1u&&!wsFairCacheValid){',
                   b' if(wsFairCacheValid&&wsFairCachedSettings.layoutStyle==6&&!wsFairCachedSettings.fairStarts){\n'
                   b'  wsMessage(out,cap,"New World fleets begin at separate western coasts. Explore across the ocean to the east.");return 1;\n'
                   b' }\n if(!wsFairOwnerMask&&wsAssignedStartCount<=1u&&!wsFairCacheValid){',
                   'describe New World starts without promising fair resource ratios')
    return fair


def apply_geography(files: dict[str, bytes]) -> None:
    staged = dict(files)
    for name in ('geo_placement.inc', 'geo_placement_zones.inc', 'geo_placement_targets.inc'):
        staged[PRIVATE + name] = atlas_source(name)
    key = PRIVATE + 'advanced_settings.h'
    staged[key] = replace(files[key],
        b'if(!reason&&(s->layoutStyle<0||s->layoutStyle>2))reason="Choose evenly spread, archipelagos or central ocean.";',
        b'if(!reason&&(s->layoutStyle<0||s->layoutStyle>12))reason="Choose a supported world layout.";',
        'thirteen verified layout choices')
    key = PRIVATE + 'advanced_layout.inc'
    staged[key] = replace(files[key], b'wsAdvancedLayoutMatches(', b'wsLegacyLayoutMatches(',
                          'retain the v6 central ocean check', 2)
    key = PRIVATE + 'balanced_layout.inc'
    data = replace(files[key], b'#include "advanced_layout.inc"',
                   b'#include "advanced_layout.inc"\n#include "geo_placement.inc"', 'geography planner')
    staged[key] = replace(data, b' if(!s||s->layoutStyle<0||s->layoutStyle>2)return 0;',
                          b' if(!s||s->layoutStyle<0||s->layoutStyle>12)return 0;\n'
                          b' if(wsGeoLayoutActive(s,count))return wsGeoPack(s,count,spacing);',
                          'exact v6 generation when all new options are off')
    key = PRIVATE + 'world_backend.c'
    data = replace(files[key], b'The selected layout cannot preserve its central ocean.',
                   b'Check locked islands, borders, protected seas and archipelago limits.', 'layout validation message')
    # A New World has fewer potential starting coasts. Retry a different
    # selection within the normal bounded loop, except when the player chose
    # a specific island. Staging an accepted preview never rerolls the map.
    data = replace(data,
        b'  if(!wsApplyPreferredStart(s,error,cap)||!wsGuaranteeStartResources(s,seed,error,cap)||!wsValidateFairStarts(s,error,cap)){planCount=0;return 0;}',
        b'  if(!wsApplyPreferredStart(s,error,cap)||!wsGuaranteeStartResources(s,seed,error,cap)||!wsValidateFairStarts(s,error,cap)){\n'
        b'   planCount=0;if(s->layoutStyle==6&&s->startIsland<0)continue;return 0;\n  }',
        'retry constrained western homes only before preview acceptance')
    staged[key] = replace(data,
        b'Island size, count, spacing and layout do not fit in the selected %u by %u world. Reduce them or choose another layout.',
        b'No fit in this %u by %u world. Check locks, group limits, border, shipping lanes, central sea, island count and spacing.',
        'placement constraints message')
    key = PRIVATE + 'start_position.inc'
    staged[key] = replace(files[key], b' if(s->fairStarts)return wsApplyFairStarts(s,error,cap);',
                          b' if(s->fairStarts||s->layoutStyle==6)return wsApplyFairStarts(s,error,cap);',
                          'relocate New World fleets with the existing scene overrides')
    key = PRIVATE + 'fair_starts.inc'
    staged[key] = _western_starts(files[key])
    files.update(staged)
