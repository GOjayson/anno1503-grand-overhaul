"""Build new in-game options on either exact native host, in fresh staging.

The historical builders and runtime profiles remain available byte-for-byte.
Candidate builds never publish/install themselves. Publication requires the
separately reviewed canonical fingerprint in PINNED_RUNTIMES.
"""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

from . import world_runtime_build as old
from .compiler import compile_dll
from .compiler_diagnostics import compilation_error
from .filesystem import checked_path
from .world_options import apply_options, generator_id, PRIVATE, SETTINGS_SIZE, PREVIEW_SIZE, VERSION
from .world_options_visibility_calls import CALLS, DISPLAY_SHA256, verify_visibility_call_preimages
from .world_options_visibility_hooks import IMPORT_HOOKS, verify_import_visibility_preimages
from .world_options_disasters import DISASTER_CALLS, verify_disaster_preimages
from .world_scene_routes import ROUTE_UNIT, stage_endless_routes
from .world_mineral_visibility import stage_terra_minerals


PINNED_RUNTIMES = {
    'world-only': '9a55e5bd6450bee84043f3dfe977defbc40fda10fd7ef9bae7422a964d08f362',
    'food-world': 'a73a048002265774a1007a621822e230981819f19c391c646857ea23739291b8',
}
PUBLIC_WORLD_RUNTIME_SHA256 = '1aed4b070356ca00725bc9e324ca93e127e89cfab195e1f5df258edc555f205c'
CULTURE_WORLD_RUNTIME_SHA256 = 'fee68be48932c698957e0821505692b58a045dc3c2fd4c2b4fa92f9e7cad8195'
PINNED_GENERATOR = 'ws6-eb699b0c8b3d23da9c9d3e197e8ad0e2b961562bc51e83d0ef3ad8b03a567a1c'
REQUIRED_EXPORTS = old.REQUIRED_EXPORTS | {'WorldSettingsSettingsSize', 'WorldSettingsBuildPlan',
    'WorldSettingsPlanCount', 'WorldSettingsPlanIsland', 'WorldSettingsStartingIslandEligible',
    'WorldSettingsStartingIslandChosen', 'WorldSettingsIslandDetails',
    'WorldSettingsStartOwner', 'WorldSettingsDescribeStarts', 'WorldSettingsExpectedFairOwners',
    'WorldSettingsVisibilityDrawTerrain', 'WorldSettingsVisibilityDrawTerrainClipped',
    'WorldSettingsVisibilityCreateMap', 'WorldSettingsVisibilityPatchStatus',
    'WorldSettingsCopyVisibilityDiagnostics', 'WorldSettingsCopyVisibilityRenderTargets',
    'WorldSettingsVisibilityRenderStatic180', 'WorldSettingsVisibilityRenderStatic188',
    'WorldSettingsVisibilityDrawWildlife',
    'WorldSettingsVisibilityDrawWildlifeClipped',
    'WorldSettingsVisibilitySaveBlob', 'WorldSettingsVisibilityStageBlob',
    'WorldSettingsVisibilityApplyBlob', 'WorldSettingsVisibilityCancelBlob',
    'WorldSettingsVisibilityBeforeLoad', 'WorldSettingsVisibilityAfterLoad',
    'WorldSettingsVisibilityCancelLoad', 'WorldSettingsVisibilityReleaseUnpublishedScene',
    'WorldSettingsVisibilityCommitFresh', 'WorldSettingsVisibilityCancelFresh',
    'WorldSettingsVisibilityBuildingCommand', 'WorldSettingsVisibilityShipQueue',
    'WorldSettingsCopyMemoryError',
    'WorldSettingsCopyVisibilityChartDiagnostics',
    'WorldSettingsCopyVisibilityPerformance'} | {row[4] for row in CALLS} | {row[5] for row in IMPORT_HOOKS} | {row[4] for row in DISASTER_CALLS}
UNITS = [PRIVATE + name for name in ('WorldSettings.c', 'world_backend.c', 'world_ai.c')]
UNITS += ['developer/source/world_factory.c', old.AI_LOADER,
          ROUTE_UNIT,
          'developer/source/runtime_dev3/compiled_hooks.c']


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def derive_activity_ai_inputs(profile: str, game: Path):
    """Derive the new policy from each profile's exact historical AI inputs."""
    from .world_native import derive_ai_candidate
    from .world_options_factions import PROFILE_INPUT_SHA256, derive_faction_ai
    if profile not in PROFILE_INPUT_SHA256:
        raise old.RuntimeBuildError('Unknown faction activity native profile.')
    frozen = checked_path(old.ROOT / '.local/baselines/world_settings/native')
    result, proof = {}, {}
    for name in ('CompLogic.dll', 'CompLogicClassic.dll'):
        payload = name.removesuffix('.dll') + '.food-ai.dll'
        prior = checked_path(frozen / payload).read_bytes()
        if profile == 'world-only':
            prior = derive_ai_candidate(name, checked_path(game / name).read_bytes(), prior)
        expected = PROFILE_INPUT_SHA256[profile][name]
        result[name], proof[name] = derive_faction_ai(name, prior, expected)
    return result, proof


