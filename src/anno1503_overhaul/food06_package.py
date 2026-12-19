"""Separate, closed Food 0.6 package recipe; Food 0.5 remains unchanged.

The original Food specification stays byte-exact for vanilla recovery. A
source-pinned preparation shim composes the new diet, artwork and reviewed
View and World derivatives with Food 0.5 edits before the existing transaction.
Food 0.6 is Food-only and requires a new world; it does not migrate old saves.
"""
from __future__ import annotations

import base64
from pathlib import Path, PurePosixPath
import os
import re

from . import packages as common
from .food_diet import VERSION, FOOD05_BGRUPPEN_SHA256, FOOD06_BGRUPPEN_SHA256


KIND = "anno1503-food06-installer-package"
PROFILE = "food-only-" + VERSION
VIEW_PAYLOAD = "food/native/View.food06.dll"
WELT_PAYLOAD = "food/native/AnnoWelt.food06.dll"
LOCALE_POLICY = "food/food_locales.json"
_NEW_SOURCES = {
    "food/support/food_diet.py": "src/anno1503_overhaul/food_diet.py",
    "food/support/food_artwork.py": "src/anno1503_overhaul/food_artwork.py",
}


def _view_policy() -> str:
    try:
        from .food_household import FOOD06_VIEW_SHA256
    except ImportError as exc:
        raise common.PackageError("The reviewed Food 0.6 household display is not ready.") from exc
    if not isinstance(FOOD06_VIEW_SHA256, str) or not re.fullmatch(r"[0-9a-f]{64}", FOOD06_VIEW_SHA256):
        raise common.PackageError("The Food 0.6 View derivative has not passed its build review.")
    return FOOD06_VIEW_SHA256


def _welt_policy(*, city_statistics_guard: bool = False) -> str:
    if type(city_statistics_guard) is not bool:
        raise common.PackageError("Invalid Food 0.6 city statistics selection.")
    try:
        if city_statistics_guard:
            from .city_statistics import FOOD06_GUARDED_WELT_SHA256 as digest
        else:
            from .food_supply import FOOD_PROGRESSION_WELT_SHA256 as digest
    except ImportError as exc:
        raise common.PackageError("The reviewed Food 0.6 household progression is not ready.") from exc
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise common.PackageError("The Food 0.6 World derivative has not passed its build review.")
    return digest


def _scope() -> dict:
    return dict(world_settings_supported=False, new_world_required=True,
                old_save_migration_supported=False, food05_profile_preserved=True)


def _spec(view_sha: str, welt_sha: str) -> dict:
    return dict(version=VERSION, profile=PROFILE,
                base_food_spec_sha256=common.FOOD_SPEC_SHA256,
                food05_resident_sha256=FOOD05_BGRUPPEN_SHA256,
                food06_resident_sha256=FOOD06_BGRUPPEN_SHA256,
                view_sha256=view_sha, view_payload="native/View.food06.dll",
                welt_sha256=welt_sha, welt_payload="native/AnnoWelt.food06.dll",
                scope=_scope(), actual_game_test_performed=False)


def _locale_policy(source: Path) -> dict:
    """Derive exact pins for all installed packs from the licensed source.

    The six localized UI pairs are byte-identical. Localized text is unique
    and gets its own stock and transformed SHA-256 per pack. Preserve the
    existing Dutch-only package recipe, including legacy backup recovery.
    """
    from . import vanilla
    from .food_locales import localized_food_text
    from .food_world_policy import FOOD_FILES

    try:
        locales = vanilla.installed_locales(source)
        if not any(locale != "Nl" for locale in locales):
            return {}
        result = {}
        for locale in locales:
            for suffix in ("ToolGfx/fenster.inc", "ToolGfx/fenster.tex", "Texte.dat"):
                name = f"Languages/{locale}/{suffix}"
                if locale == "Nl" or suffix != "Texte.dat":
                    result[name] = dict(FOOD_FILES["Languages/Nl/" + suffix])
                    continue
                before = common._read(source, name)
                digest = vanilla.verify_locale_text(locale, before)
                after = localized_food_text(locale, before)
                result[name] = dict(before_size=len(before), before_sha256=digest,
                                    after_size=len(after), after_sha256=common._sha(after), offset=None)
        return result
    except (ValueError, vanilla.VanillaError) as exc:
        raise common.PackageError("Cannot prepare the installed Food languages: " + str(exc)) from exc


