"""Opt-in AnnoWelt checks for the Venetian foot quay and 4×4 plan."""

from __future__ import annotations

from hashlib import sha256
from struct import pack, pack_into

from ..world_native import _align, _offset, _pe, checksum
from ..world_options_factions import _parent
from ..world_runtime_build import PE
from .quay import QUAY
from . import quay_placement as placement


# Only the stock and city-statistics-corrected Food Overhaul hosts.
GAME_INPUTS = {
    False: (1310648, "95951b5712848cd005f009115fafddb10e2c79ae5cf79501753a9938503ae4dc"),
    True: (1404928, "20cda6bfdcd7b21b704e058f06aabba760b39acf8311621ec50823b4b8e76741"),
}
GAME_OUTPUTS = {
    False: (1357824, "16be12662c4d74da63280b9f88fd614abaf241d70a5fd51a0771f4b2373af34d"),
    True: (1452544, "adcd2c2f3052de9aa5159d84ada04a545d3985e361a398eea9243ccb0c973efe"),
}
HEIGHT = (0x3D020, 0x3DBB2, 0x1129F8)
ROAD = (0x3E270, 0x3EBC0, 0x112A48)
FUNCTIONS = {
    placement.PARENT: placement.SHA256,
    HEIGHT: "196400b30a5b01ba9e1bd5bfe36c6955bf20ecb3cf76811717939ead7a002e1c",
    ROAD: "9802519e0a0a3f03bf179daad7f73844a7668f4091eb5d8b6f5eefb4c25e03b2",
}
LEVEL = 0x3D208
GATE = 0x3E382
RESULT = 0x3EB0C
ORIGINAL = {
    placement.SITE: placement.ORIGINAL,
    LEVEL: bytes.fromhex("450fb706b8cd09000066443bc00f8461010000b8e109000066443bc00f8452010000"),
    GATE: bytes.fromhex("410fb707662bc76683f833"),
    RESULT: bytes.fromhex("0fb64dbbb8d8090000488b555f6603cf"),
}


def _identity(image):
    return len(image), sha256(image).hexdigest()


def _jump(source, target):
    """LEA R11,[RIP+disp32] / JMP R11, preserving flags and the active frame."""
    return bytes.fromhex("4c8d1d") + pack("<i", target - source - 7) + bytes.fromhex("41ffe3")


def _commands(rva):
    # Reuse the game's native corner-height check at 3D37C for all three piers.
    # R8D holds the zero-extended command ID. The fall-through is unchanged.
    ident = pack("<H", QUAY)
    height = (bytes.fromhex("450fb706 664181f8cd09 7410 664181f8e109 7408 664181f8")
              + ident + bytes.fromhex("7506 e9") + pack("<i", 0x3D37C - LEVEL - 33) + b"\x90")

    # Open only the road ID range check for 1477. The existing routine still
    # checks neighbours, rivers, ramps and the four corner heights (16..47).
    body = bytearray(ORIGINAL[GATE][:4])            # MOVZX EAX,WORD [R15]
    body.extend(b"\x3d" + pack("<I", QUAY))         # CMP EAX,1477
    body.extend(b"\x74" + bytes([len(ORIGINAL[GATE]) - 4]))
    body.extend(ORIGINAL[GATE][4:])                # SUB AX,DI / CMP AX,51
    # JA rejects ordinary out-of-range IDs. Equality for 1477 also clears CF
    # and sets ZF, so this one extra ID passes the same branch.
    body.extend(_jump(rva + len(body), GATE + len(ORIGINAL[GATE])))

    result = rva + len(body)
    body.extend(ORIGINAL[RESULT])                  # CX = native result, RDX = command
    body.extend(bytes.fromhex("66813a") + ident)   # CMP WORD [RDX],1477
    body.extend(bytes.fromhex("751b"))             # JNE original store
    # Only a stock water-pier outcome is legal. Retain the requested ID and
    # direction; the stock success tail writes the calculated height (48).
    body.extend(bytes.fromhex("6681f9cd09 750a"))  # CMP CX,2509 / JNE reject
    body.extend(_jump(rva + len(body), 0x3EB39))
    body.extend(_jump(rva + len(body), 0x3E624))
    body.extend(_jump(rva + len(body), RESULT + len(ORIGINAL[RESULT])))
    patches = {
        LEVEL: height,
        GATE: _jump(GATE, rva).ljust(len(ORIGINAL[GATE]), b"\x90"),
        RESULT: _jump(RESULT, result).ljust(len(ORIGINAL[RESULT]), b"\x90"),
    }
    return body, patches


