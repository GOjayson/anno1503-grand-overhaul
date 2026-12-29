"""Modular installation on independent copies, with an exact vanilla journal."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import uuid

from . import legacy_adapter as adapter
from .filesystem import (
    CopyError, COPY_MARKER, atomic_json, checked_path, clone_game, file_sha,
    game_inventory, operation_lock, read_copy_marker, safe_child, update_copy_marker,
    validate_roots,
)
from .processes import require_game_closed
from .profile import resolve_selection


REPO = Path(__file__).resolve().parents[2]
INSTALL_RECORD = '.anno1503-grand-overhaul-install.json'
WORLD_MARKER = '.anno1503-worldsettings-test-copy.json'
MULTIPLAYER_COPY = '.grand-overhaul-multiplayer'
FOOD05_VERSION = '0.5.0'
FOOD06_VERSION = '0.6.0-dev.1'
FOOD06_PACKAGE_KIND = 'anno1503-food06-installer-package'
FOOD_WORLD06_PACKAGE_KIND = 'anno1503-food-world06-installer-package'
PUBLIC_FOOD_WORLD06_PACKAGE_KIND = 'anno1503-public-food-world06-package'
FOOD_WORLD06_PACKAGE_KINDS = {FOOD_WORLD06_PACKAGE_KIND, PUBLIC_FOOD_WORLD06_PACKAGE_KIND}
_MAX_INSTALL_RECORD = 1024 * 1024


class InstallerError(RuntimeError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat()


def _selection(profile: dict) -> dict:
    profile = resolve_selection(profile, auto_enable_dependencies=True)
    if not any(profile['features'].values()):
        raise InstallerError('Select a feature to install. Use Restore original game to remove installed features.')
    if profile['features']['ingame_help'] and sum(profile['features'].values()) == 1:
        raise InstallerError('Choose at least one other feature for In-game help to describe.')
    return profile


def _install_mode(features: dict) -> str:
    if not features['lan_multiplayer']:
        if features.get('navy_overhaul'):
            return 'navy'
        return 'singleplayer'
    return 'unified' if features['world_settings'] else 'multiplayer'


def _multiplayer_root(root: Path) -> Path:
    """Only legacy paired installations have a second copy."""
    return checked_path(root / MULTIPLAYER_COPY, exists=False)


def _workspace() -> Path:
    if getattr(sys, 'frozen', False):
        from .beta_paths import package_workspace
        return package_workspace()
    path = checked_path(REPO / '.local' / 'installer', exists=False)
    path.mkdir(parents=True, exist_ok=True)
    return checked_path(path)


def _read_install(root: Path) -> dict | None:
    path = safe_child(root, INSTALL_RECORD)
    if not path.exists():
        return None
    # Six installed language packs can contribute 738 exact Bug Fixes asset
    # fingerprints. Keep that bounded record readable without dropping pins.
    if path.stat().st_size > _MAX_INSTALL_RECORD:
        raise InstallerError('The installation record is invalid.')
    value = json.loads(path.read_bytes())
    if (not isinstance(value, dict) or type(value.get('schema')) is not int or value.get('schema') != 1
            or not isinstance(value.get('copy_root'), str) or Path(value.get('copy_root', '')).resolve() != root
            or value.get('baseline') != 'vanilla'
            or value.get('status') not in {'prepared', 'installed', 'restored'}):
        raise InstallerError('The installation record does not match this game copy.')
    return value


def _verify_journal(root: Path, *, installed: bool = True) -> dict:
    record = adapter.read_manifest(root)
    if not record:
        raise InstallerError('No Grand Overhaul restoration backup was found in this copy.')
    if record['source_state'] != 'vanilla':
        raise InstallerError('This backup does not describe an original vanilla game.')
    if installed and record['status'] != 'installed':
        raise InstallerError('The installation is incomplete. Restore this copy before installing again.')
    # Reuse exactly the same whole-file guards used by restoration/preflight.
    tx = adapter._transactions()
    backup = tx._path(root, tx.BACKUP, target=False)
    try:
        for entry in record['edits']:
            allowed = [tx._after(entry)] if installed else [tx._before(entry), tx._after(entry)]
            tx._require(root, entry, allowed)
            if entry['existed']:
                original = tx._path(backup, 'before/' + entry['name'], target=False)
                if tx._state(original) != tx._before(entry):
                    raise InstallerError('A restoration backup is missing or changed: ' + entry['name'])
    except tx.TransactionError as exc:
        raise InstallerError(str(exc)) from exc
    if installed:
        from .ingame_help import verify_journal
        try:
            installation = _read_install(root) or {}
            verify_journal(root, backup, installation, record)
            if (installation.get('profile', {}).get('features', {}).get('navy_overhaul')
                    or 'navy_version' in installation
                    or any(item['name'].casefold() == 'navyoverhaul.dll' for item in record['edits'])):
                from .navy_install import verify_install
                verify_install(root, installation, record)
        except ValueError as exc:
            raise InstallerError(str(exc)) from exc
    return record


def _verify_food06_bug_fixes(root: Path, record: dict, journal: dict | None = None):
    """Reconstruct selected asset fixes; a checkbox or edited journal is no proof.

    This supplements the native Food profile checks. The World launcher also
    verifies its package-bound copy of the same recipe, including direct
    shortcut launches. Older standalone Bug Fixes versions retain their own
    separately versioned package verifier.
    """
    if record.get('food_version') != FOOD06_VERSION and 'navy_version' not in record:
        return
    features = record.get('profile', {}).get('features', {})
    binding = ('bug_fixes_version', 'bug_fix_quests', 'bug_fix_sounds')
    if features.get('bug_fixes') is not True:
        if any(key in record for key in binding):
            raise InstallerError('The Food installation has Bug Fixes metadata without that feature selected.')
        if journal is None:
            journal = _verify_journal(root)
        from .ambient_sound_baselines import localized_sample_baselines
        from .bug_fixes import KING_OF_ORE_LOCALES, KING_OF_ORE_PATH
        bug_fix_paths = {
            KING_OF_ORE_PATH.replace('/Nl/', '/' + locale + '/').casefold()
            for locale in KING_OF_ORE_LOCALES
        }
        bug_fix_paths.update(
            ('Languages/' + locale + '/Samples/' + name).casefold()
            for locale in KING_OF_ORE_LOCALES
            for name in localized_sample_baselines(locale)
        )
        if any(entry['name'].casefold() in bug_fix_paths for entry in journal.get('edits', ())):
            raise InstallerError('The Food installation owns Bug Fixes assets while that feature is unchecked.')
        return
    version = record.get('bug_fixes_version')
    if version not in ('1.2', '1.3'):
        raise InstallerError('The Food installation lacks its reviewed Bug Fixes version binding.')
    if not isinstance(record.get('source_root'), str):
        raise InstallerError('The Food Bug Fixes source binding is incomplete.')
    source = checked_path(Path(record['source_root']))
    marker = read_copy_marker(root)
    if Path(marker['source_root']).resolve() != source:
        raise InstallerError('The Food Bug Fixes and managed copy have different source bindings.')
    from .ambient_sound import GULL_CALLS, ambient_sound_assets
    from .bug_fixes import king_of_ore_assets
    from .packages import ambient_sound_fingerprints, king_of_ore_fingerprints
    quests = king_of_ore_assets(source)
    sounds = ambient_sound_assets(source, (quest.locale for quest in quests), include_gulls=version == '1.3')
    if (record.get('bug_fix_quests') != king_of_ore_fingerprints(quests)
            or record.get('bug_fix_sounds') != ambient_sound_fingerprints(sounds)):
        raise InstallerError('The Food Bug Fixes assets differ from their reviewed source recipe.')
    if journal is None:
        journal = _verify_journal(root)
    entries = {entry['name']: entry for entry in journal['edits']}
    if version == '1.2':
        from .bug_fixes import KING_OF_ORE_LOCALES
        gull_paths = {f'Languages/{locale}/Samples/{name}'.casefold()
                      for locale in KING_OF_ORE_LOCALES for name in GULL_CALLS}
        if any(name.casefold() in gull_paths for name in entries):
            raise InstallerError('Bug Fixes 1.2 cannot own seagull sound effects.')
    for asset, name in [*((quest, quest.quest_path) for quest in quests),
                        *((sound, sound.path) for sound in sounds)]:
        entry = entries.get(name)
        if (entry is None or entry.get('existed') is not True or entry.get('offset') is not None
                or entry.get('before_size') != len(asset.before) or entry.get('after_size') != len(asset.after)
                or entry.get('before_sha256') != hashlib.sha256(asset.before).hexdigest()
                or entry.get('after_sha256') != hashlib.sha256(asset.after).hexdigest()
                or file_sha(safe_child(root, name, exists=True)) != entry['after_sha256']):
            raise InstallerError('The installed Food Bug Fixes asset differs from its recipe: ' + name)
    for quest in quests:
        if file_sha(safe_child(root, quest.scene_path, exists=True)) != quest.scene_sha256:
            raise InstallerError('The installed King of Ore scenario changed: ' + quest.locale)


def inspect_copy(copy_game: Path) -> dict:
    root = checked_path(copy_game)
    marker = read_copy_marker(root)
    record = _read_install(root)
    journal = adapter.read_manifest(root)
    return dict(copy_root=str(root), phase=marker['phase'], installation=record,
                transaction_status=None if journal is None else journal['status'])


def check_install(source_game: Path, copy_game: Path, profile: dict,
                  baseline_dir: Path | None = None, package: Path | None = None,
                  progress=lambda _: None, *, food_version: str | None = None) -> dict:
    """Prepare a reviewable plan; writes only to the ignored package workspace."""
    from .packages import (
        BUG_FIXES_PACKAGE_KIND, ambient_sound_fingerprints, king_of_ore_fingerprints,
        prepare_bug_fixes_package, prepare_food_package, validate_package,
    )
    from .vanilla import installed_locales, plan_vanilla_recovery

    profile = _selection(profile)
    features = profile['features']
    mode = _install_mode(features)
    # The unified runtime owns both editors. Its input is the verified stock
    # or Food 0.6 game before applying any standalone World Settings package.
    single_world = features['world_settings'] and mode == 'singleplayer'
    culture = features['culture_buildings']
    bug_fixes_only = features['bug_fixes'] and not (features['food_overhaul'] or single_world)
    if food_version not in (None, FOOD06_VERSION):
        raise InstallerError('New Food installations require Food 0.6. Keep older copies for their original saves.')
    if food_version is not None and not features['food_overhaul']:
        raise InstallerError('A Food version requires Food overhaul to be enabled.')
    requested_food_version = FOOD06_VERSION if features['food_overhaul'] else None
    if baseline_dir is not None and (culture or features['lan_multiplayer'] or features['navy_overhaul']):
        raise InstallerError('Culture Buildings, Navy and Multiplayer require the current public preparation recipes.')
    source, target = validate_roots(source_game, copy_game, REPO)
    languages = installed_locales(source)
    if target.exists():
        marker = read_copy_marker(target)
        if Path(marker['source_root']).resolve() != source:
            raise InstallerError('This modded copy belongs to a different original game folder.')
        if marker['phase'] in {'copying', 'copied', 'failed'}:
            raise InstallerError('This copy was not fully prepared. Preserve it for inspection and choose a new copy folder.')
        journal = adapter.read_manifest(target)
        if journal and journal['status'] not in {'restored', 'rolled_back'}:
            raise InstallerError('Restore original game in this copy before changing or reinstalling its features.')
        if installed_locales(target) != languages:
            raise InstallerError('The installed languages differ between the original game and this copy. '
                                 'Choose a new Modded copy folder to include the current language packs.')
    help_files = {}
    if features['ingame_help']:
        from .ingame_help import file_policy
        progress('Checking in-game help for the selected features and languages…')
        help_files = file_policy(source, features)
        if target.exists() and file_policy(target, features) != help_files:
            raise InstallerError('The copy and source have different in-game help articles.')
    quests = []
    sounds = []
    if features['bug_fixes']:
        from .bug_fixes import king_of_ore_assets

        quests = king_of_ore_fingerprints(king_of_ore_assets(source))
        if target.exists() and king_of_ore_fingerprints(king_of_ore_assets(target)) != quests:
            raise InstallerError('The copy and source have different King of Ore language files.')
    localized_bug_fixes = (bug_fixes_only and not culture and mode == 'singleplayer'
                           and any(quest['locale'] != 'Nl' for quest in quests))
    recovery_options = {'localized_bug_fixes': True} if localized_bug_fixes else {}
    progress('Preparing the selected mod files…')
    if package is None:
        if baseline_dir is None:
            from .beta_paths import package_workspace
            output = package_workspace() / ('package-' + uuid.uuid4().hex)
        else:
            output = _workspace() / ('package-' + uuid.uuid4().hex)
        if single_world:
            culture_options = {'culture_buildings': True} if culture else {}
            help_options = {'ingame_help': True} if help_files else {}
            if baseline_dir is not None and getattr(sys, 'frozen', False):
                raise InstallerError('This Windows installer prepares World Settings from your original game. Clear Advanced development files; preserved development profiles use the source installer.')
            if requested_food_version == FOOD06_VERSION:
                progress('Building Food 0.6 with World Settings for a NEW world…')
                combined_options = {'alcohol': True, **help_options}
                if features['bug_fixes']:
                    combined_options['bug_fixes_enabled'] = True
                if baseline_dir is None:
                    from .food_world_public import prepare_public_food_world_package
                    from .beta_paths import compiler_path
                    package = prepare_public_food_world_package(output, source, target,
                                                                 compiler_path=compiler_path(),
                                                                 **combined_options, **culture_options)
                else:
                    from .food_world_package import prepare_food_world_package
                    package = prepare_food_world_package(baseline_dir, output, source, target,
                                                         **combined_options)
            elif baseline_dir is None:
                from .beta_package import prepare_beta_package
                from .beta_paths import compiler_path
                progress('Building World Settings from your verified game files. This can take a few minutes…')
                package = prepare_beta_package(output, source, target, compiler_path=compiler_path(),
                                               **({'bug_fixes_enabled': True} if features['bug_fixes'] else {}),
                                               **culture_options, **help_options)
            else:
                from .world_options_package import prepare_options_package
                package = prepare_options_package(baseline_dir, output, source, target,
                                                   food_enabled=profile['features']['food_overhaul'],
                                                   **({'bug_fixes_enabled': True} if features['bug_fixes'] else {}),
                                                   **help_options)
        elif requested_food_version == FOOD06_VERSION:
            from .food06_package import prepare_food06_package
            progress('Building Food 0.6 for a NEW world. Food 0.5 saves are not migrated…')
            food_options = {'city_statistics_guard': True} if features['bug_fixes'] else {}
            package = prepare_food06_package(output, source, copy_game=target, **food_options)
        elif bug_fixes_only:
            package = prepare_bug_fixes_package(output, source, target)
        else:
            package = prepare_food_package(output, source, copy_game=target)
    package = checked_path(package)
    metadata = validate_package(package, source_game=source)
    if (getattr(sys, 'frozen', False) and single_world
            and metadata['kind'] not in {'anno1503-public-beta-world-package', PUBLIC_FOOD_WORLD06_PACKAGE_KIND}):
        raise InstallerError('This Windows installer needs a public World Settings recipe. Prepare it without Advanced development files.')
    if (metadata['kind'] == BUG_FIXES_PACKAGE_KIND) != bug_fixes_only:
        raise InstallerError('The prepared package does not match the standalone Bug Fixes selection.')
    if ((features['lan_multiplayer'] or features['navy_overhaul']) and not (bug_fixes_only or features['food_overhaul'])
            and metadata['kind'] != 'anno1503-food-installer-package'):
        raise InstallerError('This installation needs its original-game recovery package.')
    if features['bug_fixes']:
        from .ambient_sound import ambient_sound_assets

        locales = tuple(quest['locale'] for quest in quests)
        bug_fixes_version = metadata['feature_versions']['bug_fixes'] if bug_fixes_only else '1.3'
        if bug_fixes_only:
            if metadata['quests'] != quests:
                raise InstallerError('The prepared package has different King of Ore language files. Prepare it again.')
            sounds = metadata['sounds']
        else:
            sounds = ambient_sound_fingerprints(ambient_sound_assets(source, locales))
        if sounds and target.exists():
            target_sounds = ambient_sound_assets(target, locales, include_gulls=bug_fixes_version == '1.3')
            if ambient_sound_fingerprints(target_sounds) != sounds:
                raise InstallerError('The copy and source have different sound effects.')
    is_combined06 = metadata['kind'] in FOOD_WORLD06_PACKAGE_KINDS
    is_food06 = metadata['kind'] == FOOD06_PACKAGE_KIND or is_combined06
    if metadata['kind'] == FOOD06_PACKAGE_KIND and (single_world or not features['food_overhaul']):
        raise InstallerError('This Food 0.6 package is for Food-only installations. Use the combined package with World Settings.')
    city_statistics_guard = metadata.get('city_statistics_guard', False)
    if (is_food06
            and (type(city_statistics_guard) is not bool or city_statistics_guard != features['bug_fixes'])):
        raise InstallerError('The prepared Food 0.6 package has a different Bug Fixes selection. Prepare it again for the selected features.')
    if is_combined06 and not (single_world and features['food_overhaul']):
        raise InstallerError('This Food 0.6 + World Settings package requires both features. Prepare the separate Food-only or World-only package for that selection.')
    if single_world:
        if metadata.get('ingame_help', False) is not features['ingame_help']:
            raise InstallerError('The prepared World Settings package has a different In-game help selection.')
        if metadata.get('culture_buildings', False) is not culture:
            raise InstallerError('The prepared World Settings package has a different Culture Buildings selection.')
        bound_bug_fixes = metadata.get('bug_fixes_enabled', False)
        if type(bound_bug_fixes) is not bool or bound_bug_fixes != features['bug_fixes']:
            raise InstallerError('The prepared World Settings package has a different Bug Fixes selection. Prepare it again for the selected features.')
    if features['food_overhaul'] and not is_food06:
        raise InstallerError('The prepared package has a different Food version. Check the installation again to prepare Food 0.6.')
    if is_food06:
        from .alcohol import VERSION as alcohol_version
        if is_combined06 and metadata.get('alcohol_version') != alcohol_version:
            raise InstallerError('Prepare Food and World Settings again to include Vodka, Beer and Rum.')
    if Path(metadata.get('copy_root') or '').resolve() != target:
        raise InstallerError('These prepared mod files belong to another modded copy. Prepare a package for this copy.')
    if single_world:
        expected_food = (metadata['food_enabled'] if metadata['kind'] in {'anno1503-world-options-installer-package', 'anno1503-public-beta-world-package', *FOOD_WORLD06_PACKAGE_KINDS}
                         else metadata['kind'] != 'anno1503-world-only-installer-package')
        if expected_food != profile['features']['food_overhaul']:
            raise InstallerError('The prepared package has a different Food selection. Check the selected features again.')
    food = package / 'food'
    progress('Checking original-game recovery files…')
    recovery = plan_vanilla_recovery(source, food, **recovery_options)
    inventory = game_inventory(source) if not target.exists() else []
    result = dict(schema=1, source_root=str(source), copy_root=str(target), package_root=str(package),
                package_manifest_sha256=file_sha(package / 'manifest.json'),
                profile=profile, baseline='vanilla', recovery_files=len(recovery), languages=list(languages),
                copy_files=len(inventory), copy_bytes=sum(item['size'] for item in inventory),
                creates_copy=not target.exists(), checked_at=_now(), game_files_changed=False,
                food_version=requested_food_version)
    if help_files:
        result.update(help_pages=len(help_files), help_files=help_files)
    if quests:
        result.update(bug_fix_quests=quests, bug_fix_sounds=sounds,
                      bug_fixes_version=bug_fixes_version,
                      localized_bug_fixes=localized_bug_fixes)
    if is_food06:
        result.update(alcohol_version=alcohol_version, new_world_required=metadata['new_world_required'],
                      old_save_migration_supported=metadata['old_save_migration_supported'],
                      world_settings_supported=mode == 'unified' or (mode == 'navy' and features['world_settings'])
                      or metadata['world_settings_supported'])
    if city_statistics_guard is True:
        result['city_statistics_guard'] = True
    if features['navy_overhaul']:
        from .navy import VERSION
        result['navy_version'] = VERSION
    if culture or features['lan_multiplayer'] or features['navy_overhaul']:
        result['launch_mode'] = mode
    return result


def install(source_game: Path, copy_game: Path, profile: dict, *,
            baseline_dir: Path | None = None, package: Path | None = None,
            progress=lambda _: None, food_version: str | None = None) -> dict:
    from .packages import ambient_sound_fingerprints, king_of_ore_fingerprints, validate_package
    from .vanilla import apply_vanilla_recovery, verify_vanilla

    require_game_closed()
    plan = check_install(source_game, copy_game, profile, baseline_dir, package, progress,
                         food_version=food_version)
    mode = plan.get('launch_mode', 'singleplayer')
    source, root, package = (Path(plan[key]) for key in ('source_root', 'copy_root', 'package_root'))
    launcher_runtime = None
    if (getattr(sys, 'frozen', False) and (plan['profile']['features']['world_settings']
                                         or plan.get('food_version') == FOOD06_VERSION
                                         or plan['profile']['features']['lan_multiplayer'])):
        from .beta_paths import application_data
        from .frozen_runner import application_root, retain_worker
        progress('Keeping a version-matched launcher for this installation…')
        launcher_runtime = retain_worker(application_root(), application_data() / 'Launchers')
    require_game_closed()
    if plan['creates_copy']:
        clone_game(source, root, repo=REPO, progress=progress)
    recovery_options = {'localized_bug_fixes': True} if plan.get('localized_bug_fixes') else {}
    with operation_lock(root):
        marker = read_copy_marker(root)
        if marker['phase'] == 'copied':
            progress('Preparing the verified original-game baseline in the copy…')
            apply_vanilla_recovery(root, source, package / 'food', progress, **recovery_options)
            update_copy_marker(root, phase='vanilla', baseline='vanilla')
        else:
            verify_vanilla(root, package / 'food', **recovery_options)
        validate_package(package, source_game=source)
        profile = plan['profile']
        features = profile['features']
        single_world = features['world_settings'] and mode == 'singleplayer'
        kind = 'world' if single_world else 'food' if features['food_overhaul'] else None
        bug_fix_edits = ()
        if features['bug_fixes']:
            from .ambient_sound import ambient_sound_assets
            from .bug_fixes import king_of_ore_assets

            quests = king_of_ore_assets(root)
            if king_of_ore_fingerprints(quests) != plan['bug_fix_quests']:
                raise InstallerError('The copy and checked source have different King of Ore language files.')
            sounds = ()
            if plan['bug_fix_sounds']:
                sounds = ambient_sound_assets(
                    root, (quest.locale for quest in quests), include_gulls=plan['bug_fixes_version'] == '1.3',
                )
                if ambient_sound_fingerprints(sounds) != plan['bug_fix_sounds']:
                    raise InstallerError('The copy and checked source have different sound effects.')
            edit = adapter._transactions().Edit
            bug_fix_edits = (
                *(edit(quest.quest_path, quest.before, quest.after, len(quest.before)) for quest in quests),
                *(edit(sound.path, sound.before, sound.after, len(sound.before)) for sound in sounds),
            )
        if kind == 'world':
            spec = json.loads((package / 'world' / 'world_patch.json').read_bytes())
            world_marker = dict(schema=1, development_copy=True, source_root=str(source),
                                copy_root=str(root), source_exe_sha256=spec['exe_sha256'])
            marker_path = safe_child(root, WORLD_MARKER)
            if marker_path.exists() and json.loads(marker_path.read_bytes()) != world_marker:
                raise InstallerError('This copy has a conflicting World Settings marker.')
            atomic_json(marker_path, world_marker)
        prepared = None
        if kind is not None:
            prepared = adapter.prepare_edits(kind, package / kind, root,
                                             _workspace() / ('prepared-' + uuid.uuid4().hex), progress)
            if prepared['state'] != 'vanilla' or not prepared['edits']:
                raise InstallerError('Installation requires a fully verified original-game baseline.')
            prepared_names = {entry['name'].casefold() for entry in prepared['edits']}
            for bug_fix in bug_fix_edits:
                if bug_fix.name.casefold() in prepared_names:
                    raise InstallerError('Selected features modify the same game file: ' + bug_fix.name)
        require_game_closed()
        # Revalidate package contents after the isolated preparation, before publication.
        validate_package(package, source_game=source)
        if file_sha(package / 'manifest.json') != plan['package_manifest_sha256']:
            raise InstallerError('The prepared package changed after Check installation.')
        record = dict(schema=1, copy_root=str(root), source_root=str(source), baseline='vanilla',
                      status='prepared', profile=profile, package_root=str(package),
                      package_manifest_sha256=plan['package_manifest_sha256'], prepared_at=_now())
        if plan.get('food_version') is not None:
            record['food_version'] = plan['food_version']
        if plan.get('city_statistics_guard') is True:
            record['city_statistics_guard'] = True
        if features['bug_fixes']:
            record.update(bug_fixes_version=plan['bug_fixes_version'], bug_fix_quests=plan['bug_fix_quests'],
                          bug_fix_sounds=plan['bug_fix_sounds'])
        record.update(recovery_options)
        if plan.get('new_world_required'):
            record.update(new_world_required=True,
                          old_save_migration_supported=plan['old_save_migration_supported'],
                          world_settings_supported=plan['world_settings_supported'])
        if launcher_runtime is not None:
            record['launcher_runtime'] = launcher_runtime
        if 'launch_mode' in plan:
            record['launch_mode'] = mode
        if 'navy_version' in plan:
            record['navy_version'] = plan['navy_version']
        if features['food_overhaul']:
            record['alcohol_version'] = plan['alcohol_version']
        help_edits = ()
        if features['ingame_help']:
            from .ingame_help import articles
            progress('Updating the in-game help index, articles and tips…')
            pages = articles(root, features)
            if {page.name: page.fingerprint() for page in pages} != plan['help_files']:
                raise InstallerError('The in-game help files changed after preparation.')
            edit = adapter._transactions().Edit
            help_edits = tuple(edit(page.name, page.before, page.after, len(page.before)) for page in pages)
            record['help_pages'] = len(help_edits)
        if features['food_overhaul'] or features['culture_buildings'] or features['lan_multiplayer'] or features['navy_overhaul']:
            with TemporaryDirectory(prefix='overlays-', dir=_workspace()) as workspace:
                additional, multiplayer = _prepare_overlays(
                    source, root, Path(workspace), prepared, bug_fix_edits, features, mode, progress,
                )
                if features['lan_multiplayer']:
                    if (not isinstance(multiplayer, dict)
                            or multiplayer.get('unified_world', False) is not features['world_settings']):
                        raise InstallerError('The prepared runtime differs from the selected World Settings mode.')
                    record['multiplayer'] = multiplayer
                    if getattr(sys, 'frozen', False) and launcher_runtime is None:
                        raise InstallerError('The installed multiplayer profile requires a retained Windows worker.')
                require_game_closed()
                atomic_json(root / INSTALL_RECORD, record)
                journal = adapter.install_prepared(root, None, 'vanilla', progress,
                                                   additional_edits=(*additional, *help_edits))
        else:
            atomic_json(root / INSTALL_RECORD, record)
            edits = (*bug_fix_edits, *help_edits)
            additional = {'additional_edits': edits} if edits else {}
            journal = adapter.install_prepared(root, prepared, 'vanilla', progress, **additional)
        record.update(status='installed', installed_at=_now(), changed_files=len(journal['edits']))
        atomic_json(root / INSTALL_RECORD, record)
        update_copy_marker(root, phase='installed', baseline='vanilla')
        _verify_journal(root)
        return record


def _prepare_overlays(source, root, workspace, prepared, bug_fix_edits, features, mode, progress):
    from .beta_paths import compiler_path
    from .install_overlays import StagedGameEdits

    staging = workspace / 'effective'
    staging.mkdir()
    changes = StagedGameEdits(root, staging, prepared, bug_fix_edits)
    if features['culture_buildings']:
        from .culture_buildings.compose import prepare_overlay
        from .culture_buildings.reviewed import file_policy
        progress('Building Culture Buildings from the selected game files…')
        payload = prepare_overlay(changes.path, food_overhaul=features['food_overhaul'], source=source)
        policy = file_policy(features['food_overhaul'], source=source)
        if payload.keys() != policy.keys() or any((len(data), hashlib.sha256(data).hexdigest()) !=
               (policy[name]['after_size'], policy[name]['after_sha256']) for name, data in payload.items()):
            raise InstallerError('The Culture Buildings derivative differs from the reviewed files.')
        changes.apply(payload, replaces=policy.keys())
    if features['food_overhaul']:
        from .alcohol import compose
        progress('Preparing Vodka, Beer and Rum for the Tavern…')
        # World creates new files. Bug Fixes adds separate quest and sound
        # edits. Keep both outside the exact Food inventory and its backups.
        fixes = {edit.name for edit in bug_fix_edits}
        food, other = [], []
        for edit in changes.edits():
            if edit.before is None or edit.name in fixes:
                other.append(edit)
            else:
                food.append(edit)
        drinks = compose(source, root, food, compiler_path=compiler_path(),
                         culture_buildings=features['culture_buildings'],
                         city_statistics_guard=features['bug_fixes'])
        combined = (*drinks, *other)
        if not features['lan_multiplayer'] and not features.get('navy_overhaul'):
            return combined, None
        staging = workspace / 'drinks'
        staging.mkdir()
        changes = StagedGameEdits(root, staging, None, combined)
    multiplayer = None
    if features['lan_multiplayer']:
        from .multiplayer_recipe import prepare_multiplayer_payload
        progress('Preparing World Settings for both game modes…' if mode == 'unified'
                 else 'Preparing the player-hosted multiplayer runtime…')
        payload, multiplayer = prepare_multiplayer_payload(
            source, changes.read, workspace / 'multiplayer',
            world_settings=features['world_settings'], compiler_path=compiler_path(), features=features,
            candidate_path=changes.path, alcohol=features['food_overhaul'],
        )
        replaces = {name for name in payload if name in {
            'AnnoFrame.dll', 'AnnoScene.dll', 'AnnoDisplay.dll', 'AnnoWelt.dll',
            'CompLogic.dll', 'CompLogicClassic.dll', 'View.dll',
        }}
        changes.apply(payload, replaces=replaces, creates=payload.keys() - replaces)
    if features.get('navy_overhaul'):
        from .navy_install import apply_navy
        progress('Preparing Navy Overhaul, ship controls and captain skills…')
        apply_navy(source, changes, workspace, features, compiler_path())
    return changes.edits(), multiplayer


def restore(copy_game: Path, *, progress=lambda _: None, _paired=False) -> dict:
    """Restore this installer's vanilla originals; preserve saves and all backups."""
    from .vanilla import verify_vanilla

    require_game_closed()
    root = checked_path(copy_game)
    read_copy_marker(root)
    with operation_lock(root):
        record = _read_install(root)
        features = record['profile']['features'] if record else {}
        journal = _verify_journal(root, installed=False)
        if (not _paired and features.get('world_settings') and features.get('lan_multiplayer')
                and record.get('launch_mode') == 'singleplayer'):
            companion = _multiplayer_root(root)
            if companion.exists() and adapter.read_manifest(companion):
                paired_record = _read_install(companion)
                if (not paired_record or paired_record.get('profile') != record['profile']
                        or paired_record.get('source_root') != record['source_root']
                        or paired_record.get('launch_mode') != 'multiplayer'):
                    raise InstallerError('The multiplayer copy is not bound to this installation.')
                if paired_record['status'] != 'restored':
                    restore(companion, progress=progress, _paired=True)
        recovery_options = {}
        if record and record.get('localized_bug_fixes') is True:
            features = record['profile']['features']
            if (not features.get('bug_fixes') or features['food_overhaul']
                    or (features['world_settings'] and record.get('launch_mode') not in ('multiplayer', 'unified'))):
                raise InstallerError('The localized Bug Fixes backup has an incompatible selection.')
            recovery_options['localized_bug_fixes'] = True
        if record and not record['profile']['features']['food_overhaul']:
            # Check owned preimages from the journal and every unowned stock file in place.
            original_files = {}
            if features.get('culture_buildings') or record.get('launch_mode') in ('navy', 'multiplayer', 'unified'):
                tx = adapter._transactions()
                backup = tx._path(root, tx.BACKUP, target=False)
                original_files = {entry['name']: tx._path(backup, 'before/' + entry['name'], target=False)
                                  for entry in journal['edits'] if entry['existed']}
            verify_vanilla(root, REPO / 'legacy' / 'food_overhaul',
                           **({'original_files': original_files} if original_files else {}), **recovery_options)
        require_game_closed()
        state = adapter.restore(root, progress)
        if state != 'vanilla':
            raise InstallerError('The restoration journal did not return to the original game.')
        # Restoration uses the pinned source specification; the prepared package
        # is not needed to recover originals from the retained whole-file backup.
        verify_vanilla(root, REPO / 'legacy' / 'food_overhaul', **recovery_options)
        update_copy_marker(root, phase='restored', baseline='vanilla')
        if record is not None:
            record.update(status='restored', restored_at=_now())
            atomic_json(root / INSTALL_RECORD, record)
        return dict(restored=True, baseline='vanilla', copy_root=str(root),
                    backups_preserved=True, saves_changed=False)