def _worker_source(view_sha: str, welt_sha: str, *, locale_sha: str | None = None) -> bytes:
    # This source is part of the reconstructed package recipe, never supplied
    # by a downloaded provider or imported from an editable Python install.
    source = '''"""Food-only 0.6 preparation; a new world is required."""
from pathlib import Path
import hashlib
import json
import sys

PACKAGE = Path(__file__).resolve().parent
sys.path.insert(0, str(PACKAGE))
import food05_mod as base
if Path(base.__file__).resolve() != PACKAGE / 'food05_mod.py':
    raise RuntimeError('Unexpected preserved Food preparation module.')
sys.path.insert(0, str(PACKAGE / 'support'))
import food_diet
import food_artwork
for helper in (food_diet, food_artwork):
    if Path(helper.__file__).resolve() != PACKAGE / 'support' / (helper.__name__ + '.py'):
        raise RuntimeError('Unexpected Food 0.6 preparation helper.')

EXPECTED_BASE_SPEC = '@@BASE@@'
EXPECTED_VIEW = '@@VIEW@@'
EXPECTED_WELT = '@@WELT@@'
EXPECTED_SPEC = @@SPEC@@


def build_edits(root, spec, progress=print):
    raw = (PACKAGE / 'food_patch.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED_BASE_SPEC or json.loads(raw) != spec:
        raise base.fm.ModError('Food 0.6 requires its exact preserved Food 0.5 construction inputs.')
    metadata = json.loads((PACKAGE / 'food06_patch.json').read_bytes())
    if metadata != EXPECTED_SPEC:
        raise base.fm.ModError('The Food 0.6 selection or new-world policy changed.')
    view = (PACKAGE / 'native/View.food06.dll').read_bytes()
    if hashlib.sha256(view).hexdigest() != EXPECTED_VIEW:
        raise base.fm.ModError('The reviewed Food 0.6 household display changed.')
    welt = (PACKAGE / 'native/AnnoWelt.food06.dll').read_bytes()
    if hashlib.sha256(welt).hexdigest() != EXPECTED_WELT:
        raise base.fm.ModError('The reviewed Food 0.6 household supply guards changed.')
    progress('Food 0.6 requires a NEW world. Existing Food 0.5 saves are not migrated.')
@@PREPARE@@
    if state != 'vanilla':
        raise base.fm.ModError('Restore the managed copy to verified original files before installing Food 0.6.')
    indexed = {edit.name: edit for edit in edits}
    if len(indexed) != len(edits) or not {'View.dll', 'AnnoWelt.dll', 'Data/BGruppen.dat'}.issubset(indexed):
        raise base.fm.ModError('The Food 0.5 composition targets differ.')
    changed = {edit.name: edit.after for edit in edits}
    changed['View.dll'] = view
    changed['AnnoWelt.dll'] = welt
    changed['Data/BGruppen.dat'] = food_diet.transform_food05(indexed['Data/BGruppen.dat'].after)
    for index_name, texture_name in base.ui_pairs(root):
        if index_name not in indexed or texture_name not in indexed:
            raise base.fm.ModError('A Food artwork composition target is missing.')
        index, texture = indexed[index_name], indexed[texture_name]
        new_index, new_texture, proof = food_artwork.transform(
            index.before, texture.before, index.after, texture.after)
        if not isinstance(new_index, bytes) or not isinstance(new_texture, bytes) or not isinstance(proof, dict):
            raise base.fm.ModError('Food artwork preparation returned invalid outputs.')
        changed[index_name], changed[texture_name] = new_index, new_texture
    result = [base.tx.Edit(edit.name, edit.before, changed[edit.name], edit.file_size, edit.offset)
              for edit in edits if edit.before != changed[edit.name]]
    if any(not isinstance(edit.after, bytes) for edit in result):
        raise base.fm.ModError('Food 0.6 returned a mutable output.')
@@VERIFY@@    return state, result
'''
    # repr produces Python literals, including booleans; JSON does not.
    source = source.replace("@@BASE@@", common.FOOD_SPEC_SHA256).replace("@@VIEW@@", view_sha)
    source = source.replace("@@WELT@@", welt_sha).replace("@@SPEC@@", repr(_spec(view_sha, welt_sha)))
    prepare = "    state, edits = base.build_edits(root, spec, progress)"
    verify = ""
    if locale_sha is not None:
        prepare = '''    import food_locales
    if Path(food_locales.__file__).resolve() != PACKAGE / 'support' / 'food_locales.py':
        raise RuntimeError('Unexpected Food locale helper.')
    locale_bytes = (PACKAGE / 'food_locales.json').read_bytes()
    if hashlib.sha256(locale_bytes).hexdigest() != '@@LOCALE@@':
        raise base.fm.ModError('The selected Food languages changed.')
    locale_policy = json.loads(locale_bytes)
    state, edits = food_locales.build_edits(base, root, spec, progress, locale_policy)'''
        prepare = prepare.replace("@@LOCALE@@", locale_sha)
        verify = "    food_locales.verify_edits(result, locale_policy)\n"
    return source.replace("@@PREPARE@@", prepare).replace("@@VERIFY@@", verify).encode("utf-8")


