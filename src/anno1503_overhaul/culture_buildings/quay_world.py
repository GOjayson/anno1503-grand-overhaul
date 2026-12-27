"""Opt-in AnnoWelt continuation for the single-tile Venetian quay prototype."""

from __future__ import annotations

from hashlib import sha256
from struct import pack, pack_into

from ..world_native import _align, _offset, _pe, checksum
from ..world_options_factions import _parent
from ..world_runtime_build import PE
from .quay import QUAY


# Only the stock and city-statistics-corrected Food Overhaul hosts.
GAME_INPUTS = {
    False: (1310648, "95951b5712848cd005f009115fafddb10e2c79ae5cf79501753a9938503ae4dc"),
    True: (1404928, "20cda6bfdcd7b21b704e058f06aabba760b39acf8311621ec50823b4b8e76741"),
}
GAME_OUTPUTS = {
    False: (1356800, "22d40213f227a6f66573dd9ecbfa25921e98872bac74baab4d78b0343c025212"),
    True: (1451008, "201324d54f8b73d98ce608f645a1ca1cd20e315d92b8e989a2384b05c53a994e"),
}
HEIGHT = (0x3D020, 0x3DBB2, 0x1129F8)
ROAD = (0x3E270, 0x3EBC0, 0x112A48)
FUNCTIONS = {
    HEIGHT: "196400b30a5b01ba9e1bd5bfe36c6955bf20ecb3cf76811717939ead7a002e1c",
    ROAD: "9802519e0a0a3f03bf179daad7f73844a7668f4091eb5d8b6f5eefb4c25e03b2",
}
LEVEL = 0x3D208
GATE = 0x3E382
RESULT = 0x3EB0C
ORIGINAL = {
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


def _construct(image: bytes, *, food_overhaul: bool) -> bytes:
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

    section_align, file_align = pe.unpack("<II", pe.optional + 32)
    rva = _align(pe.image_size, section_align)
    payload, patches = _commands(rva)
    end = rva + len(payload)
    payload.extend(bytes(_align(len(payload), 4) - len(payload)))
    entries.append((rva, end, rva + len(payload)))
    payload.extend(bytes.fromhex("21000000") + pack("<III", *ROAD))
    pdata = (rva + len(payload), len(entries) * 12)
    payload.extend(b"".join(pack("<III", *entry) for entry in entries))

    table = info["table"] + len(info["sections"]) * 40
    if (table + 40 > min(s["raw"] for s in info["sections"] if s["size"])
            or image[table:table + 40] != bytes(40)):
        raise ValueError("No free AnnoWelt section header")
    output = bytearray(image)
    for hook, patch in patches.items():
        if len(patch) != len(ORIGINAL[hook]) or pe.read(hook, len(patch)) != ORIGINAL[hook]:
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
