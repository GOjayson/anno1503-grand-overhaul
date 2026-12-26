"""Build one World Settings library for a verified single-player and LAN host."""

from hashlib import sha256
import json

from . import beta_inputs, world_options_build as options, world_runtime_build as native
from .filesystem import checked_path, safe_child
from .multiplayer_menu_world import WORLD_RUNTIME
from .multiplayer_native_images import DISPLAY, FRAME, SCENE, WORLD
from .world_options import generator_id, replace
from .world_options_visibility_hooks import (
    verify_control_visibility_preimages, verify_import_visibility_preimages,
    verify_renderer_visibility_preimages, verify_visibility_preimages,
)


AI_NAMES = ("CompLogic.dll", "CompLogicClassic.dll")
ENGINE_PLAN = "AnnoGrandWorldSettings/runtime_engine_edits.json"
_BLOBS = {FRAME: 5, WORLD: 2, SCENE: 1}
_VISIBILITY = "developer/source/engine_resume/ai_loader/visibility_native_pins.h"

# Normalized Zig 0.16.0 output. Neither the old SP runtime nor an offline
# multiplayer-only chooser can satisfy one of these shared menu identities.
# Each pair is ordered by Culture Buildings off, then on.
_RUNTIMES = {
    "stock": (
        "27f6e62eb55d1d1dc7276751a1f59a3257f9403320b50d0cf7ed1c41881d6df4",
        "03d56e46740220540b5cad7208fa6538e0e2cc32ccbd1cba8a67f9bcabdc89a9",
    ),
    "food": (
        "3bb59a9da8ed112b9ce5a2c19cad4677158d47a76f80d5d6a0ead6e3cdd91e75",
        "5e27ce10e944d85ef542df7597e5aff1edc5dadca4c82d5dbd611bfefcfb9782",
    ),
    "food-city-statistics": (
        "b7a3a5b9a0f31fbd0a6dcb3a6a09be439c686c9d65168e662249d0e9eb2d032a",
        "f328d942d75d5fcda7afac81f6e85f0da29ceffa25d720969fbc6e13e00005ac",
    ),
    "food-drinks": (
        "affbe2513c58cda5cf1a0f375081c2948c94181f60f3017b16cdde5ff97da1a3",
        "88ca5b8e33478010731ffa2a066bc06d88bbdd473d1d8dd28071a8fc275d573f",
    ),
    "food-drinks-city-statistics": (
        "39fefc3e9d07a949843c8096a9520971a693ec62efed6b83db4896d048de380d",
        "bc585d4e94250448a70bab05794dcf778e43d36c9ad178db59e598ecef3fed34",
    ),
    "food-drinks-legacy": (
        "f7c42d470e11c1b0be27c71b8558a2c32d92c1b62ab6ca25f98352017c3d2fdc",
        "150ee810f0466e0b9c44de175b0bd99a12265d92e3a94a71bdb51ccd214fdf07",
    ),
    "food-drinks-legacy-city-statistics": (
        "14dcc132e1ea20a3d6171fdf6d184cedec660c7720e2e9fd35682593c1498dae",
        "85b5627cb78288e76af28cb53c2a3455836e14ac34ce711fdeee03e20ac2e184",
    ),
}

