"""Stage the single-player chart viewport without changing generation or saves."""
import hashlib
import struct

from .world_atlas import atlas_source
from .world_island_catalogue import IslandCatalogueError, _chunks, catalogue_rows
from .world_island_rotation import _grid
from .world_options import PRIVATE, replace


# Zero-based positions in the fingerprinted HE catalogue. No island artwork or
# terrain payload is stored here. Reproduce these sets with derive_landmarks().
_RIVERS = frozenset((
    59, 75, 76, 77, 78, 90, 98, 101, 111, 118, 120, 123, 126, 157, 158, 163,
    164, 165, 166, 167, 168, 171, 172, 178, 179, 180, 181, 182, 183, 184, 185,
    187, 188, 191, 192, 193, 194, 197, 203, 204, 205, 206, 213, 214, 227, 228,
    230, 235, 236, 237, 238, 239, 240, 241, 242, 243, 244, 247, 311, 316, 381,
    382, 389, 390, 412, 413, 414, 434, 436, 439, 440, 441,
))
_VOLCANOES = frozenset((79, 80, 81, 115, 117, 155, 156, 178, 179))
_LEVEL = frozenset((
    109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 124,
    125, 126, 235, 236, 237, 238, 239, 240, 241, 242, 243, 244, 245, 246, 247,
    409, 410, 411, 412, 413, 414, 415, 416, 417, 418, 419, 420, 438, 439, 440,
    441, 442,
))
_BROAD_COAST = frozenset((
    0, 1, 6, 10, 11, 18, 20, 32, 33, 38, 42, 44, 45, 46, 53, 54, 55, 56, 57,
    58, 60, 61, 62, 65, 66, 67, 68, 69, 70, 71, 72, 73, 76, 79, 80, 94, 99,
    103, 104, 105, 107, 108, 110, 112, 114, 119, 121, 122, 140, 141, 143, 147,
    157, 158, 159, 160, 186, 223, 236, 237, 240, 261, 263, 266, 275, 278, 283,
    284, 285, 291, 294, 295, 297, 298, 299, 301, 304, 305, 307, 308, 313, 318,
    319, 320, 321, 322, 323, 324, 325, 328, 329, 330, 331, 332, 333, 334, 335,
    336, 342, 345, 350, 353, 361, 362, 363, 364, 365, 368, 371, 373, 374, 376,
    379, 380, 393, 394, 400, 402, 409, 410, 411, 412, 413, 415, 416, 417, 418,
    419, 420, 422, 425, 427, 441, 443,
))


def _terrain_candidates(grid, width):
    """Estimate level ground and broad shore from HE's unpadded vertex grid.

    A 10-vertex-wide band has four rows of flat land facing five rows of
    water, the last three deep. This does not certify access or placement.
    """
    terrain = [grid[y:y+width] for y in range(0, len(grid), width)]
    level = [int(''.join('1' if v == 48 else '0' for v in row), 2) for row in terrain]
    area = sum((a & (a >> 1) & b & (b >> 1)).bit_count() for a, b in zip(level, level[1:]))
    for turn in range(4):
        if turn:
            terrain = list(zip(*terrain[::-1]))
            level = [int(''.join('1' if v == 48 else '0' for v in row), 2) for row in terrain]
        water = [int(''.join('1' if v < 48 else '0' for v in row), 2) for row in terrain]
        deep = [int(''.join('1' if v <= 24 else '0' for v in row), 2) for row in terrain]
        for i in range(len(terrain)-8):
            strip = (level[i] & level[i+1] & level[i+2] & level[i+3] &
                     water[i+4] & water[i+5] & deep[i+6] & deep[i+7] & deep[i+8])
            wide = strip
            for j in range(1, 10):
                wide &= strip >> j
            if wide:
                return area >= 10000, True
    return area >= 10000, False


