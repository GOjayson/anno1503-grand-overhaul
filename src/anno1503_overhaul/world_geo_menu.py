"""Add geography, terrain and per-island controls to the shared in-game editor."""

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


def apply_geo_menu(files, unified=False):
    for name in ('geo_menu.inc', 'geo_edit.inc', 'geo_drag.inc'):
        files[PRIVATE + name] = atlas_source(name)
    key = PRIVATE + 'WorldSettings.c'
    data = replace(files[key], b'enum { ID_MODE=380', b'''enum { ID_GEO_NAV=500,ID_GEO_TERRAIN,ID_GEO_LOCK,ID_GEO_ROTATE,ID_GEO_REPLACE,
 ID_GEO_UNLOCK,ID_GEO_MOVE,ID_GEO_NOTE,ID_GEO_CLEAR,ID_GEO_PLACE=520,ID_GEO_REGION,
 ID_GEO_MOUNTAIN=527,ID_GEO_RIVER,ID_GEO_COAST,ID_GEO_CAPTAIN,
 ID_GEO_SHAPE=540,ID_GEO_VOLCANO=547,ID_GEO_EMPTY=550,ID_GEO_COUNTS=580 };
enum { ID_MODE=380''', 'editor commands')
    data = replace(data, b' int blind,advanced,gridError;',
                   b' WSGeoPin geoPins[128]; int geoMoving,geoDX,geoDY;\n int blind,advanced,gridError;',
                   'island editing state')
    data = replace(data, b'[320]', b'[480]', 'capacity for two additional pages', 4)
    data = replace(data, b'pageControlCount>=320u', b'pageControlCount>=480u', 'page capacity')
    files[key] = replace(data, b'if(id==ID_REGENERATE){', b'if(id==ID_REGENERATE){wsGeoRelease(d,0);',
                         'keep permanent locks only on regenerate')
    key = PRIVATE + 'menu_create.inc'
    data = replace(files[key], b'"Grouped archipelagos","Central ocean"};',
                   b'"Grouped archipelagos","Central ocean","Continents","Island chains","Twin worlds",'
                   b'"New World","Central continent","Inland sea","Trade crossroads",'
                   b'"Remote archipelagos","Symmetrical","Ring of fire"};', 'geographical layout names')
    data = replace(data, b'180,ID_LAYOUT_STYLE),layout,3,0);',
                   b'320,ID_LAYOUT_STYLE),layout,13,0);', 'new layout list')
    data = replace(data, b'24,196,620,326,ID_ISLAND_DETAILS', b'24,280,620,242,ID_ISLAND_DETAILS',
                   'space for edit tools')
    files[key] = replace(data, b' if(!wsAtlasFooter(d,w))', b' wsGeoCreate(d);\n if(!wsAtlasFooter(d,w))',
                         'construct new pages before navigation')
    key = PRIVATE + 'atlas_controls.inc'
    data = replace(files[key], b'24,16,422,36,ID_TITLE);', b'''24,16,194,36,ID_TITLE);
 wsAtlasButton(d,ID_GEO_NAV,"Geography",224,17,114,34);
 wsAtlasButton(d,ID_GEO_TERRAIN,"Terrain",346,17,114,34);''', 'new navigation')
    if unified:
        data = replace(data, b'"Start custom world",BS_DEFPUSHBUTTON',
                       b'd->multiplayerPreview?"Use this world":"Start custom world",BS_DEFPUSHBUTTON',
                       'host confirmation')
        data = replace(data, b'developmentConfigured&&prepareBackend?configuredStatus',
                       b'(d->multiplayerPreview||(developmentConfigured&&prepareBackend))?configuredStatus',
                       'host status')
        journal = PRIVATE + 'menu_journal.inc'
        code = replace(files[journal], b' if(!wsJournalAllowReveal(d,&target))return;',
                       b' if(d->multiplayerPreview&&!wsMultiplayerOptionsSupported(&target,0)){\n'
                       b'  status(d,"These options are unavailable in this multiplayer session.");return;\n }\n'
                       b' if(!wsJournalAllowReveal(d,&target))return;', 'validate host world codes')
        files[journal] = replace(code, b' wsMenuApplySettings(d,s);',
                                 b' wsMenuApplySettings(d,s);wsMultiplayerPreviewControls(d);', 'host restrictions')
    files[key] = data
    key = PRIVATE + 'atlas_pages.inc'
    data = replace(files[key], b'page<0||page>8', b'page<0||page>10', 'two new pages')
    files[key] = replace(data, b' HWND home=GetDlgItem', b''' for(int i=0;i<2;i++){
  HWND tab=GetDlgItem(d->window,ID_GEO_NAV+i);
  ShowWindow(tab,d->advanced?SW_SHOWNA:SW_HIDE);
  if(page==9+i)SetPropA(tab,"ws.active",(HANDLE)(UINT_PTR)1);else RemovePropA(tab,"ws.active");
 }
 HWND home=GetDlgItem''', 'advanced navigation')
    key = PRIVATE + 'menu_values.inc'
    data = replace(files[key], b'static void wsMenuLegacyLimits(',
                   b'#include "geo_menu.inc"\n#include "geo_edit.inc"\nstatic void wsMenuLegacyLimits(',
                   'editor and transactions')
    data = replace(data, b'wsAtlasVisibility(d);wsGridResults(d);',
                   b'wsAtlasVisibility(d);wsGridResults(d);wsGeoRefresh(d);', 'show vacant counts')
    data = replace(data, b'!wsAtlasCargo(d,s))', b'!wsAtlasCargo(d,s)||!wsGeoRead(d,s))', 'collect geography')
    data = replace(data, b' wsGridApply(d,s);', b' wsGridApply(d,s);wsGeoSet(d,&s->geo);', 'restore geography')
    data = replace(data, b' if(wsAtlasAction(d,id,notice))',
                   b' if(!d->creating&&notice==BN_CLICKED&&(id==ID_GRID_APPLY||id==ID_GRID_RESET||'
                   b'id==ID_CLEAR_LEGACY_LIMITS||(id>=ID_RESET_ROW&&id<ID_RESET_ROW+6)))wsGeoRelease(d,0);\n'
                   b' if(wsAtlasAction(d,id,notice))', 'release temporary locks for table actions')
    data = replace(data, b' if(wsAtlasAction(d,id,notice))', b' if(wsGeoCommand(d,id,notice)||wsAtlasAction(d,id,notice))',
                   'dispatch edit commands')
    data = replace(data, b' if(id!=ID_MONEY&&id!=ID_AI_DIFFICULTY',
                   b' if(id==ID_GEO_PLACE||id==ID_LAYOUT_STYLE)wsGeoControls(d);\n'
                   b' if(id==ID_MAP_VISIBILITY&&wsMenuMapConcealed(d))wsGeoRelease(d,1);\n'
                   b' if(id!=ID_GEO_CAPTAIN&&id!=ID_MONEY&&id!=ID_AI_DIFFICULTY', 'handle changed controls')
    files[key] = replace(data, b'&&id!=ID_MERCHANT_FREQUENCY){d->preferredIsland',
                         b'&&id!=ID_MERCHANT_FREQUENCY){wsGeoRelease(d,0);d->preferredIsland',
                         'discard temporary pins when changing the map')
    key = PRIVATE + 'menu_atlas.inc'
    data = replace(files[key], b'static int wsAtlasMouse(', b'#include "geo_drag.inc"\nstatic int wsAtlasMouse(',
                   'drag island helpers')
    data = replace(data, b'd->atlasDrag=0;', b'd->atlasDrag=d->geoMoving=0;', 'cancel drag', 2)
    data = replace(data, b'  SetFocus(w);SetCapture(w);',
                   b'  SetFocus(w);wsGeoBeginDrag(d,w,lp);SetCapture(w);', 'pick land before panning')
    files[key] = replace(data, b' if(msg==WM_LBUTTONUP){',
                         b' if(d->geoMoving){wsGeoDrag(d,w,msg,dx,dy);return 1;}\n if(msg==WM_LBUTTONUP){',
                         'apply island edit only on release')
    key = PRIVATE + 'world_menu_preview.inc'
    data = replace(files[key], b'static int settingsNotification(int id,int notification){',
                   b'static int settingsNotification(int id,int notification){\n if(wsGeoNotify(id,notification))return 1;',
                   'automatic live preview')
    if unified:
        # Keep host start markers in New World even with balance turned off.
        data = replace(data, b'!d->previewSettings.fairStarts&&!chosen)continue;',
                       b'!d->previewSettings.fairStarts&&d->previewSettings.layoutStyle!=6&&!chosen&&!faction)continue;',
                       'display relocated western fleets and faction markers')
        # Capacity is a generation constraint. Reject before recording the map
        # in history or applying an island edit, including on an undo.
        data = replace(data, b' if(valid&&d->multiplayerPreview&&!wsMultiplayerCultureCapacity(d->previewIslands,d->previewCount)){\n'
                       b'  valid=0;d->previewValid=0;status(d,wsMultiplayerCultureCapacityMessage);\n }\n',
                       b'', 'move capacity check before preview commit')
        data = replace(data, b'  if(valid){if(d->previewSettings.mapSeed',
                       b'  if(valid&&d->multiplayerPreview&&!wsMultiplayerCultureCapacity(d->previewIslands,(uint32_t)count)){\n'
                       b'   valid=0;message(error,sizeof error,wsMultiplayerCultureCapacityMessage);\n  }\n'
                       b'  if(valid){if(d->previewSettings.mapSeed', 'validate the host before history')
        # The unified DLL can enter either setup. Extra western islands are
        # needed only for a cooperative scene's four player anchors.
        placement = PRIVATE + 'geo_placement.inc'
        files[placement] = replace(files[placement], b'(uint32_t)s->aiCount',
            b'((uint32_t)s->aiCount+(WorldSettingsMultiplayerPreviewActive()?3u:0u))',
            'reserve four western anchor islands and room for opponents', 3)
    data = replace(data, b'DeleteObject(match);DeleteObject(muted);',
                   b'DeleteObject(match);DeleteObject(muted);wsGeoDrawLocks(d,dc,&map);', 'show locked footprints')
    files[key] = replace(data, b'InflateRect(&selection,1,1);',
                         b'if(d->geoMoving)OffsetRect(&selection,d->geoDX,d->geoDY);\n   InflateRect(&selection,1,1);',
                         'track the snapped footprint')
