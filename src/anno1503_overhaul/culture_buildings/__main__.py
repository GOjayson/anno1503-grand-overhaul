"""Build, verify, or launch a separate Culture Buildings prototype copy."""
from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from .compose import ARCHIVE_HASHES, RESIDENTS, _build_overlay, overlay_files
from .reviewed import file_policy, locale_texts
from .full_cultures import categories, require_endpoint_rules, save_targets
from .. import city_statistics, client_context, food_launch, installer, packages, world_runtime_build
from ..filesystem import (
    COPY_MARKER, atomic_json, checked_path, clone_game, file_sha, operation_lock,
    read_copy_marker, safe_child, update_copy_marker, validate_roots,
)
from ..food06_package import VERSION as FOOD_VERSION
from ..food_diet import FOOD06_BGRUPPEN_SHA256
from ..food_household import FOOD06_VIEW_SHA256
from ..food_supply import FOOD06_WELT_SHA256, FOOD_PROGRESSION_WELT_SHA256
from ..processes import require_game_closed
from ..vanilla import installed_locales


MANIFEST = ".culture-buildings.json"
WORLD = "AnnoWelt.dll"
FOOD_CITY_GUARD_HASHES = {
    # The first Food 0.6 build predates the combined housing progression update.
    FOOD06_WELT_SHA256: "20cda6bfdcd7b21b704e058f06aabba760b39acf8311621ec50823b4b8e76741",
    FOOD_PROGRESSION_WELT_SHA256: city_statistics.FOOD06_GUARDED_WELT_SHA256,
}


@dataclass(frozen=True)
class Inputs:
    original: Path
    donor: Path
    profile: str
    executable: str
    source_modules: dict[str, str]
    donor_modules: dict[str, str]
    residents: str
    venetian_water: bool = False

    def catalog(self):
        if self.venetian_water:
            from .quay import water_categories
            return water_categories()
        return categories()

    def building_ids(self):
        targets = set(save_targets())
        if self.venetian_water:
            from .quay import IDS
            targets.update(IDS)
        return sorted(targets)

    @property
    def city_guard_hash(self) -> str | None:
        return FOOD_CITY_GUARD_HASHES.get(self.donor_modules[WORLD]) if self.profile == "on" else None

    @property
    def output_files(self) -> set[str]:
        result = set(overlay_files(installed_locales(self.original)))
        if self.city_guard_hash is not None or self.venetian_water:
            result.add(WORLD)
        return result


def _check_file(root: Path, name: str, expected: str) -> None:
    if file_sha(safe_child(root, name, exists=True)) != expected:
        raise ValueError(f"{root.name} has an unrecognized {name}.")


def _inputs(original: Path, donor: Path, profile: str, *, venetian_water=False) -> Inputs:
    original = checked_path(original)
    donor = checked_path(donor)
    if profile not in ARCHIVE_HASHES:
        raise ValueError("Choose Food Overhaul on or off.")
    food = json.loads(food_launch._imported_source("legacy/world_settings/food_patch.json"))
    executable = food["exe_sha256"]
    _check_file(original, "Anno1503.exe", executable)
    _, source_modules = food_launch.verified_ubisoft_native(original, food)
    if profile == "on":
        marker = read_copy_marker(donor)
        record = installer._read_install(donor)
        selection = record.get("profile") if record else None
        features = selection.get("features") if isinstance(selection, dict) else None
        if (marker["phase"] != "installed" or Path(marker["source_root"]) != original
                or not record or record["status"] != "installed"
                or record.get("source_root") != str(original) or record.get("food_version") != FOOD_VERSION
                or not isinstance(features, dict)
                or features.get("food_overhaul") is not True or features.get("world_settings") is not False):
            raise ValueError("Choose a managed Food 0.6-only copy from this original game.")
        # Verify the installed files directly. A donor can predate unrelated
        # updates to the archived installer recipe without changing its bytes.
        world_hash = file_sha(safe_child(donor, WORLD, exists=True))
        if world_hash not in FOOD_CITY_GUARD_HASHES and world_hash not in FOOD_CITY_GUARD_HASHES.values():
            raise ValueError("The Food Overhaul donor has an unrecognized city statistics module.")
        donor_modules = {entry["name"]: entry["after_sha256"] for entry in food["native_modules"]}
        donor_modules.update({WORLD: world_hash, "View.dll": FOOD06_VIEW_SHA256,
                              "AnnoScene.dll": world_runtime_build.STOCK_SHA256["AnnoScene.dll"]})
        residents = FOOD06_BGRUPPEN_SHA256
    else:
        donor_modules = {entry["name"]: entry["sources"]["vanilla"] for entry in food["native_modules"]}
        donor_modules["AnnoScene.dll"] = world_runtime_build.STOCK_SHA256["AnnoScene.dll"]
        donor_modules.update({
            name: digest for name, digest in world_runtime_build.STOCK_SHA256.items()
            if name.lower().endswith(".dll") and (donor / name).is_file()
        })
        residents = food["files"][RESIDENTS]["sources"]["vanilla"]
    for name, expected in {
        "Anno1503.exe": executable, RESIDENTS: residents, **donor_modules, **ARCHIVE_HASHES[profile],
    }.items():
        _check_file(donor, name, expected)
    require_endpoint_rules(safe_child(donor, RESIDENTS, exists=True))
    if not installed_locales(original) or installed_locales(original) != installed_locales(donor):
        raise ValueError("Select an original game and a donor with matching language packs.")
    if venetian_water:
        from .quay_world import GAME_INPUTS
        if FOOD_CITY_GUARD_HASHES.get(donor_modules[WORLD], donor_modules[WORLD]) != GAME_INPUTS[profile == "on"][1]:
            raise ValueError("This world module is outside the Venetian water prototype.")
    return Inputs(original, donor, profile, executable, source_modules, donor_modules, residents, venetian_water)


