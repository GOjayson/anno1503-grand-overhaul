"""Extend the normal AnnoWelt building check for the 4×4 plan only."""

from struct import pack

from .culture_menu import _Branches
from .quay import PAID_SURVEY, SURVEY

PARENT = (0x3B290, 0x3B705, 0x1129C0)
SHA256 = "3d4e39e7864668f045bb9a9eddf1f7c200f6a6832fb6cd4f578c4b81273dbdbd"
SITE = 0x3B68C
ORIGINAL = bytes.fromhex("498b0424ff90d8000000")
REJECT = 0x3B6E3


def _shore(code, axis, offset, label):
    """Five pairs of level vertices immediately inside and outside one edge."""
    code.emit("4c8bd2")  # R10 = top left vertex, R8 = byte stride
    if axis == "row":
        if offset:
            code.emit("4e8d1482")  # + four rows
        else:
            code.emit("4d2bd0")    # - one row
        code.emit("41813a30303030")
        code.branch("85", label)
        code.emit("41807a0430")
        code.branch("85", label)
        code.emit("4d03d0 41813a30303030")
        code.branch("85", label)
        code.emit("41807a0430")
        code.branch("84", "accept")
    else:
        code.emit("4983c204" if offset else "49ffca")
        for row in range(5):
            code.emit("6641813a3030")
            code.branch("85", label)
            if row < 4:
                code.emit("4d03d0")
        code.jump("accept")
    code.label(label)


def placement(rva, *, reject=REJECT, check=None):
    """RBX is the command, RSI the island. Reuse its native height call and failure exit."""
    code = _Branches(rva)
    code.emit("66813b")
    code.data.extend(pack("<H", SURVEY))
    code.branch("85", "native")
    # Native coordinates at +2/+4 are absolute. WIDTH×HEIGHT is the
    # serialized extent even though the live height stride is WIDTH+1.
    for axis in (0, 2):
        code.emit(f"0fb743{2+axis:02x} 440fb756{8+axis:02x} 412bc2")
        code.branch("82", reject)
        code.emit("83f804")
        code.branch("82", reject)
        code.emit(f"83c009 440fb756{12+axis:02x} 413bc2")
        code.branch("87", reject)

    # All sixteen tiles must be submerged at least in part. Reject even
    # one level tile (four heights of 48) or a cliff anywhere in the plan.
    code.emit("4c8bd2 41bb04000000")
    code.label("row")
    for col in range(5):
        code.emit(f"41807a{col:02x}30")
        code.branch("87", reject)
        code.emit(f"43807c02{col:02x}30")
        code.branch("87", reject)
        if col < 4:
            code.emit(f"6641817a{col:02x}3030")
            code.branch("85", f"wet{col}")
            code.emit(f"6643817c02{col:02x}3030")
            code.branch("84", reject)
            code.label(f"wet{col}")
    code.emit("4d03d0 41ffcb")
    code.branch("85", "row")
    for orientation in ("row", "column"):
        for offset in (0, 4):
            _shore(code, orientation, offset, f"{orientation}{offset}")

    # A subsequent plan can abut an existing wall or a pending survey.
    # This is an early preview filter. The complete rectangle, exact rim
    # words, ownership, ships and slopes are checked again before payment.
    # The native object plane has eight-byte records, without vertex padding.
    code.emit("440fb75b04 0fb7460a 442bd8 418d48ff 440fafd9")
    code.emit("0fb74302 440fb75608 412bc2 4403d8")
    code.emit("488b4610 4885c0")
    code.branch("84", reject)
    code.emit("4e8d1cd8 48c1e103")  # R11 = object at origin, RCX = row bytes
    for offset in ("4d8bd3 4c2bd1 4983c208", "4d8d540bf8", "4d8d540b20", "4d8d548b08"):
        code.emit(offset)
        code.emit("410fb702 25ff3f0000")
        for ident in (PAID_SURVEY, SURVEY, 3974, 3975, 3977, 3982, 3983, 3988):
            code.emit("663d")
            code.data.extend(pack("<H", ident))
            code.branch("84", "accept")
    code.jump(reject)
    code.label("accept")
    code.emit("498bcc")  # restore RCX = definition, all other arguments untouched
    if check is not None:
        code.jump(check)
    code.label("native")
    code.data.extend(ORIGINAL)
    code.jump(SITE + len(ORIGINAL))
    return code.close()
