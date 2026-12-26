"""Pair each verified World Settings runtime with its activation reader."""

from . import packages as common
from .world_options_snapshot import LIVING_SETTINGS_SIZE, LIVING_SNAPSHOT_SIZE, LEGACY_SNAPSHOT_SIZE, SETTINGS_SIZE


_V6_READER = 'e769ec977cf99dafc294dd29073b35ae817aaad37c29a86fdee8cfb0843dfbca'


def current_food_preview(alcohol, version):
    """Pre-drinks and earlier Tavern builds keep their original native ABI."""
    from .food_world_runtime import _previous_drinks

    return alcohol and not _previous_drinks(alcohol, version)


def stage_preview_reader(files, *, geography):
    """Stage an importable flat script and return its matching package sizes."""
    path = 'world/activation/preview_snapshot.py'
    if geography:
        reader = common._read(common.ROOT, 'src/anno1503_overhaul/world_options_snapshot.py')
        # The preserved activation script imports this constant to allocate
        # the remote copy buffer before requesting any preview bytes.
        files[path] = reader + b'\nSNAPSHOT_SIZE = LIVING_SNAPSHOT_SIZE\n'
        return dict(settings_size=LIVING_SETTINGS_SIZE, preview_size=LIVING_SNAPSHOT_SIZE)
    # Older package recipes compare every helper byte during restoration.
    reader = common._read(common.ROOT, 'src/anno1503_overhaul/world_options_snapshot_v6.py')
    files[path] = common._require_sha(reader, _V6_READER, 'frozen v6 preview reader')
    return dict(settings_size=SETTINGS_SIZE, preview_size=LEGACY_SNAPSHOT_SIZE)
