"""Apply the three-drink recipes to the expanded Culture Buildings catalogues."""

from hashlib import sha256

from .alcohol_data import _buildings
from .culture_buildings.fountain import _archive_catalogue
from .culture_buildings.reviewed import file_policy


OUTPUT_SHA256 = {
    "Anlagen.dat": "897729ab9798e32569068184d4a3f31ae739fc1241a4e5ea1c196f7dd1887697",
    "Anlagen.classic": "ec6759ef2f75df92eaed599d54fc3750f2da2afe581ae8428b39cbc019271262",
    "Anlagen.addon": "98068380612dd60d234e5b24f1dc2597176e065e3f5b5b8b619d8e07fe6f611f",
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
