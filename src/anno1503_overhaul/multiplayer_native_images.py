"""Derive the multiplayer native modules from reviewed licensed game images."""

from hashlib import sha256
import struct

from .food_world_runtime import expected_native_hashes
from .multiplayer_coop_lobby import COOP_LOBBY_FLAG_CALLS, verify_coop_lobby_flags
from .multiplayer_coop_selection import coop_selection_edit, verified_coop_selection_calls
from .multiplayer_internet_frame import verified_internet_room_calls
from .multiplayer_lobby_frame import LOBBY_BACKGROUND_CALLS, verify_lobby_background, verify_lobby_backdrop_inputs
from .multiplayer_lobby_roster_frame import LOBBY_ROSTER_CALLS, verify_lobby_roster
from .multiplayer_menu_coop import verified_menu_coop_calls
from .multiplayer_menu_frame import MENU_CALLBACKS, callback_load
from .multiplayer_menu_lifecycle import lifecycle_arguments, verified_menu_lifecycle_calls
from .multiplayer_save_paths import (
    PROFILE_GETTER, save_profile_arguments, verified_frame_save_paths, verified_save_path_calls,
)
from .multiplayer_scene_frame import verified_shadow_calls
from .multiplayer_saved_game import saved_game_arguments, verified_saved_game_calls
from .world_runtime_build import PE, STOCK_SHA256

ADAPTER_NAME = "AnnoGrandLoopbackProbe.dll"
FRAME = "AnnoFrame.dll"
SCENE = "AnnoScene.dll"
WORLD = "AnnoWelt.dll"
DISPLAY = "AnnoDisplay.dll"
STOCK_DISPLAY = "3cfc150fde93b572dd06ff375454792b844f1d7aab62a65c034230df64356eb2"
NATIVE_OUTPUTS = (FRAME, SCENE, WORLD, DISPLAY)


CALLS = (
    (0x72784, bytes.fromhex("ff1556bf0200"), "AnnoLoopbackBind"),
    (0x73BCF, bytes.fromhex("ff1513ab0200"), "AnnoLoopbackReceive"),
    (0x5F21F, bytes.fromhex("ff15d3ef0300"), "AnnoLoopbackScenarioReady"),
    (0x5F23A, bytes.fromhex("ff15b8ef0300"), "AnnoLoopbackScenarioReady"),
    (0x5F2BE, bytes.fromhex("ff90000100008b8b942300008d41fe83f8010f868b000000"),
     "AnnoLoopbackScenarioChild"),
    (0x4C4DA, bytes.fromhex("c60547b7070001"), "AnnoLoopbackLobbyPaintSetup"),
    (0x4E6A0, bytes.fromhex("c6058195070001488b01ff90b8010000"), "AnnoLoopbackLobbyUpdate"),
)
DIRECT_CALLS = (
    (0x4AE97, bytes.fromhex("488d15aaa10700ff5030"), "AnnoTrialHostInitialize"),
    (0x494CE, bytes.fromhex("488d1573bb0700ff5030"), "AnnoTrialGuestInitialize"),
    (0x4A09E, bytes.fromhex("ff1524420500"), "AnnoTrialGuestWait"),
    (0x43747, bytes.fromhex("ff157bab0500"), "AnnoTrialGuestWait"),
    (0x70819, bytes.fromhex("ff15c9de0200"), "AnnoTrialGuestReceive"),
    (0x4DDA1, bytes.fromhex("e8cae0feff498bcee8e2030000"), "AnnoTrialGuestRoster"),
    (0x4FCF0, bytes.fromhex("c605317f070001e984cefeff"), "AnnoTrialSelectorPaint"),
    (0x563F0, bytes.fromhex("488d4b24488d55c8482bd10f1f4400000fb601880411488d490184c075f2"),
     "AnnoTrialRosterPlayerName"),
    (0x565D6, bytes.fromhex("488d4b24488d55c8482bd10fb601880411488d490184c075f2"), "AnnoTrialRosterPlayerName"),
    (0x56AB9, bytes.fromhex("ff90a0000000"), "AnnoTrialLocalProfileName"),
)


