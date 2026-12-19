"""Apply the three-drink recipes to the expanded Culture Buildings catalogues."""

from hashlib import sha256

from .alcohol_data import _buildings
from .culture_buildings.fountain import _archive_catalogue
from .culture_buildings.reviewed import file_policy


OUTPUT_SHA256 = {
    "Anlagen.dat": "d162d3f6de6907f49e1c47658a99bb272e82ccf8a1a97f87a7100597983f33a3",
    "Anlagen.classic": "922a4e909eee7bdd65c6021c119e02a2bd017b80be9593920c73a76339356b3f",
    "Anlagen.addon": "5c16bcde545833848dff9dc66008e1f9a5d97192b95cb8aff7956826126b62ec",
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
