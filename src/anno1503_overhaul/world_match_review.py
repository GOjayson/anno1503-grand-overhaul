"""Read-only, game-owned map approval during the existing room agreement."""
from .world_options_snapshot import decode


def _lines(plan, count):
    s = plan['settings']
    visibility = ('Unexplored', 'Geography revealed', 'Fully explored')[s['mapVisibility']]
    fleet = ('Single', 'War', 'Merchant')[s['startingFleet']]
    if s['customFleet']:
        fleet = 'Custom'
    money = s['customMoney'] or s['startingMoney']
    lines = [f"{s['worldSize']} x {s['worldSize']}     {s['islandCount']} islands     {s['aiCount']} AI",
             f"{visibility}  /  "+('All activity' if s['enemyVisibility'] else 'Strict sight'),
             '   '.join(name for name, enabled in [('Pirates', s['factions'] & 1), ('Venetians', s['factions'] & 2),
                       ('Disasters', s['disasters'] and s['disasterMask'])] if enabled) or 'No special factions or hazards',
             'Group vision   '+('Live' if s['sharedSight'] else 'Charts' if s['sharedCharts'] else 'Private'),
             '', 'Seat      Gold        Fleet       Start    Group']
    for i in range(8 if count > 4 else 4):
        gold = s[f'seatGold{i}'] or money
        boats = (fleet, 'Single', 'War', 'Merchant')[s[f'seatFleet{i}']]
        spot = str(s[f'seatStart{i}'] or 'Auto')
        team = '-ABCD'[s[f'seatTeam{i}']]
        lines.append(f'{i+1:>3}   {gold:>7}     {boats:<9}   {spot:<4}      {team}')
    return lines


