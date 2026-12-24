"""Apply the three-drink recipes to the expanded Culture Buildings catalogues."""

from hashlib import sha256

from .alcohol_data import _buildings
from .culture_buildings.fountain import _archive_catalogue
from .culture_buildings.reviewed import file_policy


OUTPUT_SHA256 = {
    "Anlagen.dat": "7ed776279f0a1a9420cc7e720f36fdfb1d2af2d2980ae0c399fa037bd1c1c147",
    "Anlagen.classic": "fdb6477757b0a39a5bf7f2897ebb6ce6e02faa757315e2148ba246215d2c3b04",
    "Anlagen.addon": "2c4c8298472de0f90684d4224c7583d0399662982d52beee8a14dad11281fee8",
}
_CULTURE = file_policy(True)
OUTPUT_SIZES = {name: _CULTURE[name]["after_size"] for name in OUTPUT_SHA256}


def transform_archive(name: str, data: bytes) -> bytes:
    """Derive a whole-file replacement from a verified Culture + Food archive."""
    if (not isinstance(name, str) or name not in OUTPUT_SHA256 or not isinstance(data, bytes)
            or len(data) != OUTPUT_SIZES[name] or sha256(data).hexdigest() != _CULTURE[name]["after_sha256"]):
        raise ValueError("Expected the reviewed Culture Buildings archive with Food 0.6.")

    # Culture adds sorted entries inside ANLAGEN, changing the catalogue length.
    # Its Pirate small farm and Tavern already use the correct player templates.
    # Only the standard Brewery and Distillery change what they produce.
    start, end = _archive_catalogue(data)
    updated = _buildings(data[start:end])
    with memoryview(data) as original:
        result = b"".join((original[:start], updated, original[end:]))
    if len(result) != OUTPUT_SIZES[name] or sha256(result).hexdigest() != OUTPUT_SHA256[name]:
        raise ValueError(f"Unexpected three-drink Culture archive for {name}.")
    return result
