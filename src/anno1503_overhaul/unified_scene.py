"""Stage one SP/MP scene owner on a fresh copy of the World Settings sources."""

from .filesystem import checked_path
from .world_options import PRIVATE, ROOT, replace
from .world_runtime_build import RuntimeBuildError


_MENU = ROOT / "src/anno1503_overhaul/native/multiplayer_menu"
_FACTORY = "developer/source/world_factory.c"
_HOOKS = "developer/source/runtime_dev3/compiled_hooks.c"
_AI = PRIVATE + "world_ai.c"


def apply_unified_scene(files: dict[str, bytes]) -> None:
    """Keep certificates and checkpoint load/save handling on the SP branch."""
    factory = files[_FACTORY]
    if b"wsSinglePlayerCreateScene(" in factory:
        raise RuntimeBuildError("The unified scene factory is already staged.")
    if (b"WorldSettingsVisibilityBeforeLoad(path," not in factory or
            b"WorldSettingsVisibilityCommitFresh(*out," not in factory):
        raise RuntimeBuildError("The unified scene factory requires the guarded single-player load and start paths.")
    factory = replace(factory, b"__declspec(dllexport) int32_t WorldSettingsCreateScene(",
                      b"static int32_t wsSinglePlayerCreateScene(", "single-player scene delegate")
    # Inline the common declarations in the audited compilation unit. All
    # adapter definitions remain in its own DLL with no circular import.
    files[_FACTORY] = (factory + b"\n" + checked_path(_MENU / "menu_factory_types.h").read_bytes() +
                       b"\n" + checked_path(_MENU / "unified_scene.h").read_bytes())
    files[_AI] += b"""
int WorldSettingsSinglePlayerIdle(void)
{
    return !wsNativeActive && !WorldSettingsIsActive();
}
"""
    files[_HOOKS] += b"\n" + checked_path(_MENU / "unified_menu_boundary.h").read_bytes()
