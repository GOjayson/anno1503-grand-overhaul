"""Verify local profile selection, Frame save paths and file-only OBJCAPS_PROFILE reads."""

from hashlib import sha256

from .world_runtime_build import PE


PROFILE_GETTER = 0xA2A22
SAVE_PATH_CALLS = ((PROFILE_GETTER, bytes.fromhex("4983c00841c60000"), "AnnoTrialSaveProfile"),)


# The native selector writes the active menu profile at +c6c90. Paths
# that substitute an overlay name first copy it to +c6c50 for restoration.
# Check the setter, both conditional copies, restore and native sprintf.
_PROFILE_LAYOUT = (
    (0x52D0D, 0x52D3D, "72fcd7b82deb84bc3c6142e155c8c250244b02df6e0bb8c57784239bba3fa121"),
    (0x4FB67, 0x4FBE9, "c8bfee6e1154e2965827be28967f8950979c271cef809d485cfdea0790797f81"),
    (0x54802, 0x54889, "a6d2b941c1b200f53059f80c48ae95bd57683cd0de5a6e074996941d92348a23"),
    (0x5783A, 0x57898, "f703a01b9d94833940c089360153e7a8d5395e8ec008ca37664e51baf32288d2"),
    (0x013A0, 0x013FE, "073a525038390389dc8021d0666a9991f2275f2af32dbb1995b33cc2b91668c0"),
)

# (argument setup, LEA RDX, end of CALL, SHA-256 of setup through CALL)
# Seven callers ask the overlay for a name again. The mode-1 open at
# +43cfa uses +c6c90 instead. All pass Documents and SaveGame in R8/R9,
# profile and filename on the stack, then load the format and destination.
_FRAME_PATHS = (
    (0x3E33B, 0x3E36B, 0x3E37B, "fae0589395abf82d19347c4335582dcf21f777614cbe7b0f87523be37b77aafe"),
    (0x3E9D3, 0x3EA0A, 0x3EA1D, "73bf9f4adc23293b8acec1e5807bcaf0c897560b78d9789897c90f55878ac5cf"),
    (0x40024, 0x4005B, 0x4006F, "d107fc9b4ab6ed1361c4c5f5822c37d0a6fdb370685e6ac4c4e005b031bbda5f"),
    (0x43CC4, 0x43CEE, 0x43CFF, "e94031ba61d0a6c92244a321dc3b5da146d1e4937774c42bfed7b6543dae9f27"),
    (0x4BBDE, 0x4BC14, 0x4BC24, "cd633852676a84d9242d7a10ce8a44a5c360124e61b621d4e7a102088d6b974e"),
    (0x55B46, 0x55B7C, 0x55B8F, "d8c1567ac3cd1124f467c2e00473a8d96017acafdd9f325b24f0474398f3989d"),
    (0x5A61F, 0x5A653, 0x5A666, "c950e656c7d0d683a5d2b4492c38ca27d0aedc46502b8d040a59ff4e04c81201"),
    (0x5A7AA, 0x5A7DE, 0x5A7F1, "02bdc9a3a6fb4171627431fe9618e02b72c20229c13e64af0bb08a178b2da166"),
)


def verified_frame_save_paths(original: bytes):
    """Prove the formatter ABI and exact argument sources on the effective Frame."""
    image = PE(original)
    functions = image.function_table()

    def verify(start, end, digest):
        if (not image.executable(start, end - start)
                or not any(first <= start < end <= last for first, last, _ in functions)
                or sha256(image.read(start, end - start)).hexdigest() != digest):
            raise ValueError(f"Native save profile or path layout changed at {start:#x}.")

    for proof in _PROFILE_LAYOUT:
        verify(*proof)
    literals = b"%s\\%s\\%s\\%s".ljust(16, b"\0") + b"SaveGame\0"
    if image.read(0xA3010, len(literals)) != literals:
        raise ValueError("The native SaveGame format or directory changed.")
    calls = []
    for start, site, end, digest in _FRAME_PATHS:
        verify(start, end, digest)
        calls.append((site, image.read(site, end - site), "AnnoMenuSavePath"))
    return tuple(calls)


def save_profile_arguments(address: int, before: bytes = b"") -> bytes:
    # The existing initialization hooks reconstruct the game ID themselves.
    # Pass the original local ANSI name in the unused RDX, before it expires.
    if address == 0x4AE97:
        return bytes.fromhex("488bd3")  # mov rdx, rbx
    if address == 0x494CE:
        return bytes.fromhex("488bd5")  # mov rdx, rbp
    for _, site, end, _ in _FRAME_PATHS:
        if address != site:
            continue
        if len(before) != end - site:
            raise ValueError("Missing the reviewed save path arguments.")
        # LEA RDX,[R9-16] points to the identical format at +a3010.
        # Keep each original LEA RCX and fit a six-byte indirect call
        # without touching the instruction following the five-byte CALL.
        return bytes.fromhex("498d51f0") + before[7:-5]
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