def installed_launch_kind(record: dict | None) -> str | None:
    """Describe a supported installed route, independently of current checkboxes."""
    if not isinstance(record, dict) or record.get('status') != 'installed':
        return None
    selected = record.get('profile')
    if not isinstance(selected, dict) or not isinstance(selected.get('features'), dict):
        return None
    features = selected['features']
    mode = record.get('launch_mode')
    if features.get('navy_overhaul') or 'navy_version' in record or mode == 'navy':
        from .navy import VERSION
        from .profile import ProfileError, validate_profile
        try:
            if validate_profile(selected) != selected:
                return None
        except ProfileError:
            return None
        if (features.get('navy_overhaul') is not True or record.get('navy_version') != VERSION
                or mode != _install_mode(features)):
            return None
        if mode == 'navy':
            return None if 'multiplayer' in record else 'navy'
    if mode in ('multiplayer', 'unified'):
        multiplayer = record.get('multiplayer')
        if not isinstance(multiplayer, dict) or features.get('lan_multiplayer') is not True:
            return None
        if mode == 'unified':
            return mode if (features.get('world_settings') is True
                            and multiplayer.get('unified_world') is True) else None
        # Older paired copies predate unified_world and can have a
        # multiplayer-only World Settings runtime.
        if 'unified_world' in multiplayer and (multiplayer['unified_world'] is not False
                                               or features.get('world_settings') is not False):
            return None
        return mode
    if mode not in (None, 'singleplayer') or 'multiplayer' in record:
        return None
    if features.get('world_settings') is True:
        if record.get('food_version') == FOOD06_VERSION:
            return 'food06-world' if features.get('food_overhaul') is True else None
        return 'world'
    # Tavern builds verify every combined file in the Food launch path.
    if features.get('culture_buildings') is True and 'alcohol_version' not in record:
        return 'culture'
    if (features.get('world_settings') is False and features.get('food_overhaul') is True
            and record.get('food_version') == FOOD06_VERSION):
        return 'food06'
    if (features.get('bug_fixes') is True and features.get('food_overhaul') is False
            and features.get('world_settings') is False):
        return 'bug_fixes'
    return None