def review_map(owner, snapshot, count):
    """Require each participant to approve the same locally rebuilt map.

    The native menu worker stays in its current process. The modal is owned
    by the verified running game's lobby. A timeout or cancel rejects the
    offer without submitting the ready acknowledgement.
    """
    import ctypes as c
    from ctypes import wintypes as w
    from struct import pack

    plan = decode(snapshot)
    s = plan['settings']
    if not s.get('reviewMap'):
        return
    lines = _lines(plan, count)
    user = c.WinDLL('user32')
    gdi = c.WinDLL('gdi32')
    kernel = c.WinDLL('kernel32')
    ptr, integer, text = c.c_void_p, c.c_int, c.c_wchar_p

    def api(lib, name, result, *args):
        f = getattr(lib, name)
        f.argtypes, f.restype = args, result
        return f

    dialog = api(user, 'DialogBoxIndirectParamW', c.c_ssize_t, ptr, ptr, ptr, ptr, c.c_ssize_t)
    end = api(user, 'EndDialog', integer, ptr, c.c_ssize_t)
    child = api(user, 'CreateWindowExW', ptr, w.DWORD, text, text, w.DWORD, integer, integer, integer, integer,
                ptr, ptr, ptr, ptr)
    send = api(user, 'SendMessageW', c.c_ssize_t, ptr, w.UINT, c.c_size_t, c.c_ssize_t)
    get = api(user, 'GetDlgItem', ptr, ptr, integer)
    timer = api(user, 'SetTimer', c.c_size_t, ptr, c.c_size_t, w.UINT, ptr)
    client = api(user, 'GetClientRect', integer, ptr, c.POINTER(w.RECT))
    begin = api(user, 'BeginPaint', ptr, ptr, ptr)
    finish = api(user, 'EndPaint', integer, ptr, ptr)
    fill = api(user, 'FillRect', integer, ptr, c.POINTER(w.RECT), ptr)
    text_out = api(gdi, 'TextOutW', integer, ptr, integer, integer, text, integer)
    create = api(gdi, 'CreateSolidBrush', ptr, w.DWORD)
    select = api(gdi, 'SelectObject', ptr, ptr, ptr)
    delete = api(gdi, 'DeleteObject', integer, ptr)
    stock = api(gdi, 'GetStockObject', ptr, integer)
    colour = api(gdi, 'SetTextColor', w.DWORD, ptr, w.DWORD)
    bg = api(gdi, 'SetBkMode', integer, ptr, integer)
    oval = api(gdi, 'Ellipse', integer, ptr, integer, integer, integer, integer)
    instance = api(kernel, 'GetModuleHandleW', ptr, text)(None)
    palette = [create(rgb) for rgb in (0x241709, 0x564633, 0xDAC39B, 0xAAC0B1, 0x64A7B0,
                                       0x6CBAD3, 0x558E79, 0x5C96B7)]
    if not all(palette):
        for brush in filter(None, palette):
            delete(brush)
        raise ValueError('Could not prepare the world chart.')
    checked, accept, decline = 301, 302, 303

    def draw(hwnd):
        paint = c.create_string_buffer(128)
        dc = begin(hwnd, paint)
        try:
            rect = w.RECT()
            client(hwnd, c.byref(rect))
            fill(dc, c.byref(rect), palette[0])
            old = select(dc, stock(11))
            bg(dc, 1)
            colour(dc, 0x99D5FA)

            def write(x, y, value):
                text_out(dc, x, y, value, len(value))

            side = min(rect.bottom-110, rect.right-408)
            if side < 120:
                raise ValueError('The approval dialog is too small.')
            write(15, 13, 'World Settings    /    Map approval')
            fill(dc, c.byref(w.RECT(16, 44, 16+side, 44+side)), palette[1])
            if s['mapVisibility'] == 0:
                write(26, 44+side//2, 'Terra incognita')
                write(26, 65+side//2, 'Chart concealed')
            else:
                scale = side/s['worldSize']
                for row in plan['islands']:
                    x, y = 16+int(row['x']*scale), 44+int(row['y']*scale)
                    saved = select(dc, palette[2+row['climate']])
                    oval(dc, x, y, x+max(3, int(row['width']*scale)), y+max(3, int(row['height']*scale)))
                    select(dc, saved)
                write(16, 48+side, 'Approximate positions and sizes')
            for j, line in enumerate(lines):
                colour(dc, 0x99D5FA if j in (0, 5) else 0xDAE9F7)
                write(side+32, 52+20*j, line)
            select(dc, old)
        finally:
            finish(hwnd, paint)

    @c.WINFUNCTYPE(c.c_ssize_t, ptr, w.UINT, c.c_size_t, c.c_ssize_t)
    def proc(hwnd, msg, wp, lp):
        try:
            if msg == 0x110:
                rect = w.RECT()
                client(hwnd, c.byref(rect))
                right = rect.right
                for ident, label, style, left, width in (
                    (checked, 'I am ready', 3, 16, 156),
                    (accept, 'Accept map', 0, right-299, 140),
                    (decline, 'Decline', 0, right-149, 132)):
                    control = child(0, 'BUTTON', label, 0x50010000 | style, left, rect.bottom-43, width, 31,
                                    hwnd, ident, instance, None)
                    if not control:
                        raise ValueError('No map approval control.')
                    send(control, 0x30, stock(17), 1)
                if not timer(hwnd, 1, 20000, None):
                    raise ValueError('Could not time map approval.')
                return 1
            if msg == 15:
                draw(hwnd)
                return 1
            if msg in (16, 0x113) or (msg == 0x111 and wp & 65535 in (2, decline)):
                end(hwnd, 0)
                return 1
            if msg == 0x111 and wp & 65535 in (1, accept):
                if send(get(hwnd, checked), 0xF0, 0, 0) == 1:
                    end(hwnd, 1)
                return 1
        except Exception:
            end(hwnd, 0)
            return 1
        return 0

    # DS_CENTER, modal frame, caption and system menu. No external files.
    template = pack('<IIHhhhhHH', 0x80C80880, 0, 0, 0, 0, 428, 244, 0, 0)
    template += 'Anno 1503   /   Confirm within 20 seconds\0'.encode('utf-16le')
    try:
        if dialog(instance, c.create_string_buffer(template), owner, proc, 0) != 1:
            raise ValueError('Map declined or approval expired. Return to the lobby to choose again.')
    finally:
        for brush in palette:
            delete(brush)
