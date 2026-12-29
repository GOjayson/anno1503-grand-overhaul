"""Prepare and launch one managed game with the multiplayer menu."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from . import beta_inputs, food_launch
from .client_context import start_game
from .compiler import compile_dll
from .compiler_diagnostics import compilation_error
from .filesystem import checked_path, file_sha, read_copy_marker, safe_child
from .multiplayer_menu_world import WORLD_RUNTIME
from .multiplayer_native_images import (
    ADAPTER_NAME, DISPLAY, FRAME, SCENE, WORLD, _check_adapter_exports, derive_multiplayer_modules,
)
from .processes import require_game_closed
from .world_runtime_build import ROOT, STOCK_SHA256, normalize_pe_metadata


WORKER_PROFILE = "AnnoGrandMenuRuntime/profile.json"
_NATIVE = ROOT / "src/anno1503_overhaul/native/multiplayer_menu"
_FEATURES = {"lan_multiplayer", "world_settings", "bug_fixes", "food_overhaul", "culture_buildings"}
_GAME_MODULES = {name for name in STOCK_SHA256 if name.endswith(".dll")} | {DISPLAY}
_FAMILY_AI = ("CompLogic.dll", "CompLogicClassic.dll")
# Exact images after adding the LAN imports. Both menu modes use the same
# World image. Their Frame hooks, adapter and AI policies differ.
_DRINK_WORLDS = (
    "5f5b7f8b02d2e8971a92ed731b2824d25303e6989600a1ee847661ac8e364ced",
    "f21e47cfeb2296cb3f93e171f4949440f282f994b710832f83a41143b875dcb9",
)
_PREVIOUS_DRINK_WORLDS = (
    "050a3de8dd30d17ee327aa9f0356ca51b5f733bf726a13a016acb48e167e273a",
    "62ab4812df3e4c633ae638574931219313fb923bb0a33629fb49947e0d93451b",
)
# The standalone factory import puts the new Frame in the next 512-byte
# section alignment block. The shared factory and previous build stay smaller.
_DRINK_SIZES = {FRAME: 987136, WORLD: 1465856, "CompLogic.dll": 769024, "CompLogicClassic.dll": 747008}
_SHARED_DRINK_SIZES = {**_DRINK_SIZES, FRAME: 986624}
_PREVIOUS_DRINK_SIZES = {**_SHARED_DRINK_SIZES, WORLD: 1461760}
_LAN_FOOD = {
    FRAME: "25db856c7266e2401114ca755460ebd6b876875a9a24b53dc0b05f401e77a998",
    SCENE: "e4e7c6eeb4a22af97aabccc026b202cc448e0ed9a215c2ae88a7c49e1ef29580",
    DISPLAY: "7a6e4413d86f223343bb71c512dcf7564485eae844b23531e27531351278d733",
    ADAPTER_NAME: "6cec0b4994538334295c2b691b566b81d33ff021b4dd9bc95d1df607c0548eda",
}
_PREVIOUS_LAN_FOOD = {
    **_LAN_FOOD,
    FRAME: "c4261a68785be0cc28ec22b0ae3640171fed77c155e81478fa3cd904c8c407e1",
    ADAPTER_NAME: "34374df5c2358dc6b20c6270e99e48465e254406276f7674c5fb9fa425f2168d",
}


def _sha(data: bytes) -> str:
    return sha256(data).hexdigest()


def _verify_lan_food(pins, flags, *, version=None):
    from .alcohol import PREVIOUS_VERSION
    from .food_world_runtime import expected_native_hashes

    guard = flags["bug_fixes"]
    worlds = _PREVIOUS_DRINK_WORLDS if version == PREVIOUS_VERSION else _DRINK_WORLDS
    expected = expected_native_hashes(city_statistics_guard=guard, alcohol=True,
                                      culture_buildings=flags["culture_buildings"], version=version)
    expected.pop("Anno1503.exe")
    modules = _PREVIOUS_LAN_FOOD if version == PREVIOUS_VERSION else _LAN_FOOD
    if pins != {**expected, **modules, WORLD: worlds[guard]}:
        raise ValueError("The installed modules differ from the three-drink LAN profile.")


def verify_multiplayer_food(record, journal):
    """Recheck the installed Food recipe after the journal and backups have passed."""
    metadata = record["multiplayer"]
    pins = metadata.get("native_sha256")
    entries = {item["name"]: item for item in journal["edits"]}
    if "alcohol_version" not in record:
        worlds = _DRINK_WORLDS + _PREVIOUS_DRINK_WORLDS
        if (entries.get(WORLD, {}).get("after_sha256") in worlds
                or isinstance(pins, dict) and pins.get(WORLD) in worlds):
            raise ValueError("The multiplayer three-drink version is missing.")
        return  # Historical multiplayer installations predate the three-drink recipe.

    from . import alcohol, food06_package, vanilla

    flags = record["profile"]["features"]
    version = record["alcohol_version"]
    if (version not in (alcohol.VERSION, alcohol.PREVIOUS_VERSION)
            or record.get("food_version") != food06_package.VERSION
            or any(type(flags.get(name)) is not bool for name in _FEATURES)
            or not flags["food_overhaul"] or not flags["lan_multiplayer"]
            or record.get("city_statistics_guard", False) is not flags["bug_fixes"]
            or metadata.get("unified_world") is not flags["world_settings"]
            or not isinstance(pins, dict) or len(entries) != len(journal["edits"])):
        raise ValueError("The multiplayer three-drink version or feature selection differs.")
    if flags.get("navy_overhaul"):
        from .navy_install import verify_host
        verify_host(pins, flags, alcohol=True, version=version)
    elif flags["world_settings"]:
        from .unified_world import verify_startup
        verify_startup(pins, flags, alcohol=True, version=version)
    else:
        _verify_lan_food(pins, flags, version=version)
    source = checked_path(Path(record["source_root"]))
    if vanilla.installed_locales(source) != vanilla.installed_locales(checked_path(Path(record["copy_root"]))):
        raise ValueError("The multiplayer Food languages changed.")
    files = alcohol.file_policy(source, culture_buildings=flags["culture_buildings"],
                                city_statistics_guard=flags["bug_fixes"], version=version)
    sizes = _SHARED_DRINK_SIZES if flags["world_settings"] else _DRINK_SIZES
    if version == alcohol.PREVIOUS_VERSION:
        sizes = _PREVIOUS_DRINK_SIZES
    for name, pin in files.items():
        # Multiplayer supersedes the Food Frame and World. The unified
        # runtime also installs its own network AI at the game root.
        if name in (FRAME, WORLD) or (flags["world_settings"] and name in _FAMILY_AI):
            if not (flags.get("navy_overhaul") and name == WORLD):
                pin = {**pin, "after_sha256": pins[name], "after_size": sizes[name]}
        if flags.get("navy_overhaul"):
            from .navy_install import composed_policy
            pin = composed_policy(name, pin, flags)
        entry = entries.get(name, {})
        if entry.get("existed") is not True or any(entry.get(key) != value for key, value in pin.items()):
            raise ValueError("Incompatible multiplayer Food installation for " + name)


def _compile_adapter(compiler, scratch, calls, world_pin: str | None, *, navy=False) -> bytes:
    candidate = scratch / ADAPTER_NAME
    options = ["-DANNO_DIRECT_TRIAL", "-DANNO_PAIRED_LAN_PORT=41503", "-DANNO_MANAGED_MENU_WORKER"]
    if navy:
        options.append("-DANNO_NAVY_OVERHAUL")
    if world_pin is not None:
        header = scratch / "world_runtime_pin.h"
        values = ", ".join(f"0x{byte:02x}" for byte in bytes.fromhex(world_pin))
        header.write_text(f"static const unsigned char menu_world_runtime_sha256[32] = {{{values}}};\n",
                          encoding="ascii")
        options += ["-DWS_UNIFIED_WORLD", "-DANNO_MENU_WORLD_VISIBILITY", "-DANNO_MENU_WORLD_HUGE", "-DANNO_MENU_WORLD_DISASTERS"]

    result = compile_dll(
        [str(compiler), "cc", "-target", "x86_64-windows-gnu", "-shared", "-O2", "-Wall", "-Wextra",
         "-Werror", "-std=c11", *options, "-I", str(_NATIVE), "-I", str(scratch), "-o", str(candidate),
         str(_NATIVE / "multiplayer_adapter.c"), "-lws2_32", "-luser32", "-lgdi32", "-lbcrypt"],
        cwd=scratch, label="Multiplayer adapter", creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError(compilation_error("Multiplayer adapter", result.stdout, result.returncode))
    (scratch / "multiplayer-build.log").write_text(result.stdout, encoding="utf-8")
    binary, _ = normalize_pe_metadata(candidate.read_bytes())
    if world_pin is not None:
        calls = (*calls, (None, None, "AnnoMenuRouteScene"), (None, None, "AnnoMenuCoopScene"))
    _check_adapter_exports(binary, extra_calls=calls)
    return binary


def _terrain_pin(path: Path) -> str:
    from .world_island_rotation import definition_dimensions

    terrain = checked_path(path)
    digest = file_sha(terrain)
    dimensions = definition_dimensions(terrain)
    header = ROOT / "src/anno1503_overhaul/native/world_options/island_rotation_definitions.h"
    rows = re.findall(rb"\[(\d+)\]=(\d+)u,", header.read_bytes())
    expected = {int(ident): (int(value) & 255, int(value) >> 8) for ident, value in rows}
    if (len(expected) != 281 or any(dimensions.get(ident) != size for ident, size in expected.items())
            or file_sha(terrain) != digest):
        raise ValueError("The selected mod profile changes the reviewed landscape rotation dimensions.")
    return digest


def prepare_multiplayer_payload(source_game, candidate_image, scratch, *, world_settings: bool, compiler_path,
                                features, candidate_path=None, alcohol=False):
    """Return journal inputs and launch metadata for one exact managed profile.

    The effective image reader belongs to the installer. It sees the stock
    recovery and chosen Food and Culture derivatives before multiplayer is
    applied. Compilation writes only to independent caller-owned scratch.
    """
    if os.name != "nt":
        raise RuntimeError("Playable multiplayer preparation requires 64-bit Windows.")
    if (not isinstance(features, dict) or set(features) & _FEATURES != _FEATURES
            or any(type(features[name]) is not bool for name in _FEATURES)
            or type(alcohol) is not bool or (alcohol and not features["food_overhaul"])
            or not features["lan_multiplayer"] or features["world_settings"] is not world_settings
            or not callable(candidate_image) or (candidate_path is not None and not callable(candidate_path))):
        raise ValueError("Multiplayer preparation requires the explicit managed feature profile.")

    source = checked_path(Path(source_game))
    build = checked_path(Path(scratch), exists=False)
    if build.exists() or build == source or build in source.parents or source in build.parents:
        raise ValueError("Use a new independent multiplayer build folder.")
    compiler = Path(beta_inputs._compiler(compiler_path)["path"])
    recovered, _, _ = beta_inputs._stock_sources(source)

    def stock(name):
        return beta_inputs._small_stock(recovered[name])

    projected = {name: candidate_image(name) for name in _GAME_MODULES}
    profile, native, calls = derive_multiplayer_modules(
        source, projected.__getitem__, stock, shared_factory=world_settings,
        culture_buildings=features["culture_buildings"], alcohol=alcohol)
    if (profile != "stock") != features["food_overhaul"]:
        raise ValueError("The multiplayer disk images do not match the selected Food profile.")
    if (profile == "food06-city-statistics") != (features["food_overhaul"] and features["bug_fixes"]):
        raise ValueError("The multiplayer World image does not match the selected Food city-statistics fix.")
    build.mkdir(parents=True, exist_ok=False)

    navy_enabled = features.get("navy_overhaul", False)
    if navy_enabled:
        from . import navy_layers, navy
        # Prove the ordinary LAN hooks first. Then bind the shared runtime
        # to the final, composed DLLs instead of the intermediate images.
        native.update({name: navy_layers.compose(name, native.get(name, projected[name]))
                       for name in navy.IMPORTS})
    payload = dict(native)
    world_pin = None
    ai_pins = None
    terrain_pin = None
    if world_settings:
        if candidate_path is None:
            terrain = build / "Anlagen.dat"
            terrain.write_bytes(candidate_image("Anlagen.dat"))
        else:
            terrain = Path(candidate_path("Anlagen.dat"))
        terrain_pin = _terrain_pin(terrain)
        from .unified_world import build_payload

        payload.update(build_payload(source, projected, native, compiler, build, features, alcohol=alcohol))
        world_pin = _sha(payload[WORLD_RUNTIME])
        ai_pins = {name: _sha(payload[name]) for name in _FAMILY_AI}
    payload[ADAPTER_NAME] = _compile_adapter(compiler, build, calls, world_pin,
                                           **({"navy": True} if navy_enabled else {}))
    startup = {name: _sha(payload.get(name, projected[name])) for name in sorted(projected)}
    startup[ADAPTER_NAME] = _sha(payload[ADAPTER_NAME])
    if navy_enabled:
        from .navy_install import verify_host
        startup[navy.LIBRARY] = navy.managed_pin(True)
        verify_host(startup, features, alcohol=alcohol)
    elif world_settings:
        from .unified_world import verify_startup
        verify_startup(startup, features, alcohol=alcohol)
    elif alcohol:
        _verify_lan_food(startup, features)
    worker_pins = {name: startup[name] for name in (FRAME, SCENE, WORLD, DISPLAY, ADAPTER_NAME)}
    if navy_enabled:
        worker_pins[navy.LIBRARY] = startup[navy.LIBRARY]
        worker_pins["View.dll"] = startup["View.dll"]
    if terrain_pin is not None:
        worker_pins["Anlagen.dat"] = terrain_pin
    settings = dict(schema=1, pins=worker_pins, world_pin=world_pin, faction_ai_pins=ai_pins,
                    visibility=world_settings, huge=world_settings, stock_ai=world_settings,
                    disasters=world_settings, factions=world_settings, cultures=world_settings,
                    features={name: features[name] for name in sorted(_FEATURES)})
    if navy_enabled:
        settings["features"]["navy_overhaul"] = True
    payload[WORKER_PROFILE] = (json.dumps(settings, sort_keys=True, indent=2) + "\n").encode("utf-8")
    return payload, {"schema": 1, "native_sha256": startup, "profile_sha256": _sha(payload[WORKER_PROFILE]),
                     "unified_world": world_settings}


def launch_multiplayer(copy_game, metadata, worker_path, *, progress=None, bug_fixes_version=None):
    """Start the installed host once, then activate World Settings on that same menu."""
    food_launch._require_source_host()
    require_game_closed()
    game = checked_path(Path(copy_game))
    marker = read_copy_marker(game)
    if marker["phase"] != "installed" or not isinstance(metadata, dict) or metadata.get("schema") != 1:
        raise ValueError("Use the installed multiplayer side of a managed copy.")
    pins = metadata.get("native_sha256")
    expected_modules = _GAME_MODULES | {ADAPTER_NAME}
    if isinstance(pins, dict) and "NavyOverhaul.dll" in pins:
        from .installer import _read_install
        from .navy_install import verify_host
        record = _read_install(game)
        if not record or record.get("multiplayer") != metadata:
            raise ValueError("The Navy multiplayer installation changed.")
        verify_host(pins, record["profile"]["features"], alcohol="alcohol_version" in record,
                    version=record.get("alcohol_version"))
        expected_modules.add("NavyOverhaul.dll")
    if not isinstance(pins, dict) or pins.keys() != expected_modules:
        raise ValueError("The reviewed multiplayer startup pins are incomplete.")
    if file_sha(safe_child(game, WORKER_PROFILE, exists=True)) != metadata.get("profile_sha256"):
        raise ValueError("The managed multiplayer worker profile changed.")
    for name, digest in pins.items():
        if file_sha(safe_child(game, name, exists=True)) != digest:
            raise ValueError("The multiplayer startup image changed: " + name)
    source = checked_path(Path(marker["source_root"]))
    source_native = beta_inputs.verify_beta_source(source)["source_native_sha256"]
    activate = None
    if metadata.get("unified_world") is True:
        from .unified_launch import prepare_activation
        activate = prepare_activation(game, metadata)
    exe = STOCK_SHA256["Anno1503.exe"]
    verified = dict(
        package_root=ROOT / "legacy/food_overhaul",
        source_inputs=food_launch.menu_observer_inputs(
            source, exe, {key: value for key, value in source_native.items() if key.endswith(".dll")}),
        copy_inputs=food_launch.menu_observer_inputs(game, exe, pins),
    )
    source_probe, copy_probe = food_launch._make_probes(verified, authorized_frame_sha=pins[FRAME])
    try:
        child = start_game(food_launch.find_registered_uri(source), source, game, source_probe,
                           copy_probe=copy_probe, progress=progress, timeout=300, copy_timeout=150,
                           menu_worker=worker_path, bug_fixes_version=bug_fixes_version)
        if activate is not None:
            if progress:
                progress("Activating World Settings for single-player and multiplayer…")
            activate(child, copy_probe)
        return child
    finally:
        source_probe.close()
        copy_probe.close()
