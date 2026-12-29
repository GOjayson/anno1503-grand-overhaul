"""Shared in-game editor and fog additions for the current public profiles.

Apply only after the verified v6 generator and host-specific staging. Settings,
the map algorithm and legacy chart imports are preserved. The final per-host DLL
fingerprint covers the editor and all of its native inputs separately.
"""
from pathlib import Path

from .frozen_runner import source_directory
from .world_options import PRIVATE, replace
from .world_runtime_build import RuntimeBuildError


def atlas_source(name: str) -> bytes:
    root = Path(source_directory()) / 'native/world_atlas'
    source = root / name
    if (source.parent != root or source.resolve() != source or not source.is_file()
            or source.suffix != '.inc'):
        raise RuntimeBuildError('Missing reviewed World Settings editor source: ' + name)
    return source.read_bytes()


def _section(data, start, end, value):
    """Replace one bounded block in the already fingerprinted parent editor."""
    if data.count(start) != 1 or data.count(end) != 1 or data.index(start) >= data.index(end):
        raise RuntimeBuildError('Unrecognized World Settings editor block: ' + start.decode())
    return data[:data.index(start)] + value + data[data.index(end):]


def apply_atlas_editor(files):
    from .world_atlas_preview import apply_atlas_preview
    apply_atlas_preview(files)
    unified = b'WSPreviewSnapshot *multiplayerPreview;' in files[PRIVATE + 'WorldSettings.c']
    # Use precisely the same template filters for the editable grid and
    # the planner, without changing its active world or consuming RNG.
    policy = files[PRIVATE + 'selection_policy.inc']
    policy = replace(policy, b'static int wsEligible(const WSTemplate*t,const WSWorldSettings*s){',
                     b'static int wsAtlasEligible(const WSTemplate*t,const WSWorldSettings*s,uint32_t extent){',
                     'query eligibility for an explicit world size')
    files[PRIVATE + 'selection_policy.inc'] = replace(policy,
        b' return gap<=wsWorld/2u&&t->width<=wsWorld-2u*gap&&t->height<=wsWorld-2u*gap;',
        b''' return gap<=extent/2u&&t->width<=extent-2u*gap&&t->height<=extent-2u*gap;
}
static int wsEligible(const WSTemplate*t,const WSWorldSettings*s){
 return wsAtlasEligible(t,s,wsWorld);
}
void wsAtlasAvailability(const WSWorldSettings*s,uint32_t out[18]){
 memset(out,0,sizeof(uint32_t)*18u);
 for(unsigned i=0;i<WS_COUNT;i++)if(wsTemplates[i].climate<6&&wsAtlasEligible(&wsTemplates[i],s,s->worldSize))
  out[wsIslandQuotaCell(&wsTemplates[i])]=1;''', 'catalogue availability for each grid cell')
    for name in ('atlas_skin', 'atlas_grid', 'atlas_pages', 'menu_journal', 'atlas_choice'):
        files[PRIVATE + name + '.inc'] = atlas_source(name + '.inc')
    create = files[PRIVATE + 'menu_create.inc']
    # Preserve the selected host's cargo label and the original advanced forms.
    create = _section(create, b' label(d,"Custom world"', b' d->creatingPage=0;',
                      b' wsAtlasHeader(d);\n')
    create = _section(create, b' label(d,"Climate",24,280', b' d->creatingPage=7;',
                      b' wsGridCreate(d);\n')
    footer = b' if(!wsAtlasFooter(d,w))return 0;\n'
    if unified:
        # Keep the host profile's original occupant defaults.
        footer += create[create.index(b' if(d->multiplayerPreview){\n  for(int i=0;i<8;i++)SendDlgItemMessageA(w,ID_CULTURE'):
                         create.index(b' wsMenuShowSizeLimits(d);')]
    create = _section(create, b' d->creatingPage=-1;\n label(d,"Map seed"', b' wsMenuShowSizeLimits(d);', footer)
    create = _section(create, b' const char*tabs[]=', b' d->creatingPage=-1;d->preferredIsland', b'')
    create = replace(create, b'd->quotaClimate=0;memset(d->quotaSizeMin,0,sizeof d->quotaSizeMin);\n'
                     b' for(uint32_t i=0;i<18u;i++)d->quotaSizeMax[i]=128;', b'', 'no hidden size rows')
    visibility = b'ID_MAP_VISIBILITY),visibility,' + (
        b'd->multiplayerPreview?WS_MULTIPLAYER_VISIBILITY_CHOICES:3' if unified else b'3')
    create = replace(create, visibility+b',1);', visibility+b',d->blind?0:1);', 'cover before first paint')
    create = replace(create, b'wsMenuShowSizeLimits(d);wsMenuLegacyLimits(d);',
                     b'wsAtlasOverview(d);wsJournalButtons(d);wsMenuLegacyLimits(d);', 'initial grid')
    create = replace(create, b'wsMenuPage(d,0);', b'wsMenuPage(d,8);', 'open overview')
    create = replace(create, b'Strict line of sight shows moving enemies within 48 tiles. Buildings remain as last seen until you return.',
                     b'With strict sight, unknown waters stay dark in Terra Incognita. Explored areas outside sight turn grey. '
                     b'Buildings remain as last seen. Ships, troops and wildlife need live sight.', 'fog explanation')
    create = replace(create, b'"AI difficulty"', b'"AI aggression"', 'clarify war settings')
    create = replace(create, b'All islands count, including natives, Pirates and Venetians. Every climate is kept for resources. Overall Island size still applies; choose Mixed on Map for unrestricted sizes.',
                     b'All islands count, including inhabited ones. A dash means no eligible template. Choose Mixed on Map to allow every available size.', 'explain disabled cells')
    create = replace(create, b'24,394,620,156);', b'24,370,620,108);\n wsAtlasShare(d);', 'share controls')
    files[PRIVATE + 'menu_create.inc'] = create

    values = files[PRIVATE + 'menu_values.inc']
    values = replace(values, b'Click any island to inspect it. S: human start; 1-3: AI starts.',
                     b'Click an island for details and starting options.', 'short chart hint')
    values = _section(values, b'static void wsMenuPage(', b'static void wsMenuPutNumber(',
                      b'#include "atlas_grid.inc"\n#include "atlas_pages.inc"\n')
    values = _section(values, b'static int wsMenuReadSizeLimits(', b'static void wsMenuLegacyLimits(', b'')
    disasters = (b' if(d->multiplayerPreview&&!WS_MP_INDIVIDUAL_DISASTERS){\n  s->disasterMask='
                 if unified else b' s->disasterMask=')
    values = _section(values, b' for(uint32_t i=0;i<6u;i++)if(!integer(', disasters,
                      b' if(!wsGridCollect(d,s))return 0;\n')
    values = _section(values, b' for(uint32_t i=0;i<6u;i++){wsMenuPutNumber(', b' wsMenuPutSeed(d,s->mapSeed);',
                      b' wsGridApply(d,s);\n')
    values = _section(values, b' if(id==ID_SIZE_CLIMATE&&notice', b' if(id==ID_CLEAR_LEGACY_LIMITS',
                      b' if(wsAtlasAction(d,id,notice))return 1;\n')
    values = replace(values, b' KillTimer(d->window,WS_PREVIEW_TIMER);wsMenuApplySettings(d,&value);',
                     b' if(!wsJournalAllowReveal(d,&value))return;\n'
                     b' KillTimer(d->window,WS_PREVIEW_TIMER);invalidatePreview(d);wsMenuApplySettings(d,&value);',
                     'no silent reveal on preset import')
    values = replace(values, b' if(!wsGridCollect(d,s))return 0;',
                     b' if(!wsGridCollect(d,s)||!wsAtlasCargo(d,s))return 0;', 'explain cargo capacity')
    values = replace(values, b'static void wsMenuIslandInfo(DialogState*d){',
                     b'static void wsMenuIslandInfo(DialogState*d){\n wsAtlasVisibility(d);wsGridResults(d);',
                     'conceal all chart controls')
    values = replace(values, b'Small: 64/80 tiles; medium: 128; large: 256. Polar has no large template.',
                     b'Small 64/80   Medium 128   Large 256 tiles.\\r\\nAll counts include inhabited islands.',
                     'size legend')
    files[PRIVATE + 'menu_values.inc'] = values

    preview = files[PRIVATE + 'world_menu_preview.inc']
    preview = replace(preview, b'd->previewValid=1;wsMenuStartHint(d);',
                      b'd->previewValid=1;wsJournalRecord(d,regenerate);wsMenuStartHint(d);', 'remember map')
    preview = replace(preview, b'd->previewValid=0;d->previewCount=0;',
                      b'd->previewValid=0;d->previewCount=0;wsJournalButtons(d);', 'journal during edits')
    preview = replace(preview, b' if(id==ID_SEED||', b' if(id>=ID_GRID&&id<ID_GRID+24)return notification==EN_CHANGE;\n'
                      b' if(id==ID_SEED||', 'grid notifications')
    files[PRIVATE + 'world_menu_preview.inc'] = preview

    menu = files[PRIVATE + 'WorldSettings.c']
    menu = replace(menu, b'typedef struct DialogState {', b'''enum { ID_MODE=380, ID_OVERVIEW, ID_COPY_WORLD, ID_PASTE_WORLD, ID_HISTORY_PREV, ID_HISTORY_NEXT,
 ID_ZOOM_IN, ID_ZOOM_OUT, ID_ZOOM_FIT, ID_OVERLAY, ID_TITLE, ID_GRID_TOTAL, ID_GRID_RESET,
 ID_GRID=400, ID_RESULT=430, ID_RESET_ROW=440, ID_GRID_COPY=450, ID_GRID_APPLY, ID_GRID_AUTO };
typedef struct DialogState {''', 'atlas controls')
    menu = replace(menu, b'int32_t quotaSizeMin[18],quotaSizeMax[18];int quotaClimate;',
                   b'''WSSettings journal[10]; int journalCount,journalAt,journalReplay;
 int blind,advanced,gridError; RECT original[320]; int simple[320]; uint32_t available[18];
 HFONT heading;''', 'per-dialog state')
    menu = replace(menu, b'static HWND control(', b'#include "atlas_skin.inc"\nstatic HWND control(', 'paint controls')
    menu = replace(menu, b' if(c&&d->creatingPage>=0)', b' if(c)wsSkinControl(c);\n if(c&&d->creatingPage>=0)',
                   'theme buttons and drop-downs')
    menu = replace(menu, b'#include "menu_values.inc"', b'''static int wsJournalAllowReveal(DialogState*,const WSSettings*);
static void wsJournalCommand(DialogState*,int);
static void wsAtlasCommand(DialogState*,int);
static void wsAtlasFillOverlay(HWND);
#include "menu_values.inc"
#include "menu_journal.inc"''', 'journal support')
    menu = replace(menu, b'#include "menu_create.inc"', b'#include "atlas_controls.inc"\n#include "menu_create.inc"',
                   'atlas toolbar')
    files[PRIVATE + 'atlas_controls.inc'] = atlas_source('atlas_controls.inc')
    menu = _section(menu, b' case WM_PAINT:{PAINTSTRUCT ps;', b' case WM_CLOSE:', b''' case WM_PAINT:wsAtlasPaint(d);return 0;
 case WM_ERASEBKGND:return 1;
 case WM_CTLCOLORSTATIC:case WM_CTLCOLORBTN:case WM_CTLCOLOREDIT:case WM_CTLCOLORLISTBOX:
  return wsSkinColour(msg,(HDC)wp,(HWND)lp,d->gridError);
 case WM_NCHITTEST:return wsSkinHit(w,lp);
''')
    menu = replace(menu, b'if(!wsMenuCollectAdvanced(d,&s))return 0;',
                   b'if(s.spacing>256){status(d,"Map spacing cannot exceed 256 tiles.");return 0;}\n'
                   b' if(!wsMenuCollectAdvanced(d,&s))return 0;', 'explain spacing before catalogue filters')
    menu = replace(menu, b'if(id==ID_BACK){', b'if(id==ID_BACK||id==IDCANCEL){', 'keyboard Back')
    menu = replace(menu, b'static int dialog(HWND owner,void*setup,uint8_t*frame){',
                   b'static int dialog(HWND owner,void*setup,uint8_t*frame,int blind){', 'blind setup')
    if unified:
        menu = replace(menu, b'uint8_t*frame,WSPreviewSnapshot*selection){',
                       b'uint8_t*frame,WSPreviewSnapshot*selection,int blind){', 'shared editor entry')
        menu = replace(menu, b'dialogWithPreview(owner,setup,frame,NULL);',
                       b'dialogWithPreview(owner,setup,frame,NULL,blind);', 'pass single-player visibility')
        menu = replace(menu, b'dialogWithPreview(owner,NULL,NULL,&selected);',
                       b'dialogWithPreview(owner,NULL,NULL,&selected,0);', 'host editor initial visibility')
    menu = replace(menu, b'd.owner=owner;d.setup=', b'd.owner=owner;d.blind=blind;d.setup=', 'initial visibility')
    menu = replace(menu, b'dialog(owner,NULL,NULL)', b'dialog(owner,NULL,NULL,0)', 'development entry')
    menu = _section(menu, b' d.font=(HFONT)GetStockObject(', b' WNDCLASSEXA c={0};c.cbSize=',
                   b' d.font=wsSkinFont(scaled(&d,16),0);d.ownsFont=d.font!=NULL;'
                   b'if(!d.font)d.font=(HFONT)GetStockObject(DEFAULT_GUI_FONT);\n')
    menu = replace(menu, b'case WM_DESTROY:KillTimer(w,WS_PREVIEW_TIMER);',
                   b'case WM_DESTROY:if(d->heading)DeleteObject(d->heading);KillTimer(w,WS_PREVIEW_TIMER);',
                   'release title')
    menu = replace(menu, b'WS_CAPTION|WS_SYSMENU', b'WS_POPUP|WS_CLIPCHILDREN', 'frameless editor', 3)
    menu = replace(menu, b'WS_EX_DLGMODALFRAME|WS_EX_CONTROLPARENT', b'WS_EX_CONTROLPARENT', 'no system frame', 3)
    menu = replace(menu, b'c.hbrBackground=(HBRUSH)(COLOR_BTNFACE+1);', b'c.hbrBackground=NULL;', 'stone backing')
    files[PRIVATE + 'WorldSettings.c'] = menu
    choice = _section(files[PRIVATE + 'menu_generation.inc'], b'#ifndef WS_MENU_GENERATION_CHOOSER',
                      b'static int wsMenuClassifySelection', b'#include "atlas_choice.inc"\n')
    choice = replace(choice, b'if(choice!=2)return choice==1?1:0;', b'if(choice!=2&&choice!=3)return choice==1?1:0;',
                     'third start route')
    files[PRIVATE + 'menu_generation.inc'] = replace(choice, b'WS_MENU_OPEN_CUSTOM(owner,setup,frame)',
        b'dialog(owner,setup,(uint8_t*)frame,choice==3)', 'blind from first frame')


def apply_singleplayer_atlas(files):
    from .world_atlas_animals import apply_atlas_animals
    from .world_atlas_discovery import apply_atlas_discovery
    from .world_atlas_fog import apply_atlas_fog
    apply_atlas_editor(files)
    apply_atlas_fog(files)
    apply_atlas_animals(files)
    apply_atlas_discovery(files)
