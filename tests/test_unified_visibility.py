"""Shared World Settings activation and native session transitions, without Anno."""

import ctypes
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from anno1503_overhaul.unified_visibility import (
    _DIPLOMACY, _EXTRA_SITES, _NATIVE, apply_unified_visibility, verify_multiplayer_visibility_preimages,
)
from anno1503_overhaul.world_options import PRIVATE
from anno1503_overhaul.world_options_visibility_hooks import INSTALLER
from anno1503_overhaul.world_runtime_build import PE, RuntimeBuildError
from anno1503_overhaul.world_settings_multiplayer_disasters import apply_multiplayer_disasters
from anno1503_overhaul.world_settings_multiplayer_huge import apply_huge_engine
from anno1503_overhaul.world_settings_multiplayer_visibility import apply_multiplayer_visibility
from test_world_options_disaster_transaction import staged
from test_world_settings_multiplayer_visibility import NATIVE_CASES
from test_world_visibility_native import FIXTURE, ROOT


def shared_sources():
    files = staged()
    apply_multiplayer_visibility(files, frame_sha256="ab" * 32, display_sha256="cd" * 32,
                                 scene_sha256="ef" * 32, world_sha256="fe" * 32, peaceful_ai=True)
    with patch("anno1503_overhaul.world_settings_multiplayer_disasters.verify_disaster_preimages"):
        apply_multiplayer_disasters(files, b"", "fe" * 32)
    apply_huge_engine(files)
    apply_unified_visibility(files)
    return files


class SharedActivationTests(unittest.TestCase):
    def test_offline_preimages_match_the_eight_extra_native_sites(self):
        source = (_NATIVE / "visibility_multiplayer_install.inc").read_text(encoding="ascii")
        # Match both the named call sites and the three short activity branches.
        pattern = r'\{\s*(?:L"(\w+\.dll)",\s*)?(0x[0-9a-f]+)u,\s*(\d+),\s*(?:\d+,\s*)?\{([^}]+)\}'
        calls = {}
        for module, address, length, values in re.findall(pattern, source):
            before = bytes(int(value, 0) for value in values.split(","))
            self.assertEqual(len(before), int(length))
            calls[module or "AnnoWelt.dll", int(address, 0)] = before.hex()
        self.assertEqual(calls, {(module, rva): before for module, sites in _EXTRA_SITES.items()
                                 for rva, before in sites})
        ((slot, target, export),) = _DIPLOMACY
        self.assertIn(f'L"AnnoWelt.dll", {slot:#x}u, {target:#x}u, "{export}"', source)
        self.assertEqual(len(calls) + 1, 8)

    @unittest.skipUnless(os.environ.get("ANNO_MULTIPLAYER_STOCK_GAME"), "Licensed multiplayer inputs unavailable.")
    def test_final_shared_images_reject_modified_multiplayer_sites_even_with_a_new_digest(self):
        from anno1503_overhaul.multiplayer_native_images import derive_multiplayer_modules

        source = Path(os.environ["ANNO_MULTIPLAYER_STOCK_GAME"])

        def stock(name):
            return (source / name).read_bytes()

        _, images, _ = derive_multiplayer_modules(source, stock, stock, shared_factory=True)
        pins = {name: sha256(value).hexdigest() for name, value in images.items()}
        self.assertEqual(verify_multiplayer_visibility_preimages(images, pins)["hook_count"], 8)
        sites = [(module, rva) for module, sites in _EXTRA_SITES.items() for rva, _ in sites]
        for module, rva in sites + [("AnnoWelt.dll", _DIPLOMACY[0][0])]:
            with self.subTest(module=module, rva=rva):
                modified = bytearray(images[module])
                modified[PE(images[module]).offset(rva, 1)] ^= 1
                with self.assertRaises(RuntimeBuildError):
                    verify_multiplayer_visibility_preimages({**images, module: bytes(modified)},
                                                            {**pins, module: sha256(modified).hexdigest()})

    def test_prepares_and_checks_both_hook_sets_in_one_guarded_commit(self):
        data = shared_sources()[INSTALLER]
        ordered = [b"if(!wsPrepareVisibility(", b"if(!wsPrepareDisasterHooks(", b"if(!wsPrepareMultiplayer(",
                   b"if(patchCount!=WS_SHARED_CAPACITY)", b"if(!wsGroupPages(", b"if(!wsSuspendThreads(",
                   b"int applied=wsApplyPatches("]
        offsets = [data.index(item) for item in ordered]
        self.assertEqual(offsets, sorted(offsets))
        self.assertIn(b"#define WS_MP_EXTRA_COUNT 8u", data)
        self.assertIn(b"if(result&&!wsMultiplayerReadyUnlocked())result=0;", data)
        self.assertIn(b"if(!result&&safeToDiscard&&!wsDiscardBlobs())", data)
        self.assertIn(b"int ok=wsDiscardMultiplayer();", data)


