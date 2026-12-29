"""Extend the World Settings activation transaction for a shared game process."""

from hashlib import sha256

from .world_options import PRIVATE, replace
from .world_options_visibility_hooks import INSTALLER, _verify_dispatch_preimages
from .world_runtime_build import PE, ROOT, RuntimeBuildError


_NATIVE = ROOT / "src/anno1503_overhaul/native/world_settings_multiplayer"

# Extra sites from visibility_multiplayer_install.inc, in addition to the
# presentation and save preimages already certified by the base transaction.
_EXTRA_SITES = {
    "AnnoWelt.dll": (
        (0xCAC9C, "e85fe7ffff"),
        (0xCC3EE, "e80dd0ffff"),
        (0xD2992, "ff90f0000000"),
        (0xC96CE, "80bd6801000000"),
        (0xC9707, "41c1ef1f4585ff"),
        (0xC9A80, "837c3b0200"),
    ),
    "AnnoFrame.dll": ((0x76D8A, "b801000000"),),
}
_DIPLOMACY = ((0xFF860, 0xDF460, "WorldSettingsMultiplayerPeacefulDiplomacy"),)


def verify_multiplayer_visibility_preimages(images: dict[str, bytes], pins: dict[str, str]) -> dict:
    """Prove the eight extra preimages on the final composed native images."""
    instructions = []
    for module, sites in _EXTRA_SITES.items():
        if module not in images or sha256(images[module]).hexdigest() != pins.get(module):
            raise RuntimeBuildError("Multiplayer visibility needs the exact shared image: " + module)
        pe = PE(images[module])
        functions = pe.function_table()
        for rva, encoded in sites:
            before = bytes.fromhex(encoded)
            if (not pe.executable(rva, len(before)) or pe.read(rva, len(before)) != before or
                    not any(start <= rva and rva + len(before) <= end for start, end, _ in functions)):
                raise RuntimeBuildError(f"Multiplayer visibility preimage differs at {module}+0x{rva:X}.")
            instructions.append(dict(module=module, rva=rva, before=encoded, native_sha256=pins[module]))
    diplomacy = _verify_dispatch_preimages(images["AnnoWelt.dll"], pins["AnnoWelt.dll"], _DIPLOMACY, "World")
    return dict(hook_count=len(instructions) + diplomacy["dispatch_count"],
                instructions=instructions, diplomacy=diplomacy)


