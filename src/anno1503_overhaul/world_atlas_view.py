"""Use the certified viewport's span walker for individual discovery tiles."""

from .world_options import PRIVATE, replace


def apply_atlas_view(files: dict[str, bytes]) -> None:
    key = PRIVATE + 'start_visibility_exploration.inc'
    # Each leaf now summarizes one 8x8 bitmap. A mixed leaf propagates the
    # existing mixed sentinel up the tree even if all four siblings are mixed.
    # Uniform leaves and parents keep the original, wider pixel runs.
    view = replace(files[key], b'wsAtlasFogCell(v,side,x,z);', b'wsAtlasBlockFog(v,side,x,z);',
                   'per-block discovery and current sight')
    view = replace(view, b'Leaves retain the exact chart bit; mixed',
                   b'Leaves summarize the 64 tile states; mixed', 'tile summaries')
    view = replace(view, b'   if(!level){\n    run=wsVisibilityExplorationRun(wx,projection[2],width-x);',
                   b'   int mixed=charted==2;\n'
                   b'   if(!level&&!mixed){\n    run=wsVisibilityExplorationRun(wx,projection[2],width-x);',
                   'preserve uniform 8x8 runs')
    view = replace(view,
        b'    double span=(double)(8u<<level);int32_t bx=(int32_t)floor(wx/span),bz=(int32_t)floor(wz/span);',
        b'''    /* Only mixed leaves need a tile lookup. A one-tile run uses
     * the same inverse projection and endpoint proof as a larger block. */
    double span=mixed?1.0:(double)(8u<<level);
    int32_t bx=(int32_t)floor(wx/span),bz=(int32_t)floor(wz/span);
    if(mixed){
     charted=wsAtlasTileFog(&surface.view,(uint32_t)bx,(uint32_t)bz);
     if(charted!=WS_ATLAS_VISIBLE&&charted!=WS_ATLAS_REMEMBERED)charted=WS_ATLAS_UNCHARTED;
    }''', 'tile-sized runs only on the visible discovery boundary')
    view = replace(view, b'(!s.view.marked||s.view.map!=0)',
                   b'(!s.view.marked||(s.view.map!=0&&(s.view.map!=1||s.view.enemy)))',
                   'tint Geography with strict sight, delegate full and unrestricted views')
    view = replace(view, b'static void wsVisibilityExplorationBlack(const WSVisibilityExplorationSurface*s){',
                   b'static void wsVisibilityExplorationBlack(const WSVisibilityExplorationSurface*s){\n'
                   b' if(s->view.map)return;', 'never black out a revealed map on a missed observation')
    files[key] = replace(view, b'   if(!charted)for(uint32_t n=0;n<run;n++)',
                         b'   if(!charted&&!surface.view.map)for(uint32_t n=0;n<run;n++)',
                         'only Terra Incognita has black terrain')
