"""Short-lived, click-through feedback for the windowed single-player game."""

import logging
import sys
from threading import Event, Lock, Thread
from time import monotonic


_PREVIEW = 0.65


class QuayFeedback:
    """Keep window creation and drawing off the construction pipe thread."""

    def __init__(self, pid):
        self.pid = pid
        self._stop = Event()
        self._wake = Event()
        self._lock = Lock()
        self._preview = self._notice = None
        self._thread = None

    def __enter__(self):
        if sys.platform == "win32":
            self._thread = Thread(target=self._run, name="Quay feedback", daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=1)

    def show(self, ok: bool | None, message: str, seconds: float = _PREVIEW):
        # Coalesce repeated previews. Let the player read the result of a
        # click even if a new preview arrives immediately after construction.
        with self._lock:
            item = (monotonic() + seconds, ok, message)
            if seconds > _PREVIEW:
                self._notice, self._preview = item, None
            else:
                self._preview = item
        self._wake.set()

    def _active(self):
        with self._lock:
            now = monotonic()
            for item in (self._notice, self._preview):
                if item and item[0] > now:
                    return item[1:]
        return None

    def _run(self):
        try:
            panel = _Panel(self.pid)
            try:
                previous = None
                while not self._stop.is_set():
                    self._wake.clear()
                    panel.pump()
                    active = self._active()
                    bounds = panel.client() if active else None
                    if active and not bounds:
                        with self._lock:
                            self._notice = self._preview = None
                    current = (bounds, active) if bounds else None
                    if current != previous:
                        if current:
                            panel.draw(bounds, *active)
                        else:
                            panel.hide()
                        previous = current
                    self._wake.wait(0.03 if current else 0.2)
            finally:
                panel.close()
        except Exception:
            # Construction and the launcher's text log work independently.
            logging.getLogger(__name__).exception("Could not display quay feedback")


