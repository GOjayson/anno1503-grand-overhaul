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
    "ToolGfx/fenster.inc": (5831, "3b5edb9417dc4577dd4a8b8d3dda87c2d190ec8ad2fbdc2a9121a06d5b834267"),
    "ToolGfx/fenster.tex": (14884397, "07245bf587fa3634915b589a795fac38cac08619c63a5a5b33807fcc147cbd2b"),
    "ToolGfx/fenster8.inc": (5715, "91beb009ea4c43c4cc0a6d8bfff1816a6bd234052d1e13cce115d3603bf7b868"),
    "ToolGfx/fenster8.tex": (9109680, "e5d15e8fcc56e30d52bf410b3ac504bac2f7e5c5af397a511ccf2e9feba14492"),
    "Languages/Nl/ToolGfx/fenster.inc": (5715, "91beb009ea4c43c4cc0a6d8bfff1816a6bd234052d1e13cce115d3603bf7b868"),
    "Languages/Nl/ToolGfx/fenster.tex": (14551116, "17f7bcb756833b4f9df5774d375a9209c21e153736f9f23433d758c1d64f8984"),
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
