"""Reviewed History Edition ship call sites for the isolated Navy host.

The caller fingerprints the stock host and supplies a bounded edit collector
and an imported-function jump thunk in the same image. All addresses are
AnnoWelt AMD64 RVAs. No live process or file access takes place here.
"""
from __future__ import annotations

import struct

from .world_runtime_build import RuntimeBuildError


EXPORTS = ("navy_reload", "navy_launch", "navy_impact", "navy_damage",
           "navy_speed", "navy_travel", "navy_delta", "navy_shore",
           "navy_fire", "navy_attack_order", "navy_check_shore", "navy_range",
           "navy_splash", "navy_pursuit_aim", "navy_auto_aim", "navy_bearing",
           "navy_approach", "navy_conflict")

# HE retains both ships and the obstacle list in nonvolatile registers
# when it counts a potential collision. Marshal them in the leaf thunk
# so the six-byte INC and its existing jump target stay the same size.
THUNK_SETUP = {"navy_conflict": bytes.fromhex("4c89f94889fa4989f0")}  # rcx=r15, rdx=rdi, r8=rsi

# Start, end and unwind-info RVA for every modified function fragment and
# the two original direct callees that combat.c invokes at fixed RVAs.
_FUNCTIONS = (
    (0x15F7F, 0x16169, 0x10F1D4), (0x16169, 0x166EF, 0x10F1E8),
    (0x10F96, 0x11183, 0x10E494), (0x11183, 0x112FB, 0x10E4C0),
    (0x1A480, 0x1A4C7, 0x10D000), (0x1C555, 0x1C5AF, 0x10F8D4),
    (0x1C5D0, 0x1C794, 0x10F90C), (0x13C60, 0x13CE9, 0x10EEC8),
    (0x114B0, 0x11617, 0x10E508),
    (0x112FB, 0x1148D, 0x10E4D8), (0x1AF5C, 0x1B699, 0x10F74C),
    (0xD9A70, 0xD9BEF, 0x120038), (0xDACF7, 0xDB35B, 0x12023C),
    (0xD4340, 0xD46FE, 0x11FB28), (0x1B890, 0x1BB0E, 0x10F7E8),
    (0x15DA0, 0x15F37, 0x10F1A4), (0xDB37C, 0xDB8E8, 0x120264),
    (0xD38D0, 0xD39B4, 0x10EED8),
    (0x16BE3, 0x16E2C, 0x10F27C),
)

