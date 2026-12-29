"""Keep the selected decorative waterfront buildings at a visible native height."""

from __future__ import annotations

from hashlib import sha256
from struct import pack, pack_into

from ..world_native import _align, _offset, _pe, checksum
from ..world_options_factions import _parent
from ..world_runtime_build import PE
from . import producer_ownership
from .full_cultures import OBJECT_IDS, PIERS, VENETIAN_BRIDGES, WATERFRONT_EXTRAS
from .trade_upgrade import TYPE_BODY, TYPE_GETTER, trade_code


GAME_INPUTS = {
    False: (175032, "06af5111316276c73efe9dde355b06c479fa36d617478722a9700c36225b15bf"),
    True: (177664, "e6f01d19e8e16e6716c0a6c7d3ba00273c9df493e051b8ba62865ee4b53dfdea"),
}
LEGACY_GAME_OUTPUTS = {
    False: (183296, "4240a177671fa76387b5efe4ff97e8bab439670d80db95da8ba83673fdb3b73a"),
    True: (185856, "122b47c8bc4310d00a2254dfa33b85a3f702e4f3de171e7d7e01fffd54cf6327"),
}
GAME_OUTPUTS = {
    False: (183296, "90f2144e541f6d97d137bb7c1ede6912e19cdd8020f6a1c5d01d75c4eaa8c58c"),
    True: (185856, "c507ce934411b105c4f77f2a2de86f8de8921f14b9e13688c1aaa5a426432471"),
}
WATERFRONT_IDS = tuple(sorted(OBJECT_IDS[source] for source in PIERS | VENETIAN_BRIDGES | WATERFRONT_EXTRAS))
HEIGHT_START = 0x2530
HEIGHT_END = 0x2890
HEIGHT_SHA256 = "139567be7b6a76e458aa4c0c7a370951fb0c7e78d3854725f526139e479f3abf"
HOOK = 0x274b
PREIMAGE = bytes.fromhex("488b6c24604c8b742440")
RESUME = HOOK + len(PREIMAGE)
UNWIND_PARENT = (0x2700, 0x2770, 0x25b54)
MINIMUM_HEIGHT = 48
ORNAMENT_TYPE = 0x123
MIXED_SURFACE = 0x4087


def _identity(image: bytes) -> tuple[int, str]:
    return len(image), sha256(image).hexdigest()


def _guard_code(rva: int, *, venetian_water=False, blocks=False) -> bytes:
    """Author a no-frame continuation in the native height validator's return path."""
    if len(WATERFRONT_IDS) != 24 or len(set(WATERFRONT_IDS)) != 24:
        raise ValueError("The reviewed waterfront identity list differs")
    code = bytearray()
    fixups = []
    labels = {}

    def emit(hex_bytes):
        code.extend(bytes.fromhex(hex_bytes))

    def branch(opcode, target):
        emit(opcode)
        fixups.append((len(code), target))
        code.extend(bytes(4))

    # EAX is the native height. Unsigned comparison also keeps -1 unchanged.
    emit("83f8")
    code.append(MINIMUM_HEIGHT)
    branch("0f83", "restore")
    # The original definition pointer (RCX) is saved at [rsp+0x80].
    emit("4c8b942480000000")
    if venetian_water:
        from .quay import IDS
        from .quay import SMALL, LARGE, NEW_PLANS
        from .waterfront_set import PIERS as PLAYER_PIERS
        # Keep the original sentinel and all failed placements unchanged.
        for ident in IDS + ((SMALL, LARGE, *NEW_PLANS, *PLAYER_PIERS) if blocks else ()):
            emit("6641817a08")
            code.extend(pack("<H", ident))
            branch("0f84", "prototype_surface")
    emit("6641817a18")                # CMP WORD [R10+18h],ZIERDE
    code.extend(pack("<H", ORNAMENT_TYPE))
    branch("0f85", "restore")
    emit("6641817a1a")                # CMP WORD [R10+1ah],mixed surface
    code.extend(pack("<H", MIXED_SURFACE))
    branch("0f85", "restore")
    for ident in WATERFRONT_IDS:
        emit("6641817a08")            # CMP WORD [R10+8],definition ID
        code.extend(pack("<H", ident))
        branch("0f84", "clamp")
    branch("e9", "restore")
    if venetian_water:
        labels["prototype_surface"] = rva + len(code)
        emit("6641817a1a")
        code.extend(pack("<H", MIXED_SURFACE))
        branch("0f85", "restore")
    labels["clamp"] = rva + len(code)
    emit("b8")                        # MOV EAX,minimum height
    code.extend(pack("<I", MINIMUM_HEIGHT))
    labels["restore"] = rva + len(code)
    code.extend(PREIMAGE)               # Restore the original RBP/R14.
    branch("4c8d1d", RESUME)           # LEA R11,[RIP+disp32]
    emit("41ffe3")                     # JMP R11, preserving the active unwind frame.
    for offset, target in fixups:
        destination = labels[target] if isinstance(target, str) else target
        displacement = destination - (rva + offset + 4)
        if not -(1 << 31) <= displacement < (1 << 31):
            raise ValueError("The waterfront continuation leaves REL32 range")
        pack_into("<i", code, offset, displacement)
    return bytes(code)


