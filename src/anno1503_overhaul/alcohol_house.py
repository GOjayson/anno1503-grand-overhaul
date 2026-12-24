"""Bind the household and Tavern displays to the reviewed Food View module."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import struct

from . import alcohol_tavern
from .food_household import HOUSE_VTABLE
from .food_supply import relocation_entries
from .frozen_runner import source_directory
from .world_native import _align, _pe, checksum
from .world_runtime_build import PE


SOURCE = source_directory() / "native/alcohol_house.c"
_PANEL = SOURCE.with_name("alcohol_panel.c")
_HOUSE_SHA256 = "773c3900921eeed880d92de786dea283aab2e70c401c9d77d2702701e5711d4e"
_PANEL_SHA256 = "3c3650a15fca3dc680b7a345652db2d8d903d6db04f12ce52653ec8d82a7ea72"

# Preserve Food's existing summary hooks as the immediate predecessors.
# The house renderer calls them before adding its own read-only controls.
_HOUSE_HOOKS = {
    HOUSE_VTABLE + 0x128: (0xE68C0, "house_create"),
    HOUSE_VTABLE + 0xF0: (0xE6DD0, "house_layout"),
    HOUSE_VTABLE + 0xE0: (0xE6E10, "house_set"),
    HOUSE_VTABLE + 0x140: (0xE6E70, "house_tick"),
    HOUSE_VTABLE + 0x148: (0xE6EB0, "house_update"),
}
_TAVERN_HOOKS = {
    0xAD5E0 + 0x128: (0x5E870, "tavern_init"),
    0xAD5E0 + 0xF0: (0x5E7E0, "tavern_layout"),
    0xAD5E0 + 0x190: (0x5E6C0, "tavern_update"),
}


def _helpers(compiler: Path, source: Path, expected: str) -> PE:
    authored = alcohol_tavern._compile(compiler, source)
    if sha256(authored).hexdigest() != expected:
        raise ValueError(f"The compiled {source.name} differs from its reviewed fingerprint.")
    helper = PE(authored)
    if any(helper.directory(i) != (0, 0) for i in (1, 5, 13)):
        raise ValueError("Both display helpers must be import-free and position-independent.")
    return helper


def exports(view: PE, *, compiler_path: Path | None = None) -> dict[str, int]:
    """Resolve the embedded house entry points for offline instruction tests."""
    compiler = compiler_path or alcohol_tavern._COMPILER
    helper = _helpers(compiler, SOURCE, _HOUSE_SHA256)
    section = view.sections[-1]
    code, symbols = alcohol_tavern._bind_helpers(helper, section["rva"], set(), export_count=6)
    if section["name"] != ".drinks" or view.read(section["rva"], len(code)) != code:
        raise ValueError("Expected the embedded house display.")
    return symbols


def install(pe: PE, result: bytearray, compiler_path: Path | None) -> bytes:
    """Append one read-only code section without disturbing other menus."""
    compiler = compiler_path or alcohol_tavern._COMPILER
    info = _pe(bytes(result))
    section_align, file_align = struct.unpack_from("<II", result, pe.optional + 32)
    start = _align(pe.image_size, section_align)
    functions, relocations = pe.function_table(), relocation_entries(pe)
    payload = bytearray()
    for source, digest, hooks, extra in (
        (SOURCE, _HOUSE_SHA256, _HOUSE_HOOKS, {"house_drinks"}),
        (_PANEL, _PANEL_SHA256, _TAVERN_HOOKS, set()),
    ):
        helper = _helpers(compiler, source, digest)
        expected = {name for _, name in hooks.values()} | extra
        code, symbols = alcohol_tavern._bind_helpers(
            helper, start + len(payload), functions, export_count=len(expected))
        if set(symbols) != expected:
            raise ValueError(f"Unexpected {source.name} exports.")
        payload.extend(code)
        for site, (original, name) in hooks.items():
            at = pe.offset(site, 8)
            if site not in relocations or pe.unpack("<Q", at) != (info["image_base"] + original,):
                raise ValueError(f"Unexpected display virtual at {site:#x}.")
            struct.pack_into("<Q", result, at, info["image_base"] + symbols[name])

    ordered = sorted(functions)
    if any(a[1] > b[0] for a, b in zip(ordered, ordered[1:])):
        raise ValueError("Overlapping native display unwind entries.")
    pdata = start + len(payload)
    payload.extend(b"".join(struct.pack("<III", *item) for item in ordered))
    header = info["table"] + 40 * len(pe.sections)
    if header + 40 > pe.header_size or result[header:header + 40] != bytes(40):
        raise ValueError("No free display section header.")
    raw, size = _align(len(result), file_align), _align(len(payload), file_align)
    struct.pack_into("<8sIIIIIIHHI", result, header, b".drinks", len(payload), start,
                     size, raw, 0, 0, 0, 0, 0x60000020)
    struct.pack_into("<H", result, pe.pe + 6, len(pe.sections) + 1)
    struct.pack_into("<I", result, pe.optional + 4, pe.unpack("<I", pe.optional + 4)[0] + size)
    struct.pack_into("<I", result, pe.optional + 56, _align(start + len(payload), section_align))
    struct.pack_into("<II", result, pe.optional + 136, pdata, len(functions) * 12)
    result.extend(bytes(raw - len(result)) + payload + bytes(size - len(payload)))
    struct.pack_into("<I", result, pe.optional + 64, checksum(bytes(result)))
    output = bytes(result)
    checked = PE(output)
    if (checked.sections[:-1] != pe.sections or checked.function_table() != functions
            or relocation_entries(checked) != relocations
            or any(checked.directory(i) != pe.directory(i) for i in range(16) if i != 3)):
        raise ValueError("Drink displays altered unrelated native View metadata.")
    return output