def derive_landmarks(catalogue, read_template):
    """Offline derivation. Validate each source before inspecting its landscape."""
    rivers, volcanoes, level, coasts = set(), set(), set(), set()
    for row in catalogue_rows(catalogue):
        data = read_template(row['path'])
        if hashlib.sha256(data).hexdigest() != row['sha256']:
            raise IslandCatalogueError('Unrecognized preview landscape.')
        end = 16 + struct.unpack_from('<I', data, 12)[0]
        island, = (p for t, p in _chunks(data, 16, end) if t == b'INSEL5')
        parts = list(_chunks(island, 12, len(island)))
        width, height = row['fields'][:2]
        ground, coast = _terrain_candidates(_grid(parts, b'HEIGHT', width, height, 1), width)
        if ground:
            level.add(row['index'])
        if coast:
            coasts.add(row['index'])
        for tag, tile in parts:
            if tag not in (b'FLUESSE', b'GELAENDE'):
                continue
            if len(tile) < 6 or (len(tile)-6) % 6:
                raise IslandCatalogueError('Incomplete preview landscape tile.')
            for offset in range(6, len(tile), 6):
                definition = struct.unpack_from('<H', tile, offset)[0] & 0x3fff
                # Both HE definitions use 2708 for surf alone, 2701..2707 for
                # rivers, mouths and falls, and 1539/1540 for volcanic terrain.
                if tag == b'FLUESSE' and 2701 <= definition <= 2707:
                    rivers.add(row['index'])
                if tag == b'GELAENDE' and definition in (1539, 1540):
                    volcanoes.add(row['index'])
    return rivers, volcanoes, level, coasts


def _landmark_flags(catalogue):
    flags = []
    for row in catalogue_rows(catalogue):
        index, fields = row['index'], row['fields']
        value = (int(index in _RIVERS) | (int(index in _VOLCANOES) << 1)
                 | (int(bool(fields[5])) << 2) | (int(fields[8] >= 5000) << 3)
                 | (int(index in _LEVEL) << 4) | (int(index in _BROAD_COAST) << 5))
        flags.append(str(value))
    return ','.join(flags).encode('ascii')


