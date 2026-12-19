"""Apply the three-drink recipes to the expanded Culture Buildings catalogues."""

from hashlib import sha256

from .alcohol_data import _buildings
from .culture_buildings.fountain import _archive_catalogue
from .culture_buildings.reviewed import file_policy


OUTPUT_SHA256 = {
    "Anlagen.dat": "cfb63a9ad8b2ec5e4da6d141ab1be672fcaa95167aa77758621464c721b45282",
    "Anlagen.classic": "6a1ba1f91e278426f77de554816fc160752d32d25580a9ce03fd706ff6b43b9b",
    "Anlagen.addon": "644bfb3ea16d3a96fb1125e3eb54fdc15c3a391aa5456c103089762482ffcdcd",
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
