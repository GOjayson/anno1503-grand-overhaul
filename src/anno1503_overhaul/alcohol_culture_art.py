"""Add the three drink sprites to the reviewed Food and Culture atlases."""

from hashlib import sha256

from . import alcohol_resources
from .culture_buildings import menu, reviewed
from .vanilla import LOCALES


# Every localized pair uses the same native artwork as the Dutch template.
_TEMPLATES = {
    path.with_suffix(".inc").as_posix(): template.with_suffix(".inc").as_posix()
    for path, template in menu.atlas_paths(LOCALES)
}
_OUTPUTS = {
    "ToolGfx/fenster.inc": (6415, "0f8ac611b41fc870b7710b5f72eeca0d260e6ce8babb0cb9dc70a620e0296ae6"),
    "ToolGfx/fenster.tex": (16365077, "518bf2ab38c5216cc812c75f99bcf68f9712c8f565078671db37f8d7d2083ef0"),
    "ToolGfx/fenster8.inc": (6299, "6a14b7dd277cd419e9ad7192bc231ed41656a6e71cfe02ddf499894d045a5609"),
    "ToolGfx/fenster8.tex": (10043880, "5a5eae6448af25244b11400c29b520409f8f33618719766445cc41961d2df427"),
    "Languages/Nl/ToolGfx/fenster.inc": (6299, "6a14b7dd277cd419e9ad7192bc231ed41656a6e71cfe02ddf499894d045a5609"),
    "Languages/Nl/ToolGfx/fenster.tex": (16031796, "fad1c4377c002056cd8a376c1c1ba25edaed39518251c2ba71768aefbf78e125"),
}
OUTPUT_SIZES = {name: size for name, (size, _) in _OUTPUTS.items()}
OUTPUT_SHA256 = {name: digest for name, (_, digest) in _OUTPUTS.items()}


def sprites(name: str, index: bytes, texture: bytes) -> tuple[bytes, bytes]:
    """Preserve the Culture grids at their named ACCESS entries.

    The native menu initializes its art IDs from the grid name and cell
    offsets. Inserting two colour and two grey icons shifts the appended
    Culture grids and their ACCESS entries by the same four frames.
    """
    if not isinstance(name, str) or name not in _TEMPLATES:
        raise ValueError("Unsupported Culture atlas name.")
    template = _TEMPLATES[name]
    names = (template, template.removesuffix(".inc") + ".tex")
    inputs = reviewed.file_policy(True)
    for path, data in zip(names, (index, texture)):
        pin = inputs[path]
        if (not isinstance(data, bytes) or len(data) != pin["after_size"]
                or sha256(data).hexdigest() != pin["after_sha256"]):
            raise ValueError("Expected the reviewed Food and Culture atlas for " + path)
    result = alcohol_resources.sprites(index, texture)
    for path, data in zip(names, result):
        if (len(data), sha256(data).hexdigest()) != _OUTPUTS[path]:
            raise ValueError("Unexpected combined Tavern and Culture atlas for " + path)
    return result