def derive_sources(profile: str, files: dict[str, bytes], game: Path):
    """Preserved historical local-input build route."""
    return _derive_sources_exact(profile, files, game)


def _derive_sources_exact(profile: str, files: dict[str, bytes], game: Path, *,
                          asset_source=None, asset_root=None, activity_inputs=None):
    if profile not in PINNED_RUNTIMES:
        raise old.RuntimeBuildError('Choose the stock World-only or Food + World native profile.')
    files = dict(files)
    if profile == 'world-only':
        from .world_native import WORLD_ONLY_AI_SHA256
        files.update(old.transform_sources(files[old.BLOBS], files[old.AI_LOADER],
                                           files[old.WORLD_SETTINGS], WORLD_ONLY_AI_SHA256))
        plan = old.derive_engine_plan((game / 'AnnoWelt.dll').read_bytes(), files[old.ENGINE_PLAN])
        files[old.ENGINE_HEADER] = old.derive_engine_header(files[old.ENGINE_HEADER])
        expected = old.STOCK_SHA256
    else:
        plan = files[old.ENGINE_PLAN]
        from .packages import FOOD_SPEC_SHA256
        food_raw = (old.ROOT / 'legacy/food_overhaul/food_patch.json').read_bytes()
        if _sha(food_raw) != FOOD_SPEC_SHA256:
            raise old.RuntimeBuildError('The reviewed Food native specification changed.')
        food = json.loads(food_raw)
        expected = {**old.STOCK_SHA256,
                    **{item['name']: item['sources']['combined-0.5.0'] for item in food['native_modules']}}
    expected = {**expected, 'AnnoDisplay.dll': DISPLAY_SHA256}
    files[old.ENGINE_PLAN] = plan
    proof = old.verify_native_preimages(game, files[old.BLOBS], plan, expected_hashes=expected)
    from .world_options_visibility_hooks import (verify_visibility_preimages,
                                                verify_renderer_visibility_preimages,
                                                verify_control_visibility_preimages)
    proof['visibility_dispatch'] = verify_visibility_preimages(
        (game / 'AnnoWelt.dll').read_bytes(), expected['AnnoWelt.dll'])
    proof['visibility_renderer_dispatch'] = verify_renderer_visibility_preimages(
        (game / 'AnnoDisplay.dll').read_bytes(), expected['AnnoDisplay.dll'])
    proof['visibility_control_dispatch'] = verify_control_visibility_preimages(
        (game / 'AnnoFrame.dll').read_bytes(), expected['AnnoFrame.dll'])
    proof['visibility_import_dispatch'] = verify_import_visibility_preimages(
        {name: (game / name).read_bytes() for row in IMPORT_HOOKS for name in (row[0], row[2])}, expected)
    proof['strict_visibility_calls'] = verify_visibility_call_preimages(
        {name: (game / name).read_bytes() for name in {row[0] for row in CALLS}}, expected)
    proof['disasters'] = verify_disaster_preimages(
        {name: (game / name).read_bytes() for name in {row[0] for row in DISASTER_CALLS}}, expected)
    from .world_options_rotation import verify_rotation_native_image
    proof['island_rotation_native'] = verify_rotation_native_image(
        (game / 'AnnoWelt.dll').read_bytes(), expected['AnnoWelt.dll'])
    from .world_island_catalogue import IslandCatalogueError, validate_island_shapes, template_resolver
    try:
        proof['island_shapes'] = validate_island_shapes(
            files[PRIVATE + 'world_catalogue.h'],
            (old.ROOT / 'src/anno1503_overhaul/native/world_options/island_shapes.h').read_bytes(),
            template_resolver(game if asset_source is None else asset_source,
                              old.ROOT / '.local/baselines/world_settings/assets' if asset_root is None else asset_root))
    except IslandCatalogueError as exc:
        raise old.RuntimeBuildError('Exact island shape metadata or source inputs differ.') from exc
    from .world_island_rotation import definition_dimensions, validate_rotation_metadata
    try:
        native_options = old.ROOT / 'src/anno1503_overhaul/native/world_options'
        proof['island_rotation'] = validate_rotation_metadata(
            files[PRIVATE + 'world_catalogue.h'],
            (native_options / 'island_rotation_plan.h').read_bytes(),
            (native_options / 'island_rotation_definitions.h').read_bytes(),
            template_resolver(game if asset_source is None else asset_source,
                              old.ROOT / '.local/baselines/world_settings/assets' if asset_root is None else asset_root),
            [definition_dimensions(game / name) for name in ('Anlagen.dat', 'Anlagen.addon')])
    except IslandCatalogueError as exc:
        raise old.RuntimeBuildError('Exact island rotation metadata or landscape dimensions differ.') from exc
    result = apply_options(files)
    activity_ai, activity_proof = (derive_activity_ai_inputs(profile, game)
                                   if activity_inputs is None else activity_inputs)
    from .world_options_factions import PROFILE_INPUT_SHA256
    from .world_options import replace
    for name, value in activity_ai.items():
        result[old.AI_LOADER] = replace(result[old.AI_LOADER],
            PROFILE_INPUT_SHA256[profile][name].encode('ascii'), _sha(value).encode('ascii'),
            'exact faction activity private AI fingerprint: ' + name)
    proof['faction_activity_ai'] = activity_proof
    proof['faction_activity_ai_sha256'] = {name: _sha(value) for name, value in activity_ai.items()}
    # These exact profile-specific fingerprints also guard new read-only data
    # interfaces and original renderer delegates in the live transaction.
    names = ('AnnoWelt.dll', 'AnnoFrame.dll', 'AnnoScene.dll',
             'AnnoGame.dll', 'View.dll', 'AnnoDisplay.dll')
    pins = ['/* Generated from this profile\'s independently verified images. */',
            'typedef struct WSVisibilityModulePin {const wchar_t*name;unsigned char sha256[32];} WSVisibilityModulePin;',
            'static const WSVisibilityModulePin wsVisibilityModulePins[]={']
    for name in names:
        digest = ','.join('0x' + expected[name][at:at + 2] for at in range(0, 64, 2))
        pins.append(' {L"%s",{%s}},' % (name, digest))
    pins.append('};')
    result['developer/source/engine_resume/ai_loader/visibility_native_pins.h'] = ('\n'.join(pins) + '\n').encode('ascii')
    proof['visibility_runtime_module_pins'] = {name: expected[name] for name in names}
    return result, proof


