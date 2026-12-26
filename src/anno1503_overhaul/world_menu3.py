"""Extend the staged in-game Atlas with resource and fleet subpages."""

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_menu3(files, *, food=False, navy=False, unified=False):
    """Keep Simple, Advanced, presets and chart history on the same live controls."""
    for part in ('ids', 'resources', 'fleet', 'menu'):
        name = f'econ_ui_{part}.inc'
        files[PRIVATE + name] = atlas_source(name)

    key = PRIVATE + 'WorldSettings.c'
    menu = replace(files[key], b'enum { ID_GEO_NAV=500', b'#include "econ_ui_ids.inc"\nenum { ID_GEO_NAV=500',
                   'economy commands')
    menu = replace(menu, b'[480]', b'[640]', 'room for economy fields', 4)
    menu = replace(menu, b'pageControlCount>=480u', b'pageControlCount>=640u', 'economy field capacity')
    files[key] = replace(menu, b' WSGeoPin geoPins[128];',
                         b' WSEconomy econDraft; int fleetEdited,cargoEdited;\n WSGeoPin geoPins[128];', 'loadout draft')

    key = PRIVATE + 'atlas_pages.inc'
    pages = replace(files[key], b'page<0||page>10', b'page<0||page>WS_ECON_FLEET', 'economy subpages')
    pages = replace(pages, b'static void wsMenuPage(',
                    b'static void wsEconomyPage(DialogState*);\nstatic void wsMenuPage(', 'economy navigation')
    pages = replace(pages, b'int show=d->controlPages[i]==page||',
                    b'int show=(d->controlPages[i]==WS_ECON_SHARED&&(page==WS_ECON_CROPS||page==WS_ECON_ORES))||'
                    b'd->controlPages[i]==page||', 'shared resource controls')
    pages = replace(pages, b' if(i==page)SetPropA(tab,',
                    b' if(i==page||(i==0&&(page==WS_ECON_CROPS||page==WS_ECON_ORES))||'
                    b'(i==2&&page==WS_ECON_FLEET))SetPropA(tab,', 'highlight parent page')
    files[key] = replace(pages, b' if(visible)SendMessageA(d->window,WM_SETREDRAW,TRUE,0);',
                         b' wsEconomyPage(d);\n if(visible)SendMessageA(d->window,WM_SETREDRAW,TRUE,0);',
                         'reflect active custom choices')
    key = PRIVATE + 'menu_create.inc'
    create = replace(files[key], b' wsGeoCreate(d);',
                     b' wsGeoCreate(d);\n wsEconomyCreate(d);', 'create economy controls')
    create = replace(create, b'"World generation",24,108,632,24', b'"World generation",24,108,334,24',
                     'space for resource controls')
    create = replace(create, b'"Starting options",24,108,632,24', b'"Starting options",24,108,334,24',
                     'space for fleet controls')
    create = replace(create, b'24,510,620,138);', b'24,510,620,122);\n'
                     b' label(d,"In play, hold Ctrl + Shift over known land to inspect soil and crops.",24,639,620,32);',
                     'describe the live crop inspector')
    files[key] = replace(create, b'wsMenuPage(d,8);',
                         b'wsEconomySync(d);wsMenuPage(d,8);', 'apply initial economy states')

    key = PRIVATE + 'atlas_grid.inc'
    data = replace(files[key], b'if(!s->cargoMode)return 1;',
                   b'if(!s->cargoMode||s->econ.individualCargo)return 1;', 'individual load bypasses shared holds')
    files[key] = replace(data, b'int used=0,limit=s->startingFleet==1?8:4;',
                         b'int used=0,limit=8;\n for(int i=0;i<3;i++){\n'
                         b'  int ship=wsEconShip(s,i);\n'
                         b'  if(wsEconTrader(ship)&&wsEconHoldCount(ship)<limit)limit=wsEconHoldCount(ship);\n }',
                         'shared cargo must fit the actual trade ships')
    key = PRIVATE + 'menu_values.inc'
    values = replace(files[key], b'#include "geo_edit.inc"',
                     b'#include "geo_edit.inc"\n#include "econ_ui_menu.inc"', 'collect in-game economy choices')
    values = replace(values, b'wsGeoRefresh(d);', b'wsGeoRefresh(d);wsEconomyCounts(d);', 'refresh actual resources')
    values = replace(values, b'!wsAtlasCargo(d,s)||!wsGeoRead(d,s)',
                     b'!wsGeoRead(d,s)||!wsEconomyRead(d,s)||!wsAtlasCargo(d,s)', 'active fleet before capacity')
    values = replace(values, b'wsMenuLegacyLimits(d);wsMenuStartHint(d);d->creating=0;',
                     b'wsMenuLegacyLimits(d);wsEconomySet(d,&s->econ);wsMenuStartHint(d);d->creating=0;',
                     'apply economy to presets, history and world codes')
    values = replace(values, b' if(wsGeoCommand(d,id,notice)||',
                     b' if(wsEconomyCommand(d,id,notice)||wsGeoCommand(d,id,notice)||', 'dispatch economy controls')
    values = replace(values, b' if(id!=ID_GEO_CAPTAIN&&id!=ID_MONEY',
                     b' wsEconomyChanged(d,id);\n if(id<ID_ECON_FIRST&&id!=ID_FLEET&&id!=ID_GEO_CAPTAIN&&id!=ID_MONEY',
                     'retain edited terrain and starting position on economic changes')
    values = replace(values, b' if(id==ID_CARGO_MODE)wsMenuCargoControls(d);',
                     b' if(id==ID_CARGO_MODE)wsEconomySync(d);', 'shared supply controls')
    files[key] = replace(values, b' if(!integer(d->window,ID_CARGO_TOOLS,&s->cargoTools)||'
                         b'!integer(d->window,ID_CARGO_WOOD,&s->cargoWood)||!integer(d->window,ID_CARGO_FOOD,&s->cargoFood)){',
                         b' if(!wsEconomyReadShared(d,s)){', 'ignore invalid disabled shared cargo')
    key = PRIVATE + 'world_menu_preview.inc'
    files[key] = replace(files[key], b' if(wsGeoNotify(id,notification))',
                         b' if(wsEconomyNotify(id,notification)||wsGeoNotify(id,notification))',
                         'refresh economy options automatically')
    key = PRIVATE + 'atlas_skin.inc'
    files[key] = replace(files[key], b'(id>=ID_RESULT&&id<ID_RESULT+6))?WS_OCHRE',
                         b'(id>=ID_RESULT&&id<ID_RESULT+6)||(id>=ID_ECON_COUNT&&id<ID_ECON_COUNT+15)||'
                         b'(id>=ID_ECON_HOLDS&&id<ID_ECON_HOLDS+3))?WS_OCHRE',
                         'gold in-game resource and hold totals')