def _icon_count(catalog) -> int:
    return sum(len(category.buildings) + len(category.functional) for category in catalog)


def _stage(inputs: Inputs, staged: Path) -> dict:
    paths = {}
    for name in inputs.output_files:
        paths[name] = safe_child(inputs.donor, name, exists=True)
    before = {name: file_sha(path) for name, path in paths.items()}
    edits = {}

    def stage_file(name: str, content: bytes) -> None:
        target = staged / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        edits[name] = {"before": before[name], "after": sha256(content).hexdigest()}

    catalog = inputs.catalog()
    paths[RESIDENTS] = safe_child(inputs.donor, RESIDENTS, exists=True)
    locales = installed_locales(inputs.original)
    expected = {path: effective for path, _, effective in locale_texts(inputs.original, locales, inputs.profile == "on")}
    policy = file_policy(inputs.profile == "on", source=inputs.original, venetian_water=inputs.venetian_water)
    for name, content in _build_overlay(paths, catalog, locales, expected, food_overhaul=inputs.profile == "on",
                                        venetian_water=inputs.venetian_water):
        if sha256(content).hexdigest() != policy[name]["after_sha256"]:
            raise ValueError(f"{name} differs from the reviewed build.")
        stage_file(name, content)
    city_guard_hash = inputs.city_guard_hash
    if WORLD in paths:
        world = paths[WORLD].read_bytes()
        if city_guard_hash is not None:
            world = city_statistics.bound_supply_statistics(world)
            if sha256(world).hexdigest() != city_guard_hash:
                raise ValueError("The city supply statistics fix differs from the reviewed Food Overhaul module.")
        if inputs.venetian_water:
            from .quay_world import derive_world
            world = derive_world(world, food_overhaul=inputs.profile == "on")
        stage_file(WORLD, world)
    if edits.keys() != inputs.output_files:
        raise ValueError("The staged Culture Buildings file list differs from the expected profile.")
    for name, preimage in before.items():
        _check_file(inputs.donor, name, preimage)
    return {
        "schema": 1,
        "food_overhaul": inputs.profile,
        "building_ids": inputs.building_ids(),
        "venetian_water": inputs.venetian_water,
        "building_icons": _icon_count(catalog),
        "files": edits,
    }


