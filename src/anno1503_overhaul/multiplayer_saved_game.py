"""Reviewed save selection and resume sites for the History Edition LAN lobby."""

from hashlib import sha256

from .world_runtime_build import PE, STOCK_SHA256


# Event 1 copies the complete selection to Frame+c7430. RBX already points
# there. RDI and ESI hold the payload and its unsigned byte count.
_SELECTION = 0x3C087
_SAVED_CALLS = (
    (_SELECTION, "4c8bc6488bcb488bd7e867db0500", "AnnoMenuReceiveSelection"),
    (0x4DE04, "ff90b8010000", "AnnoMenuRosterStartControl"),
    (0x561FF, "4533c0488d55a8e87528feff", "AnnoMenuResumeLocalId"),
    # Replace all three resumed-name copies together. RBX then stays on the
    # node throughout, instead of advancing to node+0x24 and then to its NUL.
    (0x56116, "4883c324488bcb488d75c8482bf30f1f40000f1f8400000000000fb60188040e488d490184c075f2",
     "AnnoTrialRosterPlayerName"),
    (0x56153, "488bcb66660f1f8400000000000fb60188040e488d490184c075f2", "AnnoTrialRosterPlayerName"),
    (0x56183, "0f1f4000660f1f8400000000000fb60388041e488d5b0184c075f2", "AnnoTrialRosterPlayerName"),
)

_LAYOUT = (
    (0x3DA38, "41b9ac0100004c8d05eb990800"),  # event 1 is 0x1ac bytes
    (0x3C095, "803db8b4080001"),             # selection+0x124 is the mode
    (0x5A614, "c60525d6060001"),             # Load Game, mode 6
    (0x4BB49, "e832fdffff"),                 # original compatibility check
    (0x4BCC7, "488d8b3c240000"),             # HEAD table in native lobby
    (0x4BCF1, "4489b3f4300000"),             # highest index returned by the reader
    (0x3D273, "440f4cf183f91e7d2b"),         # both readers update the maximum
    (0x3D4D3, "440f4cf183f91e7d2b"),         # before skipping indices >= 30
    (0x3D560, "418bc6"),
    (0x4B5BB, "4c6bd16c"),                   # record stride
    (0x4B59B, "410fb64914"),                 # flag relative to GUID
    (0x4C640, "c64042ff"),                   # initial unassigned roster flag
    (0x560E3, "0fb64342"),                   # match saved player by flag
    (0x56145, "ba12000000"), (0x56175, "ba3a000000"), (0x561A5, "ba3d000000"),
)


def saved_game_arguments(address: int) -> bytes:
    if address == _SELECTION:
        return bytes.fromhex("488bcf8bd6")  # RCX = RDI, EDX = ESI
    if address == 0x561FF:
        return bytes.fromhex("488d55a8")  # RDX = RBP-0x58, original GUID output
    if any(address == site and name == "AnnoTrialRosterPlayerName" for site, _, name in _SAVED_CALLS):
        return bytes.fromhex("488bcb488d55c8")  # RCX = RBX, RDX = RBP-0x38
    return b""


def verified_saved_game_calls(original: bytes):
    if sha256(original).hexdigest() != STOCK_SHA256["AnnoFrame.dll"]:
        raise ValueError("The reviewed LAN save lobby image changed.")
    image = PE(original)
    functions = image.function_table()
    for rva, signature, *_ in (*_LAYOUT, *_SAVED_CALLS):
        before = bytes.fromhex(signature)
        if (image.read(rva, len(before)) != before or not image.executable(rva, len(before))
                or not any(start <= rva < rva + len(before) <= end for start, end, _ in functions)):
            raise ValueError(f"History Edition save lobby layout changed at {rva:#x}.")
    return tuple((site, bytes.fromhex(signature), name) for site, signature, name in _SAVED_CALLS)
