"""Compose Culture Buildings with reviewed stock or Food 0.6 game inputs."""

from collections.abc import Callable, Iterator
from hashlib import sha256
from pathlib import Path

from ..filesystem import checked_path, file_sha
from ..food_world_policy import FOOD_FILES
from .culture_menu import CultureCategory, _build_view, _plan_selector, _selector
from .fountain import _entry_id, append_entries
from .full_cultures import archive_entries, categories, require_endpoint_rules, save_targets
from .menu import atlas_paths, text_paths
from .reviewed import file_policy, locale_texts
from .waterfront import derive_game


RESIDENTS = "Data/BGruppen.dat"
ARCHIVES = ("Anlagen.dat", "Anlagen.addon", "Anlagen.classic")


def menu_files(locales):
    files = {"View.dll", *(path.as_posix() for path in text_paths(locales))}
    for path, _ in atlas_paths(locales):
        files.update((path.as_posix(), path.with_suffix(".inc").as_posix()))
    return frozenset(files)


def overlay_files(locales):
    return menu_files(locales).union(ARCHIVES, {"AnnoGame.dll"})


OVERLAY_OUTPUTS = overlay_files(("Nl",))
OVERLAY_INPUTS = OVERLAY_OUTPUTS | {RESIDENTS}
CULTURE_VIEW_SHA256 = {food: file_policy(food)["View.dll"]["after_sha256"] for food in (False, True)}

ARCHIVE_HASHES = {
    profile: {name: FOOD_FILES[name][key] for name in ARCHIVES}
    for profile, key in (("off", "before_sha256"), ("on", "after_sha256"))
}


def derive_view(image: bytes, *, food_overhaul: bool) -> bytes:
    """Reproduce the exact reviewed Culture View without preparing its other assets."""
    source_key = "after_sha256" if food_overhaul else "before_sha256"
    if sha256(image).hexdigest() != FOOD_FILES["View.dll"][source_key]:
        raise ValueError("Culture Buildings requires the exact base View image.")
    selector = _selector(categories())
    output = _build_view(image, selector.grids, selector=selector)
    if sha256(output).hexdigest() != CULTURE_VIEW_SHA256[food_overhaul]:
        raise ValueError("The derived Culture Buildings View differs from the reviewed image.")
    return output


def _build_overlay(
    paths: dict[str, Path], catalog: tuple[CultureCategory, ...],
    locales=("Nl",), expected_texts=None, *, food_overhaul: bool, venetian_water=False, blocks=False, arches=False,
) -> Iterator[tuple[str, bytes]]:
    require_endpoint_rules(paths[RESIDENTS])
    game = paths["AnnoGame.dll"].read_bytes()
    if venetian_water:
        from .quay import IDS, water_entries
        from .waterfront import _construct
        yield "AnnoGame.dll", _construct(game, food_overhaul=food_overhaul, venetian_water=True, blocks=blocks)
    else:
        yield "AnnoGame.dll", derive_game(game, food_overhaul=food_overhaul)
    trim = canals = districts = False
    if blocks:
        from .quay import CANAL_IDS, DISTRICT_IDS, TRIM
        tools = {item.ident for item in catalog[0].functional}
        trim = TRIM in tools
        canals = bool(tools.intersection(CANAL_IDS))
        if canals and (not trim or not tools.issuperset(CANAL_IDS)):
            raise ValueError("Incomplete Venetian canal tool set.")
        districts = bool(tools.intersection(DISTRICT_IDS))
        if districts and (not canals or not tools.issuperset(DISTRICT_IDS)):
            raise ValueError("Incomplete Venetian district tool set.")
    city = catalog[0].city
    if arches and not (city and blocks and venetian_water and not food_overhaul):
        raise ValueError("The Venetian arches require a live Food Off city.")
    if city and not districts:
        raise ValueError("The Venetian city requires the district build.")
    menu = _plan_selector(paths.__getitem__, catalog, render_buildings=True,
                          locales=locales, expected_texts=expected_texts, venetian_water=venetian_water)
    for path, content in menu.items():
        if blocks and path.as_posix() == "View.dll":
            from .quay_prices import derive_view as price_view
            content = price_view(content, trim=trim, canals=canals, districts=districts, city=city)
        yield path.as_posix(), content

    declared_ids = set(save_targets())
    if venetian_water:
        declared_ids.update(IDS)
    if blocks:
        from .block_models import block_entries
        from .canal_houses import house_entries
        from .quay import SET_IDS
        from .waterfront_set import waterfront_entries
        declared_ids.update(SET_IDS)
        if trim:
            declared_ids.add(TRIM)
        if canals:
            declared_ids.update(CANAL_IDS)
        if districts:
            from .district_catalog import district_entries
            declared_ids.update(DISTRICT_IDS)
        if city:
            from . import compact_houses
            declared_ids.update(compact_houses.IDS)
        if arches:
            from .bridge_models import arch_entries
            from .quay_crossing import ARCH_IDS
            from . import waterfront_facades
            declared_ids.update(ARCH_IDS)
            declared_ids.update(waterfront_facades.IDS)
    for name in ARCHIVES:
        path = paths[name]
        additions = archive_entries(path)
        if venetian_water:
            additions += water_entries(path)
        if blocks:
            additions += (block_entries(path, trim=trim, canals=canals, districts=districts)
                          + waterfront_entries(path, raised_lanes=arches)
                          + tuple(house_entries(path, additions, districts=districts)))
            if districts:
                additions += tuple(district_entries(path))
            if city:
                additions += tuple(compact_houses.entries(path))
            if arches:
                additions += arch_entries(path, additions)
                additions += waterfront_facades.entries(path)
        if {_entry_id(entry) for entry in additions} != declared_ids:
            raise ValueError(f"The building IDs in {name} differ from the menu.")
        catalogue = append_entries(path, additions)
        if venetian_water:
            from .survey_model import append_survey_textures
            catalogue = append_survey_textures(path, catalogue)
        yield name, catalogue