def _align(value, alignment):
    return (value + alignment - 1) & -alignment


def _check_adapter_exports(data, *, extra_calls=()):
    PE(data)
    import pefile

    image = pefile.PE(data=data)
    try:
        symbols = {entry.name.decode("ascii"): entry.address
                   for entry in image.DIRECTORY_ENTRY_EXPORT.symbols if entry.name}
        required = {entry[2] for entry in (*CALLS, *extra_calls)} | {"AnnoLoopbackProbeCounts"}
        if not required.issubset(symbols):
            raise ValueError("The multiplayer adapter is missing an expected export.")
        return symbols["AnnoLoopbackProbeCounts"]
    finally:
        image.close()


def _derive_imports(original, calls, *, edit_call=None):
    pe = PE(original)
    import_rva, import_size = pe.directory(1)
    descriptors = pe.read(import_rva, import_size)
    if not descriptors.endswith(bytes(20)) or import_size % 20 or pe.directory(11) != (0, 0):
        raise RuntimeError("The inspected import descriptor table changed.")

    section_align, file_align = pe.unpack("<II", pe.optional + 32)
    virtual = _align(pe.image_size, section_align)
    raw = _align(len(original), file_align)
    new_header = pe.optional + pe.unpack("<H", pe.pe + 20)[0] + 40 * len(pe.sections)
    headers_size = pe.unpack("<I", pe.optional + 60)[0]
    first_raw = min((section["raw"] for section in pe.sections if section["raw_size"]), default=len(original))
    if new_header + 40 > min(headers_size, first_raw) or pe.bytes(new_header, 40) != bytes(40):
        raise RuntimeError("The inspected image has no room for an import section.")

    payload = bytearray(descriptors[:-20] + bytes(40))
    descriptor_size = len(payload)

    def append(data, boundary=1):
        payload.extend(bytes(_align(len(payload), boundary) - len(payload)))
        address = virtual + len(payload)
        payload.extend(data)
        return address

    library_name = append(ADAPTER_NAME.encode("ascii") + b"\0")
    names = [append(b"\0\0" + name.encode("ascii") + b"\0", 2) for _, _, name in calls]
    thunks = struct.pack("<" + "Q" * (len(names) + 1), *names, 0)
    lookup = append(thunks, 8)
    iat = append(thunks, 8)
    struct.pack_into("<IIIII", payload, import_size - 20, lookup, 0, 0, library_name, iat)

    image = bytearray(original)
    spans = []
    for index, (rva, before, _) in enumerate(calls):
        if not pe.executable(rva, len(before)) or pe.read(rva, len(before)) != before:
            raise RuntimeError("A stock loopback or lobby call site changed.")
        at = pe.offset(rva, len(before))
        if any(prior < at + len(before) and at < end for prior, end in spans):
            raise ValueError("The multiplayer native call sites overlap.")
        spans.append((at, at + len(before)))
        # The two roster sites replace a stock copy from the roster node in
        # RBX into the native caps string at RBP-0x38.
        arguments = bytes.fromhex("488bcb488d55c8") if rva in (0x563F0, 0x565D6) else lifecycle_arguments(rva)
        arguments = arguments or save_profile_arguments(rva, before) or saved_game_arguments(rva)
        displacement = iat + 8 * index - (rva + len(arguments) + 6)
        # Both leaf replacements use the caller's return address and home space.
        opcode = b"\xff\x25" if rva in (0x4FCF0, PROFILE_GETTER) else b"\xff\x15"
        after = arguments + opcode + struct.pack("<i", displacement)
        callback = callback_load(before, struct.pack("<i", iat + 8 * index - (rva + 7)))
        if callback is not None:
            after = callback
        if rva == 0x5F2BE:
            # Keep the stock modal loop and all of its return handling. The
            # helper returns a child index or -1 for the existing early exit.
            after += b"\x89\xc1\x85\xc0\x0f\x88"
            after += struct.pack("<i", 0x5F361 - (rva + 16))
        if edit_call is not None:
            proposed = edit_call(rva, iat + 8 * index)
            if proposed is not None:
                after = proposed
        after += b"\x90" * (len(before) - len(after))
        if len(after) != len(before):
            raise RuntimeError("An adapter edit crossed its inspected call site.")
        image[at:at + len(before)] = after

    raw_size = _align(len(payload), file_align)
    image[new_header:new_header + 40] = struct.pack(
        "<8sIIIIIIHHI", b".lanimp", len(payload), virtual, raw_size, raw, 0, 0, 0, 0, 0xC0000040
    )
    struct.pack_into("<H", image, pe.pe + 6, len(pe.sections) + 1)
    struct.pack_into("<I", image, pe.optional + 8, pe.unpack("<I", pe.optional + 8)[0] + raw_size)
    struct.pack_into("<I", image, pe.optional + 56, _align(virtual + len(payload), section_align))
    struct.pack_into("<II", image, pe.optional + 112 + 8, virtual, descriptor_size)
    struct.pack_into("<II", image, pe.optional + 112 + 4 * 8, 0, 0)
    image.extend(bytes(raw - len(image)) + payload + bytes(raw_size - len(payload)))

    import pefile

    check = pefile.PE(data=bytes(image))
    try:
        imported = check.DIRECTORY_ENTRY_IMPORT[-1]
        if imported.dll.decode("ascii") != ADAPTER_NAME or [
            entry.name.decode("ascii") for entry in imported.imports
        ] != [entry[2] for entry in calls]:
            raise RuntimeError("The copied PE failed its import-table round trip.")
        struct.pack_into("<I", image, pe.optional + 64, check.generate_checksum())
    finally:
        check.close()
    return bytes(image)