def _construct(image: bytes, *, food_overhaul: bool, venetian_water=False, blocks=False,
               restore_producers=True) -> bytes:
    if blocks and (not venetian_water or food_overhaul):
        raise ValueError("The Venetian set requires the stock food water profile.")
    if (type(food_overhaul) is not bool or not isinstance(image, bytes)
            or _identity(image) != GAME_INPUTS[food_overhaul]):
        raise ValueError("Unexpected reviewed Culture AnnoGame input")
    pe, info = PE(image), _pe(image)
    if (sha256(pe.read(HEIGHT_START, HEIGHT_END - HEIGHT_START)).hexdigest() != HEIGHT_SHA256
            or pe.read(HOOK, len(PREIMAGE)) != PREIMAGE):
        raise ValueError("The native waterfront height function differs")
    entries = sorted(pe.function_table())
    parent = _parent(image, info, entries, HOOK)
    if parent != UNWIND_PARENT:
        raise ValueError("The waterfront return-path unwind parent differs")
    if pe.read(TYPE_GETTER, len(TYPE_BODY)) != TYPE_BODY:
        raise ValueError("Unexpected building type getter")
    section_align, file_align = pe.unpack("<II", pe.optional + 32)
    rva = _align(pe.image_size, section_align)
    code = _guard_code(rva, venetian_water=venetian_water, blocks=blocks)
    payload = bytearray(code)
    payload.extend(bytes(_align(len(payload), 4) - len(payload)))
    unwind = rva + len(payload)
    payload.extend(bytes.fromhex("21000000") + pack("<III", *parent))
    # The trade continuation is a separate leaf with no stack or unwind frame.
    payload.extend(bytes(_align(len(payload), 16) - len(payload)))
    trade_rva = rva + len(payload)
    trade = trade_code(trade_rva)
    payload.extend(trade)
    entries.append((rva, rva + len(code), unwind))
    if restore_producers:
        producer_patch = producer_ownership.append_scan(
            image, pe, info, entries, rva, payload, food_overhaul)
    entries.sort()
    if any(first[1] > second[0] for first, second in zip(entries, entries[1:])):
        raise ValueError("Waterfront native unwind ranges overlap")
    payload.extend(bytes(_align(len(payload), 4) - len(payload)))
    pdata = (rva + len(payload), len(entries) * 12)
    payload.extend(b"".join(pack("<III", *entry) for entry in entries))

    table = info["table"] + len(info["sections"]) * 40
    if (table + 40 > min(section["raw"] for section in info["sections"] if section["size"])
            or image[table:table + 40] != bytes(40)):
        raise ValueError("The waterfront input has no spare section header")
    patch = bytes.fromhex("4c8d1d") + pack("<i", rva - HOOK - 7) + bytes.fromhex("41ffe3")
    if len(patch) != len(PREIMAGE):
        raise ValueError("The waterfront hook length differs")
    output = bytearray(image)
    at = _offset(info, HOOK, len(PREIMAGE))
    output[at:at + len(patch)] = patch
    trade_at = _offset(info, TYPE_GETTER, len(TYPE_BODY))
    redirect = b"\xe9" + pack("<i", trade_rva - TYPE_GETTER - len(TYPE_BODY))
    output[trade_at:trade_at + len(TYPE_BODY)] = redirect
    if restore_producers:
        producer_at = _offset(info, producer_ownership.SITE, len(producer_patch))
        output[producer_at:producer_at + len(producer_patch)] = producer_patch
    raw, raw_size = _align(len(output), file_align), _align(len(payload), file_align)
    output[table:table + 40] = pack("<8sIIIIIIHHI", b".cwater", len(payload), rva,
                                    raw_size, raw, 0, 0, 0, 0, 0x60000020)
    pack_into("<H", output, info["pe"] + 6, len(info["sections"]) + 1)
    pack_into("<I", output, pe.optional + 4, pe.unpack("<I", pe.optional + 4)[0] + raw_size)
    pack_into("<I", output, pe.optional + 56, _align(rva + len(payload), section_align))
    pack_into("<II", output, pe.optional + 112 + 3 * 8, *pdata)
    output.extend(bytes(raw - len(output)) + payload + bytes(raw_size - len(payload)))
    pack_into("<I", output, pe.optional + 64, checksum(bytes(output)))

    result, checked = bytes(output), PE(bytes(output))
    if (any(checked.directory(index) != pe.directory(index) for index in range(16) if index != 3)
            or checked.function_table() != set(entries) or not checked.executable(rva, len(code))
            or not checked.executable(trade_rva, len(trade)) or checked.read(trade_rva, len(trade)) != trade):
        raise ValueError("The waterfront hook changed an unrelated native directory")
    for section in info["sections"]:
        start, size = section["raw"], section["size"]
        before = bytearray(image[start:start + size])
        if section["rva"] <= HOOK < section["rva"] + section["virtual_size"]:
            relative = at - start
            before[relative:relative + len(patch)] = patch
        if section["rva"] <= TYPE_GETTER < section["rva"] + section["virtual_size"]:
            relative = trade_at - start
            before[relative:relative + len(redirect)] = redirect
        if restore_producers and section["rva"] <= producer_ownership.SITE < section["rva"] + section["virtual_size"]:
            relative = producer_at - start
            before[relative:relative + len(producer_patch)] = producer_patch
        if result[start:start + size] != before:
            raise ValueError("The waterfront hook changed an unrelated original section byte")
    return result


def derive_game(image: bytes, *, food_overhaul: bool) -> bytes:
    """Derive a deterministic reviewed AnnoGame for one Culture Building profile."""
    output = _construct(image, food_overhaul=food_overhaul)
    if _identity(output) != GAME_OUTPUTS[food_overhaul]:
        raise ValueError("The waterfront AnnoGame result differs from the reviewed output")
    return output