def _construct(image: bytes, *, food_overhaul: bool, live=None, islands=False) -> bytes:
    if islands and live is None:
        raise ValueError("Offshore plans require the matching live city command.")
    if (type(food_overhaul) is not bool or not isinstance(image, bytes)
            or _identity(image) != GAME_INPUTS[food_overhaul] or QUAY != 1477):
        raise ValueError("Unexpected Venetian quay AnnoWelt input")
    pe, info = PE(image), _pe(image)
    entries = sorted(pe.function_table())
    for func, digest in FUNCTIONS.items():
        start, end, _ = func
        if func not in entries or sha256(pe.read(start, end - start)).hexdigest() != digest:
            raise ValueError("Unexpected native pier command function")
    if any(_parent(image, info, entries, hook) != ROAD for hook in (GATE, RESULT)):
        raise ValueError("Unexpected pier command unwind parent")
    if _parent(image, info, entries, placement.SITE) != placement.PARENT:
        raise ValueError("Unexpected foundation placement unwind parent")

    section_align, file_align = pe.unpack("<II", pe.optional + 32)
    rva = _align(pe.image_size, section_align)
    original = dict(ORIGINAL)
    if live is None:
        payload, patches = _commands(rva)
        height_start = None
    else:
        from . import waterfront_roads
        from .block_placement import block_placement
        if (_parent(image, info, entries, waterfront_roads.NEIGHBOUR) != ROAD or
                _parent(image, info, entries, LEVEL) != HEIGHT):
            raise ValueError("Unexpected waterfront road or height parent.")
        road, height, patches = waterfront_roads.commands(rva)
        original[waterfront_roads.NEIGHBOUR] = waterfront_roads.BEFORE
        original[waterfront_roads.DEPTH] = waterfront_roads.DEPTH_BEFORE
        height_start = rva + len(road)
        payload = bytearray(road + height)
    start = rva + len(payload)
    patches[placement.SITE] = _jump(placement.SITE, start)
    payload.extend(placement.placement(start) if live is None else block_placement(start, islands=islands))
    end = rva + len(payload)
    payload.extend(bytes(_align(len(payload), 4) - len(payload)))
    entries.append((rva, height_start or start, rva + len(payload)))
    payload.extend(bytes.fromhex("21000000") + pack("<III", *ROAD))
    if height_start is not None:
        entries.append((height_start, start, rva + len(payload)))
        payload.extend(bytes.fromhex("21000000") + pack("<III", *HEIGHT))
    entries.append((start, end, rva + len(payload)))
    payload.extend(bytes.fromhex("21000000") + pack("<III", *placement.PARENT))
    if live is not None:
        from . import bridge_navigation, live_build
        if food_overhaul or _parent(image, info, entries, live_build.SITE) != live_build.PARENT:
            raise ValueError("Unsupported live foundation host.")
        address, entry = live_build.add_command(pe, rva, payload, entries, live, islands=islands)
        checked_plans = block_placement(start, entry, islands=islands)
        if len(checked_plans) != end-start:
            raise ValueError("Unexpected preview command size.")
        payload[start-rva:end-rva] = checked_plans
        original[live_build.SITE] = live_build.ORIGINAL
        patches[live_build.SITE] = _jump(live_build.SITE, address).ljust(len(live_build.ORIGINAL), b"\x90")
        bridge_navigation.add_passage(pe, info, rva, payload, entries, original, patches, islands=islands)
        if islands:
            from .bridge_elevation import add_elevation
            from .venetian_shopping import add_food_priority
            from .block_placement import PATH_BEFORE, PATH_REVIEW_RETURN, PATH_SITE, path_check
            if (pe.read(PATH_REVIEW_RETURN-9, 9) != bytes.fromhex("488b01 ff90e0000000")
                    or _parent(image, info, entries, PATH_SITE) != placement.PARENT):
                raise ValueError("Unexpected quay path check parent.")
            original[PATH_SITE] = PATH_BEFORE
            check = rva + len(payload)
            patches[PATH_SITE] = _jump(PATH_SITE, check).ljust(len(PATH_BEFORE), b"\x90")
            payload.extend(path_check(check))
            limit = rva + len(payload)
            payload.extend(bytes(_align(len(payload), 4) - len(payload)))
            entries.append((check, limit, rva + len(payload)))
            payload.extend(bytes.fromhex("21000000") + pack("<III", *placement.PARENT))
            add_elevation(pe, info, rva, payload, entries, original, patches)
            add_food_priority(pe, info, rva, payload, entries, original, patches)
        end = rva + len(payload)
    pdata = (rva + len(payload), len(entries) * 12)
    payload.extend(b"".join(pack("<III", *entry) for entry in entries))

    table = info["table"] + len(info["sections"]) * 40
    if (table + 40 > min(s["raw"] for s in info["sections"] if s["size"])
            or image[table:table + 40] != bytes(40)):
        raise ValueError("No free AnnoWelt section header")
    output = bytearray(image)
    for hook, patch in patches.items():
        if len(patch) != len(original[hook]) or pe.read(hook, len(patch)) != original[hook]:
            raise ValueError("Unexpected pier command instruction sequence")
        at = _offset(info, hook, len(patch))
        output[at:at + len(patch)] = patch
    raw, raw_size = _align(len(image), file_align), _align(len(payload), file_align)
    output[table:table + 40] = pack("<8sIIIIIIHHI", b".quay", len(payload), rva,
                                    raw_size, raw, 0, 0, 0, 0, 0x60000020)
    pack_into("<H", output, info["pe"] + 6, len(info["sections"]) + 1)
    pack_into("<I", output, pe.optional + 4, pe.unpack("<I", pe.optional + 4)[0] + raw_size)
    pack_into("<I", output, pe.optional + 56, _align(rva + len(payload), section_align))
    pack_into("<II", output, pe.optional + 112 + 3 * 8, *pdata)
    output.extend(bytes(raw - len(output)) + payload + bytes(raw_size - len(payload)))
    pack_into("<I", output, pe.optional + 64, checksum(bytes(output)))
    result = bytes(output)
    checked = PE(result)
    if (any(checked.directory(i) != pe.directory(i) for i in range(16) if i != 3)
            or checked.function_table() != set(entries) or not checked.executable(rva, end - rva)
            or checked.read(rva, len(payload)) != payload):
        raise ValueError("Unexpected Venetian quay section or directory")
    return result


def derive_world(image: bytes, *, food_overhaul: bool) -> bytes:
    """Derive the private prototype without writing any files."""
    result = _construct(image, food_overhaul=food_overhaul)
    if _identity(result) != GAME_OUTPUTS[food_overhaul]:
        raise ValueError("Unexpected Venetian quay AnnoWelt output")
    return result