def multiplayer_launch_root(copy_game: Path) -> Path | None:
    """Return the installed multiplayer target for this setup selection."""
    root = checked_path(copy_game)
    record = _read_install(root)
    if installed_launch_kind(record) in ('multiplayer', 'unified') and read_copy_marker(root)['phase'] == 'installed':
        return root
    if (not record or record.get('status') != 'installed' or record.get('launch_mode') != 'singleplayer'
            or not record['profile']['features'].get('lan_multiplayer')
            or not record['profile']['features'].get('world_settings')):
        return None
    companion = _multiplayer_root(root)
    if not companion.exists():
        return None
    child = _read_install(companion)
    if (installed_launch_kind(child) == 'multiplayer' and child['profile'] == record['profile']
            and child['source_root'] == record['source_root'] and read_copy_marker(companion)['phase'] == 'installed'):
        return companion
    return None


def _menu_worker(record):
    from .frozen_runner import verify_retained_worker
    retained = record.get('launcher_runtime')
    if retained is None:
        raise InstallerError('This installation has no retained multiplayer worker. Restore and reinstall '
                             'with the packaged Windows Setup to enable the in-game multiplayer menu.')
    return verify_retained_worker(retained)


def launch_installed_game(copy_game: Path, *, progress=None, multiplayer=False, _unified_shortcut=False):
    """Dispatch only the exact installed copy's supported startup route."""
    root = checked_path(copy_game)
    if multiplayer:
        root = multiplayer_launch_root(root)
        if root is None:
            raise InstallerError('Install the selected Multiplayer profile before starting it.')
    marker = read_copy_marker(root)
    record = _read_install(root)
    route = installed_launch_kind(record)
    if _unified_shortcut and route != 'unified' and not (
            route == 'navy' and record['profile']['features']['world_settings']):
        raise InstallerError('This shortcut requires its original combined World Settings installation.')
    if marker['phase'] != 'installed' or route is None:
        selected = record.get('profile') if isinstance(record, dict) else None
        features = selected.get('features') if isinstance(selected, dict) else None
        if (route is None and record and record.get('status') == 'installed'
                and isinstance(features, dict) and features.get('food_overhaul') is True
                and record.get('food_version') in (None, FOOD05_VERSION)):
            raise InstallerError('Automatic Food 0.5 startup is not available here. Use your existing known-working Food 0.5 game or shortcut and its preserved startup instructions. This button supports World Settings or Food 0.6.')
        raise InstallerError('Install the selected features before starting this copy.')
    journal = _verify_journal(root)
    _verify_food06_bug_fixes(root, record, journal)
    if route == 'navy':
        from .navy_install import launch
        if _unified_shortcut and checked_path(Path(sys.executable)) != _menu_worker(record):
            raise InstallerError('This shortcut belongs to a different launcher version. Use Start Anno in Setup.')
        return launch(root, record, progress=progress)
    if route in ('world', 'food06-world'):
        return launch_world_settings(root)
    if route in ('multiplayer', 'unified'):
        from .multiplayer_recipe import launch_multiplayer, verify_multiplayer_food
        verify_multiplayer_food(record, journal)
        worker = _menu_worker(record)
        if _unified_shortcut and checked_path(Path(sys.executable)) != worker:
            raise InstallerError('This shortcut belongs to a different launcher version. Use Start Anno in Setup.')
        fixes = record.get('bug_fixes_version') if record['profile']['features'].get('bug_fixes') else None
        return launch_multiplayer(root, record.get('multiplayer'), worker, progress=progress,
                                  bug_fixes_version=fixes)
    if route == 'culture':
        return _launch_culture(root, record, journal, progress)
    if route == 'bug_fixes':
        from .bug_fixes_launch import launch_bug_fixes
        return launch_bug_fixes(root, progress=progress)
    if record.get('launcher_runtime') is not None or getattr(sys, 'frozen', False):
        return launch_retained_food06(root)
    from .food_launch import launch_food06
    return launch_food06(root, progress=progress)