def prepare_overlay(resolve: Callable[[str], Path], *, food_overhaul: bool,
                    source: Path | None = None) -> dict[str, bytes]:
    """Build final replacements from the effective stock or Food 0.6 files.

    The caller resolves every input to its plain source or already staged file.
    Archive paths retain the game filename because the native definitions differ
    between the three archives. All paths are read-only. The installer owns the
    transaction and any separately selected Bug Fixes changes.
    """
    locales = ("Nl",)
    expected_texts = {}
    if source is not None:
        from ..vanilla import installed_locales
        locales = installed_locales(source)
        expected_texts = {path: effective for path, _, effective in locale_texts(source, locales, food_overhaul)}
    outputs = overlay_files(locales)
    paths = {name: checked_path(resolve(name)) for name in sorted(outputs | {RESIDENTS})}
    expected = "after_sha256" if food_overhaul else "before_sha256"
    hashes = {name: FOOD_FILES[name][expected] for name in paths if name in FOOD_FILES}
    for path, template in atlas_paths(locales):
        for suffix in (".inc", ".tex"):
            hashes[path.with_suffix(suffix).as_posix()] = FOOD_FILES[template.with_suffix(suffix).as_posix()][expected]
    hashes.update({path.as_posix(): sha256(data).hexdigest() for path, data in expected_texts.items()})

    def verify_inputs() -> None:
        for name, path in paths.items():
            if name in ARCHIVES and path.name.casefold() != name.casefold():
                raise ValueError(f"Stage the Culture Buildings archive as {name}.")
            if file_sha(path) != hashes[name]:
                profile = "Food 0.6" if food_overhaul else "original-game"
                raise ValueError(f"Culture Buildings requires the reviewed {profile} input for {name}.")

    verify_inputs()
    result = dict(_build_overlay(paths, categories(), locales, expected_texts, food_overhaul=food_overhaul))
    policy = file_policy(food_overhaul, source=source)
    if result.keys() != outputs or policy.keys() != outputs:
        raise ValueError("The Culture Buildings overlay does not cover the reviewed game files.")
    for name, expected_output in policy.items():
        content = result[name]
        if (len(content) != expected_output["after_size"]
                or sha256(content).hexdigest() != expected_output["after_sha256"]):
            raise ValueError(f"Culture Buildings produced an unexpected {name} output.")
    verify_inputs()
    return result
