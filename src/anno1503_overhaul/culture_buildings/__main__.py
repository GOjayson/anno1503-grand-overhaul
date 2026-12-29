"""Build, verify, or launch a separate Culture Buildings prototype copy."""
from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import dataclass, replace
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
    live_quay: bool = False
    waterfront_set: bool = False
    ship_passage: bool = False
    placement_feedback: bool = False
    deck_outline: bool = False
    flexible_quays: bool = False
    island_quays: bool = False
    trim_quays: bool = False
    canal_quays: bool = False
    districts: bool = False
    city: bool = False
    infrastructure: bool = False
    arches: bool = False
    frontages: bool = False
    food_priority: bool = False

    def catalog(self):
        if self.venetian_water:
            from .quay import water_categories
            return water_categories(live=self.live_quay, blocks=self.waterfront_set,
                                    legacy_spans=self.waterfront_set and not self.ship_passage,
                                    legacy_blocks=not self.flexible_quays, islands=self.island_quays,
                                    trim=self.trim_quays, canals=self.canal_quays, districts=self.districts, city=self.city,
                                    frontages=self.frontages)
        return categories()

    def building_ids(self):
        targets = set(save_targets())
        if self.venetian_water:
            from .quay import CANAL_IDS, IDS, OLD_SET_IDS, SET_IDS, TRIM
            targets.update(IDS)
            if self.waterfront_set:
                targets.update(SET_IDS if self.flexible_quays else OLD_SET_IDS)
            if self.trim_quays:
                targets.add(TRIM)
            if self.canal_quays:
                targets.update(CANAL_IDS)
            if self.districts:
                from .quay import DISTRICT_IDS
                targets.update(DISTRICT_IDS)
            if self.city:
                from .compact_houses import IDS as compact_ids
                targets.update(compact_ids)
            if self.arches:
                from .quay_crossing import ARCH_IDS
                targets.update(ARCH_IDS)
            if self.frontages:
                from .waterfront_facades import IDS as facade_ids
                targets.update(facade_ids)
        return sorted(targets)

    @property
    def city_guard_hash(self) -> str | None:
        return FOOD_CITY_GUARD_HASHES.get(self.donor_modules[WORLD]) if self.profile == "on" else None

    @property
    def output_files(self) -> set[str]:
        result = set(overlay_files(installed_locales(self.original)))
        if self.city_guard_hash is not None or self.venetian_water:
            result.add(WORLD)
        if self.deck_outline:
            result.add("AnnoFrame.dll")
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


def _live_inputs(inputs, live):
    if type(live) is not bool:
        raise ValueError("Invalid live quay mode.")
    if not live:
        return inputs
    from .live_build import FRAME
    if not inputs.venetian_water or inputs.profile != "off":
        raise ValueError("The live quay trial uses a Food Overhaul off water copy.")
    _check_file(inputs.donor, "AnnoFrame.dll", FRAME)
    return replace(inputs, live_quay=True, waterfront_set=True, ship_passage=True,
                   placement_feedback=True, deck_outline=True, flexible_quays=True, island_quays=True,
                   trim_quays=True, canal_quays=True, districts=True, city=True, infrastructure=True, arches=True,
                   frontages=True, food_priority=True)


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
    policy = file_policy(inputs.profile == "on", source=inputs.original, venetian_water=inputs.venetian_water,
                         live_quay=inputs.live_quay, blocks=inputs.waterfront_set,
                         islands=inputs.island_quays, trim=inputs.trim_quays, canals=inputs.canal_quays,
                         districts=inputs.districts, city=inputs.city, arches=inputs.arches,
                         frontages=inputs.frontages)
    for name, content in _build_overlay(paths, catalog, locales, expected, food_overhaul=inputs.profile == "on",
                                        venetian_water=inputs.venetian_water, blocks=inputs.waterfront_set,
                                        arches=inputs.arches):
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
        if inputs.live_quay:
            from .live_build import compile_surface, ISLAND_OUTPUT
            from .quay_world import _construct
            world = _construct(world, food_overhaul=False, live=compile_surface(islands=True), islands=True)
            if sha256(world).hexdigest() != ISLAND_OUTPUT:
                raise ValueError("Unexpected live quay module.")
        elif inputs.venetian_water:
            from .quay_world import derive_world
            world = derive_world(world, food_overhaul=inputs.profile == "on")
        stage_file(WORLD, world)
    if inputs.deck_outline:
        from .quay_outline import derive_frame
        stage_file("AnnoFrame.dll", derive_frame(paths["AnnoFrame.dll"].read_bytes(), trim=inputs.trim_quays,
                                                 canals=inputs.canal_quays, districts=inputs.districts))
    if edits.keys() != inputs.output_files:
        raise ValueError("The staged Culture Buildings file list differs from the expected profile.")
    for name, preimage in before.items():
        _check_file(inputs.donor, name, preimage)
    return {
        "schema": 1,
        "food_overhaul": inputs.profile,
        "building_ids": inputs.building_ids(),
        "venetian_water": inputs.venetian_water,
        "live_quay": inputs.live_quay,
        "waterfront_set": inputs.waterfront_set,
        "ship_passage": inputs.ship_passage,
        "placement_feedback": inputs.placement_feedback,
        "preview_poll": inputs.placement_feedback,
        "aligned_preview": inputs.waterfront_set,
        "outlined_preview": inputs.waterfront_set,
        "deck_outline": inputs.deck_outline,
        "flexible_quays": inputs.flexible_quays,
        "island_quays": inputs.island_quays,
        "trim_quays": inputs.trim_quays,
        "canal_quays": inputs.canal_quays,
        "districts": inputs.districts,
        "city": inputs.city,
        "infrastructure": inputs.infrastructure,
        "arches": inputs.arches,
        "detailed_arches": inputs.arches,
        "bridge_elevation": inputs.arches,
        "bridge_lanes": inputs.arches,
        "frontages": inputs.frontages,
        "food_priority": inputs.food_priority,
        "producer_ownership": True,
        "building_icons": _icon_count(catalog),
        "files": edits,
    }


