"""Draw quay previews and obstructions at deck level in the isolated live prototype."""

from hashlib import sha256
from struct import pack, pack_into

from ..world_native import _align, _offset, _pe, checksum
from ..world_runtime_build import PE
from .culture_menu import _Branches
from .live_build import FRAME
from .quay import CANAL, PLAN_SIZES, TRIM

STATUS = 0xC7D00
# The stock line rasterizer keeps just the low word (green, red).
# Blue is discarded, so use yellow for the one-tile obstruction ring.
READY, REJECTED, PENDING, BLOCKER = 0xFFFF00, 0x00FF, 0xA5FF, 0xFFFF
OUTPUT = "dd8aedb738d9f3b7fb42f30ee49d47f5c11a9023de53d5fa7135708832ea8270"
TRIM_OUTPUT = "932c2bf9182c7c9a61035637a74fe0b52e377ee53641f445fa59eb8059b56afb"
CANAL_OUTPUT = "189148273c57d5e2c291f33d7ec149777a7b91cf2c4ab00845ace53cb70a082a"
DISTRICT_OUTPUT = "e1e2b9a3bc640ff5e2e2b52fb2f9141bbb8874bd4ba74e1f089eaf152e1be418"
BORDER_OUTPUT = "aa908352cc2836b5aef374962f54515ea29b43110f6c218496f6715bc0c5f680"
_PARENT = (0xD090, 0xD167, 0xB52B8)
_SITE = 0xD0A3
_ORIGINAL = bytes.fromhex("80b9dcf7ffff00 488bd9")


def _outline(start, tables, *, trim=False, canals=False, districts=False):
    """Use Frame's line strip, independent of the radius and seabed."""
    code = _Branches(start)
    short = []

    def near(op, target):
        code.emit(op)
        short.append((len(code.data), target))
        code.emit("00")

    # Require a known plan ID and either of its exact rotated rectangles.
    # Frame has already rotated these signed, half-open coordinates.
    code.emit("0fb781b4e3ffff")
    first, last = min(PLAN_SIZES), 1500 if districts else CANAL if canals else TRIM if trim else max(PLAN_SIZES)
    code.emit("2d")
    code.data.extend(pack("<I", first))
    code.emit(f"83f8{last-first:02x}")
    near("77", "stock")
    code.emit("4c8d99b8e3ffff")  # R11 = rectangle
    code.emit("418b5308 412b13 83fa08")
    near("77", "stock")
    code.emit("458b530c 452b5304 4183fa08")
    near("77", "stock")
    code.emit("41c1e204 4401d2")  # width | height << 4
    code.reference("4c8d15", tables + 8)
    code.emit("413a1442")
    near("74", "deck")
    code.emit("413a544201")
    near("74", "deck")
    code.label("stock")
    code.data.extend(_ORIGINAL)
    code.jump(_SITE + len(_ORIGINAL))

    code.label("deck")
    # Keep rectangle and optional blocking tile in caller-owned storage.
    # A previous cursor's verdict must never paint a different site green.
    code.emit("498bdb 834c2424ff" if districts else "498bdb c7442424ffffffff")  # RBX = rect
    code.emit("c7442420")
    code.data.extend(pack("<I", REJECTED))
    code.reference("4c8d15", STATUS)
    code.emit("410fb702 663b43fc")
    near("75", "begin")
    for slot, step in ((2, 0), (4, 4)):
        code.emit(f"410fb742{slot:02x} 3b43{step:02x}")
        near("75", "begin")
    if trim:
        # Only the matching one-tile removal cursor may use the enlarged
        # preview. Never alter the original cursor or its click position.
        code.emit("66817bfc")
        code.data.extend(pack("<H", TRIM))
        near("72" if canals else "75", "normal")
        code.emit("498d5a10")  # RBX = checked, half-open rectangle at STATUS+16
        code.label("normal")
    code.emit("410fb74208 85c0")
    near("75", "status")
    code.emit("418b420c 89442424")
    near("eb", "begin")
    code.label("status")
    code.emit("83f802")
    near("77", "begin")
    code.reference("4c8d15", tables)
    code.emit("418b4482fc 89442420")
    code.label("begin")
    code.emit("488bcf 488b07 ff9040010000")  # acquire strip
    code.emit("488bd0 488b4808")             # RDX = strip, RCX = vertices
    code.emit("4885db")
    near("74", "mark")
    code.emit("0f1003" if districts else "f30f6f03")                    # XMM0 = left, top, right, bottom
    near("eb", "draw")
    code.label("mark")
    code.emit("660f6e442424 660fefc9 660f61c1 660f6cc0")  # x, y, x, y
    code.emit("660f76c9 660f73f908 660ffac1")             # right++, bottom++
    code.emit("c7442420")
    code.data.extend(pack("<I", BLOCKER))
    code.label("draw")
    # Five 24-byte vertices: (x, level, y, colour, unused UV). Level 48
    # at 0.04 per height step plus the native 0.08 line lift = 2.0.
    code.emit("0f5bc0 660f6e542420 b800000040 660f6ed8 660f62da")
    for n, pair in enumerate((4, 6, 14, 12) if districts else (4, 6, 14, 12, 4)):
        code.emit(f"660f70c8{pair:02x} 0f14cb 0f1149{24*n:02x}")
        if districts and n == 0:
            code.emit("0f114960")  # reuse vertex 0 to close the strip
    code.emit("c7421805000000 488bcf 488b07 ff9050010000")
    if districts:
        # A second, disjoint strip is only legal after the shared first
        # rectangle. Never read beyond the original Frame cursor structure.
        code.reference("488d05", STATUS + 16)
        code.emit("4839c3")
        near("75", "after_arm")
        code.emit("837b1000")
        near("74", "after_arm")
        code.emit("4883c310")
        code.jump("begin")
        code.label("after_arm")
    code.emit("4885db")
    code.branch("84", 0xD15C)
    code.emit("31db 837c2424ff")
    code.branch("85", "begin")
    code.jump(0xD15C)

    for offset, target in short:
        pack_into("<b", code.data, offset, code.labels[target] - start - offset - 1)
    return code.close()


