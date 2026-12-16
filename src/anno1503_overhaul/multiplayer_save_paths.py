"""Verify the ANSI profile and the file-only callers of OBJCAPS_PROFILE."""

from hashlib import sha256

from .world_runtime_build import PE


PROFILE_GETTER = 0xA2A22
SAVE_PATH_CALLS = ((PROFILE_GETTER, bytes.fromhex("4983c00841c60000"), "AnnoTrialSaveProfile"),)


def save_profile_arguments(address: int) -> bytes:
    # The existing initialization hooks reconstruct the game ID themselves.
    # Pass the original local ANSI name in the unused RDX, before it expires.
    if address == 0x4AE97:
        return bytes.fromhex("488bd3")  # mov rdx, rbx
    if address == 0x494CE:
        return bytes.fromhex("488bd5")  # mov rdx, rbp
    return b""


def verified_save_path_calls(frame: bytes, world: bytes, view: bytes):
    """Prove the calling conventions on the effective Food/Culture images too."""
    frame, world, view = PE(frame), PE(world), PE(view)
    # From GetLocalAccountUserName through the final instruction before each
    # existing init hook, including both small-string and heap cases.
    for start, end, digest in (
        (0x4AE11, 0x4AE97, "e5d380dbeb388099914ac72da236c722586e5b6dd1a20b29a2ce7440e654baed"),
        (0x493BF, 0x494CE, "3dae3c12840cbc96609d1b15e2734db08c0bd2bdac00ec5e488b4060525f2f00"),
    ):
        if (not frame.executable(start, end - start)
                or sha256(frame.read(start, end - start)).hexdigest() != digest):
            raise ValueError("The native multiplayer profile input changed.")

    # Unmodified View callers can be shared by Food, Culture and World Settings.
    # End each proof immediately after the indirect call at vtable offset 0x98.
    list_call = "488b8ec80700004c8d8500060000ba3d000000488b01ff9098000000"
    for image, end, raw in (
        (frame, 0x23F44, "488b4e484c8d842450020000418d54243d488b01ff9098000000"),
        (view, 0x1F0CD, "488b8bc80700004c8d842430010000ba3d000000488b01ff9098000000"),
        (view, 0x868A0, "488b8ec80700004c8d45600f10442458ba3d000000488b010f11442440ff9098000000"),
        (view, 0x86CB3, list_call),
        (view, 0x8BBC3, list_call),
        (view, 0x8CCE3, "488b8bc80700004c8d842460020000ba3d000000488b01ff9098000000"),
    ):
        before = bytes.fromhex(raw)
        start = end - len(before)
        if not image.executable(start, len(before)) or image.read(start, len(before)) != before:
            raise ValueError("A native save path caller changed.")

    # The leaf switch leaves the player in R9, caps in R8 and the image base
    # in RCX. Only capability 0x3d may enter the reviewed profile-copy arm.
    switch = bytes.fromhex("83c2f74c8bc983fa340f87690100004863c2488d0d07d7f5ff"
                           "0fb68401942a0a008b94815c2a0a004803d1ffe2")
    indices = world.read(0xA2A94, 0x35)
    if (world.read(0xA28E0, len(switch)) != switch or indices[-1] != 12 or 12 in indices[:-1]
            or int.from_bytes(world.read(0xA2A5C + 12 * 4, 4), "little") != PROFILE_GETTER
            or sha256(world.read(PROFILE_GETTER, 0x36)).hexdigest()
            != "b208a7eda58c1a906f62c06c8263ae926bfff3613c60d017cffb14c3253f3f75"):
        raise ValueError("The native player profile getter changed.")
    return SAVE_PATH_CALLS