def build(original: Path, donor: Path, output: Path, profile: str, *,
          venetian_water=False, live_quay=False) -> Path:
    """Create and patch a new managed copy. The donor and original are read-only inputs."""
    inputs = _inputs(original, donor, profile, venetian_water=venetian_water or live_quay)
    inputs = _live_inputs(inputs, live_quay)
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
    inputs = _live_inputs(inputs, report.get("live_quay", False))
    blocks = report.get("waterfront_set", False)
    if type(blocks) is not bool or (blocks and not inputs.live_quay):
        raise ValueError("Invalid Venetian waterfront set selection.")
    passage = report.get("ship_passage", False)
    if type(passage) is not bool or (passage and not blocks):
        raise ValueError("Ship passage requires the live Venetian waterfront set.")
    feedback = report.get("placement_feedback", False)
    if type(feedback) is not bool or (feedback and not passage):
        raise ValueError("Placement feedback requires the live Venetian canal build.")
    poll = report.get("preview_poll", False)
    if type(poll) is not bool or (poll and not feedback):
        raise ValueError("Preview polling requires live placement feedback.")
    aligned = report.get("aligned_preview", False)
    if type(aligned) is not bool or (aligned and not poll):
        raise ValueError("Aligned previews require live preview polling.")
    outlined = report.get("outlined_preview", False)
    if type(outlined) is not bool or (outlined and not aligned):
        raise ValueError("Outlined previews require the aligned waterfront set.")
    deck_outline = report.get("deck_outline", False)
    if type(deck_outline) is not bool or (deck_outline and not outlined):
        raise ValueError("The deck outline requires the full-width waterfront graphics.")
    flexible = report.get("flexible_quays", False)
    if type(flexible) is not bool or (flexible and not deck_outline):
        raise ValueError("Flexible quay construction requires the deck outline.")
    islands = report.get("island_quays", False)
    if type(islands) is not bool or (islands and not flexible):
        raise ValueError("Offshore quays require the flexible waterfront set.")
    trim = report.get("trim_quays", False)
    if type(trim) is not bool or (trim and not islands):
        raise ValueError("Quay removal requires live offshore quays.")
    ownership = report.get("producer_ownership", False)
    if type(ownership) is not bool or (ownership and blocks and not trim):
        raise ValueError("Invalid producer ownership profile.")
    canals = report.get("canal_quays", False)
    if type(canals) is not bool or (canals and not (trim and ownership)):
        raise ValueError("Custom quays require the live removal and ownership profile.")
    districts = report.get("districts", False)
    if type(districts) is not bool or (districts and not canals):
        raise ValueError("Venetian districts require the live canal build.")
    city = report.get("city", False)
    if type(city) is not bool or (city and not districts):
        raise ValueError("The Venetian city requires the district build.")
    infrastructure = report.get("infrastructure", False)
    if type(infrastructure) is not bool or (infrastructure and not city):
        raise ValueError("The new bridge and berth tools require the live city build.")
    arches = report.get("arches", False)
    if type(arches) is not bool or (arches and not infrastructure):
        raise ValueError("The Venetian arches require live infrastructure.")
    detailed = report.get("detailed_arches", False)
    if type(detailed) is not bool or (detailed and not arches):
        raise ValueError("Detailed bridge models require Venetian arches.")
    elevation = report.get("bridge_elevation", False)
    if type(elevation) is not bool or (elevation and not detailed):
        raise ValueError("Bridge elevation requires the detailed Venetian arches.")
    lanes = report.get("bridge_lanes", False)
    if type(lanes) is not bool or (lanes and not elevation):
        raise ValueError("Bridge lanes require the raised walking surface.")
    frontages = report.get("frontages", False)
    if type(frontages) is not bool or (frontages and not lanes):
        raise ValueError("Venetian frontages require the current bridge lanes.")
    food_priority = report.get("food_priority", False)
    if type(food_priority) is not bool or (food_priority and not frontages):
        raise ValueError("Venetian shopping priority requires the current live waterfront.")
    inputs = replace(inputs, infrastructure=infrastructure, island_quays=islands, arches=arches,
                     frontages=frontages, food_priority=food_priority,
                     trim_quays=trim, canal_quays=canals,
                     districts=districts, city=city, waterfront_set=blocks,
                     ship_passage=passage, flexible_quays=flexible, placement_feedback=feedback,
                     deck_outline=deck_outline)
    if inputs.live_quay and not deck_outline:
        from .live_build import FRAME
        _check_file(output, "AnnoFrame.dll", FRAME)
    if marker["source_exe_sha256"] != inputs.executable:
        raise ValueError("The copy and original executable fingerprints differ.")
    edits = report.get("files")
    if (not isinstance(edits, dict) or edits.keys() != inputs.output_files
            or report.get("building_ids") != inputs.building_ids()
            or report.get("building_icons") != _icon_count(inputs.catalog())):
        raise ValueError("The copy does not have the complete Culture Buildings catalogue.")
    # Manifest counts alone cannot distinguish prior builds with the same
    # icons/IDs but different producer registration or native menu data.
    for name, policy in file_policy(profile == "on", source=inputs.original, venetian_water=water,
                                    live_quay=inputs.live_quay, blocks=blocks,
                                    legacy_spans=blocks and not passage, legacy_preview=not aligned,
                                    legacy_outline=not outlined, legacy_blocks=not flexible,
                                    islands=islands, trim=trim, canals=canals, districts=districts, city=city, arches=arches,
                                    first_arches=arches and not detailed, legacy_detailed=detailed and not elevation,
                                    legacy_elevated=elevation and not lanes, frontages=frontages,
                                    legacy_producers=not ownership).items():
        if not isinstance(edits.get(name), dict) or edits[name].get("after") != policy["after_sha256"]:
            raise ValueError(f"{name} differs from the reviewed catalogue. Build a fresh Culture Buildings copy.")
    world_hash = inputs.city_guard_hash
    if inputs.live_quay:
        from .live_build import (ARCADE_OUTPUT, BORDER_OUTPUT, CANAL_WORLD_OUTPUT, DISTRICT_WORLD_OUTPUT,
                                 ISLAND_OUTPUT, LAGOON_OUTPUT, LEGACY_ISLAND_OUTPUT, OUTPUT, RIALTO_OUTPUT,
                                 PHASE2_OUTPUT, PHASE3_OUTPUT, PHASE4_OUTPUT, PHASE56_OUTPUT,
                                 RIVA_OUTPUT, TRIM_WORLD_OUTPUT)
        world_hash = (ISLAND_OUTPUT if food_priority else RIVA_OUTPUT if frontages else
                      RIALTO_OUTPUT if elevation else
                      ARCADE_OUTPUT if arches else
                      LAGOON_OUTPUT if infrastructure else
                      DISTRICT_WORLD_OUTPUT if districts else
                      CANAL_WORLD_OUTPUT if canals else
                      TRIM_WORLD_OUTPUT if trim else LEGACY_ISLAND_OUTPUT if islands else
                      OUTPUT if flexible else BORDER_OUTPUT if poll else
                      PHASE56_OUTPUT if feedback else
                      PHASE4_OUTPUT if passage else
                      PHASE3_OUTPUT if blocks else PHASE2_OUTPUT)
    elif water:
        from .quay_world import GAME_OUTPUTS
        world_hash = GAME_OUTPUTS[profile == "on"][1]
    if world_hash is not None and edits[WORLD] != {
        "before": inputs.donor_modules[WORLD], "after": world_hash,
    }:
        raise ValueError("The copy has an unexpected AnnoWelt build.")
    if deck_outline:
        from .live_build import FRAME
        from .quay_outline import BORDER_OUTPUT, CANAL_OUTPUT, DISTRICT_OUTPUT, OUTPUT, TRIM_OUTPUT
        outline_hash = (DISTRICT_OUTPUT if districts else CANAL_OUTPUT if canals else
                        TRIM_OUTPUT if trim else OUTPUT if flexible else BORDER_OUTPUT)
        if edits["AnnoFrame.dll"] != {"before": FRAME, "after": outline_hash}:
            raise ValueError("The copy has an unexpected Venetian outline build.")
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


