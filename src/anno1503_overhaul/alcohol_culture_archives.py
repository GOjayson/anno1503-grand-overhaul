"""Apply the three-drink recipes to the expanded Culture Buildings catalogues."""

from hashlib import sha256

from .alcohol_data import _buildings
from .culture_buildings.fountain import _archive_catalogue
from .culture_buildings.reviewed import file_policy


OUTPUT_SHA256 = {
    "Anlagen.dat": "57fe4033d97a3665d82cfdd3f714d26134cf7c3e66455292bd370b161a87e519",
    "Anlagen.classic": "0918118719e7f9ef91d63bd08cc3af1c569fae4cf15fda1a3f6f3d6de50fcc4e",
    "Anlagen.addon": "acabc86ff5b4722843f8282fdbea60b780f99fb6b9e80214a7fee85303abd619",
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
