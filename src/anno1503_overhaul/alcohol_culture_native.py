"""Compose the three-drink inventory with the two Culture construction menus.

Both inputs have already passed the ordinary Food and Culture builders. The
combined profile has its own fingerprints. Neither standalone profile accepts
these outputs as a substitute for its native modules.
"""

from hashlib import sha256
from pathlib import Path

from . import alcohol_data, alcohol_display
from .culture_buildings.reviewed import file_policy
from .food_supply import relocation_entries
from .world_runtime_build import PE


OUTPUT_SHA256 = {
    "AnnoGame.dll": "7b315417b0fd0bc21c79d06a9767b3314d25dc4a2074ef138c836b7480353328",
    "View.dll": "cc7fabc0cc65443933a83a7bb3ad7ee859349223c9278db86b8ec4de052b74e3",
}
OUTPUT_SIZES = {"AnnoGame.dll": 184832, "View.dll": 1066496}


def _compose(name: str, data: bytes, *, compiler_path: Path | None = None) -> bytes:
    expected = file_policy(True)[name]
    if (not isinstance(data, bytes) or len(data) != expected["after_size"]
            or sha256(data).hexdigest() != expected["after_sha256"]):
        raise ValueError(f"Expected the exact Food 0.6 + Culture Buildings {name}.")

    game = name == "AnnoGame.dll"
    output = (alcohol_data._game(data) if game else
              alcohol_display._apply_view(data, compiler_path=compiler_path))
    if len(output) != OUTPUT_SIZES[name] or sha256(output).hexdigest() != OUTPUT_SHA256[name]:
        raise ValueError(f"Unexpected Tavern + Culture Buildings output for {name}.")

    # AnnoGame gains two good-name relocations. View adds a display section
    # and keeps every Culture entry in its expanded unwind table.
    before, after = PE(data), PE(output)
    extra = {0x22490, 0x22498} if game else set()
    old, new = before.function_table(), after.function_table()
    if ((game and (after.image_size != before.image_size or old != new))
            or (not game and (after.sections[:-1] != before.sections or not old < new
                              or after.sections[-1]["name"] != ".drinks"))
            or relocation_entries(after) != relocation_entries(before) | extra
            or any(before.directory(i) != after.directory(i) for i in range(16)
                   if i != (5 if game else 3))):
        raise ValueError(f"Unexpected change to native Culture Buildings metadata in {name}.")
    return output


def transform_game(data: bytes) -> bytes:
    """Add the drink names while retaining waterfront placement and trade upgrades."""
    return _compose("AnnoGame.dll", data)


def transform_view(data: bytes, *, compiler_path: Path | None = None) -> bytes:
    """Apply consumer inventory and Tavern changes alongside the Culture menus."""
    return _compose("View.dll", data, compiler_path=compiler_path)
