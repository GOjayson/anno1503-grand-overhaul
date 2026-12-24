"""Single-player Navy + World Settings development profile.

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
RUNTIME_SHA256 = 'c81c5de09aa2becf5e5412fcbbc600aabc759acd0bb81a0782f900518390a099'
PINS = 'developer/source/engine_resume/ai_loader/visibility_native_pins.h'
OBSERVER = Path(__file__).parent / 'native/navy_world/observer.inc'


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


def _world_blob(data):
    for name, count in (('AnnoWelt.dll', 2), ('AnnoScene.dll', 1)):
        data = replace(data, base._c_digest(base.STOCK_SHA256[name]), base._c_digest(navy.EXPECTED[name]),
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
    base.verify_native_preimages(temp, _world_blob(stock_blob), files[PLAN], expected_hashes=host)
    world = images['AnnoWelt.dll']
    verify_visibility_preimages(world, host['AnnoWelt.dll'])
    verify_rotation_native_image(world, host['AnnoWelt.dll'])
    imports = options.verify_import_visibility_preimages(images, host)
    if _scene_imports(imports) != _scene_imports(proof['visibility_import_dispatch']):
        raise ValueError('Navy changed the World Settings scene import.')
    options.verify_visibility_call_preimages(images, host)
    options.verify_disaster_preimages(images, host)
    files[base.BLOBS] = _world_blob(files[base.BLOBS])
    pins = files[PINS]
    for name in navy.IMPORTS:
        prior = proof['visibility_runtime_module_pins'][name]
        pins = replace(pins, base._c_digest(prior), base._c_digest(host[name]), name + ' visibility pin')
    # The borrowed chart callback must also belong to the exact Navy build.
    line = b' {L"NavyOverhaul.dll",{' + base._c_digest(navy.EXPECTED[navy.LIBRARY]) + b'}},\n};'
    files[PINS] = replace(pins, b'\n};', b'\n' + line, 'Navy runtime pin')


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