def build_options_runtime(profile, game, tools=None, *, output=None, publish=False):
    """Preserved historical builder and publication location."""
    return _build_options_runtime(profile, game, tools, output=output, publish=publish)


def _public_runtime_inputs(input_root):
    from .beta_inputs import validate_beta_inputs
    from .world_options_factions import PROFILE_INPUT_SHA256, derive_faction_ai
    verified = validate_beta_inputs(input_root)
    values, proof = {}, {}
    for name in ('CompLogic.dll', 'CompLogicClassic.dll'):
        prior = checked_path(verified['ai_base_root'] / name).read_bytes()
        values[name], proof[name] = derive_faction_ai(name, prior, PROFILE_INPUT_SHA256['world-only'][name])
        if checked_path(verified['private_ai_root'] / name).read_bytes() != values[name]:
            raise old.RuntimeBuildError('Public beta private AI differs from its exact stock-derived policy.')
    return dict(verified=verified, activity_inputs=(values, proof))


def public_runtime_hash(*, culture_buildings=False):
    return CULTURE_WORLD_RUNTIME_SHA256 if culture_buildings else PUBLIC_WORLD_RUNTIME_SHA256


def _culture_visibility(files, proof, game, *, food_overhaul):
    from .culture_buildings.compose import derive_view
    from .culture_buildings.waterfront import derive_game
    from .food_household import HOOKS as food_view_hooks, HOUSE_VTABLE
    from .world_options import replace

    name = 'View.dll'
    base = checked_path(game / name).read_bytes()
    derived = derive_view(base, food_overhaul=food_overhaul)
    prior = proof['visibility_runtime_module_pins']
    if _sha(base) != prior[name]:
        raise old.RuntimeBuildError('The original World Settings View pin differs.')
    game_name = 'AnnoGame.dll'
    game_base = checked_path(game / game_name).read_bytes()
    game_derived = derive_game(game_base, food_overhaul=food_overhaul)
    if _sha(game_base) != prior[game_name]:
        raise old.RuntimeBuildError('The original World Settings Game pin differs.')
    pins = {**prior, name: _sha(derived), game_name: _sha(game_derived)}
    native_images = {module: checked_path(game / module).read_bytes()
                     for row in IMPORT_HOOKS for module in (row[0], row[2]) if module != name}
    imports = verify_import_visibility_preimages({**native_images, name: derived}, pins)
    prior_imports = proof['visibility_import_dispatch']
    if imports['import_dispatch_preimages'] != prior_imports['import_dispatch_preimages']:
        raise old.RuntimeBuildError('Culture Buildings changed a World Settings native import.')
    if food_overhaul:
        initial, composed = old.PE(base), old.PE(derived)
        if (not initial.function_table() <= composed.function_table()
                or any(initial.read(HOUSE_VTABLE + slot, 8) != composed.read(HOUSE_VTABLE + slot, 8)
                       for slot in food_view_hooks)):
            raise old.RuntimeBuildError('Culture Buildings changed a Food household hook or unwind entry.')

    pin_header = 'developer/source/engine_resume/ai_loader/visibility_native_pins.h'
    files[pin_header] = replace(files[pin_header], old._c_digest(prior[name]), old._c_digest(pins[name]),
                                'reviewed Culture Buildings View fingerprint')
    files[pin_header] = replace(files[pin_header], old._c_digest(prior[game_name]), old._c_digest(pins[game_name]),
                                'reviewed Culture Buildings Game fingerprint')
    proof['visibility_runtime_module_pins'] = pins
    proof['visibility_import_dispatch'] = imports
    proof['culture_view_coexistence'] = dict(base_sha256=prior[name], composed_sha256=pins[name],
        preserved_visibility_import=True, preserved_food_household=True if food_overhaul else None)
    proof['culture_game_coexistence'] = dict(base_sha256=prior[game_name], composed_sha256=pins[game_name])


