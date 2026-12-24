/* A short-lived, click-through owned window. No game memory is ever passed
 * to the UI worker. Only that worker creates, paints and destroys the alert.
 * Do not change focus, pump messages on the game thread or cover other apps. */
typedef struct {
    volatile LONG busy;
    HWND owner;
    char text[144];
} NavyAlert;
static NavyAlert alerts[3];
static const wchar_t alert_class[]=L"Anno1503.Navy.Sighting.9";

static LRESULT CALLBACK alert_proc(HWND window,UINT msg,WPARAM wp,LPARAM lp) {
    if (msg==WM_NCHITTEST) return HTTRANSPARENT;
    if (msg==WM_MOUSEACTIVATE) return MA_NOACTIVATE;
    if (msg==WM_PAINT) {
        PAINTSTRUCT ps;
        HDC dc=BeginPaint(window,&ps);
        RECT rect;
        GetClientRect(window,&rect);
        HBRUSH brush=GetStockObject(DC_BRUSH);
        SetDCBrushColor(dc,RGB(14,37,48));
        FillRect(dc,&rect,brush);
        SetDCBrushColor(dc,RGB(219,180,99));
        FrameRect(dc,&rect,brush);
        rect.left+=14;
        rect.right-=14;
        SetBkMode(dc,TRANSPARENT);
        SetTextColor(dc,RGB(255,235,185));
        HFONT font=CreateFontW(-19,0,0,0,FW_SEMIBOLD,0,0,0,DEFAULT_CHARSET,
            OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,L"Segoe UI");
        HFONT old=font ? SelectObject(dc,font) : NULL;
        const char *line=(const char *)GetWindowLongPtrW(window,GWLP_USERDATA);
        if (line) DrawTextA(dc,line,-1,&rect,DT_CENTER|DT_VCENTER|DT_SINGLELINE|DT_NOPREFIX|DT_END_ELLIPSIS);
        if (font) { SelectObject(dc,old); DeleteObject(font); }
        EndPaint(window,&ps);
        return 0;
    }
    return DefWindowProcW(window,msg,wp,lp);
}

static DWORD WINAPI present_alert(void *snapshot) {
    NavyAlert *a=snapshot;
    HWND owner=a->owner;
    RECT rect;
    POINT pos={0};
    WNDCLASSW cls={0};
    cls.lpfnWndProc=alert_proc;
    cls.lpszClassName=alert_class;
    cls.hInstance=GetModuleHandleW(L"NavyOverhaul.dll");
    if (GetForegroundWindow()!=owner || !GetClientRect(owner,&rect) ||
        rect.right<360 || rect.bottom<260 || !ClientToScreen(owner,&pos) || !cls.hInstance ||
        (!RegisterClassW(&cls) && GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)) goto done;
    int width=rect.right<680 ? rect.right-20 : 660;
    HWND window=CreateWindowExW(WS_EX_TRANSPARENT|WS_EX_LAYERED|WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW,
        alert_class,L"",WS_POPUP,pos.x+(rect.right-width)/2,pos.y+58+48*(int)(a-alerts),
        width,44,owner,NULL,cls.hInstance,NULL);
    if (!window) goto done;
    SetWindowLongPtrW(window,GWLP_USERDATA,(LONG_PTR)a->text);
    if (SetLayeredWindowAttributes(window,0,240,LWA_ALPHA) && GetForegroundWindow()==owner) {
        ShowWindow(window,SW_SHOWNOACTIVATE);
        DWORD start=GetTickCount();
        while (GetTickCount()-start<6000 && GetForegroundWindow()==owner && IsWindow(window)) {
            MSG msg;
            while (PeekMessageW(&msg,window,0,0,PM_REMOVE)) DispatchMessageW(&msg);
            Sleep(80);
        }
    }
    DestroyWindow(window);
done:
    InterlockedExchange(&a->busy,0);
    return 0;
}

static int alert_line(const char *text) {
    HWND owner=GetForegroundWindow();
    DWORD pid=0;
    if (!owner || !GetWindowThreadProcessId(owner,&pid) || pid!=GetCurrentProcessId()) return 0;
    for (unsigned i=0;i<sizeof alerts/sizeof *alerts;++i) {
        NavyAlert *a=alerts+i;
        if (InterlockedCompareExchange(&a->busy,1,0)) continue;
        a->owner=owner;
        snprintf(a->text,sizeof a->text,"%s",text);
        HANDLE worker=CreateThread(NULL,0,present_alert,a,0,NULL);
        if (worker) { CloseHandle(worker); return 1; }
        InterlockedExchange(&a->busy,0);
        break;
    }
    return 0;
}
