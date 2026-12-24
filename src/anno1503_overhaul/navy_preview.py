"""HE ship-founded warehouse preview. Leave gold and upkeep alone."""
import struct

from .food_supply import relocation_entries
from .world_runtime_build import RuntimeBuildError


VIEW_EXPORTS = ("navy_preview_material",)
_FUNCTION = (0x35E6D, 0x36026, 0xC4A54)
_RVA = 0x35F15
_BEFORE = bytes.fromhex("488b0633d2488bce895c2430ff90a0010000")
_GUARDS = (
    # tViewInfoSchiff_Main creates tViewBauInfo (0xa1a), assigns itself
    # as parent via property 0x387 and records its selected hull at +7f8.
    (0x6E43D, "ba1a0a0000"),
    (0x6E483, "4c8d44243048895c2438ba870300004c8b0941ff91a0000000"),
    (0x1FB84, "498b4008488981b0070000"),
    (0x6D67C, "3d001500000f85cd0000004889bdf8070000"),
    # The stock text formatter truncates positive fixed-point values.
    (0x35F27, "9941b80a0000000fb6ca488d54242003c8c1f908"),
    (0x35F78, "488b064533c0488bce418d5001ff90a0010000"),
    (0x35FC6, "488b06ba02000000488bce448d42ffff90a0010000"),
)


def apply(name, pe, edit, thunk):
    if name != "View.dll":
        return
    if (_FUNCTION not in pe.function_table() or not pe.executable(_RVA, len(_BEFORE))
            or pe.read(_RVA, len(_BEFORE)) != _BEFORE):
        raise RuntimeBuildError("Navy warehouse preview function changed.")
    base, = pe.unpack("<Q", pe.optional + 24)
    relocations = relocation_entries(pe)
    if any(rva in relocations for rva in range(_RVA - 7, _RVA + len(_BEFORE))):
        raise RuntimeBuildError("Navy warehouse preview overlaps a relocation.")
    for slot, method in ((0xA9120 + 0xA0, 0x1FB50), (0xA9120 + 0x140, 0x35E10),
                         (0xAF328 + 0xE0, 0x6D650), (0xAF328 + 0x128, 0x6E410)):
        if slot not in relocations or pe.read(slot, 8) != struct.pack("<Q", base + method):
            raise RuntimeBuildError("Navy warehouse preview class changed.")
    for rva, code in _GUARDS:
        expected = bytes.fromhex(code)
        if not pe.executable(rva, len(expected)) or pe.read(rva, len(expected)) != expected:
            raise RuntimeBuildError(f"Navy warehouse preview changed at {rva:#x}.")
    # RCX = definition, RDX = preview, R8D = material. Preserve the
    # property index on the stack and the original call's shadow space.
    setup = bytes.fromhex("488bce488bd7895c2430e8")
    displacement = thunk("navy_preview_material") - (_RVA + len(setup) + 4)
    if not -(1 << 31) <= displacement < 1 << 31:
        raise RuntimeBuildError("Navy warehouse preview call out of range.")
    replacement = setup + struct.pack("<i", displacement)
    edit(_RVA, _BEFORE, replacement.ljust(len(_BEFORE), b"\x90"))