def _recipe(source: str, copy: str | None, view: bytes, welt: bytes, *,
            city_statistics_guard: bool = False) -> dict[str, bytes]:
    view_pin, welt_pin = _view_policy(), _welt_policy(city_statistics_guard=city_statistics_guard)
    for name, value, pin in (("View", view, view_pin), ("World", welt, welt_pin)):
        if not isinstance(value, bytes):
            raise common.PackageError("The Food 0.6 " + name + " derivative must be immutable bytes.")
        common._require_sha(value, pin, "Food 0.6 household " + name + " derivative")
        common._amd64(value, "Food 0.6 household " + name + " derivative")
    files = common._source_recipe(copy, kinds=("food",))
    files["food/food05_mod.py"] = files["food/food_mod.py"]
    localized = _locale_policy(Path(source))
    locale_sha = None
    if localized:
        files[LOCALE_POLICY] = common._encoded(localized)
        files["food/support/food_locales.py"] = common._read(
            common.ROOT, "src/anno1503_overhaul/food_locales.py")
        locale_sha = common._sha(files[LOCALE_POLICY])
    files["food/food_mod.py"] = _worker_source(view_pin, welt_pin, locale_sha=locale_sha)
    for destination, public in _NEW_SOURCES.items():
        files[destination] = common._read(common.ROOT, public)
    files["food/food06_patch.json"] = common._encoded(_spec(view_pin, welt_pin))
    files[VIEW_PAYLOAD] = view
    files[WELT_PAYLOAD] = welt
    return files


def _manifest(source: str, copy: str | None, files: dict[str, bytes], *,
              city_statistics_guard: bool = False) -> dict:
    result = dict(schema_version=1, kind=KIND, version=VERSION, profile=PROFILE,
                  source_root=source, copy_root=copy,
                  feature_versions={"food_overhaul": VERSION},
                  base_food_spec_sha256=common.FOOD_SPEC_SHA256,
                  view_sha256=_view_policy(), welt_sha256=_welt_policy(city_statistics_guard=city_statistics_guard),
                  scope=_scope(), files={name: common._sha(value) for name, value in sorted(files.items())},
                  actual_game_test_performed=False)
    if city_statistics_guard:
        result["city_statistics_guard"] = True
    return result


def _paths(source_value, copy_value):
    if not isinstance(source_value, str) or copy_value is not None and not isinstance(copy_value, str):
        raise common.PackageError("Invalid Food 0.6 game paths.")
    source = common._checked_path(Path(source_value))
    if not source.is_dir() or str(source) != source_value:
        raise common.PackageError("The Food 0.6 source path is not a canonical directory.")
    copy = None if copy_value is None else common._checked_path(Path(copy_value), exists=False)
    if copy is not None and (str(copy) != copy_value or copy == source
                             or copy.is_relative_to(source) or source.is_relative_to(copy)):
        raise common.PackageError("Choose an independent, non-overlapping Food 0.6 copy.")
    return source, copy