def build_public_options_runtime(input_root, *, output, require_reviewed=True, culture_buildings=False):
    """Compile the World-only beta from freshly reconstructed public inputs.

    No historical local runtime, Food AI or frozen private package is opened.
    The default accepts only the currently reviewed generator/runtime pair;
    maintainers may create an uninstalled candidate before reviewing its pin.
    """
    if type(require_reviewed) is not bool or type(culture_buildings) is not bool:
        raise old.RuntimeBuildError('Choose an explicit reviewed-runtime and Culture Buildings policy.')
    if require_reviewed and generator_id() != PINNED_GENERATOR:
        raise old.RuntimeBuildError('Public beta generator source changed after runtime review; nothing was compiled.')
    inputs = _public_runtime_inputs(checked_path(input_root))
    verified = inputs['verified']
    game = verified.get('native_host_root', verified['source_game'])
    variant = {'_culture_buildings': True} if culture_buildings else {}
    report = _build_options_runtime('world-only', game, output=output, _public_inputs=inputs, **variant)
    if require_reviewed and (not report['matches_reviewed_runtime'] or report['generator_id'] != PINNED_GENERATOR):
        raise old.RuntimeBuildError('The public beta candidate differs from the reviewed runtime; nothing was installed.')
    return report


def build_multiplayer_options_runtime(input_root, *, output, visibility_pins=None,
                                      allow_huge_planning=False, huge_engine_frame=None, allow_stock_ai=False,
                                      disaster_engine_world=None, allow_populated_factions=False, allow_populated_cultures=False,
                                      allow_peaceful_ai=False, allow_faction_activity=False,
                                      food_world_image=None):
    """Compile the World Settings chooser for an independently staged multiplayer launch mode."""
    if type(allow_huge_planning) is not bool:
        raise old.RuntimeBuildError("Choose an explicit offline Huge world planning policy.")
    if type(allow_stock_ai) is not bool:
        raise old.RuntimeBuildError("Choose an explicit stock multiplayer AI policy.")
    if type(allow_peaceful_ai) is not bool or (allow_peaceful_ai and not (allow_stock_ai and visibility_pins)):
        raise old.RuntimeBuildError("Peaceful multiplayer AI requires stock opponents and the exact optional visibility runtime.")
    if type(allow_populated_cultures) is not bool:
        raise old.RuntimeBuildError("Choose an explicit multiplayer culture policy.")
    if type(allow_populated_factions) is not bool:
        raise old.RuntimeBuildError("Choose an explicit multiplayer faction policy.")
    if type(allow_faction_activity) is not bool or (allow_faction_activity and not allow_populated_factions):
        raise old.RuntimeBuildError("Multiplayer faction frequency requires populated native faction islands.")
    if huge_engine_frame is not None and (not allow_huge_planning or not visibility_pins
                                          or not visibility_pins.get("scene_sha256")):
        raise old.RuntimeBuildError("Huge multiplayer requires the reviewed chooser and all native visibility pins.")
    if disaster_engine_world is not None and not (visibility_pins and visibility_pins.get("world_sha256")):
        raise old.RuntimeBuildError("Multiplayer disaster options require the exact derived World image.")
    if food_world_image is not None and (
            not isinstance(food_world_image, bytes)
            or huge_engine_frame is None or disaster_engine_world is None):
        raise old.RuntimeBuildError("The Food multiplayer engine requires separately verified Frame and World inputs.")
    if generator_id() != PINNED_GENERATOR:
        raise old.RuntimeBuildError('The base World Settings generator differs from its reviewed source.')
    inputs = _public_runtime_inputs(checked_path(input_root))
    verified = inputs['verified']
    return _build_options_runtime('world-only', verified.get('native_host_root', verified['source_game']),
                                  output=output, _public_inputs=inputs, _multiplayer_preview=True,
                                  _multiplayer_visibility_pins=visibility_pins,
                                  _multiplayer_huge_planning=allow_huge_planning,
                                  _multiplayer_huge_engine_frame=huge_engine_frame,
                                  _multiplayer_stock_ai=allow_stock_ai,
                                  _multiplayer_disaster_world=disaster_engine_world,
                                  _multiplayer_populated_factions=allow_populated_factions,
                                  _multiplayer_populated_cultures=allow_populated_cultures,
                                  _multiplayer_peaceful_ai=allow_peaceful_ai,
                                  _multiplayer_faction_activity=allow_faction_activity,
                                  _multiplayer_food_world=food_world_image)


