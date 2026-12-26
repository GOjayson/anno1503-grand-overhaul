"""World Settings on a verified Navy host, managed or standalone.

Build a new copy only. Neither parent profile is a source of mutable files:
Navy owns the verified host, and World Settings gets an independent runtime
built for that host. No registration, launch or live activation occurs here.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

from . import beta_inputs, navy, world_options_build as options, world_runtime_build as base
from .compiler import compile_dll
from .filesystem import checked_path, file_sha, read_copy_marker, safe_child, update_copy_marker
from .food_household import _compiler
from .frozen_runner import source_directory
from .world_native import WORLD_ONLY_AI_SHA256, derive_public_ai_candidate
from .world_options import PRIVATE, generator_id, replace
from .world_mineral_visibility import stage_terra_minerals
from .world_options_factions import PROFILE_INPUT_SHA256, derive_faction_ai
from .world_options_rotation import verify_rotation_native_image
from .world_options_visibility_hooks import verify_visibility_preimages

PACKAGE = '.navy-world'
DEFAULT = navy.DEFAULT.with_name('Navy + World Settings ' + navy.VERSION)
RUNTIME = 'native/AnnoWorldSettings.dll'
PLAN = base.ENGINE_PLAN
SPEC = 'world_patch.json'
RUNTIME_SHA256 = '7156a4bd9840361580b92da74fc2c778206058ce72bd22e40d441f2a8c3f3125'
PINS = 'developer/source/engine_resume/ai_loader/visibility_native_pins.h'
OBSERVER = source_directory() / 'native/navy_world/observer.inc'

# Rows are keyed by (LAN menu, Food, city statistics guard). Each pair
# selects Culture Buildings off, then on. No older Food variants apply.
_MANAGED_RUNTIME = {
    (False, False, False): (
        RUNTIME_SHA256,
        '27e2c768ac7257e57acf5013d9fdfdcaf036799e8f56f97a57d379e28880f2d8',
    ),
    (False, True, False): (
        '48f60d24b38cb533ae5d858eacb5f9305f671f3c30a63adbccad75c1ae0fd493',
        '5fec73dfc3b8f0074a0733e5d5969170ed304699f2bcc872e195660c67cca46b',
    ),
    (False, True, True): (
        'ba8c827c6b65e36fb4a73e378fcb72935ef8c67fb8ae361e4264c46e6c00fc07',
        'd1b5365c8ac6100141e4574b82b95d73ea82de278cd95a39bd495cc927f495dc',
    ),
    (True, False, False): (
        '7a31ebc8bcbe891bba3a7c87374f788b05b8e55d0ee5feb90af1cc5cbee4f4ba',
        '89c00ace2606756ee5a07951e99edbb622e5a702ce3bbf6ebef56714f78263fb',
    ),
    (True, True, False): (
        '912dcd3ada306666e847395a0c0178fa48714b5fd269b9ab7d498421324c74c3',
        'a2a3cf1a0f24b9574e92abbb87f400821c4846333ee4a0fd776ab631d9f77007',
    ),
    (True, True, True): (
        '8b8f54b4a1bcb47f20052aee319ab7a91a023659fd773010eaf85c9729b67e42',
        'e944d666d37c3b5db84586b94884c2407f0b7fc26da558f190c538d39469621b',
    ),
}


def runtime_pin(food, guard, culture, *, multiplayer=False):
    if not all(type(value) is bool for value in (food, guard, culture, multiplayer)):
        raise base.RuntimeBuildError('Navy needs an explicit World Settings profile.')
    return _MANAGED_RUNTIME[multiplayer, food, food and guard][culture]


def _host():
    return {**base.STOCK_SHA256, 'AnnoDisplay.dll': options.DISPLAY_SHA256,
            **{name: navy.EXPECTED[name] for name in navy.IMPORTS}}


def _original_sources():
    base._verified_sources(navy.ROOT)
    if generator_id() != options.PINNED_GENERATOR:
        raise ValueError('The reviewed World Settings generator changed.')
    original = {}
    for entry in json.loads((navy.ROOT / 'provenance/legacy_import.json').read_bytes())['source_files']:
        path = entry['path']
        if path.startswith(base.SOURCE_PREFIX):
            data = safe_child(navy.ROOT, path, exists=True).read_bytes()
            if base._sha(data) != entry['imported_sha256']:
                raise ValueError('Changed World Settings source: ' + path)
            original[path.removeprefix(base.SOURCE_PREFIX)] = data
    return original


def _chart_sources(files):
    """Keep live sight, settlement memory and charting on one per-observer radius."""
    context = PRIVATE + 'start_visibility_runtime.inc'
    vision = PRIVATE + 'start_visibility_vision.inc'
    chart = PRIVATE + 'start_visibility_chart.inc'
    header = PRIVATE + 'start_visibility_chart.h'
    refresh = PRIVATE + 'start_visibility_map_refresh.inc'
    # Both minimap and scene memos copy and compare the entire source. Include
    # the radius so a stationary transfer or skill change invalidates both.
    files[context] = replace(files[context], b'WSVisibilityVisionSource {float left,top,right,bottom;',
        b'WSVisibilityVisionSource {float left,top,right,bottom,radius;', 'observer radius')
    files[PRIVATE + 'navy_observer.inc'] = checked_path(OBSERVER).read_bytes()
    files[vision] = replace(files[vision], b'#include "start_visibility_actor_layouts.h"',
        b'#include "start_visibility_actor_layouts.h"\n#include "navy_observer.inc"', 'Navy observer')
    data = replace(files[vision], b'WSVisibilityVisionSource source={0};',
        b'WSVisibilityVisionSource source={.radius=WS_VISIBILITY_SIGHT_RADIUS};', 'ordinary observer')
    position = b'source.right=source.left;source.bottom=source.top;have=1;'
    data = replace(data, position, position + b'\n   if(c->view.map==0)source.radius=wsNavyChartRadius(object);',
                   'ship-only Terra Incognita scouting bonus')
    data = replace(data, b's->top=s->bottom=z;', b's->top=s->bottom=z;s->radius=WS_VISIBILITY_SIGHT_RADIUS;',
                   'land observer')
    files[vision] = replace(data, b'WS_VISIBILITY_SIGHT_RADIUS*WS_VISIBILITY_SIGHT_RADIUS',
                            b's->radius*s->radius', 'foreign actor sight')
    files[refresh] = replace(files[refresh], b'WS_VISIBILITY_SIGHT_RADIUS', b's->radius',
                             'old and new minimap bounds', 4)
    signature = b'wsChartCoreMark(WSChartCore*c,float left,float top,float right,float bottom)'
    data = replace(files[header], signature, signature[:-1] + b',float radius)', 'chart range argument')
    data = replace(data, b'48.0f', b'radius', 'chart candidate bounds', 4)
    files[header] = replace(data, b'2304.0f', b'(radius*radius)', 'chart disk clipping')
    # Both the minimap read and the normal scene draw mark the same chart.
    call = b'wsChartCoreMark(&marked,c->vision[n].left,c->vision[n].top,c->vision[n].right,c->vision[n].bottom)'
    data = replace(files[chart], call, call[:-1] + b',c->vision[n].radius)', 'mark per-ship chart cells', 2)
    data = replace(data, b'if(dx*dx+dz*dz<=2304.0f)', b'if(dx*dx+dz*dz<=s->radius*s->radius)',
                   'settlement sight')
    bounds = b'(s->left-48),z0=(int32_t)(s->top-48),x1=(int32_t)(s->right+48),z1=(int32_t)(s->bottom+48)'
    files[chart] = replace(data, bounds, bounds.replace(b'48', b's->radius'), 'settlement scan bounds')


def _world_blob(data, previous, current):
    for name, count in (('AnnoWelt.dll', 2), ('AnnoScene.dll', 1)):
        data = replace(data, base._c_digest(previous[name]), base._c_digest(current[name]),
                       'Navy host ' + name, count)
    return data


def _scene_imports(proof):
    # Navy moves View's table of import descriptors. World locates it from
    # the PE header, but all individual thunks, slots and targets must match.
    return [{k: v for k, v in row.items() if k != 'import_descriptor_rva'}
            for row in proof['import_dispatch_preimages']]


def _verify_host(stock, temp, original, files, proof):
    # Prove the same engine, visibility and disaster sites against the final
    # transformed host. The original 173 edits are intentionally unchanged.
    host = _host()
    images = {}
    temp.mkdir()
    for name, digest in host.items():
        data = safe_child(stock, name, exists=True).read_bytes()
        if name in navy.IMPORTS:
            data = navy.transform(name, data)
        if base._sha(data) != digest:
            raise ValueError('Unexpected host image for Navy + World Settings: ' + name)
        images[name] = data
        (temp / name).write_bytes(data)
    if base._sha(files[PLAN]) != base.WORLD_ONLY_ENGINE_PLAN_SHA256:
        raise ValueError('The World engine instruction plan differs.')
    stock_blob = base.transform_sources(original[base.BLOBS], original[base.AI_LOADER],
                                        original[base.WORLD_SETTINGS], WORLD_ONLY_AI_SHA256)[base.BLOBS]
    _bind_host(temp, images, host, stock_blob, files, proof)


def _bind_host(temp, images, host, original_blob, files, proof, *, food=False, guard=False):
    prior = proof['visibility_runtime_module_pins']
    blob = _world_blob(original_blob, prior, host)
    proof['navy_host'] = base.verify_native_preimages(temp, blob, files[PLAN], expected_hashes=host)
    world = images['AnnoWelt.dll']
    proof['visibility_dispatch'] = verify_visibility_preimages(world, host['AnnoWelt.dll'])
    imports = options.verify_import_visibility_preimages(images, host)
    if _scene_imports(imports) != _scene_imports(proof['visibility_import_dispatch']):
        raise ValueError('Navy changed the World Settings scene import.')
    proof['visibility_import_dispatch'] = imports
    proof['strict_visibility_calls'] = options.verify_visibility_call_preimages(images, host)
    proof['disasters'] = options.verify_disaster_preimages(images, host)
    files[base.BLOBS] = _world_blob(files[base.BLOBS], prior, host)
    pins = files[PINS]
    for name in navy.IMPORTS:
        pins = replace(pins, base._c_digest(prior[name]), base._c_digest(host[name]), name + ' visibility pin')
    files[PINS] = pins
    proof['visibility_runtime_module_pins'] = {name: host[name] for name in prior}
    bind_visibility(files, proof, images, blob, multiplayer=False, food=food, guard=guard)


def bind_visibility(files, proof, images, header, *, multiplayer, food, guard):
    """Recheck the final World image and pin its captain callback provider."""
    host = proof['visibility_runtime_module_pins']
    proof['island_rotation_native'] = verify_rotation_native_image(images['AnnoWelt.dll'], host['AnnoWelt.dll'])
    if food:
        from .food_world_runtime import _coexistence_proof
        proof['food06_coexistence'] = _coexistence_proof(
            images, header, files[PLAN], city_statistics_guard=guard, alcohol=True)
    digest = navy.managed_pin(multiplayer)
    line = b' {L"NavyOverhaul.dll",{' + base._c_digest(digest) + b'}},\n};'
    files[PINS] = replace(files[PINS], b'\n};', b'\n' + line, 'Navy runtime pin')
    host[navy.LIBRARY] = digest


def bind_managed_host(files, proof, original_blob, projected, *, food, guard):
    """Recheck the engine transaction on the final, post-Navy SP images."""
    from . import navy_layers
    from .food_world_runtime import engine_plan_hash

    prior = proof['visibility_runtime_module_pins']
    if any(base._sha(projected[name]) != digest for name, digest in prior.items()):
        raise base.RuntimeBuildError('The Navy overlay does not match the World Settings host.')
    engine_pin = engine_plan_hash(guard, alcohol=True) if food else base.WORLD_ONLY_ENGINE_PLAN_SHA256
    if base._sha(files[PLAN]) != engine_pin:
        raise base.RuntimeBuildError('The managed Navy engine plan differs.')
    # The frozen preimage proof uses the pre-generator blob header. Rebind
    # its Food 0.5 addresses to the already verified managed profile.
    for name, count in (('AnnoFrame.dll', 5), ('AnnoWelt.dll', 2)):
        original_blob = replace(original_blob, base._c_digest(base.FOOD_SHA256[name]),
                                base._c_digest(prior[name]), name + ' base identity', count)
    images = {name: projected[name] for name in prior}
    host = dict(prior)
    for name in navy.IMPORTS:
        images[name] = navy_layers.compose(name, projected[name])
        host[name] = navy_layers.output_pin(name, prior[name])[0]
    with tempfile.TemporaryDirectory(prefix='anno-navy-verify-') as name:
        temp = checked_path(Path(name))
        _write(temp, images)
        _bind_host(temp, images, host, original_blob, files, proof, food=food, guard=guard)


def managed_payload(source, projected, compiler, scratch, features):
    """Return one journal-ready World Settings layer for the managed SP copy."""
    from .food_world_public import _private_ai
    from .food_world_runtime import PROFILE
    from .navy_install import projected_host
    from .unified_world import WORLD_RUNTIME, ENGINE_PLAN, _stage_host

    if (features['navy_overhaul'] is not True or features['world_settings'] is not True
            or features['lan_multiplayer'] is not False or generator_id() != options.PINNED_GENERATOR):
        raise base.RuntimeBuildError('Expected the current single-player Navy and World Settings profile.')
    food, culture = features['food_overhaul'], features['culture_buildings']
    guard = food and features['bug_fixes']
    if navy._hashes(projected) != projected_host(features):
        raise base.RuntimeBuildError('The original Navy World Settings profile does not match the selected features.')
    inputs = scratch / 'world-inputs'
    beta_inputs.prepare_beta_inputs(source, inputs, compiler_path=compiler)
    public = options._public_runtime_inputs(inputs)
    public['navy_images'] = projected
    verified = public['verified']
    game = verified['native_host_root']
    if food:
        stock = verified['stock_native_bytes']
        game = _stage_host(scratch / 'food-host', {**projected, 'Anno1503.exe': stock['Anno1503.exe']})
        public.update(profile=PROFILE, activity_inputs=_private_ai(stock))
    output = scratch / 'world-compiler'
    result = options._build_options_runtime(
        public.get('profile', 'world-only'), game, output=output, _public_inputs=public,
        _food06_profile=food, city_statistics_guard=guard, _culture_buildings=culture,
        _alcohol=food, _navy_overhaul=True)
    runtime = checked_path(output / 'package/developer/source/runtime_dev3/AnnoWorldSettings.dll').read_bytes()
    engine = checked_path(output / 'package' / PLAN).read_bytes()
    if (not result['matches_reviewed_runtime'] or not result['navy_overhaul']
            or base._sha(runtime) != runtime_pin(food, guard, culture)
            or base._sha(engine) != result['engine_plan_sha256']):
        raise base.RuntimeBuildError('The managed Navy World Settings compilation outputs changed.')
    payload = {WORLD_RUNTIME: runtime, ENGINE_PLAN: engine}
    for name, relative in verified['manifest']['introduced_files'].items():
        data = safe_child(inputs, relative, exists=True).read_bytes()
        if base._sha(data) != verified['manifest']['data_payloads'][relative]:
            raise base.RuntimeBuildError('Navy World Settings island input changed: ' + name)
        payload[name] = data
    for name, data in public['activity_inputs'][0].items():
        payload['WorldSettingsAI/' + name] = data
    return payload


def _payloads(stock):
    assets, _ = beta_inputs.derive_beta_assets(stock)
    ai, proofs = {}, {}
    for name, digest in beta_inputs._CURRENT_AI.items():
        raw = safe_child(stock, name, exists=True).read_bytes()
        prior = derive_public_ai_candidate(name, raw)
        ai[name], proofs[name] = derive_faction_ai(name, prior, PROFILE_INPUT_SHA256['world-only'][name])
        if base._sha(ai[name]) != digest:
            raise ValueError('Unexpected World Settings private AI: ' + name)
    return assets, ai, proofs


def _write(root, files):
    for name, data in files.items():
        path = safe_child(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with safe_child(root, name).open('xb') as stream:
            stream.write(data)


def _exports(data, required):
    from .food_launch import _imported_source
    parser = 'legacy/world_settings/activation/pe_exports.py'
    reader = {}
    exec(compile(_imported_source(parser), parser, 'exec'), reader)
    reader['exports'](data, required)


def _candidate(stock, compiler=navy.COMPILER):
    """Build in a private temporary directory. Never install an unpinned candidate."""
    stock = checked_path(stock)
    zig, flags = _compiler(compiler)
    original = _original_sources()
    assets, ai, proofs = _payloads(stock)
    with tempfile.TemporaryDirectory(prefix='nw-') as name:
        work = checked_path(Path(name))
        _write(work, assets)
        files, proof = options._derive_sources_exact('world-only', original, stock,
            asset_root=work / 'assets', activity_inputs=(ai, proofs))
        options.stage_endless_routes(files)
        _verify_host(stock, work / 'host', original, files, proof)
        stage_terra_minerals(files)
        _chart_sources(files)
        from .world_atlas import apply_singleplayer_atlas
        apply_singleplayer_atlas(files)
        # Keep command-line unit order and normalization identical to the
        # reviewed World builder, while staging only compilation inputs.
        sources = {n: v for n, v in files.items() if n.startswith('developer/source/')
                   and n.endswith(('.c', '.h', '.inc'))}
        _write(work, sources)
        cwd = work / 'developer/source/runtime_dev3'
        dll = cwd / 'AnnoWorldSettings.dll'
        command = [str(zig), 'cc', '-target', 'x86_64-windows-gnu', '-shared', '-O2', '-g0',
                   '-Wall', '-Wextra', '-Werror', '-I', str(cwd), '-o', str(dll),
                   *[str(work / unit) for unit in options.UNITS],
                   '-lbcrypt', '-luser32', '-lgdi32', '-lkernel32']
        run = compile_dll(command, cwd=cwd, label='Navy + World Settings', timeout=240, **flags)
        if run.returncode:
            raise ValueError(run.stdout)
        if any(safe_child(work, n, exists=True).read_bytes() != v for n, v in sources.items()):
            raise ValueError('The staged Navy + World Settings sources changed during compilation.')
        runtime, _ = base.normalize_pe_metadata(dll.read_bytes())
        _exports(runtime, options.REQUIRED_EXPORTS)
        if _original_sources() != original:
            raise ValueError('World Settings inputs changed during compilation.')
        return runtime, files[PLAN], assets, ai


def _native():
    return {name: digest for name, digest in (_host() | navy.EXPECTED).items() if name != 'Anno1503.exe'}


def _private():
    return {'WorldSettingsAI/' + name: digest for name, digest in beta_inputs._CURRENT_AI.items()}


def _specification(assets):
    spec = dict(profile='navy-world-singleplayer', navy_version=navy.VERSION,
                world_settings=options.VERSION, generator_id=options.PINNED_GENERATOR,
                exe_sha256=base.STOCK_SHA256['Anno1503.exe'], native_sha256=_native(),
                runtime_sha256=RUNTIME_SHA256, private_native_sha256=_private(),
                islands=navy._hashes(assets), expanded_engine_patch_count=173,
                expanded_engine_plan_sha256=base.WORLD_ONLY_ENGINE_PLAN_SHA256)
    return (json.dumps(spec, sort_keys=True, indent=2) + '\n').encode()


def build(stock, destination, compiler=navy.COMPILER, *, ingame_help=False):
    """Only a successful pinned, offline compile may create a fresh game clone."""
    stock = checked_path(stock)
    if os.path.lexists(destination):
        raise ValueError('Choose a new folder for the Navy + World Settings copy.')
    runtime, plan, assets, ai = _candidate(stock, compiler)
    if base._sha(runtime) != RUNTIME_SHA256:
        raise ValueError('Unreviewed Navy + World Settings runtime: ' + base._sha(runtime))
    folder = navy.build(stock, destination, compiler)
    try:
        update_copy_marker(folder, phase='copying', navy_world=navy.VERSION)
        for name in (PACKAGE, 'WorldSettingsAI', 'WorldSettingsIslands', 'AnnoWorldSettings.dll'):
            if os.path.lexists(safe_child(folder, name)):
                raise ValueError('Unexpected World Settings files in the new clone: ' + name)
        files = {PACKAGE + '/' + RUNTIME: runtime, PACKAGE + '/' + PLAN: plan,
                 PACKAGE + '/' + SPEC: _specification(assets)}
        files.update({'WorldSettingsAI/' + name: data for name, data in ai.items()})
        files.update({name.removeprefix('assets/'): data for name, data in assets.items()})
        _write(folder, files)
        if ingame_help:
            navy._stage_help(folder)
        update_copy_marker(folder, phase='installed')
        return verify(folder)
    except BaseException:
        update_copy_marker(folder, phase='failed')
        raise


def verify_activation(folder):
    """Rebuild the expected inventory rather than trusting the clone's record."""
    folder = checked_path(folder)
    if read_copy_marker(folder).get('navy_world') != navy.VERSION:
        raise ValueError('Select the separate Navy + World Settings development copy.')
    navy.verify(folder)
    if os.path.lexists(safe_child(folder, 'AnnoWorldSettings.dll')):
        raise ValueError('The selected copy contains a second World Settings runtime.')
    assets, _ = beta_inputs.derive_beta_assets(folder)
    spec = _specification(assets)
    pins = {**_host(), **navy.EXPECTED, **_private(),
            PACKAGE + '/' + RUNTIME: RUNTIME_SHA256,
            PACKAGE + '/' + PLAN: base.WORLD_ONLY_ENGINE_PLAN_SHA256,
            PACKAGE + '/' + SPEC: base._sha(spec)}
    pins.update({name.removeprefix('assets/'): base._sha(data) for name, data in assets.items()})
    for name, digest in pins.items():
        path = safe_child(folder, name, exists=True)
        if path.stat().st_nlink != 1 or file_sha(path) != digest:
            raise ValueError('Navy + World Settings input differs: ' + name)
    _exports((folder / PACKAGE / RUNTIME).read_bytes(), options.REQUIRED_EXPORTS)
    return dict(source=folder, copy=folder, exe_sha256=pins['Anno1503.exe'],
                native_sha256=_native(), runtime_sha256=RUNTIME_SHA256,
                private_native_sha256=_private(), spec_sha256=base._sha(spec))


def verify(folder):
    return verify_activation(folder)['copy']
