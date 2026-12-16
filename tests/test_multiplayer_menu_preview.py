"""Exercise the actual multiplayer poll loop with Win32 pipes and a virtual clock."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "src/anno1503_overhaul/native/multiplayer_menu"
FIXTURE = r"""
#ifdef NDEBUG
#undef NDEBUG
#endif
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <windows.h>
#include <assert.h>
#include <stdint.h>
#include <wchar.h>

/* No game, windows or worker process. An event stands in for process exit. */
static ULONGLONG clock_ms;
static BOOL enabled, stopped, base_maps;
static WCHAR status[256];
static HANDLE writer;
static int dialog, game;
#define DIALOG ((HWND)&dialog)
#define GAME ((HWND)&game)
static BOOL enable(HWND window, BOOL value);
static BOOL show(HWND window, int command);
static BOOL set_text(HWND window, int id, const WCHAR *text);
#define GetTickCount64() clock_ms
#define IsWindowEnabled(window) ((window) == DIALOG && enabled)
#define EnableWindow enable
#define SetDlgItemTextW set_text
#define ShowWindow show
#define GetDlgItem(window, id) ((void)(window), (HWND)(UINT_PTR)(id))
#define SendDlgItemMessageW(window, id, msg, w, l) ((void)(window), 0)
#define KillTimer(window, id) ((void)(window))
#define TerminateProcess(worker, code) ((void)(stopped = TRUE))
#include "multiplayer_adapter.c"

static BOOL enable(HWND window, BOOL value)
{
    assert(window != GAME);
    if (window == DIALOG) enabled = value;
    return TRUE;
}

static BOOL show(HWND window, int command)
{
    if (window == (HWND)(UINT_PTR)MENU_BASE) base_maps = command == SW_SHOW;
    return TRUE;
}

static BOOL set_text(HWND window, int id, const WCHAR *text)
{
    assert(window == DIALOG);
    if (id == MENU_STATUS) wcscpy(status, text);
    return TRUE;
}

static void start(MenuDialog *menu, bool preview)
{
    menu->action = LAN_HOST;
    menu->companion = true;
    menu->owner = GAME;
    menu->previewing = preview;
    clock_ms = 0;
    menu->deadline = preview ? 600000 : 90000;
    enabled = TRUE;
    stopped = FALSE;
    status[0] = 0;
    menu->worker = CreateEventW(NULL, TRUE, FALSE, NULL);
    assert(menu->worker && CreatePipe(&menu->results, &writer, NULL, sizeof(MenuResponse)));
}

static void finish(MenuDialog *menu, const MenuResponse *reply)
{
    DWORD written;
    if (reply) {
        assert(WriteFile(writer, reply, sizeof *reply, &written, NULL));
        assert(written == sizeof *reply);
    }
    assert(CloseHandle(writer) && SetEvent(menu->worker));
    menu_poll(DIALOG, menu);
    assert(!menu->worker && !stopped && enabled);
}

int main(void)
{
    MenuDialog menu = {0};
    MenuResponse reply = {.preview_size = MENU_PREVIEW_BYTES};
    memset(reply.preview, 0x5a, sizeof reply.preview);
    start(&menu, true);
    enabled = FALSE;
    for (clock_ms = 0; clock_ms <= 3600000; clock_ms += 60000) {
        menu_poll(DIALOG, &menu);
        assert(menu.worker && !stopped && !enabled);
    }
    /* The editor restores the LAN window before the response reaches the pipe. */
    enabled = TRUE;
    menu_poll(DIALOG, &menu);
    assert(menu.worker && !stopped);
    finish(&menu, &reply);
    assert(menu.has_preview && base_maps && wcsstr(status, L"Custom map ready"));
    assert(!memcmp(menu.preview, reply.preview, sizeof menu.preview));

    start(&menu, true);
    finish(&menu, &(MenuResponse){.status = 2});
    assert(menu.has_preview && base_maps && wcsstr(status, L"Custom map ready"));
    start(&menu, true);
    enabled = FALSE;
    finish(&menu, NULL);
    assert(base_maps && wcsstr(status, L"previous map") && !memcmp(menu.preview, reply.preview, sizeof menu.preview));

    menu.has_preview = false;
    start(&menu, true);
    finish(&menu, &(MenuResponse){.preview_size = MENU_PREVIEW_BYTES - 1});
    assert(!menu.has_preview && !base_maps && wcsstr(status, L"World Settings"));
    start(&menu, true);
    finish(&menu, &(MenuResponse){.status = 1, .message = "Specific error"});
    assert(!wcscmp(status, L"Specific error"));

    /* A worker that never opens the editor and a real pairing still time out. */
    start(&menu, true);
    clock_ms = 600000;
    menu_poll(DIALOG, &menu);
    assert(CloseHandle(writer) && stopped && !menu.worker && wcsstr(status, L"World Settings"));
    start(&menu, false);
    clock_ms = 90000;
    menu_poll(DIALOG, &menu);
    assert(CloseHandle(writer) && stopped && !menu.worker && wcsstr(status, L"No compatible player"));
    return 0;
}
"""


@unittest.skipUnless(os.name == "nt", "The menu worker uses Windows pipes.")
class MenuPreviewTests(unittest.TestCase):
    def test_modal_preview_lifetime_and_recovery(self):
        zig = Path(os.environ.get("ANNO_MULTIPLAYER_ZIG", ROOT / ".local/toolchain/ziglang/zig.exe"))
        if not zig.is_file():
            self.skipTest("The local Zig compiler is unavailable.")
        with TemporaryDirectory(prefix="anno-menu-preview-") as directory:
            folder = Path(directory)
            fixture, exe = folder / "preview.c", folder / "preview.exe"
            fixture.write_text(FIXTURE, encoding="ascii")
            command = [str(zig), "cc", "-target", "x86_64-windows-gnu", "-std=c11", "-O2",
                       "-Wall", "-Wextra", "-Werror", "-DANNO_DIRECT_TRIAL", "-DANNO_MANAGED_MENU_WORKER",
                       "-DANNO_PAIRED_LAN_PORT=41503", "-I", str(NATIVE), str(fixture), "-o", str(exe),
                       "-lws2_32", "-luser32", "-lgdi32", "-lbcrypt"]
            built = subprocess.run(command, capture_output=True, text=True, timeout=120)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
