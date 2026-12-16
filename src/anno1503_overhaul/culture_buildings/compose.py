"""Compose Culture Buildings with reviewed stock or Food 0.6 game inputs."""

from collections.abc import Callable, Iterator
from hashlib import sha256
from pathlib import Path

from ..filesystem import checked_path, file_sha
from ..food_world_policy import FOOD_FILES
from .culture_menu import LANGUAGES, CultureCategory, _build_view, _plan_selector, _selector
from .fountain import _entry_id, append_entries
from .full_cultures import archive_entries, categories, require_endpoint_rules, save_targets
from .menu import ATLAS_HASHES, INDEX_HASHES
from .reviewed import file_policy


RESIDENTS = "Data/BGruppen.dat"
ARCHIVES = ("Anlagen.dat", "Anlagen.addon", "Anlagen.classic")
MENU_FILES = frozenset({"View.dll", *(path.as_posix() for path in (*ATLAS_HASHES, *INDEX_HASHES, *LANGUAGES))})
OVERLAY_OUTPUTS = MENU_FILES.union(ARCHIVES)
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
) -> Iterator[tuple[str, bytes]]:
    require_endpoint_rules(paths[RESIDENTS])
    for path, content in _plan_selector(paths.__getitem__, catalog, render_buildings=True).items():
        yield path.as_posix(), content

    declared_ids = set(save_targets())
    for name in ARCHIVES:
        path = paths[name]
        additions = archive_entries(path)
        if {_entry_id(entry) for entry in additions} != declared_ids:
            raise ValueError(f"The building IDs in {name} differ from the menu.")
        yield name, append_entries(path, additions)


def prepare_overlay(resolve: Callable[[str], Path], *, food_overhaul: bool) -> dict[str, bytes]:
    """Build final replacements from the effective stock or Food 0.6 files.

    The caller resolves every input to its plain source or already staged file.
    Archive paths retain the game filename because the native definitions differ
    between the three archives. All paths are read-only. The installer owns the
    transaction and any separately selected Bug Fixes changes.
    """
    expected = "after_sha256" if food_overhaul else "before_sha256"
    paths = {name: checked_path(resolve(name)) for name in sorted(OVERLAY_INPUTS)}

    def verify_inputs() -> None:
        for name, path in paths.items():
            if name in ARCHIVES and path.name.casefold() != name.casefold():
                raise ValueError(f"Stage the Culture Buildings archive as {name}.")
            if file_sha(path) != FOOD_FILES[name][expected]:
                profile = "Food 0.6" if food_overhaul else "original-game"
                raise ValueError(f"Culture Buildings requires the reviewed {profile} input for {name}.")

    verify_inputs()
    result = dict(_build_overlay(paths, categories()))
    policy = file_policy(food_overhaul)
    if result.keys() != OVERLAY_OUTPUTS or policy.keys() != OVERLAY_OUTPUTS:
        raise ValueError("The Culture Buildings overlay does not cover the reviewed game files.")
    for name, expected_output in policy.items():
        content = result[name]
        if (len(content) != expected_output["after_size"]
                or sha256(content).hexdigest() != expected_output["after_sha256"]):
            raise ValueError(f"Culture Buildings produced an unexpected {name} output.")
    verify_inputs()
    return result
