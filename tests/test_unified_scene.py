"""Exercise the staged factory and real adapter dispatch in one synthetic process."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from anno1503_overhaul.unified_scene import apply_unified_scene
from anno1503_overhaul.world_options import PRIVATE
from anno1503_overhaul.world_options_visibility import apply_memory_factory
from anno1503_overhaul.world_runtime_build import RuntimeBuildError


ROOT = Path(__file__).resolve().parents[1]
MENU = ROOT / "src/anno1503_overhaul/native/multiplayer_menu"
FACTORY = "developer/source/world_factory.c"
AI = PRIVATE + "world_ai.c"
HOOKS = "developer/source/runtime_dev3/compiled_hooks.c"


def sources():
    return {FACTORY: (ROOT / "legacy/world_settings" / FACTORY).read_bytes(), AI: b"", HOOKS: b""}


FIXTURE = r"""
#ifdef NDEBUG
#undef NDEBUG
#endif
#define WIN32_LEAN_AND_MEAN
#define WS_UNIFIED_WORLD
#include <winsock2.h>
#include <windows.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <string.h>
#include "multiplayer_settings.h"

enum { CLIENT_GLOBAL = 0xc6c10, SERVER_GLOBAL = 0xc6c18, ROSTER_GLOBAL = 0xc7c38,
       LOBBY_VTABLE = 0xa44c0, NODE_COLOR = 0x42, WS_ENGINE_PATCH_COUNT = 173 };
static _Alignas(8) unsigned char frame[0xc8000];
static int live, active, wsNativeActive, absent = 1, restored = 1, adapter = 1;
static unsigned int native_calls, loads, commits, clears, resets, attempts;
static int object, save_list, metadata;
static SRWLOCK wsInstallLock = SRWLOCK_INIT;

static HMODULE fixture_module(LPCWSTR name)
{
    if (!wcscmp(name, L"AnnoFrame.dll")) return (HMODULE)frame;
    if (!wcscmp(name, L"AnnoScene.dll")) return (HMODULE)&object;
    if (!wcscmp(name, L"AnnoGrandLoopbackProbe.dll") && adapter) return (HMODULE)&adapter;
    return NULL;
}
static void *symbol(HMODULE, LPCSTR);
#define GetModuleHandleW fixture_module
#define GetProcAddress symbol
#include "factory.c"
#include "idle.c"
static DWORD WorldSettingsEnginePatchStatus(void) { return WS_ENGINE_PATCH_COUNT; }
static int wsEngineWorldAbsent(void) { return absent; }
#include "boundary.c"
int WorldSettingsRestoreNativeSetup(void) { return restored; }
int WorldSettingsResetSessionVisibility(void) { ++resets; return 1; }
int WorldSettingsIsActive(void) { return active; }
const char *WorldSettingsPendingPath(void) { return "prepared"; }
void WorldSettingsFinishAttempt(int ok) { assert(ok == active); active = 0; ++attempts; }
int WorldSettingsValidateScene(void *scene, char *error, uint32_t length)
{ return scene == &object && error && length; }
int WorldSettingsBindAIProfileWorld(void *scene, char *error, uint32_t length)
{ return WorldSettingsValidateScene(scene, error, length); }
int WorldSettingsVisibilityBeforeLoad(const char *path, char *error, uint32_t length)
{ ++loads; return !strcmp(path, "normal") && error && length; }
int WorldSettingsVisibilityAfterLoad(void *scene, char *error, uint32_t length)
{ return WorldSettingsValidateScene(scene, error, length); }
int WorldSettingsVisibilityCommitFresh(void *scene, char *error, uint32_t length)
{ ++commits; return WorldSettingsValidateScene(scene, error, length); }
void WorldSettingsVisibilityCancelFresh(void) { assert(false); }
void WorldSettingsVisibilityCancelLoad(void) { assert(false); }
int WorldSettingsVisibilityReleaseUnpublishedScene(void *unused) { (void)unused; assert(false); return 0; }
static uint32_t get32(const void *p) { uint32_t v; memcpy(&v, p, 4); return v; }
static const TrialSettings *named_direct_session(unsigned char *f)
{ return f == frame && live ? settings() : NULL; }
static void menu_clear_world(void) { ++clears; }
static bool armed;
static bool anno_shadow_is_armed(void) { return armed; }
static bool menu_restore_huge(void) { return true; }
#include "menu_lifecycle.h"
#include "menu_coop.h"
#include "menu_shared_scene.h"

