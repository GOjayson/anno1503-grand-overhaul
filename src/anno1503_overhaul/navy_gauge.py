"""Use HE's proportional gauge on ship cargo tiles."""
import struct

from .world_runtime_build import RuntimeBuildError


VIEW_EXPORTS = ("navy_ship_gauge",)

# tViewInfoSchiff_HandelEigen, _HandelFremd (also used for native
# settlements), and _Main. Each sends the selected hold limit in tons.
# Leave the route sliders, warehouses and passenger readouts alone.
_SITES = (
    (0x6407B, (0x63FF8, 0x64207, 0xC6670)),
    (0x683B5, (0x6834E, 0x6855B, 0xC6B18)),
    (0x6DC88, (0x6DAA0, 0x6DF22, 0xC6EFC)),
)
_LIMIT = bytes.fromhex("babc010000 c1f808 89442428 488b03")
_DISPATCH = bytes.fromhex("ff90a0000000")


def apply(pe, edit, thunk):
    """Redirect only the existing property setter, preserving its arguments."""
    functions = pe.function_table()
    target = thunk(VIEW_EXPORTS[0])
    changes = []
    for rva, span in _SITES:
        original = _LIMIT + _DISPATCH
        if (span not in functions or not pe.executable(rva, len(original))
                or pe.read(rva, len(original)) != original):
            raise RuntimeBuildError(f"Ship gauge property changed at View.dll + {rva:#x}.")
        call = rva + len(_LIMIT)
        delta = target - (call + 5)
        if not -(1 << 31) <= delta < 1 << 31:
            raise RuntimeBuildError("Ship gauge dispatch does not fit.")
        changes.append((call, _DISPATCH, b"\xe8" + struct.pack("<i", delta) + b"\x90"))
    for change in changes:
        edit(*change)