def _prove_shared_factory(frame, call, stock_iat):
    """Verify the original factory call and its transcribed import slot."""
    import pefile

    address, before, _ = call
    image = PE(frame)
    slot = address + len(before) + struct.unpack("<i", before[2:])[0]
    if (slot != 0x9E300 or not image.executable(address, len(before))
            or image.read(address, len(before)) != before or image.read(slot, 8) != stock_iat):
        raise ValueError("The shared scene factory no longer has its reviewed call and IAT preimage.")
    imports = pefile.PE(data=frame, fast_load=True)
    try:
        imports.parse_data_directories([1])
        names = [(group.dll.lower(), entry.name)
                 for group in imports.DIRECTORY_ENTRY_IMPORT for entry in group.imports
                 if entry.address - imports.OPTIONAL_HEADER.ImageBase == slot]
        if names != [(b"annoscene.dll", b"CreateAnnoSceneInstance")]:
            raise ValueError("The shared scene factory import changed.")
    finally:
        imports.close()


def derive_multiplayer_modules(source, effective, stock, *, shared_factory: bool = False,
                               culture_buildings: bool = False, alcohol: bool = False):
    """Compose disk hooks onto an exact reviewed stock or Food 0.6 profile.

    The stock proofs certify the unchanged call sites and native callback
    conventions. The transformed images independently prove every write's
    original bytes, nonoverlap, spare header, and function table. A shared
    runtime must take ownership of the factory hook and require the adapter's
    AnnoMenuCoopScene export for its multiplayer delegation.
    """
    if any(type(value) is not bool for value in (shared_factory, culture_buildings, alcohol)):
        raise ValueError("Choose explicitly the shared scene factory, Culture Buildings and three-drink profile.")
    native_names = (*NATIVE_OUTPUTS, "AnnoGame.dll", "View.dll")
    stock_pins = {**STOCK_SHA256, DISPLAY: STOCK_DISPLAY}
    before = {name: effective(name) for name in native_names}
    pins = {name: sha256(image).hexdigest() for name, image in before.items()}
    if culture_buildings and not alcohol:
        from .culture_buildings.reviewed import file_policy

        stock_culture = file_policy(False)
        stock_pins.update({name: stock_culture[name]["after_sha256"] for name in ("AnnoGame.dll", "View.dll")})
    # Three-drink installations cannot use any historical Food or stock pair.
    profiles = [
        (profile, expected_native_hashes(city_statistics_guard=guard, alcohol=alcohol,
                                         culture_buildings=culture_buildings))
        for profile, guard in (("food06", False), ("food06-city-statistics", True))
    ]
    if not alcohol:
        profiles.append(("stock", stock_pins))
    matching = [profile for profile, expected in profiles if all(pins[n] == expected[n] for n in native_names)]
    if len(matching) != 1:
        raise ValueError("Multiplayer requires exact stock or current Food 0.6 native inputs matching the Culture Buildings selection.")

    stock_frame = stock(FRAME)
    stock_world = stock(WORLD)
    verify_lobby_background(stock_frame)
    verify_lobby_roster(stock_frame)
    verify_coop_lobby_flags(stock_frame)
    factory_calls = verified_menu_coop_calls(stock_frame)
    if shared_factory:
        stock_factory_iat = PE(stock_frame).read(0x9E300, 8)
        (factory_call,) = factory_calls
        _prove_shared_factory(before[FRAME], factory_call, stock_factory_iat)
        factory_calls = ()
    frame_calls = (
        *CALLS, *DIRECT_CALLS, *MENU_CALLBACKS, *verified_menu_lifecycle_calls(stock_frame),
        *LOBBY_BACKGROUND_CALLS, *factory_calls,
        *LOBBY_ROSTER_CALLS, *verified_internet_room_calls(stock_frame),
        *COOP_LOBBY_FLAG_CALLS,
        *verified_saved_game_calls(stock_frame),
        *verified_frame_save_paths(before[FRAME]),
        (0x705D7, bytes.fromhex("ff15e3e00200"), "AnnoTrialDirectSocket"),
        (0x70636, bytes.fromhex("ff154ce00200"), "AnnoTrialPeerPort"),
        *verified_shadow_calls(FRAME, stock_frame),
        *verified_coop_selection_calls(FRAME, stock_frame),
    )
    world_calls = (
        *verified_coop_selection_calls(WORLD, stock_world),
        *verified_save_path_calls(before[FRAME], before[WORLD], before["View.dll"]),
    )
    scene_calls = verified_shadow_calls(SCENE, before[SCENE])
    frame = _derive_imports(before[FRAME], frame_calls, edit_call=coop_selection_edit)
    if shared_factory:
        _prove_shared_factory(frame, factory_call, stock_factory_iat)
    world = _derive_imports(before[WORLD], world_calls, edit_call=coop_selection_edit)
    scene = _derive_imports(before[SCENE], scene_calls)
    output = {FRAME: frame, WORLD: world, SCENE: scene}
    for name, data in output.items():
        if PE(data).function_table() != PE(before[name]).function_table():
            raise ValueError("Multiplayer changed the native function table: " + name)

    display = before[DISPLAY]
    verify_lobby_backdrop_inputs(source, display, STOCK_DISPLAY)
    site = 0x2AADF
    initializer = bytes.fromhex("c70001010100")
    image = PE(display)
    if image.read(site, len(initializer)) != initializer:
        raise ValueError("The reviewed direct multiplayer initializer changed.")
    offset = image.offset(site, len(initializer)) + len(initializer) - 1
    output[DISPLAY] = display[:offset] + b"\x01" + display[offset + 1:]
    return matching[0], output, (*frame_calls, *world_calls, *scene_calls)
