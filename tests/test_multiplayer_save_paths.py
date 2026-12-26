"""Verify LAN file routing without reading saves or starting the game."""

import os
from pathlib import Path
from struct import unpack
import subprocess
from tempfile import TemporaryDirectory
import unittest

from anno1503_overhaul import multiplayer_native_images as images
from anno1503_overhaul.culture_buildings.compose import derive_view
from anno1503_overhaul.multiplayer_save_paths import (
    PROFILE_GETTER, SAVE_PATH_CALLS, save_profile_arguments, verified_save_path_calls,
)
from anno1503_overhaul.world_runtime_build import PE


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "src/anno1503_overhaul/native/multiplayer_menu"


class SavePathImageTests(unittest.TestCase):
    def test_only_local_initializers_pass_the_original_profile(self):
        edits = {address: save_profile_arguments(address) for address, _, _ in images.DIRECT_CALLS
                 if save_profile_arguments(address)}
        self.assertEqual(edits, {0x4AE97: b"\x48\x8b\xd3", 0x494CE: b"\x48\x8b\xd5"})

    def test_verified_images_use_a_tail_jump_and_reject_call_site_drift(self):
        inputs = {key: Path(os.environ[key]) for key in ("ANNO_MULTIPLAYER_STOCK_GAME",
                                                        "ANNO_MULTIPLAYER_COMPOSED_GAME") if os.environ.get(key)}
        if not inputs:
            self.skipTest("Reviewed local game images are unavailable.")
        for key, path in inputs.items():
            with self.subTest(key=key):
                parts = [(path / name).read_bytes() for name in (images.FRAME, images.WORLD, "View.dll")]
                self.assertEqual(verified_save_path_calls(*parts), SAVE_PATH_CALLS)
                culture = derive_view(parts[2], food_overhaul=key == "ANNO_MULTIPLAYER_COMPOSED_GAME")
                self.assertEqual(verified_save_path_calls(parts[0], parts[1], culture), SAVE_PATH_CALLS)
                frame = PE(images._derive_imports(parts[0], images.DIRECT_CALLS))
                for address in (0x4AE97, 0x494CE):
                    self.assertEqual(frame.read(address, 5), save_profile_arguments(address) + b"\xff\x15")
                    self.assertEqual(frame.read(address + 9, 1), b"\x90")
                world = PE(images._derive_imports(parts[1], SAVE_PATH_CALLS))
                body = world.read(PROFILE_GETTER, 8)
                self.assertEqual(body[:2], b"\xff\x25")
                self.assertEqual(body[6:], b"\x90\x90")
                slot = PROFILE_GETTER + 6 + unpack("<i", body[2:6])[0]
                name = unpack("<Q", world.read(slot, 8))[0] + 2
                self.assertEqual(world.read(name, 21), b"AnnoTrialSaveProfile\0")
                for index, address in ((0, 0x493BF), (0, 0x4AE11), (0, 0x23F3E), (1, 0xA2AC8),
                                       (1, PROFILE_GETTER), (2, 0x8BBBD), (2, 0x8CCDD)):
                    changed = parts.copy()
                    edited = bytearray(changed[index])
                    edited[PE(changed[index]).offset(address, 1)] ^= 1
                    changed[index] = bytes(edited)
                    with self.assertRaises(ValueError):
                        verified_save_path_calls(*changed)


