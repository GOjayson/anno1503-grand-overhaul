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
        "ee6a4872bb891e6fbea6600402d555b34f3ad7b0650625381068cd4c6088f3ac",
        "d4af9fd909d1cdfb8c66ade0c19cee14a748bf453c0049951ed8119d474d42ab",
    ),
    "food": (
        "ae7168dda1341f6377cefab041d9798ff49598c14e23f0a8175728c2a20a0496",
        "3f17258ad6e039a05182735a8e55a8b4541af245a0426b38ea22ed8885139a37",
    ),
    "food-city-statistics": (
        "685beda72f3dd267ffc168555aa137be81e6a2e9c5ebd192dbbe9c13b2debb77",
        "5c8c7195a962a2bb309cff07995d97b56f122221f72688de22c9bac6f2835a33",
    ),
    "food-drinks": (
        "193dce4e50be710a100c09792b0286b0f9dc835524c423018f2e37aceec07255",
        "57248773559444b5069368fb805098fcdd730b6f6d51041892dbcd213f1a2a68",
    ),
    "food-drinks-city-statistics": (
        "52d5e8797c9f9bcc877078e2bdb8647c6e2fa5ab100b117d32072f2896ea0eea",
        "79301bb6d12967384e9366829c3f103af164f63f0c55c7fe45b0137ca7279839",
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
        "d817cbf4ad54e727a253fa75c9a0521da948d00a05f68fabfe68e1741b7b28c9",
        "161eb9f4bb3629ef365089ce207e8b90e020207ee3809d1c8833599c3de3ed0b",
    ),
    "food": (
        "b756b3d5c3b91d57757c30eb0b2f7c557b89ad5f1e6232986d20080e60525d23",
        "3c1588c717109afbedbf23dbf5ffb27327649c52bbf174bd7911c57aed91321e",
    ),
    "food-city-statistics": (
        "7fae325cdcb4a95f71010f91d5545627e6fe81e8ab3b618f675a4cb592241499",
        "8369776dd7ae59519e125e6a5ad05cf43bf4319ae44c0a1af83684a243e03337",
    ),
    "food-drinks": (
        "e2de9bcb2406fb924b51f72a01289509301027b417f8f94e412bea732dc361af",
        "29be63f837b1ed591fe0d22a133e664d2080738a4f80d5b7f36edeeb88c9ddac",
    ),
    "food-drinks-city-statistics": (
        "3c5c4a1a45859cf29de848c358670503f81b0d60f88c8ec0e52a4049461289a1",
        "d95bd4e9328a241ce577bbc31d34035e87549976d500897059258c949121ad6c",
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


def runtime_pin(food, guard, culture, *, alcohol=False, version=None):
    return _RUNTIMES[_profile(food, guard, alcohol, version)][culture]


def verify_startup(pins, flags, *, alcohol=False, version=None):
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


def bind_unified_host(files, proof, original_header, host):
    """Re-prove the single-player transaction against the final LAN images."""
    from .unified_visibility import verify_multiplayer_visibility_preimages

    root, pins = host["root"], host["host"]
    prior = proof["visibility_runtime_module_pins"]
    images = {name: checked_path(root / name).read_bytes() for name in prior}
    for name, count in _BLOBS.items():
        original_pin = native.FOOD_SHA256.get(name, native.STOCK_SHA256[name])
        original_header = replace(original_header, native._c_digest(original_pin),
                                  native._c_digest(pins[name]), "original DLL " + name, count)
        files[native.BLOBS] = replace(files[native.BLOBS], native._c_digest(prior[name]),
                                      native._c_digest(pins[name]), "shared DLL " + name, count)
    for name in prior:
        if name not in {*_BLOBS, DISPLAY} and pins[name] != prior[name]:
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
    result = options._build_options_runtime(
        public.get("profile", "world-only"), game, output=output, _public_inputs=public,
        _food06_profile=food, city_statistics_guard=guard, _culture_buildings=culture, _alcohol=alcohol,
        _unified_host=dict(root=root, host=pins, base={name: _sha(projected[name]) for name in AI_NAMES}),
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
