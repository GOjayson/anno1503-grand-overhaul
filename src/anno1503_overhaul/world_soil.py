"""Show staple crops and local soil without changing any production rules."""
from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_soil_guide(files):
    key = PRIVATE + 'menu_island_text.inc'
    data = replace(files[key], b'"Flax"', b'"Hemp (flax)"', 'rope crop in nearby lists')
    data = replace(data, b'wsMenuResourceNames(p->cropMask&0x1fffu', b'wsMenuResourceNames(p->cropMask&0xff6u',
                   'separate optional crop bonuses')
    data = replace(data, b'"Occupants: %s\\r\\nPlanned crops: %s\\r\\nPlanned minerals: %s\\r\\n"',
                   b'"Occupants: %s\\r\\nStaples on fertile land: %s\\r\\nCrop bonuses: %s\\r\\n"'
                   b'\n  "The crop bar includes staples. Ctrl + Shift shows local soil.\\r\\nPlanned minerals: %s\\r\\n"',
                   'distinguish staples, bonuses and actual soil')
    files[key] = replace(data, b'faction,plantText,oreText,',
                         b'faction,(d->fertileLand&&p->climate)?"Grain, Potatoes, Hemp (flax)":"None",plantText,oreText,',
                         'exclude polar and infertile plots')
    key = PRIVATE + 'menu_atlas.inc'
    data = replace(files[key], b'{"Flax",8,0,0,0}', b'{"Hemp (flax)",8,0,0,0}', 'rope crop layer')
    files[key] = replace(data, b'{"Grain",1,0,0,0}', b'{"Staple crops",0x1009,0,0,0},{"Grain",1,0,0,0}',
                         'staple crop filter')

    # The optional tile inspection can also request a surface without fog.
    # Bad projections there skip the guide, never turning the display black.
    key = PRIVATE + 'start_visibility_exploration.inc'
    data = replace(files[key], b'wsVisibilityExplorationSurfaceRead(void*renderer,void*context,WSVisibilityExplorationSurface*out)',
                   b'wsInspectSurface(void*renderer,void*context,WSVisibilityExplorationSurface*out,int guide)',
                   'inspect certified viewport on demand')
    data = replace(data, b'(!s.view.marked||(s.view.map!=0&&(s.view.map!=1||s.view.enemy)))',
                   b'(!s.view.marked||(!guide&&s.view.map!=0&&(s.view.map!=1||s.view.enemy)))',
                   'never query unmarked legacy worlds')
    data = replace(data, b'static int wsVisibilityExplorationPreflight(',
                   b'static int wsVisibilityExplorationSurfaceRead(void*r,void*c,WSVisibilityExplorationSurface*out){\n'
                   b' return wsInspectSurface(r,c,out,0);\n}\nstatic int wsVisibilityExplorationPreflight(',
                   'retain original normal preflight')
    data = replace(data, b'wsVisibilityExplorationSurfaceRead(s->renderer,s->context,&n)==',
                   b'wsInspectSurface(s->renderer,s->context,&n,s->view.map!=0)==', 'verify current surface ownership')
    data = replace(data, b'static int wsVisibilityApplyExploredSea(',
                   b'#include "soil_guide.inc"\nstatic int wsVisibilityApplyExploredSea(', 'in-game soil guide')
    data = replace(data, b' if(!status)return 0;if(status==2||surface.empty)return 1;',
                   b''' if(!status)return 0;
 if(status==2){
  wsSoilStatus(&surface.view,liveFrameContext);
  if(surface.view.marked==1&&wsSoilHeld()){
   double transform[6];
   if(wsInspectSurface(renderer,liveFrameContext,&surface,1)==1&&!surface.empty&&surface.view.map!=0&&
      wsVisibilityExplorationProjection(&surface,transform))wsSoilDraw(&surface);
  }
  return 1;
 }
 if(surface.empty)return 1;''', 'inspect discovered land outside Terra mode')
    files[key] = replace(data, b' wsVisibilityChartReadEnd(&read);return 1;',
                         b' wsSoilStatus(&surface.view,liveFrameContext);\n'
                         b' if(wsSoilHeld())wsSoilDraw(&surface);\n wsVisibilityChartReadEnd(&read);return 1;',
                         'inspect under same discovery guard as the visible terrain')
    for name in ('soil_guide.inc', 'soil_row.inc', 'soil_art.inc', 'soil_status.inc'):
        files[PRIVATE + name] = atlas_source(name)