static int32_t original(int32_t mode, const char *path, void *save, void **out, void *view,
                        uint32_t index, uint32_t flags)
{
    assert(mode == 0 && !strcmp(path, active ? "prepared" : "normal"));
    assert(save == &save_list && view == &metadata && index == 0xabcdef01u && flags == 0x81234567u);
    ++native_calls;
    *out = &object;
    return 17;
}
static void *symbol(HMODULE mod, LPCSTR name)
{
    if (mod == (HMODULE)&object && !strcmp(name, "CreateAnnoSceneInstance")) return original;
    if (mod == (HMODULE)&adapter && !strcmp(name, "AnnoMenuRouteScene")) return AnnoMenuRouteScene;
    return NULL;
}
static void start(bool accepted)
{
    const unsigned int before = native_calls;
    void *scene = &metadata;
    int32_t result = WorldSettingsCreateScene(0, "normal", &save_list, &scene, &metadata, 0xabcdef01u,
                                              0x81234567u, original);
    assert(result == (accepted ? 17 : E_FAIL));
    assert(scene == (accepted ? &object : NULL) && native_calls == before + (unsigned int)accepted);
}
int main(void)
{
    MenuNativeSceneFactory *slot = (MenuNativeSceneFactory *)(frame + MENU_COOP_SCENE_FACTORY);
    *slot = original;
    start(true); /* A normal SP save follows the checkpoint path. */
    active = 1;
    assert(!WorldSettingsEnterMultiplayerMenu());
    start(true); /* A fresh SP world uses the pending preview and certificate. */
    assert(!active && attempts == 1 && loads == 1 && commits == 1);
    wsNativeActive = 1;
    assert(!WorldSettingsEnterMultiplayerMenu());
    wsNativeActive = 0; absent = 0;
    assert(!WorldSettingsEnterMultiplayerMenu());
    absent = 1; restored = 0;
    assert(!WorldSettingsEnterMultiplayerMenu() && !resets);
    restored = 1;
    assert(WorldSettingsEnterMultiplayerMenu() && resets == 1 && attempts == 2);

    TrialSettings plan = {.role = TRIAL_HOST, .player_count = 2,
                          .host_name = "Host", .guest_name = "Guest"};
    memcpy(plan.signature, "ANNOLAB1", 8);
    plan.local = htonl(0x0a000001); plan.peer = htonl(0x0a000002);
    menu_set_plan(&plan);
    start(false); /* No link. */
    frame[CLIENT_GLOBAL] = 1;
    assert(WorldSettingsNetworkActive() && !WorldSettingsEnterMultiplayerMenu());
    start(false); /* Unverified link. */
    live = 1;
    start(true);
    plan.role = TRIAL_GUEST;
    menu_set_plan(&plan);
    start(true);
    active = 1;
    start(false); /* A pending SP attempt cannot become an MP world. */
    active = 0;
    memcpy(plan.signature, "ANNOCOOP", 8);
    menu_set_plan(&plan);
    start(false); /* No co-op roster. */
    unsigned char roster[0x28] = {0}, host[0x48] = {0}, guest[0x48] = {0};
    *(void **)(frame + ROSTER_GLOBAL) = roster;
    *(void **)(roster + 0x20) = host;
    *(void **)(host + 8) = guest;
    guest[0x20] = 1;
    host[NODE_COLOR] = 7;
    char *directory = (char *)frame + MENU_COOP_SCENARIO_DIRECTORY;
    GetModuleFileNameA(NULL, directory, MAX_PATH);
    *strrchr(directory, '\\') = 0;
    strcpy((char *)frame + MENU_COOP_SCENARIO_NAME, "Scenes\\0500MultiEndlos\\NewEarth.sze");
    start(true);
    assert(menu_wire_flag_pair(host[NODE_COLOR], guest[NODE_COLOR], true));
    assert(guest[NODE_COLOR] == 7 && loads == 1 && commits == 1);
    frame[MENU_COOP_SCENARIO_MODE] = 1;
    start(false); /* A scenario path cannot stand in for a saved game. */
    strcpy((char *)frame + MENU_COOP_SCENARIO_NAME, "shared.sav");
    start(false); /* Missing transport identities. */
    host[0x10] = 1;
    guest[0x10] = 2;
    armed = true;
    start(false); /* A fresh preview must never override a saved world. */
    armed = false;
    guest[NODE_COLOR] = 2;
    start(false);
    guest[NODE_COLOR] = 7;
    start(true);
    assert(loads == 1 && commits == 1); /* No single-player state consumed. */
    frame[MENU_COOP_SCENARIO_MODE] = 0;

    anno_menu_clear_closed_session(frame);
    assert(!clears && settings()->role == TRIAL_GUEST);
    frame[CLIENT_GLOBAL] = 0;
    frame[SERVER_GLOBAL] = 1;
    assert(WorldSettingsNetworkActive());
    frame[SERVER_GLOBAL] = 0;
    anno_menu_clear_closed_session(frame);
    assert(clears == 1 && !WorldSettingsNetworkActive() && !settings()->role);
    start(true);
    assert(loads == 2 && commits == 1);
    assert(WorldSettingsEnterMultiplayerMenu() && resets == 2);
    menu_set_plan(&plan);
    unsigned char startup[0x2220] = {0};
    AnnoMenuFinishBack(startup);
    assert(clears == 2 && !settings()->role);
    active = 1;
    start(true);
    assert(loads == 2 && commits == 2);
    *slot = NULL;
    start(false);
    *slot = original;
    adapter = 0;
    start(false);
    return 0;
}
"""


class SharedSceneTests(unittest.TestCase):
    def test_requires_existing_single_player_guards_and_one_factory_owner(self):
        files = sources()
        with self.assertRaises(RuntimeBuildError):
            apply_unified_scene(files)
        apply_memory_factory(files)
        apply_unified_scene(files)
        self.assertEqual(files[FACTORY].count(b"__declspec(dllexport) int32_t WorldSettingsCreateScene("), 1)
        with self.assertRaises(RuntimeBuildError):
            apply_unified_scene(files)

    @unittest.skipUnless(os.name == "nt", "The shared menu uses the Windows native ABI.")
    def test_local_network_coop_and_cancelled_sessions_in_one_process(self):
        zig = ROOT / ".local/toolchain/ziglang/zig.exe"
        if not zig.is_file():
            self.skipTest("The native compiler is unavailable.")
        files = sources()
        apply_memory_factory(files)
        apply_unified_scene(files)
        with TemporaryDirectory(prefix="anno-shared-scene-") as directory:
            path = Path(directory)
            for name, content in (("factory", FACTORY), ("idle", AI), ("boundary", HOOKS)):
                (path / (name + ".c")).write_bytes(files[content])
            (path / "fixture.c").write_text(FIXTURE, encoding="ascii")
            built = subprocess.run(
                [str(zig), "cc", "-target", "x86_64-windows-gnu", "-std=c11", "-O2",
                 "-Wall", "-Wextra", "-Werror", "-I", str(MENU), "fixture.c", "-lws2_32", "-o", "fixture.exe"],
                cwd=path, text=True, capture_output=True, timeout=180,
            )
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(path / "fixture.exe")], cwd=path, text=True, capture_output=True, timeout=20)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
