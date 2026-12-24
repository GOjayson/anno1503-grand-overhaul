"""Build, verify or start Navy Overhaul with single-player World Settings."""
from __future__ import annotations

import argparse
from pathlib import Path

from . import navy, navy_world
from .filesystem import read_copy_marker, safe_child
from .world_runtime_build import WORLD_ONLY_ENGINE_PLAN_SHA256


def prepare_activation(inputs):
    from .unified_launch import _bind_transaction, _transaction

    folder = inputs['copy']
    package = safe_child(folder, navy_world.PACKAGE, exists=True)
    if (folder != inputs['source'] or inputs['runtime_sha256'] != navy_world.RUNTIME_SHA256
            or any(inputs['native_sha256'].get(key) != value for key, value in navy.EXPECTED.items())):
        raise ValueError('The Navy and World Settings modules belong to different builds.')
    tx = _transaction()
    tx['REQUIRED_NATIVE'].update({navy.LIBRARY.lower(), 'annodisplay.dll'})
    tx.update(DLL=safe_child(package, navy_world.RUNTIME, exists=True),
              ENGINE_PLAN=safe_child(package, navy_world.PLAN, exists=True),
              managed_specification=dict(expanded_engine_plan_sha256=WORLD_ONLY_ENGINE_PLAN_SHA256,
                                         expanded_engine_patch_count=173))
    tx['exported_rvas']()
    return _bind_transaction(tx, inputs)


def launch(folder, source=None):
    """Activate only in the new combined copy after the normal menu handoff."""
    from .client_context import start_game
    from .food_launch import _make_probes, find_registered_uri
    from .processes import require_game_closed

    require_game_closed()
    inputs = navy_world.verify_activation(folder)
    activate = prepare_activation(inputs)
    if source is None:
        source = Path(read_copy_marker(inputs['copy'])['source_root'])
    verified = navy._launch_inputs(inputs['copy'], source)
    source_probe, copy_probe = _make_probes(verified)
    try:
        source = verified['source_root']
        child = start_game(find_registered_uri(source), source, verified['copy_root'],
                           source_probe, copy_probe=copy_probe, progress=print)
        if navy_world.verify_activation(folder) != inputs:
            raise RuntimeError('The combined game files changed during startup. Close and restart Anno.')
        activate(child, copy_probe)
        return child
    finally:
        source_probe.close()
        copy_probe.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'verify', 'start'))
    parser.add_argument('--stock', type=Path, default=navy.DEFAULT.with_name('Grand Overhaul'))
    parser.add_argument('--copy', type=Path, default=navy_world.DEFAULT)
    parser.add_argument('--compiler', type=Path, default=navy.COMPILER)
    parser.add_argument('--ingame-help', action='store_true', help='Build localized Navy and World Help in a new copy')
    parser.add_argument('--source', type=Path, help='Registered Ubisoft game directory for startup')
    args = parser.parse_args(argv)
    if args.ingame_help and args.action != 'build':
        parser.error('--ingame-help is a build option. Choose a fresh copy folder.')
    try:
        if args.action == 'build':
            print('Prepared Navy + World Settings', navy_world.build(args.stock, args.copy, args.compiler,
                                                                     ingame_help=args.ingame_help))
        elif args.action == 'verify':
            inputs = navy_world.verify_activation(args.copy)
            prepare_activation(inputs)
            print('Verified Navy + World Settings', inputs['copy'])
        else:
            print('Navy + World Settings', navy.VERSION, '- single-player development copy')
            print('Wait for activation at the menu. Use a new save slot.')
            child = launch(args.copy, args.source)
            print('Navy + World Settings ready', child.pid)
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print('Navy + World Settings could not continue.', error)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