def _tables(*, trim=False, canals=False, districts=False):
    table = bytearray(pack("<II", READY, PENDING))
    for ident in range(min(PLAN_SIZES), max(PLAN_SIZES)+1):
        w, h = PLAN_SIZES.get(ident, (15, 15))
        table.extend((w | h << 4, h | w << 4))
    if trim:
        table.extend((0xff, 0xff, 0x11, 0x11))  # 1490, then 1491
        if canals:
            table.extend((0x11, 0x11, 0x11, 0x11))
            if districts:
                table.extend(b"\x11" * 14)
    return table


def _extend(output, info, section, data):
    """Use only the verified zero fill before the file alignment boundary."""
    index, part = next((i, s) for i, s in enumerate(info["sections"]) if s["name"] == section)
    at = part["raw"] + part["virtual_size"]
    size = part["virtual_size"] + len(data)
    if size > part["size"] or output[at:at+len(data)] != bytes(len(data)):
        raise ValueError("Missing space for the Venetian outline.")
    output[at:at+len(data)] = data
    pack_into("<I", output, info["table"] + 40*index + 8, size)


def _construct(image, *, trim=False, canals=False, districts=False):
    if (canals and not trim) or (districts and not canals):
        raise ValueError("Custom layout requires the corner preview.")
    if not isinstance(image, bytes) or sha256(image).hexdigest() != FRAME:
        raise ValueError("Unexpected Venetian outline Frame input.")
    pe, info = PE(image), _pe(image)
    text = pe.sections[0]
    pdata, size = pe.directory(3)
    if (text["name"] != ".text" or pe.read(_SITE, len(_ORIGINAL)) != _ORIGINAL
            or _PARENT not in pe.function_table() or pe.sections[3]["name"] != ".pdata"
            or (pdata, size) != (pe.sections[3]["rva"], pe.sections[3]["virtual"])):
        raise ValueError("Unexpected cursor or unwind data.")
    tail = text["rva"] + text["virtual"]
    marker = _align(tail, 16)
    data = pe.sections[2]
    if (marker != 0x9D450 or data["name"] != ".data" or data["rva"] + data["virtual"] > STATUS
            or not data["flags"] & 0x80000000 or STATUS + (48 if districts else 32 if trim else 16) > pdata):
        raise ValueError("Unexpected Frame preview layout.")
    start = marker + 4
    rdata = pe.sections[1]
    code = _outline(start, rdata["rva"] + rdata["virtual"], trim=trim, canals=canals, districts=districts)
    end = start + len(code)
    unwind = _align(end, 4)
    output = bytearray(image)
    # Reserve the sixteen-byte preview record in the zero-initialized
    # end of writable .data. Never extend into another section.
    pack_into("<I", output, info["table"] + 40*2 + 8, STATUS + (48 if districts else 32 if trim else 16) - data["rva"])
    # The cursor prologue has already saved RBX/RDI and reserved shadow
    # space. Chain the extra range to its original unwind information.
    _extend(output, info, ".rdata", _tables(trim=trim, canals=canals, districts=districts))
    _extend(output, info, ".text", bytes(marker-tail) + (b"QF18" if districts else b"QF14" if canals else b"QF12" if trim else b"QF78") + code + bytes(unwind-end)
            + bytes.fromhex("21000000") + pack("<III", *_PARENT))
    entry = (start, end, unwind)
    _extend(output, info, ".pdata", pack("<III", *entry))
    pack_into("<I", output, pe.optional + 112 + 3*8 + 4, size + 12)
    at = _offset(info, _SITE, len(_ORIGINAL))
    output[at:at+len(_ORIGINAL)] = (b"\xe9" + pack("<i", start-_SITE-5)).ljust(len(_ORIGINAL), b"\x90")
    pack_into("<I", output, pe.optional + 64, checksum(bytes(output)))
    result = bytes(output)
    check = PE(result)
    if (check.function_table() != pe.function_table() | {entry} or not check.executable(start, len(code))
            or check.read(start, len(code)) != code or check.image_size != pe.image_size):
        raise ValueError("Unexpected Venetian outline image.")
    return result


def derive_frame(image: bytes, *, trim=False, canals=False, districts=False) -> bytes:
    result = _construct(image, trim=trim, canals=canals, districts=districts)
    if sha256(result).hexdigest() != (DISTRICT_OUTPUT if districts else CANAL_OUTPUT if canals else TRIM_OUTPUT if trim else OUTPUT):
        raise ValueError("Unexpected Venetian outline Frame output.")
    return result