def launch(output: Path, progress, *, quay_profile=None, quay_language=None) -> int:
    """Relay an ordinary registered Ubisoft launch to the verified copy."""
    food_launch._require_source_host()
    require_game_closed()
    output = checked_path(output)
    inputs, modules = verify(output)
    session = None
    if inputs.live_quay and quay_profile is None:
        raise ValueError("Immediate construction requires --quay-profile with the test player's name.")
    if quay_profile is not None:
        from .quay_session import QuaySession
        session = QuaySession.prepare(quay_profile, output, inputs)
    uri = food_launch.find_registered_uri(inputs.original)
    source_probe, copy_probe = food_launch._make_probes({
        "package_root": Path(__file__).parent,
        "source_inputs": food_launch.menu_observer_inputs(inputs.original, inputs.executable, inputs.source_modules),
        "copy_inputs": food_launch.menu_observer_inputs(output, inputs.executable, modules),
    }, authorized_frame_sha=modules["AnnoFrame.dll"] if inputs.deck_outline else None)
    try:
        # A first launch of the water test copy can play the full introduction
        # twice. Give each menu its own deadline without relaxing either probe.
        timing = {"timeout": 300, "copy_timeout": 300} if inputs.venetian_water else {"timeout": 150}
        process = client_context.start_game(uri, inputs.original, output, source_probe,
                                            copy_probe=copy_probe, progress=progress, **timing)
    finally:
        source_probe.close()
        copy_probe.close()
    if session is not None:
        if inputs.live_quay:
            from threading import Thread
            from .live_pipe import serve_construction
            from .culture_menu import LANGUAGES
            packs = installed_locales(inputs.original)
            if quay_language is None and len(packs) == 1:
                quay_language = LANGUAGES[Path("Languages") / packs[0] / "Texte.dat"][0]
            if inputs.island_quays:
                from .quay_history import ShoreHistory
                session = replace(session, history=ShoreHistory(session.directory, progress, session.dimensions))
            Thread(target=serve_construction, args=(process, quay_profile, session.dimensions, progress,
                                                   (quay_language or "en") if inputs.placement_feedback else None),
                   kwargs=dict(islands=inputs.island_quays, journal=session.history,
                               infrastructure=inputs.infrastructure),
                   name="quay construction", daemon=True).start()
        session.serve(process, progress, live=inputs.live_quay)
    return process.pid