def build(original: Path, donor: Path, output: Path, profile: str, *, venetian_water=False) -> Path:
    """Create and patch a new managed copy. The donor and original are read-only inputs."""
    inputs = _inputs(original, donor, profile, venetian_water=venetian_water)
    _, output = validate_roots(inputs.original, output, repo=packages.ROOT)
    validate_roots(inputs.donor, output, repo=packages.ROOT)
    if os.path.lexists(output):
        raise ValueError("Choose a new output folder for Culture Buildings.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".culture-buildings-", dir=output.parent) as temporary:
        staged = Path(temporary)
        report = _stage(inputs, staged)
        marker = clone_game(inputs.donor, output, repo=packages.ROOT)
        with operation_lock(output):
            try:
                for name, digest in {RESIDENTS: inputs.residents, **inputs.donor_modules}.items():
                    _check_file(output, name, digest)
                _check_file(output, "Anno1503.exe", inputs.executable)
                for name, edit in report["files"].items():
                    _check_file(output, name, edit["before"])
                for name, edit in report["files"].items():
                    os.replace(staged / name, safe_child(output, name, exists=True))
                    _check_file(output, name, edit["after"])
                atomic_json(output / MANIFEST, report)
                marker.update(source_root=str(inputs.original), donor_root=str(inputs.donor),
                              phase="installed", culture_buildings=True)
                atomic_json(output / COPY_MARKER, marker)
            except BaseException:
                update_copy_marker(output, phase="failed")
                raise
    return output


def verify(output: Path) -> tuple[Inputs, dict[str, str]]:
    """Verify a Culture Buildings copy and reconstruct the startup module fingerprints."""
    output = checked_path(output)
    marker = read_copy_marker(output)
    if marker.get("phase") != "installed" or marker.get("culture_buildings") is not True:
        raise ValueError("Select a built Culture Buildings copy.")
    report = packages._json(packages._read(output, MANIFEST), "Culture Buildings manifest")
    profile = report.get("food_overhaul")
    donor = marker.get("donor_root")
    if report.get("schema") != 1 or not isinstance(profile, str) or not isinstance(donor, str):
        raise ValueError("The Culture Buildings manifest is incomplete.")
    water = report.get("venetian_water", False)
    if type(water) is not bool:
        raise ValueError("Invalid Venetian water prototype selection.")
    inputs = _inputs(Path(marker["source_root"]), Path(donor), profile, venetian_water=water)
    if marker["source_exe_sha256"] != inputs.executable:
        raise ValueError("The copy and original executable fingerprints differ.")
    edits = report.get("files")
    if (not isinstance(edits, dict) or edits.keys() != inputs.output_files
            or report.get("building_ids") != inputs.building_ids()
            or report.get("building_icons") != _icon_count(inputs.catalog())):
        raise ValueError("The copy does not have the complete Culture Buildings catalogue.")
    # Manifest counts alone cannot distinguish prior builds with the same
    # icons/IDs but different producer registration or native menu data.
    for name, policy in file_policy(profile == "on", source=inputs.original, venetian_water=water).items():
        if not isinstance(edits.get(name), dict) or edits[name].get("after") != policy["after_sha256"]:
            raise ValueError(f"{name} differs from the reviewed catalogue. Build a fresh Culture Buildings copy.")
    world_hash = inputs.city_guard_hash
    if water:
        from .quay_world import GAME_OUTPUTS
        world_hash = GAME_OUTPUTS[profile == "on"][1]
    if world_hash is not None and edits[WORLD] != {
        "before": inputs.donor_modules[WORLD], "after": world_hash,
    }:
        raise ValueError("The copy has an unexpected AnnoWelt build.")
    modules = dict(inputs.donor_modules)
    for name, edit in edits.items():
        if not isinstance(edit, dict) or edit.keys() != {"before", "after"}:
            raise ValueError(f"Invalid file identity in the Culture Buildings manifest: {name}")
        _check_file(inputs.donor, name, edit["before"])
        _check_file(output, name, edit["after"])
        if name in modules:
            modules[name] = edit["after"]
    for name, expected in {"Anno1503.exe": inputs.executable, RESIDENTS: inputs.residents, **modules}.items():
        _check_file(output, name, expected)
    return inputs, modules


def launch(output: Path, progress) -> int:
    """Relay an ordinary registered Ubisoft launch to the verified copy."""
    food_launch._require_source_host()
    require_game_closed()
    output = checked_path(output)
    inputs, modules = verify(output)
    uri = food_launch.find_registered_uri(inputs.original)
    source_probe, copy_probe = food_launch._make_probes({
        "package_root": Path(__file__).parent,
        "source_inputs": food_launch.menu_observer_inputs(inputs.original, inputs.executable, inputs.source_modules),
        "copy_inputs": food_launch.menu_observer_inputs(output, inputs.executable, modules),
    })
    try:
        # A first launch of the water test copy can play the full introduction
        # twice. Give each menu its own deadline without relaxing either probe.
        timing = {"timeout": 300, "copy_timeout": 300} if inputs.venetian_water else {"timeout": 150}
        process = client_context.start_game(uri, inputs.original, output, source_probe,
                                            copy_probe=copy_probe, progress=progress, **timing)
        return process.pid
    finally:
        source_probe.close()
        copy_probe.close()


def main(argv=None) -> int:
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    builder = commands.add_parser("build", help="Create a new copy and generate its culture-building icons.")
    builder.add_argument("--original-game", type=Path, required=True)
    builder.add_argument("--donor", type=Path, required=True)
    builder.add_argument("--food-overhaul", choices=ARCHIVE_HASHES, required=True)
    builder.add_argument("--venetian-water", action="store_true",
                         help="Enable the experimental single-player quay and foundation survey.")
    foundation = commands.add_parser("commission", help="Finish paid surveys in a new Add-On save.")
    foundation.add_argument("--save", type=Path, required=True)
    foundation.add_argument("--output", type=Path, required=True)
    foundation.add_argument("--title", default="Venetian foundation")
    design = foundation.add_mutually_exclusive_group()
    design.add_argument("--mooring", action="store_true",
                        help="Create a buildable stone deck with Venetian moorings and steps.")
    design.add_argument("--district", action="store_true",
                        help="Join adjacent 4x4 surveys. Leave 10 empty tiles between banks for a canal.")
    from .waterfront_preview import MAX_SAVE_BYTES, MODELS, preview
    waterfront = commands.add_parser("preview-waterfront", help="Stage a decorative waterfront in a new lab save.")
    waterfront.add_argument("--save", type=Path, required=True)
    waterfront.add_argument("--output", type=Path, required=True)
    waterfront.add_argument("--model", choices=MODELS, required=True)
    waterfront.add_argument("--island", type=int, required=True)
    waterfront.add_argument("--x", type=int, required=True, help="Local leftmost house column.")
    waterfront.add_argument("--y", type=int, required=True, help="Local first house row, with the sea at increasing Y.")
    for command in (builder, foundation, waterfront, commands.add_parser("verify"), commands.add_parser("launch")):
        command.add_argument("--copy", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            print(build(args.original_game, args.donor, args.copy, args.food_overhaul,
                        venetian_water=args.venetian_water))
        elif args.command == "commission":
            from .foundation import commission
            inputs, _ = verify(args.copy)
            if not inputs.venetian_water:
                raise ValueError("Select an experimental Venetian water copy.")
            site = commission(args.save, args.output, archive=safe_child(args.copy, "Anlagen.addon", exists=True),
                              food_overhaul=inputs.profile == "on", title=args.title,
                              mooring=args.mooring, district=args.district)
            if args.district:
                print(f"Commissioned {len(site)} surveys at {site} in {args.output}.")
            else:
                kind = "mooring quay" if args.mooring else "foundation"
                print(f"Completed a 4x4 {kind} at {site} in {args.output}.")
        elif args.command == "preview-waterfront":
            from ..world_island_rotation import definition_dimensions
            inputs, _ = verify(args.copy)
            if not inputs.venetian_water:
                raise ValueError("Select an experimental Venetian water copy.")
            source = checked_path(args.save)
            target = checked_path(args.output, exists=False)
            if source.suffix.lower() != ".sav" or target.suffix.lower() != ".sav" or target.exists():
                raise ValueError("Specify a .sav source and a new .sav destination.")
            if not source.is_file() or source.stat().st_size > MAX_SAVE_BYTES:
                raise ValueError("Expected a regular save file of at most 64 MiB.")
            archive = safe_child(args.copy, "Anlagen.addon", exists=True)
            before = source.read_bytes()
            result = preview(before, island=args.island, x=args.x, y=args.y, model=args.model,
                             dimensions=definition_dimensions(archive), food_overhaul=inputs.profile == "on")
            if source.read_bytes() != before:
                raise ValueError("The save changed during preview preparation.")
            with target.open("xb") as stream:
                stream.write(result)
            print(f"Created the {args.model} waterfront preview in {target}.")
        elif args.command == "verify":
            verify(args.copy)
            print(f"Verified Culture Buildings copy at {args.copy}.")
        else:
            pid = launch(args.copy, lambda message: print(message, file=sys.stderr, flush=True))
            print(f"Verified Culture Buildings main menu in process {pid}.")
    except (ValueError, RuntimeError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