# Digest of the sorted startup module manifest, including the adapter that
# carries the matching runtime pin. A changed local journal cannot authorize
# another set of game DLLs at startup.
_HOSTS = {
    "stock": (
        "03233edffa429fcb494fb50e9b46ebf2b91e37be3263d7d5902529609d420c91",
        "c45019e1c25000f29e418a27289e67603fb4a792923a0a06c0948bf008c81bb2",
    ),
    "food": (
        "47c64acdaaf2dd79cd34adf3124207dbea8b96792b9a98d5c1f83493ddc1c549",
        "7ef97fda5c1ba1173267a46d74ede036cf1b13bebcf11c6b5afca3adb2ff7f15",
    ),
    "food-city-statistics": (
        "3f1b93aa638dc4467e11039324bc1e18b4812b7a0e6ac6662143bd7b068dd9f9",
        "b005c46e7ae261c3e502951ea0280bb30f666e695d398db215a3f2e18ac133de",
    ),
    "food-drinks": (
        "6ad2a644c231b50352a3fa306a5635f57d9aa575acb2f6993943cd367389e5ee",
        "eae5db9f1fa8a7d737e59e658ca309ad2e52aa23ad303bd705298012d43621df",
    ),
    "food-drinks-city-statistics": (
        "6dbd167009d075b650cafa218bee0f9630cab11505a992e33b2f4a57315abe29",
        "879ccbcd5a979d86c57610cd3abd45cfd8c5414c91bec0799dd70357d1491ea6",
    ),
    "food-drinks-legacy": (
        "05236636da81d4cb82ff695b236817301fcc763b2a41b1231e964d4af3b4c708",
        "4d327b6394711ede12ed3e39598d94765f666cf7abdd31c775473aac85670724",
    ),
    "food-drinks-legacy-city-statistics": (
        "ab9eb8690713faf5aeb541d4b5aab6e67094592a3fa81bf4f1f64b7cf8bd1320",
        "8ca39119cdfceeffa98f1806f1d7dc6a0fdaeb8e32dd2ca7c1ee2e803cb5ad3b",
    ),
}


def _profile(food, guard, alcohol, version=None):
    if type(alcohol) is not bool or (alcohol and not food):
        raise ValueError("The three-drink profile requires Food.")
    if version is not None:
        from .alcohol import PREVIOUS_VERSION, VERSION
        if not alcohol or version not in (VERSION, PREVIOUS_VERSION):
            raise ValueError("Unknown Tavern version for the shared World Settings profile.")
        if version == PREVIOUS_VERSION:
            return "food-drinks-legacy" + ("-city-statistics" if guard else "")
    if not food:
        return "stock"
    base = "food-drinks" if alcohol else "food"
    return base + ("-city-statistics" if guard else "")


def runtime_pin(food, guard, culture, *, alcohol=False, version=None, navy=False):
    if navy:
        from .alcohol import VERSION
        from .navy_world import runtime_pin as navy_pin
        if alcohol is not food or (version is not None and (not food or version != VERSION)):
            raise ValueError("The Navy profile requires the current Food and Tavern recipe.")
        return navy_pin(food, food and guard, culture, multiplayer=True)
    return _RUNTIMES[_profile(food, guard, alcohol, version)][culture]


def verify_startup(pins, flags, *, alcohol=False, version=None):
    if flags.get("navy_overhaul"):
        from .navy_install import verify_host
        verify_host(pins, flags, alcohol=alcohol, version=version)
        return
    profile = _profile(flags["food_overhaul"], flags["bug_fixes"], alcohol, version)
    if _sha(json.dumps(pins, sort_keys=True).encode()) != _HOSTS[profile][flags["culture_buildings"]]:
        raise ValueError("The installed game modules differ from the shared World Settings profile.")


def _sha(data):
    return sha256(data).hexdigest()