def apply_unified_visibility(files: dict[str, bytes]) -> None:
    """Run after staging multiplayer visibility, disasters and Huge worlds.

    The existing transaction still certifies exactly 218 sites. Only after
    that proof can the eight extra multiplayer sites enter the same commit.
    No game thread is suspended or memory changed between the two preflights.
    """
    loader = files[INSTALLER]
    loader = replace(loader, b"#define WS_MAX_HOOKS (45+WS_ENGINE_PATCH_COUNT)",
        b"#ifndef WS_UNIFIED_WORLD\n#error This loader requires the shared World Settings build\n#endif\n"
        b"#define WS_MAX_HOOKS (45+WS_ENGINE_PATCH_COUNT)\n"
        b"#define WS_MP_EXTRA_COUNT 8u\n"
        b"#define WS_SHARED_CAPACITY (WS_MAX_HOOKS+WS_MP_EXTRA_COUNT)\n"
        b"static int wsMultiplayerReadyUnlocked(void);\n"
        b"static int wsDiscardMultiplayer(void);",
        "shared World Settings transaction capacity")
    loader = replace(loader, b"static DWORD wsDisasterPatchStatusUnlocked(void);",
        b"static DWORD wsDisasterPatchStatusUnlocked(void);\n"
        b"static int wsPrepareMultiplayer(HMODULE,WSPatch*,uint32_t*);",
        "shared multiplayer preflight")
    loader = replace(loader, b" WSPatch patches[WS_MAX_HOOKS];WSPage pages[WS_MAX_HOOKS];",
        b" WSPatch patches[WS_SHARED_CAPACITY];WSPage pages[WS_SHARED_CAPACITY];",
        "reserve both native site and protection page capacity")
    loader = replace(loader, b" if(!wsPrepareDisasterHooks(self,patches,patchCount))goto done;",
        b" if(!wsPrepareDisasterHooks(self,patches,patchCount))goto done;\n"
        b" if(!wsPrepareMultiplayer(self,patches,&patchCount))goto done;",
        "add multiplayer-only sites after the complete common hook certificate")
    loader = replace(loader, b" if(patchCount!=17u+WS_ENGINE_PATCH_COUNT+WS_VISIBILITY_HOOK_COUNT){",
        b" if(patchCount!=WS_SHARED_CAPACITY){", "exact shared membership before suspension")
    loader = replace(loader, b"static int wsDiscardBlobs(void){\n int ok=1;",
        b"static int wsDiscardBlobs(void){\n int ok=wsDiscardMultiplayer();",
        "release additional leaves on clean rollback only")
    files[INSTALLER] = replace(loader, b" if(result&&wsDisasterPatchStatusUnlocked()!=8u)result=0;",
        b" if(result&&wsDisasterPatchStatusUnlocked()!=8u)result=0;\n"
        b" if(result&&!wsMultiplayerReadyUnlocked())result=0;",
        "recheck multiplayer sites, leaves and callbacks at readiness")

    # A successfully committed SP checkpoint supersedes any previous match's
    # local projection. Otherwise the next draw would discard that new chart.
    chart = PRIVATE + "start_visibility_chart.inc"
    files[chart] = replace(files[chart],
        b"wsChartWorldBinding=(uintptr_t)world;wsVisibilityChartTransientReset();",
        b"wsChartMultiplayerGeneration=0;wsChartWorldBinding=(uintptr_t)world;wsVisibilityChartTransientReset();",
        "switch chart ownership on fresh, empty and restored single-player checkpoints", count=3)

    memory = PRIVATE + "start_visibility_memory_io.inc"
    data = b"extern int WorldSettingsNetworkActive(void);\n" + files[memory]
    data = replace(data, b" if(InterlockedCompareExchange(&wsMemorySaveBusy,1,0))",
        b" if(WorldSettingsNetworkActive()||InterlockedCompareExchange(&wsMemorySaveBusy,1,0))",
        "leave network saves and desync snapshots entirely native")
    files[memory] = replace(data, b" if(!wsMemoryString(filename,captured)){",
        b" if(WorldSettingsNetworkActive())return ((WSMemoryNativeLoadA8)target)(scene,filename,index,world,flag);\n"
        b" if(!wsMemoryString(filename,captured)){",
        "keep native network reloads independent of single-player checkpoint state")
    files[PRIVATE + "unified_session.inc"] = (_NATIVE / "unified_session.inc").read_bytes()
    backend = PRIVATE + "world_backend.c"
    files[backend] = replace(files[backend], b'#include "start_visibility_memory_io.inc"',
        b'#include "start_visibility_memory_io.inc"\n#include "unified_session.inc"',
        "clear prior render and checkpoint bindings at multiplayer menu entry")


def apply_unified_atlas_sight(files):
    """Publish local scene sight without copying actors or changing network saves.

    Multiplayer skips the single-player building capture pass. Its scene still
    has to publish *current* sight, independently of accumulated discovery.
    Picker and minimap visits must never replace a complete scene observation.
    """
    key = PRIVATE + "start_visibility_chart.inc"
    mark = b"static int wsVisibilityChartMarkContext(const WSVisibilityDrawContext*c){"
    chart = replace(files[key], mark,
        b"static int wsAtlasMarkContext(const WSVisibilityDrawContext*c,int scene){",
        "distinguish a local scene observation from an auxiliary chart read")
    chart = replace(chart, b"unsigned char bits[8192];memcpy(bits,read->bits,read->bitBytes);",
        b"unsigned char bits[8192];if(scene)memset(bits,0,read->bitBytes);"
        b"else memcpy(bits,read->bits,read->bitBytes);",
        "collect live multiplayer vision separately from explored water")
    chart = replace(chart, b"int discovered=0;if(!wsAtlasDiscover(c,0,&discovered))return 0;",
        b"int discovered=0;if(!wsAtlasDiscover(c,scene,&discovered))return 0;\n"
        b" if(scene)wsAtlasMergeSight(&c->view,bits,read->bits,read->bitBytes);",
        "publish tile and block sight under the existing chart guard")
    chart = replace(chart, b"static int wsVisibilityChartSaveBlob(",
        mark + b"\n return wsAtlasMarkContext(c,0);\n}\nstatic int wsVisibilityChartSaveBlob(",
        "preserve auxiliary readers")
    files[key] = replace(chart, b"  if(wsVisibilityChartMarkContext(c))return 1;",
        b"  if(wsAtlasMarkContext(c,1)){c->chart.generation=wsChartActive.generation;return 1;}",
        "update local strict sight on each multiplayer scene")