def _launch_culture(root, record, journal, progress):
    from . import client_context, food_launch
    from .culture_buildings.reviewed import file_policy

    require_game_closed()
    food_launch._require_source_host()
    source = checked_path(Path(record['source_root']))
    food = json.loads(food_launch._imported_source('legacy/world_settings/food_patch.json'))
    exe_sha = food['exe_sha256']
    _, source_modules = food_launch.verified_ubisoft_native(source, food)
    entries = {entry['name']: entry for entry in journal['edits']}
    food_on = record['profile']['features']['food_overhaul']
    fixes = record.get('bug_fixes_version') if record['profile']['features'].get('bug_fixes') else None
    for name, expected in file_policy(food_on, source=source).items():
        if name not in entries or any(entries[name].get(key) != value for key, value in expected.items()):
            raise InstallerError('The installed Culture Buildings recipe differs: ' + name)
    native = {item['name']: item['sources']['vanilla'] for item in food['native_modules']}
    native['AnnoScene.dll'] = source_modules['AnnoScene.dll']
    native.update({name: entries[name]['after_sha256'] for name in native if name in entries})
    if (file_sha(safe_child(root, 'Anno1503.exe', exists=True)) != exe_sha
            or any(file_sha(safe_child(root, name, exists=True)) != digest for name, digest in native.items())):
        raise InstallerError('The installed Culture Buildings native modules differ.')
    source_probe, copy_probe = food_launch._make_probes(dict(
        package_root=REPO,
        source_inputs=food_launch.menu_observer_inputs(source, exe_sha, source_modules),
        copy_inputs=food_launch.menu_observer_inputs(root, exe_sha, native),
    ))
    try:
        return client_context.start_game(food_launch.find_registered_uri(source), source, root, source_probe,
                                         copy_probe=copy_probe, progress=progress, bug_fixes_version=fixes)
    finally:
        source_probe.close()
        copy_probe.close()


