"""Compose captain gameplay last and verify its exact installation at each launch."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from . import navy, navy_layers, vanilla
from .filesystem import checked_path, file_sha, read_copy_marker, safe_child
from .multiplayer_native_images import ADAPTER_NAME, DISPLAY, FRAME, SCENE, STOCK_DISPLAY, WORLD
from .world_runtime_build import STOCK_SHA256, WORLD_ONLY_ENGINE_PLAN_SHA256

# Pre-Navy images created by the verified menu recipe. Only Frame differs
# between ordinary multiplayer and the shared World Settings scene factory.
_LAN_FRAME = {
    (False, False): '88797c640b02b5610bcc25f0755c64fd9adcbe322b261f1fd658c8ae3dedcd80',
    (False, True): '0a3432860e60f2b2b83c38a9f4c9dd5eaa0d61d69cca5d768e3a629e30bdda93',
    (True, True): '1cff7253e2b355371db689a4918e40d3998e981d3712c237c8d0bcf1a4690112',
}
_LAN_WORLD = '9a45d92cfe16c3b25f14cb64461afb3d42303f666991b12308fec7e886238bea'
# Adapter embeds its World Settings runtime identity, if selected.
_ADAPTERS = {
    '91d14e3b79107a600d100d3b6683183d9f1af5c0ee222e6b0c8885962353a684':
        '133d01dbd98380d0f3c029310699c72386fcf7e04360aabaa7b672d1155efdc9',
    '4e0c65684fb680591a7f555e0690ab55260b2b980d0a795596f4edd077e10419':
        'a2ff68e4af15dd581e1ca615f64c70d8d1206b0fc552bd455315fbc4f3a0589b',
    '2578a8ecfd6ebd3bbd93fa05ed11a44007861137f2287ad869d4dfa54c4de39d':
        '83e20a01bfda32de5242eaa25c5dadfc7bd2661274a05779b42d83e8953c9cee',
    '5a9f902ef4abdd996b4c7c11ee790c569b02e691a70681090fd0f196b479508d':
        '558e66ad04d2ad9101aa2e1bf46f235e7dd2c7071e59103eaf2750d7123d2616',
    None: '602f0019a0dd283bfafeef73aef92e6d36d4323adb6c40f7687c2dbd3526b907',
    '486b7819796a23dc4ee9c7b3efe1614eb1431eda74d80e2ff7a0d5eeebf7a5a0':
        '1d05a0ad3a400d496b1e59f1bb9ea90cc8c28812f9381bd7526937a17f45c38e',
    '324bbf66b1f8e3d7487178343df2fcd64395005fa5ce16e445b34ea0abc4ebdb':
        'd81d4001d981436615679a02f67e4462097f8236a4575e72409cedb4cf413bce',
}


def _lan_pins(flags):
    from .multiplayer_recipe import _DRINK_WORLDS, _LAN_FOOD
    food, shared = flags['food_overhaul'], flags['world_settings']
    return {
        FRAME: _LAN_FRAME.get((food, shared), _LAN_FOOD[FRAME]),
        SCENE: _LAN_FOOD[SCENE], DISPLAY: _LAN_FOOD[DISPLAY],
        WORLD: _DRINK_WORLDS[flags['bug_fixes']] if food else _LAN_WORLD,
    }


def _runtime_pin(flags):
    from .navy_world import runtime_pin
    food = flags['food_overhaul']
    return runtime_pin(food, food and flags['bug_fixes'], flags['culture_buildings'],
                       multiplayer=flags['lan_multiplayer'])


def projected_host(flags):
    """Verify the effective native files before the LAN and Navy stages."""
    from .culture_buildings.reviewed import file_policy
    from .food_world_runtime import expected_native_hashes

    if not flags.get('navy_overhaul'):
        raise ValueError('Navy is missing from this installation profile.')
    food, culture = flags['food_overhaul'], flags['culture_buildings']
    if food:
        pins = expected_native_hashes(city_statistics_guard=flags['bug_fixes'], alcohol=True,
                                      culture_buildings=culture)
    else:
        pins = {**STOCK_SHA256, DISPLAY: STOCK_DISPLAY}
        if culture:
            files = file_policy(False)
            for name in ('View.dll', 'AnnoGame.dll'):
                pins[name] = files[name]['after_sha256']
    pins.pop('Anno1503.exe')
    return pins


def expected_host(flags):
    """Select a complete host by feature choices, never by the installed files."""
    pins = projected_host(flags)
    food, lan = flags['food_overhaul'], flags['lan_multiplayer']
    if lan:
        pins.update(_lan_pins(flags))
        runtime = None
        if flags['world_settings']:
            from .food_world_ai import OUTPUT_SHA256
            from .world_settings_multiplayer_faction_activity import MULTIPLAYER_FREQUENCY_AI_SHA256
            pins.update(OUTPUT_SHA256 if food else MULTIPLAYER_FREQUENCY_AI_SHA256)
            runtime = _runtime_pin(flags)
        if (flags['world_settings'] and not runtime) or runtime not in _ADAPTERS:
            raise ValueError('Missing reviewed Navy multiplayer adapter for this World Settings profile.')
        pins[ADAPTER_NAME] = _ADAPTERS[runtime]
    for name in navy.IMPORTS:
        pins[name] = navy_layers.output_pin(name, pins[name])[0]
    pins[navy.LIBRARY] = navy.managed_pin(lan)
    return pins


def verify_host(pins, flags, *, alcohol, version=None):
    from .alcohol import VERSION
    if (alcohol is not flags['food_overhaul'] or (version is not None and (not alcohol or version != VERSION))
            or pins != expected_host(flags)):
        raise ValueError('Navy modules do not match the selected gameplay features.')


def composed_policy(name, pin, flags):
    """Rebind only files owned by Navy. Preserve the vanilla backup fingerprints."""
    if name not in navy.IMPORTS and name not in vanilla.VANILLA_UI_HASHES:
        return pin
    before = pin['after_sha256']
    if flags['lan_multiplayer'] and name in (WORLD, SCENE):
        before = _lan_pins(flags)[name]
    digest, size = navy_layers.output_pin(name, before)
    return {**pin, 'after_sha256': digest, 'after_size': size}


def apply_navy(source, changes, workspace, flags, compiler):
    """Journal against the unmodified copy, including existing Food and Culture edits."""
    from .multiplayer_recipe import _GAME_MODULES

    lan = flags['lan_multiplayer']
    navy._check(changes.root, navy.ASSETS)
    pins = expected_host(flags)
    projected = {name: changes.read(name) for name in _GAME_MODULES}
    updates = navy_layers.atlases(changes.root, changes.read)
    # LAN has already composed all three images before building its World DLL.
    if not lan:
        for name in navy.IMPORTS:
            updates[name] = navy_layers.compose(name, projected[name])
    for name, data in projected.items():
        if sha256(updates.get(name, data)).hexdigest() != pins[name]:
            raise ValueError('Unexpected prepared Navy game module: ' + name)
    added = {navy.LIBRARY: navy.compile_navy(compiler, multiplayer=lan)}
    if sha256(added[navy.LIBRARY]).hexdigest() != pins[navy.LIBRARY]:
        raise ValueError('The compiled Navy library does not match the selected profile.')
    if flags['world_settings'] and not lan:
        from .navy_world import managed_payload
        added.update(managed_payload(source, projected, compiler, workspace / 'navy-world', flags))
    changes.apply({**updates, **added}, replaces=updates, creates=added)


def _world_files(flags):
    from . import beta_inputs, food_world_ai, food_world_runtime
    from .unified_world import ENGINE_PLAN, WORLD_RUNTIME
    food = flags['food_overhaul']
    private = food_world_ai.OUTPUT_SHA256 if food else beta_inputs._CURRENT_AI
    engine = (food_world_runtime.engine_plan_hash(flags['bug_fixes'], alcohol=True)
              if food else WORLD_ONLY_ENGINE_PLAN_SHA256)
    return {ENGINE_PLAN: engine, WORLD_RUNTIME: _runtime_pin(flags),
            **{'WorldSettingsAI/' + name: value for name, value in private.items()}}


def verify_install(root, record, journal):
    """Called after the generic transaction check, including the menu worker path."""
    from . import alcohol
    from .culture_buildings.reviewed import file_policy
    from .installer import FOOD06_VERSION, installed_launch_kind

    flags = record.get('profile', {}).get('features', {})
    marker = read_copy_marker(root)
    if (not flags.get('navy_overhaul') or record.get('navy_version') != navy.VERSION
            or installed_launch_kind(record) not in ('navy', 'unified', 'multiplayer')
            or marker['source_root'] != record.get('source_root')
            or marker['phase'] != 'installed' or record['copy_root'] != str(root)):
        raise ValueError('The installed Navy profile or original game binding changed.')
    source = checked_path(Path(record['source_root']))
    food, culture, lan = flags['food_overhaul'], flags['culture_buildings'], flags['lan_multiplayer']
    if (vanilla.installed_locales(root) != vanilla.installed_locales(source)
            or record.get('alcohol_version') != (alcohol.VERSION if food else None)
            or record.get('food_version') != (FOOD06_VERSION if food else None)
            or record.get('city_statistics_guard', False) is not (food and flags['bug_fixes'])):
        raise ValueError('The Navy language or Food installation binding changed.')
    entries = {item['name']: item for item in journal['edits']}
    if len(entries) != len(journal['edits']):
        raise ValueError('Duplicate Navy installation file.')
    pins = expected_host(flags)
    from .multiplayer_recipe import WORKER_PROFILE
    from .unified_world import WORLD_RUNTIME
    if (lan != (WORKER_PROFILE in entries) or flags['world_settings'] != (WORLD_RUNTIME in entries)
            or lan and (record['multiplayer'].get('native_sha256') != pins
                        or record['multiplayer'].get('profile_sha256') != entries[WORKER_PROFILE]['after_sha256'])):
        raise ValueError('The installed Navy game mode or multiplayer profile differs.')
    required = {**pins}
    if flags['world_settings']:
        from .beta_inputs import derive_beta_assets
        required.update(_world_files(flags))
        assets, _ = derive_beta_assets(source)
        required.update({name.removeprefix('assets/'): sha256(data).hexdigest() for name, data in assets.items()})
    if file_sha(safe_child(root, 'Anno1503.exe', exists=True)) != STOCK_SHA256['Anno1503.exe']:
        raise ValueError('Unexpected Navy game executable.')
    for name, expected in required.items():
        entry = entries.get(name)
        if entry is not None:
            ok = entry['after_sha256'] == expected
        else:
            ok = name in STOCK_SHA256 or name == DISPLAY
            ok = ok and file_sha(safe_child(root, name, exists=True)) == expected
        if not ok:
            raise ValueError('Incompatible Navy installation file: ' + name)
    for name in navy.IMPORTS:
        if entries.get(name, {}).get('before_sha256') != STOCK_SHA256[name]:
            raise ValueError('Missing original Navy module: ' + name)
    if entries[navy.LIBRARY]['existed'] is not False:
        raise ValueError('Unexpected previous Navy library.')
    if food:
        files = alcohol.file_policy(source, culture_buildings=culture,
                                    city_statistics_guard=flags['bug_fixes'])
    else:
        files = file_policy(False, source=source) if culture else {}
    navy._check(root, {name: pin for name, pin in navy.ASSETS.items() if name not in files})
    for name in navy.navy_atlas.names(source):
        before = vanilla.VANILLA_UI_HASHES[name]
        files.setdefault(name, dict(before_sha256=before, after_sha256=before, offset=None))
    for name, policy in files.items():
        if lan and (name in (FRAME, WORLD) or flags['world_settings'] and name in ('CompLogic.dll', 'CompLogicClassic.dll')):
            # These files have their own final multiplayer fingerprints above.
            continue
        pin = composed_policy(name, policy, flags)
        entry = entries.get(name, {})
        if entry.get('existed') is not True or any(entry.get(k) != v for k, v in pin.items()):
            raise ValueError('Navy file does not match the selected gameplay recipe: ' + name)


def prepare_activation(root, flags, pins):
    from .unified_launch import _bind_transaction, _transaction
    from .unified_world import ENGINE_PLAN, WORLD_RUNTIME
    from .installer import INSTALL_RECORD
    files = _world_files(flags)
    tx = _transaction()
    tx['REQUIRED_NATIVE'].update({navy.LIBRARY.lower(), DISPLAY.lower()})
    tx.update(DLL=safe_child(root, WORLD_RUNTIME, exists=True),
              ENGINE_PLAN=safe_child(root, ENGINE_PLAN, exists=True),
              managed_specification=dict(expanded_engine_plan_sha256=files[ENGINE_PLAN],
                                         expanded_engine_patch_count=173))
    tx['exported_rvas']()
    inputs = dict(source=root, copy=root, exe_sha256=STOCK_SHA256['Anno1503.exe'],
                  native_sha256=pins, runtime_sha256=files[WORLD_RUNTIME],
                  private_native_sha256={k: v for k, v in files.items() if k.startswith('WorldSettingsAI/')},
                  spec_sha256=file_sha(safe_child(root, INSTALL_RECORD, exists=True)))
    return _bind_transaction(tx, inputs)


def launch(root: Path, record: dict, *, progress=None):
    """Solo launch through the same verified Ubisoft menu and guarded World transaction."""
    from . import food_launch, installer
    from .client_context import start_game
    from .processes import require_game_closed

    require_game_closed()
    food_launch._require_source_host()
    flags = record['profile']['features']
    source = checked_path(Path(record['source_root']))
    pins = expected_host(flags)
    originals = navy._source_inputs(source)
    exe = STOCK_SHA256['Anno1503.exe']
    activate = prepare_activation(root, flags, pins) if flags['world_settings'] else None
    original, copied = food_launch._make_probes(dict(package_root=navy.ROOT,
        source_inputs=food_launch.menu_observer_inputs(source, exe, originals),
        copy_inputs=food_launch.menu_observer_inputs(root, exe, pins)))
    try:
        child = start_game(food_launch.find_registered_uri(source), source, root, original,
                           copy_probe=copied, progress=progress)
        if activate is not None:
            if installer._read_install(root) != record:
                raise RuntimeError('The Navy profile changed during launch. Close and restart Anno.')
            installer._verify_journal(root)
            activate(child, copied)
        return child
    finally:
        original.close()
        copied.close()
