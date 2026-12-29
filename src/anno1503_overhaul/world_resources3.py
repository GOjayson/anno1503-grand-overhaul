"""Add optional resource editing only to the staged economy planner."""

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_resources3(files, *, food=False, unified=False):
    """Keep the geography and v6 generator inputs immutable.

    All profiles stage identical source. The build supplies WS_ECON_FOOD and
    WS_ECON_UNIFIED in the settings header alongside the other optional flags.
    """
    staged = dict(files)
    for name in ('econ_resource_selection.inc', 'econ_resource_match.inc', 'econ_resources.inc'):
        staged[PRIVATE + name] = atlas_source(name)
    key = PRIVATE + 'island_selection.inc'
    staged[key] = replace(files[key], b'static int wsSelectIslands(',
                          b'#include "econ_resource_selection.inc"\nstatic int wsSelectIslands(',
                          'resource minimum filler')
    staged[key] = replace(staged[key], b'int pick=wsChooseBalancedFill(s,n);',
                          b'int pick=wsEconFill(s,n);', 'prefer compatible uninhabited templates')

    key = PRIVATE + 'resource_distribution.inc'
    data = replace(files[key], b'static int wsValidateStartResources(',
                   b'#include "econ_resources.inc"\nstatic int wsValidateStartResources(',
                   'resource limits and coverage')
    staged[key] = replace(data, b' if(s->guaranteeBasics&&!wsResourceRequirementsMet(',
                          b' if(!wsEconRecheckResources(s,error,cap))return 0;\n'
                          b' if(s->guaranteeBasics&&!wsResourceRequirementsMet(',
                          'recount resource limits on preview and scene preparation')
    key = PRIVATE + 'world_backend.c'
    data = replace(files[key], b'!wsGuaranteeStartResources(s,seed,error,cap)',
                   b'!wsEconApplyResources(s,seed,error,cap)', 'trusted start anchors before economy choices')
    # A specific start must stay on the selected map. Otherwise retry a bounded
    # number of packed previews for climate/shore requirements before refusing.
    data = replace(data, b' for(int attempt=0;attempt<(s->islandVariety?64:32);attempt++){',
                   b' unsigned resourceAttempts=0;\n'
                   b' for(int attempt=0;attempt<(s->islandVariety?64:32);attempt++){',
                   'bounded retries for economic constraints')
    staged[key] = replace(data, b'planCount=0;if(s->layoutStyle==6&&s->startIsland<0)continue;return 0;',
                          b'planCount=0;if(s->startIsland<0&&(s->layoutStyle==6||'
                          b'(wsEconActive(s)&&++resourceAttempts<8u)))continue;return 0;',
                          'retry before accepting a resource preview')
    files.update(staged)