def _bind_ai_loader(loader, pins):
    """Keep the original single-player controllers private to single-player.

    Network matches use the same verified root modules as the LAN-only recipe.
    Always request an absolute path, even if a DLL with the same basename has
    already been loaded by a previous game in this process.
    """
    for name in AI_NAMES:
        loader = replace(loader, pins["base"][name].encode(), pins["host"][name].encode(),
                         "installed multiplayer AI controller " + name)
    loader = replace(loader, b"static HMODULE lastLoaded;",
                     b"static HMODULE lastLoaded;\nextern int WorldSettingsNetworkActive(void);",
                     "network controller selection")
    loader = replace(loader, b" if(!configured||!hookReady||!lastLoaded)return NULL;",
                     b" if(!configured||!hookReady||!lastLoaded||WorldSettingsNetworkActive())return NULL;",
                     "single-player controller identity")
    loader = replace(loader, b" if(!shaPE(candidates[which],candidateHashes[which]))return NULL;\n"
                     b" HMODULE loaded=WS_NATIVE_LOAD(candidates[which]);",
                     b" const int network=WorldSettingsNetworkActive();\n"
                     b" const char *selected=network?originals[which]:candidates[which];\n"
                     b" lastLoaded=NULL;\n"
                     b" if(!shaPE(selected,network?sourceHashes[which]:candidateHashes[which]))return NULL;\n"
                     b" HMODULE loaded=WS_NATIVE_LOAD(selected);", "mode-specific AI module")
    loader = replace(loader, b"_stricmp(resolved,candidates[which])", b"_stricmp(resolved,selected)",
                     "verify resolved controller path")
    return replace(loader, b" else lastLoaded=loaded;", b" else if(!network)lastLoaded=loaded;",
                   "keep network AI out of single-player policy")


def bind_unified_host(files, proof, original_header, host, *, food=False, guard=False):
    """Re-prove the single-player transaction against the final LAN images."""
    from .unified_visibility import verify_multiplayer_visibility_preimages

    root, pins = host["root"], host["host"]
    prior = proof["visibility_runtime_module_pins"]
    navy_enabled = host.get("navy", False)
    images = {name: checked_path(root / name).read_bytes() for name in prior}
    for name, count in _BLOBS.items():
        original_pin = native.FOOD_SHA256.get(name, native.STOCK_SHA256[name])
        original_header = replace(original_header, native._c_digest(original_pin),
                                  native._c_digest(pins[name]), "original DLL " + name, count)
        files[native.BLOBS] = replace(files[native.BLOBS], native._c_digest(prior[name]),
                                      native._c_digest(pins[name]), "shared DLL " + name, count)
    for name in prior:
        if (name not in {*_BLOBS, DISPLAY} and pins[name] != prior[name]
                and not (navy_enabled and name == "View.dll")):
            raise native.RuntimeBuildError("Unexpected shared runtime input: " + name)
        files[_VISIBILITY] = replace(files[_VISIBILITY], native._c_digest(prior[name]),
                                     native._c_digest(pins[name]), "shared visibility " + name)
    proof["unified_host"] = native.verify_native_preimages(
        root, original_header, files[native.ENGINE_PLAN], expected_hashes=pins)
    proof["visibility_dispatch"] = verify_visibility_preimages(images[WORLD], pins[WORLD])
    proof["visibility_renderer_dispatch"] = verify_renderer_visibility_preimages(images[DISPLAY], pins[DISPLAY])
    proof["visibility_control_dispatch"] = verify_control_visibility_preimages(images[FRAME], pins[FRAME])
    proof["visibility_import_dispatch"] = verify_import_visibility_preimages(images, pins)
    proof["strict_visibility_calls"] = options.verify_visibility_call_preimages(images, pins)
    proof["multiplayer_callbacks"] = verify_multiplayer_visibility_preimages(images, pins)
    proof["visibility_runtime_module_pins"] = {name: pins[name] for name in prior}
    if navy_enabled:
        from .navy_world import bind_visibility
        bind_visibility(files, proof, images, original_header, multiplayer=True, food=food, guard=guard)
    files[native.AI_LOADER] = _bind_ai_loader(files[native.AI_LOADER], host)


def _stage_host(folder, images):
    folder.mkdir()
    for name, data in images.items():
        safe_child(folder, name).write_bytes(data)
    return folder


