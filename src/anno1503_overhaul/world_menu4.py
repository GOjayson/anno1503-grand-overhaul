"""Add living-world pages to the existing game-owned advanced editor."""
from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_menu4(files, *, food=False, navy=False, unified=False):
    files[PRIVATE+'living_menu.inc'] = atlas_source('living_menu.inc')
    key = PRIVATE+'WorldSettings.c'
    data = replace(files[key], b'[640]', b'[800]', 'living controls', 4)
    files[key] = replace(data, b'pageControlCount>=640u', b'pageControlCount>=800u', 'living control limit')
    key = PRIVATE+'atlas_pages.inc'
    data = replace(files[key], b'page>WS_ECON_FLEET', b'page>19', 'living pages')
    files[key] = replace(data, b'if(i==page||', b'if(i==page||(i==1&&(page==15||page==19))||'
                         b'(i==5&&page==17)||(i==7&&page==18)||', 'parent tabs')
    key = PRIVATE+'menu_create.inc'
    data = replace(files[key], b' wsEconomyCreate(d);', b' wsEconomyCreate(d);wsLifeCreate(d);', 'create living controls')
    for title, width in ((b'Players and cultures', 222), (b'Exploration and visibility', 332), (b'Disasters', 330)):
        data = replace(data, title+b'",24,108,632,24', title+f'",24,108,{width},24'.encode(), 'living links')
    files[key] = replace(data, b'Fire and plague use Normal severity.',
                         b'Open Timing and warnings for fire and plague.', 'describe progression')
    key = PRIVATE+'menu_values.inc'
    data = replace(files[key], b'#include "econ_ui_menu.inc"',
                   b'#include "econ_ui_menu.inc"\n#include "living_menu.inc"', 'living editor')
    data = replace(data, b'!wsEconomyRead(d,s)||', b'!wsEconomyRead(d,s)||!wsLifeRead(d,&s->living)||', 'collect')
    data = replace(data, b'wsEconomySet(d,&s->econ);', b'wsEconomySet(d,&s->econ);wsLifeSet(d,&s->living);', 'restore')
    data = replace(data, b' if(wsEconomyCommand(d,id,notice)||',
                   b' if(wsLifeCommand(d,id,notice)||wsEconomyCommand(d,id,notice)||', 'living command')
    files[key] = replace(data, b' wsEconomyChanged(d,id);',
                         b' wsEconomyChanged(d,id);wsLifeSync(d);\n'
                         b' if(id>=LIVING_ID(pirateRegion)&&id<=LIVING_ID(nativeAbundance))wsEconomyReselect(d);',
                         'settlement changes affect selection')
    key = PRIVATE+'world_menu_preview.inc'
    files[key] = replace(files[key], b' if(wsEconomyNotify(id,notification)||',
                         b' if(wsLifeNotify(id,notification)||wsEconomyNotify(id,notification)||', 'living preview')