# A replacement consists of optional register setup, a normal five-byte
# call, and optional postlude. All sites already have Win64 shadow space.
_SITES = (
    # Keep HE's proximity, closing-distance and velocity checks and its
    # unconditional registration of the obstacle at 16d7b.
    (0x16D75, "ff86080c0000", "navy_conflict", "", "90"),
    (0x15FDB, "e880dcffff", "navy_reload", "", ""),
    (0x16351, "ff90e0010000", "navy_launch", "", "90"),
    # End of flight. Pass the shot in RSI instead of its figure in RCX.
    # EDX = 0x4bd and R8 = native effect record, both unchanged.
    (0x10FAB, "488b01ff9098000000", "navy_splash", "4889f1", "90"),
    (0x11129, "e882030000", "navy_impact", "", ""),
    (0x112D1, "e8da010000", "navy_impact", "", ""),
    (0x1A4B5, "e846c3ffff", "navy_damage", "", ""),
    # Auto-fire and manual ship/shore orders share the original five
    # arguments. The player ship's +1e0 slot resolves to 15f40.
    (0x1B1E7, "e854adffff", "navy_fire", "", ""),
    (0xD9BC6, "41ff92e0010000", "navy_fire", "", "9090"),
    (0xDB0C2, "41ff92e0010000", "navy_fire", "", "9090"),
    # Ordered and automatic fire. Omit only the load of world+328
    # into r10 and replace call r10. The six arguments stay unchanged.
    (0xDB3B7, "4c8b9128030000488bce48895c244048897c2448498d550c4889542428498bd748897c242041ffd2",
     "navy_pursuit_aim", "488bce48895c244048897c2448498d550c4889542428498bd748897c2420", "9090909090"),
    (0x1B0EF, "4c8b9228030000488d5424304889542428488bd6488944242041ffd2",
     "navy_auto_aim", "488d5424304889542428488bd64889442420", "9090909090"),
    (0xD9B1A, "ff9010020000", "navy_bearing", "", "90"),
    (0x1B19C, "ff9010020000", "navy_bearing", "", "90"),
    # Candidate tile of an entity attack. Preserve all seven arguments.
    (0xD3946, "4c8b90e0020000488d4424404889442430488b4310c744242800000000488944242041ffd2",
     "navy_approach", "488d4424404889442430488b4310c7442428000000004889442420", "9090909090"),
    # Preserve the three HP query arguments and supply the shot in r9.
    (0x113B6, "498b0424458bc78bd5498bccff90a8010000", "navy_shore",
     "4989f1458bc78bd5498bcc", "9090"),
    # Ship coastal order scope, direct aim check, island tile check,
    # pathfinding range. The last two read the same owner + figure pair.
    (0x1B9C7, "ff9050020000", "navy_attack_order", "", "90"),
    (0x15ED6, "41ff9218030000", "navy_check_shore", "", "9090"),
    (0xD43B1, "488b01498bd1ff90f8010000", "navy_range", "498bd1", "90909090"),
    (0xDB129, "ff90f8010000", "navy_range", "", "90"),
    # rcx = ship, eax = zero-extended tick delta. Restore xmm6 and
    # compare the native action speed to zero again before the branch.
    (0x1C5FD, "0f2e7944660f6ef00f5bf6f30f59359c370e00", "navy_delta",
     "89c2", "0f28f00f2e7f449090909090"),
    # rcx = ship (r14), edx = cargo speed percent (ebp). Resume at
    # 1c5a1 with the final speed multiplier in xmm0 for the native float store.
    (0x1C555, "498b4e104c8b0141ff9028010000", "navy_speed",
     "4c89f189ea", "9090eb3e"),
    # rcx = ship (rdi), xmm1 = native step distance (xmm3). Write back
    # remaining distance in the callee and repeat comiss xmm7,xmm0 before jb.
    (0x1C67D, "f30f104740f30f5cc30f2ff8f30f114740", "navy_travel",
     "4889f90f28cb", "0f2ff8909090"),
)


def apply(welt, edit, thunk):
    """Validate all call sites before passing same-size edits to the builder."""
    if not welt.function_table().issuperset(_FUNCTIONS):
        raise RuntimeBuildError("Navy combat function boundaries or unwind records changed.")
    for rva, expected in (
        (0x13C60, "48895c2408574883ec300f29"),
        (0x114B0, "48895c240848897424104889"),
        (0x10E5C, "8883e8000000488983f0000000488983f8000000"),
        (0x1096F, "8991fc000000"),
        (0x10A01, "488983f0000000"),
        (0x1104C, "8b86fc000000"),
        (0x1107B, "c6466b0283f8020f8573020000"),
        (0x112FB, "83f804740983f8010f852b010000"),
        (0x1C5A1, "f3410f114650"),
        (0x1C68E, "0f829e000000"),
    ):
        before = bytes.fromhex(expected)
        if not welt.executable(rva, len(before)) or welt.read(rva, len(before)) != before:
            raise RuntimeBuildError(f"Navy combat native continuation changed at {rva:#x}.")
    plan = []
    for rva, expected, name, setup, postlude in _SITES:
        before = bytes.fromhex(expected)
        if not welt.executable(rva, len(before)) or welt.read(rva, len(before)) != before:
            raise RuntimeBuildError(f"Navy combat call site changed at {rva:#x}.")
        prefix = bytes.fromhex(setup)
        offset = thunk(name) - (rva + len(prefix) + 5)
        if not -(1 << 31) <= offset < 1 << 31:
            raise RuntimeBuildError("Navy combat thunk lies outside the call range.")
        after = prefix + b"\xe8" + struct.pack("<i", offset) + bytes.fromhex(postlude)
        if len(before) != len(after):
            raise RuntimeBuildError("Navy combat instruction span changed.")
        plan.append((rva, before, after))
    for change in plan:
        edit(*change)