def validate_food06_package(path, source_game=None):
    root = common._checked_path(Path(path))
    manifest = common._json(common._read(root, "manifest.json"), "Food 0.6 package manifest")
    if manifest.get("kind") != KIND:
        raise common.PackageError("Unknown Food 0.6 package kind.")
    city_statistics_guard = manifest.get("city_statistics_guard", False)
    if type(city_statistics_guard) is not bool:
        raise common.PackageError("Invalid Food 0.6 city statistics selection.")
    source, copy = _paths(manifest.get("source_root"), manifest.get("copy_root"))
    if source_game is not None and common._checked_path(Path(source_game)) != source:
        raise common.PackageError("This Food 0.6 package belongs to another original game.")
    files = _recipe(str(source), None if copy is None else str(copy),
                    common._read(root, VIEW_PAYLOAD), common._read(root, WELT_PAYLOAD),
                    city_statistics_guard=city_statistics_guard)
    expected = _manifest(str(source), None if copy is None else str(copy), files,
                         city_statistics_guard=city_statistics_guard)
    if common._encoded(manifest) != common._encoded(expected):
        raise common.PackageError("The Food 0.6 manifest differs from its reviewed recipe.")
    for name, value in files.items():
        if common._read(root, name) != value:
            raise common.PackageError("A Food 0.6 helper, source or payload changed: " + name)
    names = set(files) | {"manifest.json"}
    directories = {str(parent) for name in names for parent in PurePosixPath(name).parents if str(parent) != "."}
    for folder, dirs, entries in os.walk(root, followlinks=False):
        for child in dirs + entries:
            item = Path(folder) / child
            common._checked_path(item)
            relative = item.relative_to(root).as_posix()
            if item.is_dir():
                if relative not in directories:
                    raise common.PackageError("Unexpected Food 0.6 package directory: " + relative)
            elif not item.is_file() or relative not in names:
                raise common.PackageError("Unexpected Food 0.6 package file: " + relative)
    return dict(expected, root=root, path=root, food_path=root / "food", world_path=None,
                launcher_path=None, verified=True, new_world_required=True,
                old_save_migration_supported=False, world_settings_supported=False)


def _food05_native(data: bytes, spec: dict, name: str) -> bytes:
    """Reconstruct one fixed Food 0.5 native input without legacy imports."""
    matches = [item for item in spec["native_modules"] if item["name"] == name]
    if len(matches) != 1:
        raise common.PackageError("The preserved Food native module is absent or ambiguous: " + name)
    entry = matches[0]
    common._amd64(data, "source " + name)
    digest = common._sha(data)
    if digest == entry["after_sha256"]:
        return data
    if digest not in set(entry["sources"].values()) or digest not in entry["changes"]:
        raise common.PackageError("The source " + name + " is outside the preserved Food inputs.")
    change = entry["changes"][digest]
    output, occupied = bytearray(data), set()
    for patch in change["patches"]:
        at = patch["offset"]
        before, after = bytes.fromhex(patch["before"]), bytes.fromhex(patch["after"])
        if type(at) is not int or at < 0:
            raise common.PackageError("A preserved Food native patch has an invalid offset.")
        indices = set(range(at, at + len(before)))
        if (len(before) != len(after) or at + len(before) > len(data)
                or occupied & indices or data[at:at + len(before)] != before):
            raise common.PackageError("A preserved Food native preimage differs.")
        occupied.update(indices)
        output[at:at + len(before)] = after
    output += base64.b64decode(change["append_base64"], validate=True)
    result = bytes(output[:change["result_size"]])
    common._require_sha(result, entry["after_sha256"], "reconstructed Food 0.5 " + name)
    return result


def _food05_view(data: bytes, spec: dict) -> bytes:
    """Compatibility wrapper for the fixed Food 0.5 View reconstruction."""
    return _food05_native(data, spec, "View.dll")