def build_payload(source, projected, multiplayer, compiler, scratch, features, *, alcohol=False):
    """Use the selected public SP build as the base for the shared menu."""
    from .world_settings_multiplayer_faction_activity import derive_multiplayer_faction_ai

    if generator_id() != options.PINNED_GENERATOR:
        raise native.RuntimeBuildError("The reviewed World Settings generator changed.")
    inputs = scratch / "world-inputs"
    beta_inputs.prepare_beta_inputs(source, inputs, compiler_path=compiler)
    public = options._public_runtime_inputs(inputs)
    verified = public["verified"]
    stock = verified["stock_native_bytes"]
    food, culture = features["food_overhaul"], features["culture_buildings"]
    guard = food and features["bug_fixes"]
    game = verified["native_host_root"]
    if food:
        from .food06_package import _build_game_from_source, _build_view_from_source
        from .food_world_public import _private_ai

        # Older Food builds recompose Culture in the SP recipe. Three-drink
        # builds verify the final composed Game and View before binding LAN.
        base = {**projected, "Anno1503.exe": stock["Anno1503.exe"]}
        if culture and not alcohol:
            base["View.dll"], _ = _build_view_from_source(source, compiler)
            base["AnnoGame.dll"] = _build_game_from_source(source)
        game = _stage_host(scratch / "food-host", base)
        public.update(profile="food06-world", activity_inputs=_private_ai(stock))
        controllers = public["activity_inputs"][0]
    else:
        controllers = {name: derive_multiplayer_faction_ai(name, stock[name])[0] for name in AI_NAMES}
    private = public["activity_inputs"][0]
    images = {**projected, **multiplayer, **controllers}
    root = _stage_host(scratch / "shared-host", images)
    pins = {name: _sha(data) for name, data in images.items()}
    visibility = {label + "_sha256": pins[name] for label, name in (
        ("frame", FRAME), ("world", WORLD), ("scene", SCENE), ("display", DISPLAY), ("game", "AnnoGame.dll"))}
    output = scratch / "world-compiler"
    navy_enabled = features.get("navy_overhaul", False)
    result = options._build_options_runtime(
        public.get("profile", "world-only"), game, output=output, _public_inputs=public,
        _food06_profile=food, city_statistics_guard=guard, _culture_buildings=culture, _alcohol=alcohol,
        _unified_host=dict(root=root, host=pins, base={name: _sha(projected[name]) for name in AI_NAMES},
                           navy=navy_enabled),
        **({"_navy_overhaul": True} if navy_enabled else {}),
        _multiplayer_preview=True, _multiplayer_visibility_pins=visibility,
        _multiplayer_huge_planning=True, _multiplayer_huge_engine_frame=root / FRAME,
        _multiplayer_disaster_world=root / WORLD, _multiplayer_stock_ai=True,
        _multiplayer_populated_factions=True, _multiplayer_populated_cultures=True,
        _multiplayer_faction_activity=True, _multiplayer_peaceful_ai=True,
    )
    runtime = checked_path(output / "package/developer/source/runtime_dev3/AnnoWorldSettings.dll").read_bytes()
    engine = checked_path(output / "package" / native.ENGINE_PLAN).read_bytes()
    if (result["runtime_variant"] != "world-settings-unified" or not result["matches_reviewed_runtime"]
            or _sha(runtime) != result["runtime_sha256"]
            or _sha(engine) != result["engine_plan_sha256"]):
        raise native.RuntimeBuildError("Unified World Settings compilation outputs changed.")
    # SP loads these islands directly from the managed copy. LAN uses its own
    # per-match generated files. All static inputs share one restore journal.
    assets = {}
    for name, relative in verified["manifest"]["introduced_files"].items():
        data = safe_child(inputs, relative, exists=True).read_bytes()
        if _sha(data) != verified["manifest"]["data_payloads"][relative]:
            raise native.RuntimeBuildError("World Settings island input changed: " + name)
        assets[name] = data
    return {WORLD_RUNTIME: runtime, ENGINE_PLAN: engine, **controllers, **assets,
            **{"WorldSettingsAI/" + name: data for name, data in private.items()}}