def apply_atlas_preview(files):
    """Apply after the shared coast rotation codec, on staged files only."""
    menu = files[PRIVATE + 'WorldSettings.c']
    menu = replace(menu, b'} DialogState;', b''' int atlasLevel,atlasX,atlasY,atlasWheel,atlasDrag;
 int atlasDownX,atlasDownY,atlasFromX,atlasFromY;
 uint32_t atlasLayer; unsigned char atlasMatch[128];
} DialogState;''', 'per-editor chart state')
    # Win32 sends wheel events to the focused control even if the pointer is
    # over the chart. Route only events inside the preview before dialog keys.
    menu = replace(menu, b'if(!IsDialogMessageA(w,&m)){TranslateMessage(&m);',
                   b'if(m.message==WM_MOUSEWHEEL&&!SendDlgItemMessageA(w,ID_OVERLAY,CB_GETDROPPEDSTATE,0,0)'
                   b'&&wsAtlasWheel(&d,m.wParam,m.lParam))continue;\n'
                   b'  if(!IsDialogMessageA(w,&m)){TranslateMessage(&m);', 'wheel over chart')
    files[PRIVATE + 'WorldSettings.c'] = menu
    files[PRIVATE + 'menu_atlas.inc'] = replace(
        atlas_source('menu_atlas.inc'), b'/* reviewed catalogue flags */',
        _landmark_flags(files[PRIVATE + 'world_catalogue.h']), 'checked landscape census')

    click = files[PRIVATE + 'menu_preview.inc']
    click = replace(click, b''' RECT client;GetClientRect(window,&client);int width=client.right-client.left,height=client.bottom-client.top;
 int size=width<height?width:height;if(size<=0)return;
 int x=(int)(short)LOWORD(position)-client.left-(width-size)/2;
 int y=(int)(short)HIWORD(position)-client.top-(height-size)/2;''',
                    b''' RECT client;if(!GetClientRect(window,&client))return;
 RECT map=wsAtlasProjection(d,&client);int size=map.right-map.left;
 POINT at={(short)LOWORD(position),(short)HIWORD(position)};
 if(!PtInRect(&client,at))return;
 int x=at.x-map.left,y=at.y-map.top;''', 'shared pan and zoom coast hits')
    files[PRIVATE + 'menu_preview.inc'] = click

    preview = files[PRIVATE + 'world_menu_preview.inc']
    preview = replace(preview, b'static void paintPreview(',
                      b'static void wsMenuPreviewClick(DialogState*,HWND,LPARAM);\n'
                      b'#include "menu_atlas.inc"\nstatic void paintPreview(', 'chart helpers')
    preview = replace(preview, b''' int width=client->right-client->left,height=client->bottom-client->top;
 int size=width<height?width:height;RECT map={client->left+(width-size)/2,client->top+(height-size)/2,0,0};map.right=map.left+size;map.bottom=map.top+size;''',
                      b' RECT map=wsAtlasProjection(d,client);int size=map.right-map.left;',
                      'project all map features')
    preview = replace(preview, b'  HBRUSH land[6];',
                      b'  HBRUSH match=CreateSolidBrush(RGB(255,215,100)),muted=CreateSolidBrush(RGB(97,125,133));\n'
                      b'  HBRUSH land[6];', 'gold chart highlights')
    # Clip scanline iteration in screen space while preserving the original
    # full-island coordinates for the shared inverse rotation.
    preview = replace(preview, b'   for(int y=0;y<ih;y++){', b'''   int firstX=left<client->left?client->left-left:0,lastX=right>client->right?client->right-left:iw;
   int firstY=top<client->top?client->top-top:0,lastY=bottom>client->bottom?client->bottom-top:ih;
   if(firstX>=lastX||firstY>=lastY)continue;
   HBRUSH colour=d->atlasLayer?(d->atlasMatch[i]?match:muted):land[p->climate];
   for(int y=firstY;y<lastY;y++){''', 'visible chart rows')
    preview = replace(preview, b'    for(int x=0;x<=iw;x++){', b'    for(int x=firstX;x<=lastX;x++){',
                      'visible chart columns')
    preview = replace(preview, b'int solid=x<iw&&wsRotationPreviewSolid(',
                      b'int solid=x<lastX&&wsRotationPreviewSolid(', 'flush clipped scanlines')
    preview = replace(preview, b'FillRect(dc,&run,land[p->climate]);',
                      b'FillRect(dc,&run,colour);', 'highlight matching coastlines')
    preview = replace(preview, b'  for(int i=0;i<6;i++)DeleteObject(land[i]);',
                      b'  DeleteObject(match);DeleteObject(muted);\n'
                      b'  for(int i=0;i<6;i++)DeleteObject(land[i]);', 'release highlight brushes')
    preview = replace(preview, b'   if(p->templateIndex>=sizeof(wsTemplateFactions)',
                      b'   if(d->atlasLayer)continue;\n'
                      b'   if(p->templateIndex>=sizeof(wsTemplateFactions)',
                      'leave small resource islands unobstructed')
    preview = replace(preview, b' if(msg==WM_LBUTTONUP){wsMenuPreviewClick(d,w,lp);return 0;}',
                      b' if(wsAtlasMouse(d,w,msg,wp,lp))return 0;', 'capture drag and wheel')
    preview = replace(preview, b' d->previewValid=0;d->previewCount=0;',
                      b' wsAtlasStopDrag(d);d->atlasLayer=0;d->atlasWheel=0;\n'
                      b' d->previewValid=0;d->previewCount=0;', 'forget stale highlights')
    preview = replace(preview, b'if(valid){d->previewSettings=d->settings;',
                      b'if(valid){if(d->previewSettings.mapSeed!=d->settings.mapSeed||'
                      b'd->previewSettings.worldSize!=d->settings.worldSize)'
                      b'd->atlasLevel=d->atlasX=d->atlasY=0;\n'
                      b'   d->previewSettings=d->settings;', 'fit new worlds')
    preview = replace(preview, b' d->previewBusy=0;EnableWindow(',
                      b' d->previewBusy=0;if(valid)wsAtlasFilter(d,0);EnableWindow(',
                      'refresh layer without changing the map')
    files[PRIVATE + 'world_menu_preview.inc'] = preview