def _build_game_from_source(source: Path) -> bytes:
    raw_spec = common._require_sha(common._read(common.ROOT, "legacy/food_overhaul/food_patch.json"),
                                   common.FOOD_SPEC_SHA256, "preserved Food specification")
    spec = common._json(raw_spec, "preserved Food specification")
    common._require_sha(common._read(source, "Anno1503.exe"), spec["exe_sha256"],
                        "supported History Edition executable")
    # Food 0.6 retains the exact Food 0.5 Game derivative.
    from .food_world_policy import FOOD_FILES
    result = _food05_native(common._read(source, "AnnoGame.dll"), spec, "AnnoGame.dll")
    return common._require_sha(result, FOOD_FILES["AnnoGame.dll"]["after_sha256"],
                               "reviewed Food 0.6 Game image")


def _build_view_from_source(source: Path, compiler: Path) -> tuple[bytes, dict]:
    raw_spec = common._require_sha(common._read(common.ROOT, "legacy/food_overhaul/food_patch.json"),
                                   common.FOOD_SPEC_SHA256, "preserved Food specification")
    spec = common._json(raw_spec, "preserved Food specification")
    exe = common._read(source, "Anno1503.exe")
    common._require_sha(exe, spec["exe_sha256"], "supported History Edition executable")
    food05 = _food05_view(common._read(source, "View.dll"), spec)
    from .food_household import build_view
    return build_view(food05, compiler)


def _guard_welt(welt: bytes) -> bytes:
    from .city_statistics import bound_supply_statistics

    common._require_sha(welt, _welt_policy(), "Food 0.6 city statistics base")
    return common._require_sha(
        bound_supply_statistics(welt), _welt_policy(city_statistics_guard=True),
        "Food 0.6 guarded city statistics derivative",
    )


def _build_welt_from_source(source: Path, *, city_statistics_guard: bool = False) -> tuple[bytes, dict]:
    raw_spec = common._require_sha(common._read(common.ROOT, "legacy/food_overhaul/food_patch.json"),
                                   common.FOOD_SPEC_SHA256, "preserved Food specification")
    spec = common._json(raw_spec, "preserved Food specification")
    common._require_sha(common._read(source, "Anno1503.exe"), spec["exe_sha256"],
                        "supported History Edition executable")
    food05 = _food05_native(common._read(source, "AnnoWelt.dll"), spec, "AnnoWelt.dll")
    from .food_supply import build_progression_welt

    welt, proof = build_progression_welt(food05)
    if city_statistics_guard:
        welt = _guard_welt(welt)
        proof = dict(proof, city_statistics_guard_sha256=common._sha(welt))
    return welt, proof


def prepare_food06_package(output_dir, source_game, copy_game=None, *,
                           compiler_path=None, city_statistics_guard: bool = False):
    """Build reviewed Food-only inputs in a fresh folder, never in the game."""
    view_pin, welt_pin = _view_policy(), _welt_policy(city_statistics_guard=city_statistics_guard)
    source, copy = _paths(str(common._checked_path(Path(source_game))),
                          None if copy_game is None else str(common._checked_path(Path(copy_game), exists=False)))
    output = common._package_output(output_dir, source, copy)
    if compiler_path is None:
        from .beta_paths import compiler_path as find_compiler
        compiler_path = find_compiler()
    compiler = common._checked_path(Path(compiler_path))
    if not compiler.is_file():
        raise common.PackageError("Select the reviewed Food 0.6 compiler executable.")
    view, proof = _build_view_from_source(source, compiler)
    if not isinstance(proof, dict):
        raise common.PackageError("The Food household build returned no review proof.")
    common._require_sha(view, view_pin, "compiled Food 0.6 household display")
    welt, supply_proof = _build_welt_from_source(source)
    if not isinstance(supply_proof, dict):
        raise common.PackageError("The Food household supply build returned no review proof.")
    if city_statistics_guard:
        welt = _guard_welt(welt)
    common._require_sha(welt, welt_pin, "reviewed Food 0.6 household progression")
    files = _recipe(str(source), None if copy is None else str(copy), view, welt,
                    city_statistics_guard=city_statistics_guard)
    files["manifest.json"] = common._encoded(_manifest(
        str(source), None if copy is None else str(copy), files, city_statistics_guard=city_statistics_guard,
    ))
    return common._publish(files, output, source)