def launch_retained_food06(copy_game: Path):
    """Start Food-only through its sealed, version-owned Windows launcher."""
    from .frozen_runner import validate_package_closure, verify_retained_worker
    require_game_closed()
    root = checked_path(copy_game)
    marker = read_copy_marker(root)
    record = _read_install(root)
    if marker['phase'] != 'installed' or installed_launch_kind(record) != 'food06':
        raise InstallerError('Install the Food 0.6 Food-only profile before starting its retained launcher.')
    journal = _verify_journal(root)
    _verify_food06_bug_fixes(root, record, journal)
    retained = record.get('launcher_runtime')
    if not isinstance(retained, dict) or not isinstance(retained.get('launcher_path'), str):
        raise InstallerError('This Food installation has no retained Windows launcher. Restore and reinstall it with the current installer.')
    worker = verify_retained_worker(retained)
    package = checked_path(Path(record['package_root']))
    metadata = validate_package_closure(package, record['package_manifest_sha256'], copy_root=root)
    if metadata.get('kind') != FOOD06_PACKAGE_KIND:
        raise InstallerError('The retained Food launcher requires its exact Food-only package.')
    executable = checked_path(Path(retained['launcher_path']))
    return subprocess.Popen([str(executable), '--launch-food06', '--copy', str(root)],
                            cwd=worker.parent, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def launch_world_settings(copy_game: Path):
    """Start the guarded, explicitly bound automatic launcher, without a shell."""
    from .packages import validate_package

    require_game_closed()
    root = checked_path(copy_game)
    marker = read_copy_marker(root)
    record = _read_install(root)
    route = installed_launch_kind(record)
    if route == 'unified' or (route == 'navy' and record['profile']['features']['world_settings']):
        return launch_installed_game(root)
    if route not in ('world', 'food06-world'):
        raise InstallerError('Install World Settings on this copy before starting its launcher.')
    journal = _verify_journal(root)
    _verify_food06_bug_fixes(root, record, journal)
    package = checked_path(Path(record['package_root']))
    retained = record.get('launcher_runtime')
    if retained:
        from .frozen_runner import validate_package_closure, verify_retained_worker
        executable = verify_retained_worker(retained)
        validate_package_closure(package, record['package_manifest_sha256'], copy_root=root)
    else:
        validate_package(package, source_game=Path(marker['source_root']))
        executable = Path(sys.executable)
    config = json.loads((package / 'launcher' / 'launcher_config.json').read_bytes())
    if Path(config.get('copy_root', '')).resolve() != root:
        raise InstallerError('The automatic launcher is bound to another game copy.')
    pythonw = executable.with_name('pythonw.exe')
    if pythonw.is_file():
        executable = pythonw
    return subprocess.Popen([str(executable), '-B', str(package / 'launcher' / 'launch_world_settings.pyw')],
                            cwd=package / 'launcher', creationflags=subprocess.CREATE_NO_WINDOW)


def create_world_shortcut(copy_game: Path):
    """Create an entry for the installed version-owned launcher, without starting Anno."""
    from .packages import validate_package
    from .shortcuts import create_desktop_shortcut
    root = checked_path(copy_game)
    marker = read_copy_marker(root)
    record = _read_install(root)
    route = installed_launch_kind(record)
    if marker['phase'] != 'installed' or not (route in ('world', 'food06-world', 'unified')
            or (route == 'navy' and record['profile']['features']['world_settings'])):
        raise InstallerError('Install World Settings before creating its shortcut.')
    journal = _verify_journal(root)
    _verify_food06_bug_fixes(root, record, journal)
    retained = record.get('launcher_runtime')
    if route in ('unified', 'navy'):
        # This installation owns its World Settings runtime through the journal.
        # Its stock/Food base package has no standalone World launcher script.
        worker = _menu_worker(record)
        if not isinstance(retained.get('launcher_path'), str):
            raise InstallerError('The retained Windows Setup for this shortcut is missing.')
        executable = checked_path(Path(retained['launcher_path']))
        return create_desktop_shortcut(executable, ['--launch-unified', '--copy', str(root)], worker.parent)
    package = checked_path(Path(record['package_root']))
    if retained:
        from .frozen_runner import validate_package_closure, verify_retained_worker
        verify_retained_worker(retained)
        validate_package_closure(package, record['package_manifest_sha256'], copy_root=root)
        executable = checked_path(Path(retained['launcher_path']))
    else:
        validate_package(package, source_game=Path(marker['source_root']))
        executable = Path(sys.executable)
        windowless = executable.with_name('pythonw.exe')
        if windowless.is_file():
            executable = windowless
    return create_desktop_shortcut(executable, ['-B', str(package / 'launcher/launch_world_settings.pyw')], package / 'launcher')
