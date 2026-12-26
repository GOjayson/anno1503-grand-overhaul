"""Build, verify and start a separate, optional Navy Overhaul development copy."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile

from . import navy_atlas
from .compiler import compile_dll
from .filesystem import (COPY_MARKER, atomic_json, checked_path, clone_game, file_sha, read_copy_marker,
                         safe_child, update_copy_marker)
from .food_household import _compiler
from .frozen_runner import source_directory
from .navy_native import IMPORTS, LIBRARY, transform
from .world_runtime_build import STOCK_SHA256, normalize_pe_metadata

ROOT = Path(__file__).resolve().parents[2]
SOURCES = source_directory() / 'native' / 'navy'
VERSION = '0.2.0-dev.12'
DEFAULT = ROOT / '.local' / 'game-copies' / ('Navy Overhaul ' + VERSION + ' Academy')
COMPILER = ROOT / '.local' / 'toolchain' / 'ziglang' / 'zig.exe'
HEADER = '7a188648d446bf2794663d6c70cb8a75908aef8b39ef046666f080d974808437'
RECORD = '.navy-overhaul.json'


def _exports(data, *, multiplayer=False):
    parser = ROOT / 'legacy/world_settings/activation/pe_exports.py'
    module = importlib.util.spec_from_file_location('_navy_pe_exports', parser)
    reader = importlib.util.module_from_spec(module)
    module.loader.exec_module(reader)
    names = {name for items in IMPORTS.values() for name in items}
    names.add('navy_chart_radius')
    if multiplayer:
        names.update(('navy_begin_session', 'navy_replay_order'))
    if set(reader.exports(data, names)) != names:
        raise ValueError('The Navy module exports an unexpected interface.')


def compile_navy(compiler=COMPILER, *, multiplayer=False):
    zig, options = _compiler(compiler)
    with tempfile.TemporaryDirectory(prefix='anno-navy-') as name:
        work = Path(name)
        out = work / LIBRARY
        units = ['captains.c', 'combat.c', 'panel.c', 'save.c', 'merchant.c', 'tree.c', 'watch.c',
                 'holds.c', 'quarters.c']
        cmd = [str(zig), 'cc', '-target', 'x86_64-windows-gnu', '-std=c11', '-O2',
               '-g0', '-Wall', '-Wextra', '-Werror', '-shared',
               *(['-DANNO_NAVY_OVERHAUL'] if multiplayer else []),
               *(str(SOURCES / item) for item in units), '-luser32', '-lgdi32', '-o', str(out)]
        run = compile_dll(cmd, cwd=work, label='Navy Overhaul', timeout=240, **options)
        if run.returncode:
            raise ValueError(run.stdout)
        data, _ = normalize_pe_metadata(out.read_bytes())
        _exports(data, multiplayer=multiplayer)
        return data


def _check(folder, hashes):
    for name, digest in hashes.items():
        if file_sha(safe_child(folder, name, exists=True)) != digest:
            raise ValueError(f'Unexpected Navy input or output for {name}.')


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _hashes(images):
    return {name: _digest(data) for name, data in images.items()}


def outputs(stock, compiler=COMPILER):
    _check(stock, {**STOCK_SHA256, 'FigurenHeader.dat': HEADER})
    if os.path.lexists(stock / LIBRARY):
        raise ValueError('The stock input already contains a Navy module.')
    return {**{name: transform(name, (stock / name).read_bytes()) for name in IMPORTS},
            LIBRARY: compile_navy(compiler)}


BASELINE = ROOT / 'legacy' / 'food_overhaul'
ASSETS = {
    'FigurenHeader.dat': HEADER,
    'Figuren.dat': 'c69116f6535ab90c308b83d31efa9e60123d87672405006c817c0b31378765e7',
    'Figuren.addon': '5f4ad6580248aeead7156da9189157eb6fd6a939ffad312ec4f6865ac6aad525',
    'Data/FensterAddOn.dat': 'db748849647069c3ace6c1ad56a371c38d23b926aebaf5c6e3829c274d361426',
}
# These fingerprints bind the independent development build.
EXPECTED = {
    'View.dll': '5fa3a5d883a417f90cf7ceb5ee1f74c4a814c65937071ba28667803ea497ab93',
    'AnnoWelt.dll': 'bae553a902b07c048361d8eb12241058653585fd9fe167c7d59b5608343badfa',
    'AnnoScene.dll': '14e8aa3d0e6416650f199818a1a1c81a3c82dce096455d3efeded1616284605f',
    LIBRARY: '3a1e70975fd8803834f8f482a1b5d56b261e70795a589834a3b6a58cedbec02f',
}


def managed_pin(multiplayer: bool) -> str:
    """Keep the LAN-aware captain library separate from the solo build."""
    return ('a0a5604a354ccf27c89a9d79a569e1f77de2bd12270a84d4a006144e6f07a721'
            if multiplayer else EXPECTED[LIBRARY])


def _backup(folder, name):
    return safe_child(folder, '.navy-original/' + name, exists=True)


def _source_inputs(source):
    from .food_launch import verified_ubisoft_native
    from .vanilla import _spec

    source = checked_path(source)
    if os.path.lexists(source / COPY_MARKER) or os.path.lexists(source / LIBRARY):
        raise ValueError('Navy must be cloned directly from the original Ubisoft game.')
    _check(source, {'Anno1503.exe': STOCK_SHA256['Anno1503.exe']})
    return verified_ubisoft_native(source, _spec(BASELINE))[1]


def build(stock, destination, compiler=COMPILER, *, ingame_help=False):
    """Only prepare a never-before-used directory. A failed stage cannot launch."""
    from .vanilla import verify_vanilla

    stock = checked_path(stock)
    if os.path.lexists(destination):
        raise ValueError('Choose a new folder for the Navy development build.')
    _check(stock, ASSETS)
    verify_vanilla(stock, BASELINE)
    images = outputs(stock, compiler)
    actual = _hashes(images)
    if actual != EXPECTED:
        raise ValueError(f'Unreviewed Navy build output. Check compiler and sources. {actual}')
    # A recovered reference copy supplies the verified patch inputs only.
    # The fresh clone must retain the real Ubisoft game as its direct parent.
    source = (checked_path(Path(read_copy_marker(stock)['source_root']))
              if os.path.lexists(stock / COPY_MARKER) else stock)
    _source_inputs(source)
    clone_game(source, destination, repo=ROOT)
    return _install_clone(checked_path(destination), source, images, ingame_help=ingame_help)


def _install_clone(folder, source, images, *, ingame_help=False):
    from .vanilla import apply_vanilla_recovery

    marker = read_copy_marker(folder)
    if (marker['phase'] != 'copied' or checked_path(Path(marker['source_root'])) != source
            or marker.get('source_exe_sha256') != STOCK_SHA256['Anno1503.exe']):
        raise ValueError('Navy installation needs a fresh, directly bound Ubisoft copy.')
    if _hashes(images) != EXPECTED:
        raise ValueError('Unreviewed Navy image set.')
    try:
        apply_vanilla_recovery(folder, source, BASELINE)
        _check(folder, {**STOCK_SHA256, **ASSETS})
        sheets = navy_atlas.outputs(folder)
        atlas = _hashes(sheets)
        backup = folder / '.navy-original'
        backup.mkdir()
        # Copying completed before the first derivative is published. Only
        # files of this newly created clone are ever renamed or written.
        for name in (*IMPORTS, *sheets):
            path = safe_child(folder, name, exists=True)
            saved = safe_child(backup, name)
            if path.stat().st_nlink != 1 or os.path.lexists(saved):
                raise ValueError('Unexpected linked original in new Navy copy.')
            saved.parent.mkdir(parents=True, exist_ok=True)
            path.rename(saved)
        for name, data in (images | sheets).items():
            with safe_child(folder, name).open('xb') as stream:
                stream.write(data)
        _check(folder, EXPECTED | atlas)
        if ingame_help:
            _stage_help(folder)
        atomic_json(folder / RECORD, dict(version=VERSION, outputs=EXPECTED, atlas=atlas))
        update_copy_marker(folder, phase='installed', navy=VERSION)
        verify(folder)
    except BaseException:
        update_copy_marker(folder, phase='failed')
        raise
    return folder


def _help_features(marker):
    return dict(navy_overhaul=True, ingame_help=True, world_settings=marker.get('navy_world') == VERSION)


def _stage_help(folder):
    """Add local articles only to a freshly staged Navy or Navy + World copy."""
    from .ingame_help import articles
    from .vanilla import installed_locales

    marker = read_copy_marker(folder)
    if marker['phase'] not in ('copied', 'vanilla', 'copying'):
        raise ValueError('Navy Help requires a fresh development build.')
    pages = articles(folder, _help_features(marker))
    backup = safe_child(folder, '.navy-original/help')
    backup.mkdir()
    for page in pages:
        path = safe_child(folder, page.name, exists=True)
        if path.stat().st_nlink != 1 or path.read_bytes() != page.before:
            raise ValueError('Unexpected original Navy Help article: ' + page.name)
        saved = safe_child(backup, page.name)
        saved.parent.mkdir(parents=True, exist_ok=True)
        path.rename(saved)
        with path.open('xb') as stream:
            stream.write(page.after)
    update_copy_marker(folder, navy_help=list(installed_locales(folder)))


def _verify_help(folder, marker):
    from .ingame_help import articles
    from .vanilla import installed_locales

    backup = safe_child(folder, '.navy-original/help')
    if 'navy_help' not in marker and not os.path.lexists(backup):
        return
    if (marker.get('navy_help') != list(installed_locales(folder)) or not backup.is_dir()
            or installed_locales(backup) != installed_locales(folder)):
        raise ValueError('The Navy Help language packs differ from the original build.')
    pages = articles(backup, _help_features(marker))
    _check(folder, {page.name: _digest(page.after) for page in pages})


def verify(folder):
    """Check stock assets, originals, all derived modules and the actual runtime."""
    import json
    from .vanilla import verify_vanilla

    folder = checked_path(folder)
    marker = read_copy_marker(folder)
    record = safe_child(folder, RECORD, exists=True)
    if (marker['phase'] != 'installed' or marker.get('navy') != VERSION or
            record.stat().st_size > 16384):
        raise ValueError('This is not the selected version of the standalone Navy build.')
    backups = {name: _backup(folder, name) for name in (*IMPORTS, *navy_atlas.names(folder))}
    verify_vanilla(folder, BASELINE, original_files=backups)
    # Never trust sheet hashes from the marker alone. Recreate every added
    # sprite from the checked originals before accepting a launch.
    atlas = _hashes(navy_atlas.outputs(folder, backups))
    if json.loads(record.read_bytes()) != dict(version=VERSION, outputs=EXPECTED, atlas=atlas):
        raise ValueError('This is not the selected version of the standalone Navy build.')
    _check(folder, {**STOCK_SHA256, **ASSETS, **EXPECTED, **atlas})
    _verify_help(folder, marker)
    for name in IMPORTS:
        if _digest(transform(name, backups[name].read_bytes())) != EXPECTED[name]:
            raise ValueError('The Navy copy differs from its reviewed patch plan.')
    _exports((folder / LIBRARY).read_bytes())
    return folder


def _launch_inputs(folder, source):
    from .food_launch import menu_observer_inputs

    folder, source = verify(folder), checked_path(source)
    exe = STOCK_SHA256['Anno1503.exe']
    marker = read_copy_marker(folder)
    if (checked_path(Path(marker['source_root'])) != source or
            marker.get('source_exe_sha256') != exe):
        raise ValueError('Navy copy does not match the selected original Ubisoft game.')
    existing = _source_inputs(source)
    copied = {name: STOCK_SHA256[name] for name in existing}
    copied.update(EXPECTED)
    return dict(source_root=source, copy_root=folder, package_root=ROOT,
                source_inputs=menu_observer_inputs(source, exe, existing),
                copy_inputs=menu_observer_inputs(folder, exe, copied))


def launch(folder, source=None):
    """Use Grand Overhaul's normal fresh-menu handoff. No process editing."""
    from .client_context import start_game
    from .food_launch import _make_probes, find_registered_uri
    from .processes import require_game_closed

    require_game_closed()
    if read_copy_marker(folder).get('navy_world'):
        raise ValueError('Use the combined Navy and World Settings launcher for this copy.')
    if source is None:
        source = Path(read_copy_marker(folder)['source_root'])
    verified = _launch_inputs(folder, source)
    source_probe, copy_probe = _make_probes(verified)
    try:
        source = verified['source_root']
        return start_game(find_registered_uri(source), source, verified['copy_root'],
                          source_probe, copy_probe=copy_probe, progress=print)
    finally:
        source_probe.close()
        copy_probe.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'verify', 'start'))
    parser.add_argument('--stock', type=Path, default=DEFAULT.with_name('Grand Overhaul'))
    parser.add_argument('--copy', type=Path, default=DEFAULT)
    parser.add_argument('--compiler', type=Path, default=COMPILER)
    parser.add_argument('--ingame-help', action='store_true', help='Build localized Navy Help in a new copy')
    parser.add_argument('--source', type=Path, help='Registered Ubisoft game directory for startup')
    args = parser.parse_args(argv)
    if args.ingame_help and args.action != 'build':
        parser.error('--ingame-help is a build option. Choose a fresh copy folder.')
    try:
        if args.action == 'build':
            print('Prepared Navy Overhaul', build(args.stock, args.copy, args.compiler, ingame_help=args.ingame_help))
        elif args.action == 'verify':
            print('Verified Navy Overhaul', verify(args.copy))
        else:
            print('Navy Overhaul', VERSION, '- Single-player Add-On development copy')
            print('Use a new save slot. Close existing games yourself before startup.')
            game = launch(args.copy, args.source)
            print('Navy Overhaul started', game.pid)
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print('Navy Overhaul could not continue.', error)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