class _Panel:
    """A layered STATIC uses our bitmap without a Python window procedure."""

    def __init__(self, pid):
        import ctypes as c
        from ctypes import wintypes as w

        self.pid = pid
        self.c, self.w = c, w
        u = self.user = c.WinDLL("user32", use_last_error=True)
        g = self.gdi = c.WinDLL("gdi32", use_last_error=True)
        ptr, i, d, s = c.c_void_p, c.c_int, w.DWORD, w.LPCWSTR

        def bind(fn, result, *args):
            fn.argtypes = args
            fn.restype = result

        if hasattr(u, "SetThreadDpiAwarenessContext"):
            bind(u.SetThreadDpiAwarenessContext, ptr, ptr)
            u.SetThreadDpiAwarenessContext(-4)  # per-monitor v2, this worker only
        bind(u.GetForegroundWindow, ptr)
        bind(u.GetWindowThreadProcessId, d, ptr, ptr)
        bind(u.GetClientRect, i, ptr, ptr)
        bind(u.ClientToScreen, i, ptr, ptr)
        bind(u.IsIconic, i, ptr)
        bind(u.CreateWindowExW, ptr, d, s, s, d, i, i, i, i, ptr, ptr, ptr, ptr)
        bind(u.DestroyWindow, i, ptr)
        bind(u.ShowWindow, i, ptr, i)
        bind(u.PeekMessageW, i, ptr, ptr, i, i, i)
        bind(u.DispatchMessageW, c.c_ssize_t, ptr)
        bind(u.GetDC, ptr, ptr)
        bind(u.ReleaseDC, i, ptr, ptr)
        bind(u.DrawTextW, i, ptr, s, i, ptr, d)
        bind(u.FillRect, i, ptr, ptr, ptr)
        bind(u.UpdateLayeredWindow, i, ptr, ptr, ptr, ptr, ptr, ptr, d, ptr, d)
        bind(g.CreateCompatibleDC, ptr, ptr)
        bind(g.CreateCompatibleBitmap, ptr, ptr, i, i)
        bind(g.CreateFontW, ptr, i, i, i, i, i, *([d] * 8), s)
        bind(g.SelectObject, ptr, ptr, ptr)
        bind(g.GetStockObject, ptr, i)
        bind(g.SetDCBrushColor, d, ptr, d)
        bind(g.SetBkMode, i, ptr, i)
        bind(g.SetTextColor, d, ptr, d)
        bind(g.DeleteDC, i, ptr)
        bind(g.DeleteObject, i, ptr)
        # WS_EX_NOACTIVATE | LAYERED | TOOLWINDOW | TRANSPARENT | TOPMOST.
        # No cross-process window owner or game-thread input queue attachment.
        self.hwnd = u.CreateWindowExW(0x080800A8, "STATIC", "", 0x80000000,
                                      0, 0, 1, 1, None, None, None, None)
        if not self.hwnd:
            raise c.WinError(c.get_last_error())

    def pump(self):
        msg = self.w.MSG()
        while self.user.PeekMessageW(self.c.byref(msg), None, 0, 0, 1):
            self.user.DispatchMessageW(self.c.byref(msg))

    def client(self):
        u, w, ref = self.user, self.w, self.c.byref
        hwnd = u.GetForegroundWindow()
        pid, rect, pos = w.DWORD(), w.RECT(), w.POINT()
        if (hwnd and u.GetWindowThreadProcessId(hwnd, ref(pid)) and pid.value == self.pid
                and not u.IsIconic(hwnd) and u.GetClientRect(hwnd, ref(rect))
                and rect.right >= 360 and rect.bottom >= 260 and u.ClientToScreen(hwnd, ref(pos))):
            return hwnd, pos.x, pos.y, rect.right, rect.bottom
        return None

    def hide(self):
        self.user.ShowWindow(self.hwnd, 0)

    def close(self):
        self.user.DestroyWindow(self.hwnd)

    def draw(self, bounds, ok, message):
        u, g, w, c = self.user, self.gdi, self.w, self.c
        hwnd, left, top, width, height = bounds
        em = min(28, max(17, height // 58))
        screen = u.GetDC(None)
        if not screen:
            raise c.WinError(c.get_last_error())
        dc = font = bitmap = None
        try:
            dc = g.CreateCompatibleDC(screen)
            font = g.CreateFontW(-em, 0, 0, 0, 600, 0, 0, 0, 1, 0, 0, 4, 0, "Segoe UI")
            if not dc or not font or not g.SelectObject(dc, font):
                raise OSError("Could not prepare quay text")
            # DT_CENTER | WORDBREAK | NOPREFIX. Measure before allocating so
            # short instructions take less space and translations can wrap.
            flags = 0x811
            text = w.RECT(0, 0, min(width - 3*em, 46*em), 0)
            if not u.DrawTextW(dc, message, -1, c.byref(text), flags | 0x400):
                return
            wide = min(width - em, text.right + 2*em)
            high = min(5*em, text.bottom + em)
            bitmap = g.CreateCompatibleBitmap(screen, wide, high)
            if not bitmap or not g.SelectObject(dc, bitmap):
                raise OSError("Could not prepare quay panel")
            # GDI uses COLORREF (BGR). Keep a bright stripe at both ends.
            brush = g.GetStockObject(18)  # DC_BRUSH
            # A free, unfinished plan is amber. Red means placement failed.
            stripe, background = {True: (0xA7E677, 0x302E10), False: (0x7286FF, 0x212044),
                                  None: (0x57CDFF, 0x103246)}[ok]
            g.SetDCBrushColor(dc, stripe)
            u.FillRect(dc, c.byref(w.RECT(0, 0, wide, high)), brush)
            g.SetDCBrushColor(dc, background)
            u.FillRect(dc, c.byref(w.RECT(em//3, 1, wide-em//3, high-1)), brush)
            g.SetBkMode(dc, 1)
            g.SetTextColor(dc, 0xEDF9FF)
            text = w.RECT(em, em//2, wide-em, high)
            u.DrawTextW(dc, message, -1, c.byref(text), flags | 0x8000)
            pos = w.POINT(left+(width-wide)//2, top+max(60, height//13))
            blend = (c.c_ubyte * 4)(0, 0, 246, 0)
            if not u.UpdateLayeredWindow(self.hwnd, screen, c.byref(pos), c.byref(w.SIZE(wide, high)),
                                         dc, c.byref(w.POINT()), 0, blend, 2):
                raise c.WinError(c.get_last_error())
            if u.GetForegroundWindow() == hwnd:
                u.ShowWindow(self.hwnd, 4)  # SW_SHOWNOACTIVATE
            else:
                self.hide()
        finally:
            if dc:
                g.DeleteDC(dc)
            if bitmap:
                g.DeleteObject(bitmap)
            if font:
                g.DeleteObject(font)
            u.ReleaseDC(None, screen)
