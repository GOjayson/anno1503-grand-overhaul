"""Reviewed History Edition construction-menu input fingerprints."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
from .. import food_artwork as formats


ADDON_ORNAMENTS = "THUMBNAILZIERDE_ADDON"

VIEW_HASHES = {
    "ed1c13167d6fc9fd220f074da52bb63d396b6a11b722c48a44a2babd8c6f4aef",
    "b5af6086d34a614a31f4c30a83c9fc9b213dee186a660394dbe664776ec160b2",
}

# These are the unmodified and Food 0.6 atlases from the two reviewed hosts.
ATLAS_HASHES = {
    Path("ToolGfx/fenster.tex"): {
        "8cc32a5e92594d0f915e72329349bb2b915eb5e4ba75afcc22a86da4ef4732b8",
        "5ffe4c898d00c38d1fed3e9beda4f3c0180f6a62ee87373e940e60ac4b3509c8",
    },
    Path("ToolGfx/fenster8.tex"): {
        "f0b97e0c83f5e4fd36c2d3f21555bcbfe1b04eaa05b1e372eb17c8e0597438ec",
        "fbffe486805a4e833a40bf028a3858552bdbbb496955910401713f2d0e134203",
    },
    Path("Languages/Nl/ToolGfx/fenster.tex"): {
        "2135e79aa74e906ef25d10cf79ac98fdbd70ab40f23c851685d1ef1a4c5ca777",
        "1449f7b247176bb643ade208f4572db41cabdaa8ddb9b0a98ad0de071f7bff96",
    },
}

INDEX_HASHES = {
    Path("ToolGfx/fenster.inc"): {
        "e223b51dce9c5f693d21a40cdb0a28a824a8cbf84b147de62ee2730ce469a4c0",
        "cc095d5906ef151763d425261b2a02f6386c83de553c6c8a0515a5af5acbcd64",
    },
    Path("ToolGfx/fenster8.inc"): {
        "634341be7c876af8b27d673ded2d5d57ca4511d1f11452b384b5a7b40499220a",
        "1614fa724a3e54644a0cc025dcf0d8b4f71480df149fa8fb2f0d38b73cead602",
    },
    Path("Languages/Nl/ToolGfx/fenster.inc"): {
        "634341be7c876af8b27d673ded2d5d57ca4511d1f11452b384b5a7b40499220a",
        "1614fa724a3e54644a0cc025dcf0d8b4f71480df149fa8fb2f0d38b73cead602",
    },
}


CLASSIC_TOOLTIP_HASHES = {
    Path("Texte.dat"): "566be5386996171b1e8c9b1f02d40a035e076fcfe13c4c760de3e60db2c276b9",
    Path("Languages/Texte.dat"): "76514e30b1fff1fa32ddebddd4f6b57cb1a343546da43309daae3f9b814a1105",
    Path("Languages/Nl/Texte.dat"): "03931e5c24e43298e6a25dd2ce599825fb9e9b0aacaddac68bc26281223a182c",
}

ADDON_TOOLTIP_HASHES = {
    Path("Texte.dat"): "859734cd8a051b94103ac2e5a5d4634e7b949c3c4a77fee3cf956bfcb30cbe64",
    Path("Languages/Texte.dat"): "ca467e6bca423f1ac6d345db7fd314c68c599db868ad08877af2f2381b03ce3c",
    Path("Languages/Nl/Texte.dat"): "c6906aa2339d2dfb1147bf8af2879509561843854514c4ba73f429d463476fc0",
}


def atlas_paths(locales):
    """Map each installed atlas to its byte-identical reviewed reference."""
    for path in ATLAS_HASHES:
        if path.parts[0] == "Languages":
            for locale in locales:
                yield Path("Languages", locale, "ToolGfx", path.name), path
        else:
            yield path, path


def text_paths(locales):
    yield Path("Texte.dat")
    yield Path("Languages/Texte.dat")
    for locale in locales:
        yield Path("Languages", locale, "Texte.dat")


@dataclass(frozen=True)
class OrnamentGrid:
    table_rva: int
    cells: int
    table_sha256: str
    link_slot: int
    art: str
    tooltip: bytes
    tooltip_hashes: dict[Path, str]


# Both tables use (definition ID, writable art ID) pairs. The classic table
# has a gap before Cathedral and Flower bed. Its trailing cells have no art.
ORNAMENT_GRIDS = (
    OrnamentGrid(0xCB540, 24, "f36745463139616352cad0e30159f90571cff54a342346f568bef5c42b302927",
                 18, "THUMBNAILZIERDE", b"[TOOLTIP:BAUMENU_WIGWAMS]", CLASSIC_TOOLTIP_HASHES),
    OrnamentGrid(0xCB040, 32, "a7ca697d4dee05ae89b75cbf2c58c3f8e81d27db5603741e39a9e965bae31449",
                 30, ADDON_ORNAMENTS, b"[TOOLTIP:BAUMENU_WIGWAMS_ADDON]", ADDON_TOOLTIP_HASHES),
)


def _verified_source(path: Path, expected: set[str]) -> bytes:
    data = path.read_bytes()
    if sha256(data).hexdigest() not in expected:
        raise ValueError(f"Unrecognized prototype menu input {path.name}")
    return data


def _section(data: bytes, header: bytes) -> tuple[int, int]:
    markers = tuple(re.finditer(rb"(?m)^" + re.escape(header) + rb"\r?\n", data))
    if len(markers) != 1:
        raise ValueError(f"Expected one text section {header.decode()}")
    start = markers[0].start()
    return start, data.index(b"\n[", start) + 1