FIXTURE = r"""
#ifdef NDEBUG
#undef NDEBUG
#endif
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <windows.h>
#include <assert.h>
#include <stdio.h>
#include <wchar.h>

/* Fake module addresses and the caller of the stock profile leaf. */
static unsigned char frame[0xd0000], world[0x100000], view[0x90000], display[0x1347460];
static unsigned char instance[0x60], options[4], client[0x1500], server[0x1100];
static unsigned char player[0x100], caps[0x108];
static const char alias[] = "..\\LAN label";
static unsigned char *fixture_return_address;
static HMODULE module(const WCHAR *name)
{
    if (!wcscmp(name, L"AnnoFrame.dll")) return (HMODULE)frame;
    if (!wcscmp(name, L"AnnoWelt.dll")) return (HMODULE)world;
    if (!wcscmp(name, L"AnnoDisplay.dll")) return (HMODULE)display;
    if (!wcscmp(name, L"View.dll")) return (HMODULE)view;
    return NULL;
}
#define GetModuleHandleW module
#define __builtin_return_address(n) fixture_return_address
#include "multiplayer_adapter.c"

static void check(unsigned char *from, const char *expected)
{
    unsigned char before[sizeof player];
    memcpy(before, player, sizeof before);
    fixture_return_address = from;
    memset(caps, 0xaa, sizeof caps);
    assert(AnnoTrialSaveProfile(world, world + 0xa2a22, caps, player) == 1);
    assert(!strcmp((char *)caps + 8, expected));
    assert(caps[7] == 0xaa && caps[9 + strlen(expected)] == 0xaa);
    assert(!memcmp(before, player, sizeof before));
}

static void check_path(const char *profile, const char *file, const char *expected)
{
    char path[MAX_PATH];
    int n = menu_format_save_path(sprintf, path, "%s\\%s\\%s\\%s",
                                  "Root", "SaveGame", profile, file);
    assert(!strcmp(path, expected));
    assert(n == (*expected ? (int)strlen(expected) : -1));
}

int main(void)
{
    *(void **)(display + DISPLAY_INSTANCE) = instance;
    *(void **)(instance + 0x58) = options;
    options[3] = 1;
    check_path("Solo", "*.sav", "Root\\SaveGame\\Solo\\*.sav");
    *(void **)player = world + 0xfabe0;
    *(const char **)(player + 0x40) = alias;
    memcpy(player + 0x48, alias, sizeof alias);
    check(frame + 0x23f44, alias); /* SP, direct transport option still set */
    *(void **)(frame + CLIENT_GLOBAL) = client;
    *(void **)client = frame + CLIENT_VTABLE;
    client[0x14c2] = client[0x92] = 1;
    *(SOCKET *)(client + 0x40) = 1;
    TrialSettings plan = {.role = TRIAL_GUEST, .peer = 1, .local = 2};
    struct sockaddr_in *peer = (struct sockaddr_in *)(client + 0x50);
    peer->sin_family = AF_INET;
    peer->sin_addr.s_addr = plan.peer;
    peer->sin_port = htons(trial_host_port());
    /* A reconnect can return a different overlay username without the
       player changing the actual profile shown on the main menu. */
    char *selected = (char *)frame + MENU_CURRENT_PROFILE;
    for (unsigned attempt = 0; attempt < 2; ++attempt) {
        menu_set_plan(&plan);
        strcpy(selected, "Local Player");
        assert(menu_begin_save_profile(frame));
        strcpy(selected, "Temporary");
        assert(menu_remember_save_profile(attempt ? "PC_1" : "Account"));
        check_path("Temporary", "*.sav", "Root\\SaveGame\\Local Player\\*.sav");
        check_path("PC_1", "roundtrip.sav", "Root\\SaveGame\\Local Player\\roundtrip.sav");
        check(frame + 0x23f44, "Local Player");
        check(view + 0x868a0, "Local Player");
        check(frame + 0x767af, alias);
        char oversized[MAX_PATH + 1];
        memset(oversized, 'x', MAX_PATH);
        oversized[MAX_PATH] = 0;
        check_path("PC_1", oversized, "");
        options[3] = 0;
        check_path("Solo", "*.sav", "Root\\SaveGame\\Solo\\*.sav");
        options[3] = 1;
        menu_set_plan(NULL);
        check_path("Solo", "*.sav", "Root\\SaveGame\\Solo\\*.sav");
    }
    menu_set_plan(&plan);
    strcpy(selected, "..");
    assert(!menu_begin_save_profile(frame));
    selected[0] = 0;
    assert(menu_begin_save_profile(frame));
    assert(menu_remember_save_profile("Other_PC_1"));
    check(frame + 0x23f44, "Other_PC_1");
    check(view + 0x8bbc3, "Other_PC_1");
    check(frame + 0x767af, alias); /* identity snapshot */
    check(view + 0x8bbc4, alias);
    check(view + 0x8b101, alias); /* options */
    options[3] = 0;
    check(frame + 0x23f44, alias);
    options[3] = 1;
    plan.role = TRIAL_HOST;
    menu_set_plan(&plan);
    char copy[50];
    assert(!menu_copy_save_profile(copy));
    strcpy(selected, "My_PC_1");
    assert(menu_begin_save_profile(frame));
    check_path("Account", "*.sav", "Root\\SaveGame\\My_PC_1\\*.sav");
    *(void **)(frame + SERVER_GLOBAL) = server;
    *(void **)server = frame + SERVER_VTABLE;
    *(void **)(client + 0x30) = server;
    *(void **)(server + 8) = client;
    server[0x1010] = server[0x5b0] = server[0xde8] = 1;
    struct sockaddr_in *host = (struct sockaddr_in *)(server + 0xdbc);
    host->sin_family = AF_INET;
    host->sin_addr.s_addr = plan.local;
    host->sin_port = 1;
    memcpy(server + 0xdd4, peer, sizeof *peer);
    assert(menu_remember_save_profile("Different"));
    check(frame + 0x23f44, "My_PC_1");
    check(view + 0x1f0cd, "My_PC_1");
    check(view + 0x868a0, "My_PC_1");
    check(view + 0x86cb3, "My_PC_1");
    check(view + 0x8bbc3, "My_PC_1");
    check(view + 0x8cce3, "My_PC_1");
    menu_set_plan(NULL);
    assert(!menu_copy_save_profile(copy));
    check(frame + 0x23f44, alias);
    *(const char **)(player + 0x40) = NULL;
    check(frame + 0x23f44, "");
    memset(copy, 'x', sizeof copy);
    assert(!menu_remember_save_profile(copy));
    copy[49] = 0;
    assert(menu_remember_save_profile(copy));
    assert(!menu_remember_save_profile(NULL));
    assert(!menu_remember_save_profile(""));
    assert(!menu_remember_save_profile(".."));
    assert(!menu_remember_save_profile("C:save"));
    assert(!menu_remember_save_profile("a/b"));
    assert(!menu_remember_save_profile(alias));
    return 0;
}
"""


@unittest.skipUnless(os.name == "nt", "The direct multiplayer adapter uses Win32.")
class SavePathNativeTests(unittest.TestCase):
    def test_file_paths_are_local_and_identities_unchanged(self):
        zig = Path(os.environ.get("ANNO_MULTIPLAYER_TEST_ZIG", ROOT / ".local/toolchain/ziglang/zig.exe"))
        if not zig.is_file():
            self.skipTest("Local Zig compiler unavailable.")
        with TemporaryDirectory(prefix="anno-save-profile-") as directory:
            source, exe = Path(directory) / "fixture.c", Path(directory) / "fixture.exe"
            source.write_text(FIXTURE, encoding="ascii")
            command = [str(zig), "cc", "-target", "x86_64-windows-gnu", "-std=c11", "-O2",
                       "-Wall", "-Wextra", "-Werror", "-DANNO_DIRECT_TRIAL", "-DANNO_MANAGED_MENU_WORKER",
                       "-DANNO_PAIRED_LAN_PORT=41503", "-I", str(NATIVE), str(source), "-o", str(exe),
                       "-lws2_32", "-luser32", "-lgdi32", "-lbcrypt"]
            built = subprocess.run(command, capture_output=True, text=True, timeout=120)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=15)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