_SESSION = r"""
#include <bcrypt.h>
#include "disaster_policy.inc"
static int network, warnings;
int WorldSettingsNetworkActive(void) { return network; }
#define WS_MEMORY_NATIVE_SAVE(module) nativeSave
#define WS_MEMORY_REPORT_FAILURE(message) (++warnings)
static uintptr_t nativeSave(void *, const char *, const char *, unsigned char);
#include "start_visibility_memory_io.inc"
#include "unified_session.inc"
static uintptr_t nativeSave(void *owner, const char *alias, const char *filename, unsigned char desync)
{
    (void)owner; (void)alias; (void)filename; (void)desync;
    return wsMemorySaveBusy ? 0u : 42u;
}
int WorldSettingsValidateFactionActivityWorld(void *world, char *error, uint32_t cap)
{
    (void)world; (void)error; (void)cap; return 0;
}
int32_t WorldSettingsCreateScene(int32_t mode, const char *path, void *save, void **out,
    void *metadata, uint32_t index, uint32_t flags, WSMemorySceneFactory factory)
{
    return factory(mode, path, save, out, metadata, index, flags);
}

__declspec(dllexport) int switchModes(uint32_t seat)
{
    unsigned char *blob = NULL;
    uint32_t size = 0, policy = wsVisibilityEncode(1, 0);
    uint32_t disaster[8] = {1, 31, 341, 341};
    WSVisibilityWorld view;
    prepare(policy, 1);
    if (spyFailure || !wsChartCoreMark(&wsChartActive, 225, 225, 225, 225) ||
        !WorldSettingsVisibilitySaveBlob(&blob, &size, NULL, 0))
        return 1;
    wsDisasterCurrent.active = 1;
    wsDisasterPending[0] = 1;
    wsMemorySaveBusy = 1;
    if (WorldSettingsResetSessionVisibility() || !wsChartActive.bits) return 2;
    wsMemorySaveBusy = 0;
    if (!WorldSettingsResetSessionVisibility() || wsChartActive.bits || wsChartWorldBinding ||
        wsDisasterCurrent.active || wsDisasterPending[0]) return 3;

    network = 1;
    if (!WorldSettingsConfigureMultiplayerDisasters((const unsigned char *)disaster) ||
        !wsMpDisasterPolicy.active || multiplayerDraw(seat, (uint16_t)(1u << seat), 1, 0) ||
        !wsChartMultiplayerGeneration || wsChartCorePoint(&wsChartActive, 225, 225)) return 4;
    ptr(lockstep + 0x10, worldBytes);
    if (WorldSettingsVisibilitySave(lockstep, NULL, NULL, 1) != 42 || warnings) return 5;
    WorldSettingsConfigureMultiplayerDisasters(NULL);
    if (wsMpDisasterPolicy.active || wsMultiplayerWorldScope() || wsMultiplayerVisibilityThread) return 6;

    network = 0;
    /* Simulate a single-player reload at the exact same native address. */
    wsPut32(worldBytes + 0x1e4, 0);
    wsPut32(worldBytes + 0x6eec, policy | 0x86u);
    if (!WorldSettingsVisibilityStageBlob(blob, size, NULL, 0) ||
        !WorldSettingsVisibilityApplyBlob(worldBytes, NULL, 0)) return 7;
    free(blob);
    if (wsChartMultiplayerGeneration || !wsVisibilityWorldRead(worldBytes, &view) ||
        !wsVisibilityChartEnsure(&view) || !wsChartCorePoint(&wsChartActive, 225, 225)) return 8;
    return WorldSettingsResetSessionVisibility() ? 0 : 9;
}
"""


@unittest.skipUnless(os.name == "nt", "Requires the Windows native fixture ABI.")
class SharedSessionTests(unittest.TestCase):
    def test_switching_back_preserves_the_single_player_chart_on_the_first_draw(self):
        zig = ROOT / ".local/toolchain/ziglang/zig.exe"
        if not zig.is_file():
            self.skipTest("Native compiler unavailable.")
        with TemporaryDirectory(prefix="anno-shared-visibility-") as directory:
            folder = Path(directory)
            for name, value in shared_sources().items():
                if name.startswith(PRIVATE) and name.endswith((".h", ".inc")):
                    (folder / Path(name).name).write_bytes(value)
            fixture = FIXTURE.replace('#include "start_visibility_runtime.inc"', r"""
static void spyActivityTiles(void *, const void *, uint32_t, uint32_t, void *);
static uintptr_t spyDiplomacy(void *, uint32_t, uint32_t, void *, void *);
#define WS_MP_NATIVE_ACTIVITY_TILES(module) spyActivityTiles
#define WS_MP_NATIVE_ACTIVITY_PROPERTY(target) ((WSVisibilityNativeActivityProperty)(target))
#define WS_MP_NATIVE_DIPLOMACY(module) spyDiplomacy
#include "start_visibility_runtime.inc"
""")
            source = folder / "fixture.c"
            source.write_text(fixture + NATIVE_CASES + _SESSION, encoding="utf-8")
            library = folder / "fixture.dll"
            result = subprocess.run([str(zig), "cc", "-DWS_UNIFIED_WORLD", "-std=c11",
                                     "-target", "x86_64-windows-gnu", "-shared", "-O2",
                                     "-Wall", "-Wextra", "-Werror", str(source),
                                     "-luser32", "-lbcrypt", "-o", str(library)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            import _ctypes
            native = ctypes.CDLL(str(library))
            try:
                for seat in (0, 7):
                    with self.subTest(seat=seat):
                        self.assertEqual(native.switchModes(seat), 0)
            finally:
                _ctypes.FreeLibrary(native._handle)