def _build_options_runtime(profile, game, tools=None, *, output=None, publish=False, _public_inputs=None,
                           _food06_profile=False, _food06_asset_source=None, _food06_asset_root=None,
                           city_statistics_guard=False, _culture_buildings=False, _alcohol=False,
                           _multiplayer_preview=False, _multiplayer_visibility_pins=None,
                           _multiplayer_huge_planning=False, _multiplayer_huge_engine_frame=None,
                           _multiplayer_stock_ai=False, _multiplayer_disaster_world=None,
                           _multiplayer_populated_factions=False, _multiplayer_populated_cultures=False,
                           _multiplayer_peaceful_ai=False, _multiplayer_faction_activity=False,
                           _multiplayer_food_world=None, _unified_host=None, _navy_overhaul=False):
    unified = _unified_host is not None
    if (type(_navy_overhaul) is not bool
            or unified and _unified_host.get('navy', False) is not _navy_overhaul
            or _navy_overhaul and (publish or _public_inputs is None or _multiplayer_preview is not unified
                                   or _food06_profile is not _alcohol
                                   or (not unified and 'navy_images' not in _public_inputs))):
        raise old.RuntimeBuildError('Navy requires the current public World Settings host and matching menu mode.')
    if type(_alcohol) is not bool or (_alcohol and (not _food06_profile or _public_inputs is None)):
        raise old.RuntimeBuildError('Three drinks requires the public Food 0.6 profile.')
    if unified and (not _multiplayer_preview or _public_inputs is None or publish
                    or _multiplayer_food_world is not None or not _multiplayer_visibility_pins
                    or _multiplayer_huge_engine_frame is None or _multiplayer_disaster_world is None
                    or not _multiplayer_peaceful_ai or not _multiplayer_faction_activity):
        raise old.RuntimeBuildError('A shared World Settings build needs the complete verified game profile.')
    if type(_culture_buildings) is not bool or (
            _culture_buildings and (_public_inputs is None or publish or (_multiplayer_preview and not unified))):
        raise old.RuntimeBuildError('Choose the explicit public single-player Culture Buildings variant.')
    if type(_food06_profile) is not bool or type(city_statistics_guard) is not bool:
        raise old.RuntimeBuildError('Choose an explicit native runtime profile.')
    if _multiplayer_visibility_pins is not None and not _multiplayer_preview:
        raise old.RuntimeBuildError("Select the optional multiplayer visibility build explicitly.")
    if _multiplayer_huge_planning and not _multiplayer_preview:
        raise old.RuntimeBuildError("Offline Huge planning requires the multiplayer preview build.")
    if _multiplayer_stock_ai and not _multiplayer_preview:
        raise old.RuntimeBuildError("Stock multiplayer AI requires the multiplayer preview build.")
    if _multiplayer_populated_cultures and not _multiplayer_preview:
        raise old.RuntimeBuildError("Populated cultures require the multiplayer preview build.")
    if _multiplayer_populated_factions and not _multiplayer_preview:
        raise old.RuntimeBuildError("Populated factions require the multiplayer preview build.")
    if _multiplayer_faction_activity and not (_multiplayer_preview and _multiplayer_populated_factions):
        raise old.RuntimeBuildError("Multiplayer faction frequency requires populated native faction islands.")
    if _multiplayer_huge_engine_frame is not None and not (
            _multiplayer_preview and _multiplayer_huge_planning and _multiplayer_visibility_pins):
        raise old.RuntimeBuildError("Select a separate multiplayer Huge runtime with its exact Frame.")
    if _multiplayer_preview and not unified and (_public_inputs is None or profile != 'world-only' or publish or _food06_profile):
        raise old.RuntimeBuildError('The multiplayer chooser requires its own uninstalled World-only build.')
    if _food06_profile:
        from .food_world_runtime import PROFILE, derive_sources as food06_sources, runtime_hash
        if profile != PROFILE or publish:
            raise old.RuntimeBuildError('Food 0.6 uses its separate candidate build and review route.')
        expected_runtime = runtime_hash(city_statistics_guard, culture_buildings=_culture_buildings, alcohol=_alcohol,
                                        public=_public_inputs is not None)
    elif _food06_asset_source is not None or _food06_asset_root is not None:
        raise old.RuntimeBuildError('Food 0.6 asset inputs belong only to its separate native profile.')
    elif city_statistics_guard:
        raise old.RuntimeBuildError('The city statistics guard belongs only to the Food 0.6 native profile.')
    if not _food06_profile:
        if profile not in PINNED_RUNTIMES:
            raise old.RuntimeBuildError('Choose the stock World-only or Food + World native profile.')
        expected_runtime = (public_runtime_hash(culture_buildings=_culture_buildings)
                            if _public_inputs is not None and not _multiplayer_preview else PINNED_RUNTIMES[profile])
    if os.name != 'nt':
        raise old.RuntimeBuildError('Native compilation requires 64-bit Windows and the reviewed Zig toolchain.')
    repo, game = checked_path(old.ROOT), checked_path(game)
    compiled = old._verified_sources(repo)
    source = repo / old.SOURCE_PREFIX
    # Include metadata required by generation and all public source files. Only
    # our explicit transformations may change staged bytes.
    provenance = json.loads((repo / 'provenance/legacy_import.json').read_bytes())
    original = {}
    for record in provenance['source_files']:
        if not record['path'].startswith(old.SOURCE_PREFIX):
            continue
        name = record['path'].removeprefix(old.SOURCE_PREFIX)
        value = checked_path(source / name).read_bytes()
        if _sha(value) != record['imported_sha256']:
            raise old.RuntimeBuildError('Reviewed staged source changed: ' + name)
        original[name] = value
    generation = generator_id()
    if _public_inputs is None:
        files, proof = (food06_sources(original, game, asset_source=_food06_asset_source,
                                       asset_root=_food06_asset_root,
                                       city_statistics_guard=city_statistics_guard) if _food06_profile
                        else derive_sources(profile, original, game))
        tools = checked_path(tools if tools is not None else repo / '.local/toolchain')
        zig = checked_path(tools / 'ziglang/zig.exe')
    else:
        if (profile != ('food06-world' if _food06_profile else 'world-only') or publish
                or _public_inputs.get('profile', 'world-only') != profile):
            raise old.RuntimeBuildError('Public beta inputs belong only to their exact separate native profile.')
        verified = _public_inputs['verified']
        if _food06_profile:
            files, proof = food06_sources(original, game,
                asset_source=verified['source_data_root'], asset_root=verified['assets_root'],
                activity_inputs=_public_inputs['activity_inputs'], city_statistics_guard=city_statistics_guard,
                alcohol=_alcohol, culture_buildings=_alcohol and _culture_buildings)
        else:
            files, proof = _derive_sources_exact(profile, original, game,
                asset_source=verified['source_data_root'], asset_root=verified['assets_root'],
                activity_inputs=_public_inputs['activity_inputs'])
        proof['public_beta_inputs'] = verified['manifest']
        zig = checked_path(verified['compiler_path'])
        # The public single-player chooser also runs in the unified LAN host.
        # Leave historical and dedicated multiplayer preview builds unchanged.
        if (unified or not _multiplayer_preview) and ROUTE_UNIT in UNITS:
            stage_endless_routes(files)
            if profile == 'world-only' and not _multiplayer_preview:
                stage_terra_minerals(files)
    # Three-drink inputs already include both Culture images when selected.
    # Their native imports and hook sites were verified on those final bytes.
    if _culture_buildings and not _alcohol:
        _culture_visibility(files, proof, game, food_overhaul=_food06_profile)
    if unified:
        from .unified_world import bind_unified_host, runtime_pin
        expected_runtime = runtime_pin(_food06_profile, city_statistics_guard, _culture_buildings,
                                       alcohol=_alcohol, navy=_navy_overhaul)
        bind_unified_host(files, proof, original[old.BLOBS], _unified_host,
                          food=_food06_profile, guard=city_statistics_guard)
    if _navy_overhaul:
        from . import navy_world
        if not unified:
            expected_runtime = navy_world.runtime_pin(_food06_profile, city_statistics_guard, _culture_buildings)
            navy_world.bind_managed_host(files, proof, original[old.BLOBS], _public_inputs['navy_images'],
                                         food=_food06_profile, guard=city_statistics_guard)
        if unified or _food06_profile:
            # Stock public single-player already staged this transform.
            stage_terra_minerals(files)
        navy_world._chart_sources(files)
    # Only current public profiles share the Atlas editor and v8 settings.
    atlas = (ROUTE_UNIT in UNITS and _public_inputs is not None and (not _multiplayer_preview or unified)
             and (not _food06_profile or _alcohol))
    if atlas and not _navy_overhaul and (_food06_profile or unified):
        # These profiles also launch custom solo worlds, without Navy's staging step.
        stage_terra_minerals(files)
    required_exports = REQUIRED_EXPORTS
    if _multiplayer_preview:
        if _multiplayer_food_world is not None:
            from .food_world_runtime import derive_engine_header, derive_engine_plan

            files[old.ENGINE_PLAN] = derive_engine_plan(_multiplayer_food_world, original[old.ENGINE_PLAN])
            files[old.ENGINE_HEADER] = derive_engine_header(original[old.ENGINE_HEADER])
        from .world_settings_multiplayer_native import (
            BUILD_EXPORT, BUILD_STARTS_EXPORT, PREVIEW_EXPORT, PREVIEW_PRESETS_EXPORT, PREVIEW_STARTS_EXPORT,
            CULTURE_CAPACITY_EXPORT, FACTION_FREQUENCY_EXPORT, FACTION_MASK_EXPORT, STOCK_AI_CAPACITY_EXPORT,
            apply_multiplayer_preview,
        )
        apply_multiplayer_preview(files, allow_huge_planning=_multiplayer_huge_planning,
                                  allow_huge_matches=_multiplayer_huge_engine_frame is not None,
                                  allow_stock_ai=_multiplayer_stock_ai,
                                  allow_disasters=_multiplayer_disaster_world is not None,
                                  allow_populated_factions=_multiplayer_populated_factions,
                                  allow_populated_cultures=_multiplayer_populated_cultures,
                                  allow_peaceful_ai=_multiplayer_peaceful_ai,
                                  allow_faction_activity=_multiplayer_faction_activity)
        required_exports = required_exports | {
            BUILD_EXPORT, BUILD_STARTS_EXPORT, PREVIEW_EXPORT, PREVIEW_PRESETS_EXPORT, PREVIEW_STARTS_EXPORT,
        }
        if _multiplayer_stock_ai:
            required_exports |= {STOCK_AI_CAPACITY_EXPORT}
        if _multiplayer_populated_factions:
            required_exports |= {FACTION_MASK_EXPORT}
        if _multiplayer_faction_activity:
            required_exports |= {FACTION_FREQUENCY_EXPORT}
        if _multiplayer_populated_cultures:
            required_exports |= {CULTURE_CAPACITY_EXPORT}
        if _multiplayer_visibility_pins is not None:
            from .world_settings_multiplayer_visibility import (
                DISABLE_VISIBILITY_EXPORT, PEACEFUL_AI_EXPORT, VISIBILITY_ACTIVITY_EXPORTS, VISIBILITY_EXPORT,
                VISIBILITY_RELOAD_EXPORT, VISIBILITY_VIEW_EXPORT,
                apply_multiplayer_visibility,
            )
            apply_multiplayer_visibility(files, peaceful_ai=_multiplayer_peaceful_ai, **_multiplayer_visibility_pins)
            required_exports |= {
                VISIBILITY_EXPORT, DISABLE_VISIBILITY_EXPORT, VISIBILITY_VIEW_EXPORT, VISIBILITY_RELOAD_EXPORT,
                *VISIBILITY_ACTIVITY_EXPORTS,
            }
            if _multiplayer_peaceful_ai:
                required_exports.add(PEACEFUL_AI_EXPORT)
            proof["multiplayer_visibility_module_pins"] = _multiplayer_visibility_pins
        if _multiplayer_disaster_world is not None:
            from .world_settings_multiplayer_disasters import CLEAR_DISASTERS, PREPARE_DISASTERS, apply_multiplayer_disasters

            world = checked_path(_multiplayer_disaster_world).read_bytes()
            proof["multiplayer_disasters"] = apply_multiplayer_disasters(
                files, world, _multiplayer_visibility_pins["world_sha256"],
            )
            required_exports |= {CLEAR_DISASTERS, PREPARE_DISASTERS}
        if _multiplayer_huge_engine_frame is not None:
            from .world_settings_multiplayer_huge import CLEAR_EXPORT, PREPARE_EXPORT, apply_huge_engine, prove_huge_frame

            frame = checked_path(_multiplayer_huge_engine_frame).read_bytes()
            proof["multiplayer_huge_engine"] = prove_huge_frame(
                frame, _multiplayer_visibility_pins["frame_sha256"], files[old.ENGINE_PLAN],
                world=world if _multiplayer_disaster_world is not None else None, alcohol=_alcohol,
            )
            apply_huge_engine(files)
            required_exports |= {CLEAR_EXPORT, PREPARE_EXPORT}
        if unified:
            from .unified_scene import apply_unified_scene
            from .unified_visibility import apply_unified_visibility
            apply_unified_visibility(files)
            apply_unified_scene(files)
            required_exports |= {'WorldSettingsEnterMultiplayerMenu', 'WorldSettingsCreateScene'}
    if atlas:
        from .world_atlas import apply_singleplayer_atlas
        from .world_options_snapshot import LIVING_SETTINGS_SIZE, LIVING_SNAPSHOT_SIZE
        from .world_update2 import apply_update2
        from .world_update3 import apply_update3
        apply_singleplayer_atlas(files)
        apply_update2(files, navy=_navy_overhaul, unified=unified)
        apply_update3(files, food=_food06_profile, navy=_navy_overhaul, unified=unified)
        if unified:
            from .unified_visibility import apply_unified_atlas_sight
            apply_unified_atlas_sight(files)
        from .world_update4 import apply_update4
        apply_update4(files, food=_food06_profile, navy=_navy_overhaul, unified=unified)
        if unified:
            required_exports.add('WorldSettingsLivingMatch')
    compiler_options = ({'creationflags':subprocess.CREATE_NO_WINDOW}
                        if _public_inputs is not None and os.name == 'nt' else {})
    version = subprocess.check_output([str(zig), 'version'], text=True, **compiler_options).strip()
    if version != '0.16.0':
        raise old.RuntimeBuildError('This native build requires the reviewed Zig 0.16.0 toolchain.')
    if _public_inputs is None:
        builds = checked_path(repo / '.local/builds', exists=False)
        builds.mkdir(parents=True, exist_ok=True)
        output = checked_path(output if output is not None else builds / ('options-' + profile + '-' + uuid.uuid4().hex), exists=False)
        if output == builds or not output.is_relative_to(builds) or output.exists() or output.is_relative_to(game):
            raise old.RuntimeBuildError('Choose a new build folder beneath ignored .local/builds.')
    else:
        output = checked_path(output, exists=False)
        protected = (repo, game, verified['source_game'], verified['root'])
        if output.exists() or any(output == p or output in p.parents for p in protected) or any(
                output.is_relative_to(p) for p in protected if p != repo):
            raise old.RuntimeBuildError('Choose a new independent public beta build folder.')
    stage = output / 'package'
    stage.mkdir(parents=True)
    for name, data in files.items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    closure = {name: _sha(value) for name, value in files.items() if name in UNITS
               or name.startswith(PRIVATE) and name.endswith(('.h', '.inc'))
               or name in (old.BLOBS, old.AI_LOADER, old.ENGINE_HEADER,
                           'developer/source/engine_resume/ai_loader/visibility_hooks.inc',
                           'developer/source/engine_resume/ai_loader/visibility_multiplayer_install.inc',
                           'developer/source/engine_resume/ai_loader/huge_multiplayer_install.inc',
                           'developer/source/engine_resume/ai_loader/disaster_hooks.inc',
                           'developer/source/engine_resume/ai_loader/visibility_native_pins.h')
               or name.startswith('developer/source/') and name.endswith(('.c', '.h', '.inc'))
               and name in {n.removeprefix(old.SOURCE_PREFIX) for n in compiled}}
    report = dict(schema_version=1, version=VERSION, profile=profile, generator_id=generation,
                  created_at=datetime.now(timezone.utc).isoformat(), settings_size=LIVING_SETTINGS_SIZE if atlas else SETTINGS_SIZE,
                  preview_snapshot_size=LIVING_SNAPSHOT_SIZE if atlas else PREVIEW_SIZE, engine_plan_sha256=_sha(files[old.ENGINE_PLAN]),
                  native_preimage_proof=proof, imported_compiled_source_sha256=compiled,
                  staged_compiled_source_sha256=closure,
                  transformations=[dict(path=n, before_sha256=_sha(original[n]) if n in original else None,
                                        after_sha256=_sha(value))
                                   for n, value in files.items() if original.get(n) != value],
                  toolchain_version=version, game_executed=False, installed=False,
                  game_files_modified=False, output_root=str(output))
    if _multiplayer_preview:
        report['runtime_variant'] = 'world-settings-unified' if unified else 'world-settings-multiplayer-preview'
    if _navy_overhaul:
        report['navy_overhaul'] = True
    if _multiplayer_huge_planning:
        report['multiplayer_huge_planning'] = True
    (output / 'SOURCE_PROOF.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    working = stage / 'developer/source/runtime_dev3'
    runtime = working / 'AnnoWorldSettings.dll'
    command = [str(zig), 'cc', '-target', 'x86_64-windows-gnu', '-shared', '-O2', '-Wall', '-Wextra', '-Werror',
               *(['-DWS_UNIFIED_WORLD'] if unified else []),
               '-I', str(working), '-o', str(runtime), *[str(stage / name) for name in UNITS],
               '-lbcrypt', '-luser32', '-lgdi32', '-lkernel32']
    if _public_inputs is None:
        # Keep the historical development build and its on-disk compiler evidence.
        build = output / 'compiler'
        build.mkdir()
        environment = os.environ.copy()
        for key, child in (('ZIG_GLOBAL_CACHE_DIR', 'global'), ('ZIG_LOCAL_CACHE_DIR', 'local'),
                           ('TEMP', 'tmp'), ('TMP', 'tmp')):
            directory = build / child
            directory.mkdir(exist_ok=True)
            environment[key] = str(directory)
        result = subprocess.run(command, cwd=working, env=environment, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
    else:
        result = compile_dll(command, cwd=working, label='World options', **compiler_options)
        if result.returncode:
            # The unified installer removes its staging directory on exit.
            raise old.RuntimeBuildError(compilation_error('World options', result.stdout, result.returncode))
    (output / 'build.log').write_text(result.stdout, encoding='utf-8')
    if result.returncode:
        raise old.RuntimeBuildError('World options compilation failed; staged sources and build.log were retained: ' + str(output))
    if any(_sha((stage / name).read_bytes()) != value for name, value in closure.items()):
        raise old.RuntimeBuildError('A staged native input changed during compilation.')
    if old._verified_sources(repo) != compiled or generator_id() != generation:
        raise old.RuntimeBuildError('Historical native inputs changed during compilation.')
    normalized, metadata = old.normalize_pe_metadata(runtime.read_bytes())
    runtime.write_bytes(normalized)
    module = importlib.util.spec_from_file_location('_options_exports', repo / 'legacy/world_settings/activation/pe_exports.py')
    parser = importlib.util.module_from_spec(module)
    module.loader.exec_module(parser)
    exports = parser.exports(normalized, required_exports)
    report.update(built=True, runtime_path=str(runtime), runtime_sha256=_sha(normalized),
                  normalized_metadata=metadata, exports=exports,
                  matches_reviewed_runtime=_sha(normalized) == expected_runtime)
    (output / 'BUILD_RESULT.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if publish:
        if not report['matches_reviewed_runtime'] or generation != PINNED_GENERATOR:
            raise old.RuntimeBuildError('Candidate differs from its reviewed runtime pin; no profile was published.')
        profiles = checked_path(repo / '.local/runtime-profiles', exists=False)
        profiles.mkdir(parents=True, exist_ok=True)
        target = profiles / ('options-' + profile + '-' + report['runtime_sha256'][:16])
        if target.exists():
            raise old.RuntimeBuildError('Runtime profile exists; it was preserved.')
        candidates, candidate_proof = derive_activity_ai_inputs(profile, game)
        if (candidate_proof != report['native_preimage_proof']['faction_activity_ai'] or
                {name: _sha(data) for name, data in candidates.items()} !=
                report['native_preimage_proof']['faction_activity_ai_sha256']):
            raise old.RuntimeBuildError('The private AI derivation changed after compilation.')
        target.mkdir()
        (target / 'AnnoWorldSettings.dll').write_bytes(normalized)
        (target / 'runtime_engine_edits.json').write_bytes(files[old.ENGINE_PLAN])
        private = target / 'WorldSettingsAI'
        private.mkdir()
        for name, data in candidates.items():
            (private / name).write_bytes(data)
        report['profile_root'] = str(target)
        (target / 'runtime-profile.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report
