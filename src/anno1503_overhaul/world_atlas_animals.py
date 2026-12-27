"""Apply strict sight to moving wildlife in the single-player Atlas build."""

from .world_options import PRIVATE, replace


def apply_atlas_animals(files: dict[str, bytes]) -> None:
    vision_name = PRIVATE + 'start_visibility_vision.inc'
    runtime_name = PRIVATE + 'start_visibility_runtime.inc'
    # The audited actor layouts distinguish live whales from OccurrenceWal
    # (a resource), and the three wild animals from player-owned pack animals.
    # This common decision covers both guarded dispatch and its fast path.
    vision = replace(files[vision_name],
        b' int wildlife=a->vtable==0xf0ed0u||a->vtable==0xf13d0u||a->vtable==0xf1738u||a->vtable==0xf0570u;\n'
        b' if(!wildlife&&!c->view.enemy&&owner&&(!knownOwner||player))return wsVisibilityInSight(c,x,z);',
        b' int wildlife=a->vtable==0xf0ed0u||a->vtable==0xf13d0u||a->vtable==0xf1738u||\n'
        b'              a->vtable==0xf0570u||a->vtable==0xf0260u||a->vtable==0xf0bc0u;\n'
        b' if(!c->view.enemy&&(wildlife||(owner&&(!knownOwner||player))))return wsVisibilityInSight(c,x,z);',
        'strict sight for animals, wolves, whales, birds and dolphins')

    # Land animals also have separate draw and clipped-draw hooks outside
    # resident dispatch. Keep the existing identity and island bounds checks.
    runtime = replace(files[runtime_name],
        b'  if(!view.marked||view.map!=0)return 0;',
        b'  if(!view.marked||(view.map!=0&&view.enemy))return 0;',
        'standalone wildlife policy')
    runtime = replace(runtime,
        b' if(!context->view.marked||context->view.map!=0)return 0;',
        b' if(!context->view.marked||(context->view.map!=0&&context->view.enemy))return 0;',
        'per-draw wildlife policy')
    runtime = replace(runtime,
        b'   WSVisibilityChartReadView chart;if(!wsVisibilityChartReadBegin(&context->view,&chart))return -1;\n'
        b'   int visible=wsVisibilityChartMarkContext(context)&&wsVisibilityChartPoint(&context->view,x,y);wsVisibilityChartReadEnd(&chart);return !visible;',
        b'''   /* A terrain draw already owns a chart read view. Picking must
    * never mark a moved observer, nor rebuild the chart for every animal. */
   if(!context->view.map){
    if(context==wsVisibilityDrawContext){
     if(!wsVisibilityChartPoint(&context->view,x,y))return 1;
    }else{
     WSVisibilityChartReadView chart;if(!wsVisibilityChartReadBegin(&context->view,&chart))return -1;
     int known=wsVisibilityChartMarkContext(context)&&wsVisibilityChartPoint(&context->view,x,y);
     wsVisibilityChartReadEnd(&chart);if(!known)return 1;
    }
   }
   return !wsVisibilityInSight(context,x,y);''',
        'active sight on both audited land-wildlife draw paths')
    files[vision_name] = vision
    files[runtime_name] = runtime