def main(argv=None) -> int:
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    builder = commands.add_parser("build", help="Create a new copy and generate its culture-building icons.")
    builder.add_argument("--original-game", type=Path, required=True)
    builder.add_argument("--donor", type=Path, required=True)
    builder.add_argument("--food-overhaul", choices=ARCHIVE_HASHES, required=True)
    builder.add_argument("--venetian-water", action="store_true",
                         help="Enable the experimental single-player quay and foundation survey.")
    builder.add_argument("--live-quay", action="store_true",
                         help="Build the Venetian construction set and immediate foundations with Food Overhaul off.")
    foundation = commands.add_parser("commission", help="Complete quay plans and pay for them in a new Add-On save.")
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
    removal = commands.add_parser("remove-quay", help="Restore the seabed under an empty quay in a new save.")
    removal.add_argument("--save", type=Path, required=True, help="Current save with the empty quay.")
    removal.add_argument("--before", type=Path, required=True, help="Earlier save of the same shore.")
    removal.add_argument("--output", type=Path, required=True, help="New .sav file.")
    removal.add_argument("--title", default="Venice - quay removed")
    launcher = commands.add_parser("launch")
    launcher.add_argument("--quay-language", choices=("de", "en", "es", "fr", "it", "nl"),
                          help="Language for live quay messages. Defaults to the sole language pack or English.")
    launcher.add_argument("--quay-profile", metavar="PLAYER",
                        help="Enable construction for this local water test player and stay open.")
    for command in (builder, foundation, waterfront, removal, commands.add_parser("verify"), launcher):
        command.add_argument("--copy", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            print(build(args.original_game, args.donor, args.copy, args.food_overhaul,
                        venetian_water=args.venetian_water, live_quay=args.live_quay))
        elif args.command == "remove-quay":
            from .quay_remove import remove
            inputs, _ = verify(args.copy)
            if not inputs.flexible_quays:
                raise ValueError("Select a flexible Venetian quay test copy.")
            remove(args.save, args.before, args.output, title=args.title,
                   archive=safe_child(args.copy, "Anlagen.addon", exists=True))
            print(f"Restored the original shoreline in {args.output}.")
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
            pid = launch(args.copy, lambda message: print(message, file=sys.stderr, flush=True),
                         quay_profile=args.quay_profile, quay_language=args.quay_language)
            if args.quay_profile is None:
                print(f"Verified Culture Buildings main menu in process {pid}.")
            else:
                print(f"Quay session ended for process {pid}.")
    except (ValueError, RuntimeError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
