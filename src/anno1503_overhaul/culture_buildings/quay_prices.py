"""Show a single finished deck's cost in the construction information panel.

Plan definitions remain free. The construction panel has no location, so
it shows the shore price. The live preview quotes the complete job at the
selected site. Only the native construction command can debit a settlement.
"""

from hashlib import sha256
from struct import pack, pack_into

from ..world_native import _align, _pe, checksum
from ..world_runtime_build import PE
from .culture_menu import _Branches
from .quay import PLAN_SIZES, PRICE


INPUT = "19ad877d0484b277f988626e5c05d7bc7653603ee4be91730168493471c33433"
TRIM_INPUT = "6eeccb88a4e46829e0e9fbb5b307df0e4e95a95ec9c0430d0577a10f56a83a76"
CANAL_INPUT = "fa672bdc1221e7aabdddf4b9326f85d5f6486f03118a66fdd085471738f68fc4"
DISTRICT_INPUT = "4e1690358a3600f72577a05c8b08ac3e79dd524b8d05a28d4a0544bcb1330db9"
CITY_INPUT = "9a2e6f8e4933269e3ea443f237889b22b7c67308c873eed1ac63686af00e5445"
OUTPUT = "ae5b41e656ac3e93c4f925b53c921129aed2497159a8f787647304f49fd1f0ad"
TRIM_OUTPUT = "acdda295a3671fb79d42522f4a58cd07855e9f598a1186afe90858f2565832ad"
CANAL_OUTPUT = "a89c3a0dd68e3d2b228e33146548d114fb104dc48b52f6628d3d0e3ebb00d285"
DISTRICT_OUTPUT = "1902c9fa0722c0e0baf88ad641ea5820f6c50ba743c28255ef00476e3adf56ad"
CITY_OUTPUT = "3355ee7e5a4bc1bbdcb279abc366b8ecdb6ba39f1c24b3a29d17eed5c16a95a3"
FRONTAGE_INPUT = "3d7183aa3e191d47cc9029f1bf4c315dc21b45aac13ef6cd523ce4a6b546b19f"
FRONTAGE_OUTPUT = "cf101167e063b73e54b5243c1a23fed3f0cd645197678f890d166abc37b76812"
_PANEL = "88b28c17b5667f80834376b4bc0a7532432b4ce7faed66f0777df03de19cc21b"
_PARENT = 0x35E6D, 0x36026, 0xC4A54
_MATERIALS, _COINS = 0x35F21, 0x35F85
_QUERY = bytes.fromhex("ff90a0010000")  # call qword ptr [rax+1a0h]


def price(tiles: int, *, offshore: bool = False) -> tuple[int, ...]:
    """Whole-plan coins, bricks, wood and tools, matching the native debit.

    The coast price covers the full footprint even when a dry strip remains
    in place. Round each offshore total once, after multiplying by area.
    """
    if type(tiles) is not int or tiles <= 0 or type(offshore) is not bool:
        raise ValueError("Invalid quay price request.")
    units = tiles * (3 if offshore else 2)
    return tuple((value * units + 1) // 2 for value in PRICE)


def _quote(start):
    # Both callers supply RCX = definition, RAX = its vtable. Leave these
    # and the original arguments untouched when tail-calling the stock query.
    # This leaf uses only volatile registers and does not change RSP.
    code = _Branches(start)
    first, last = min(PLAN_SIZES), max(PLAN_SIZES)
    code.emit("440fb75108 4181ea")            # R10D = definition ID - first
    code.data.extend(pack("<I", first))
    code.emit(f"4183fa{last-first:02x}")
    code.branch("87", "native")
    code.reference("4c8d1d", "areas")
    code.emit("470fb61413 4585d2")            # R10D = area, zero between plan IDs
    code.branch("84", "native")
    code.emit("85d2")
    code.branch("84", "material")
    code.emit("83fa01")
    code.branch("85", "native")
    coins, bricks, wood, tools = PRICE
    code.emit("4169c2")                       # EAX = R10D * coins
    code.data.extend(pack("<I", coins))
    code.emit("c3")
    code.label("material")
    code.emit("458d58d7 4183fb03")            # R11D = ware - 41
    code.branch("87", "native")
    code.reference("488d05", "goods")
    code.emit("420fb60418 410fafc2 c1e008 c3")  # native 8-bit fractional units
    code.label("native")
    code.emit("ffa0a0010000")                 # jmp qword ptr [rax+1a0h]
    code.label("goods")
    code.data.extend((tools, wood, bricks, 0))
    code.label("areas")
    for ident in range(first, last+1):
        width, height = PLAN_SIZES.get(ident, (0, 0))
        code.data.append(width*height)
    return code.close()


def _construct(image, *, trim=False, canals=False, districts=False, city=False):
    expected = (CITY_INPUT if city else DISTRICT_INPUT if districts else
                CANAL_INPUT if canals else TRIM_INPUT if trim else INPUT)
    if city and isinstance(image, bytes) and sha256(image).hexdigest() == FRONTAGE_INPUT:
        expected = FRONTAGE_INPUT
    if not isinstance(image, bytes) or sha256(image).hexdigest() != expected:
        raise ValueError("Unexpected waterfront menu for construction prices.")
    pe = PE(image)
    if (_PARENT not in pe.function_table()
            or sha256(pe.read(0x35E10, 0x36052-0x35E10)).hexdigest() != _PANEL
            or any(pe.read(site, len(_QUERY)) != _QUERY for site in (_MATERIALS, _COINS))):
        raise ValueError("Unexpected tViewBauInfo price query.")
    # Use only zero padding in the private, executable menu section.
    index = len(pe.sections)-2
    section = pe.sections[index]
    offset = _align(section["virtual"], 16)
    start = section["rva"] + offset
    code = _quote(start)
    size = offset + len(code)
    at = section["raw"] + section["virtual"]
    if (section["name"] != ".venmenu" or section["flags"] != 0x60000020
            or size > section["raw_size"]
            or image[at:section["raw"]+size] != bytes(size-section["virtual"])):
        raise ValueError("No verified space for the construction price display.")
    result = bytearray(image)
    pack_into("<I", result, _pe(image)["table"] + 40*index + 8, size)
    pos = section["raw"] + offset
    result[pos:pos+len(code)] = code
    for site in (_MATERIALS, _COINS):
        pack_into("<BiB", result, pe.offset(site, len(_QUERY)), 0xe8, start-site-5, 0x90)
    pack_into("<I", result, pe.optional+64, checksum(bytes(result)))
    updated = PE(bytes(result))
    if (not updated.executable(start, len(code)) or updated.read(start, len(code)) != code
            or updated.function_table() != pe.function_table()
            or any(updated.directory(i) != pe.directory(i) for i in range(16))):
        raise ValueError("Unexpected construction price image.")
    return updated.data


def derive_view(image: bytes, *, trim=False, canals=False, districts=False, city=False) -> bytes:
    result = _construct(image, trim=trim, canals=canals, districts=districts, city=city)
    expected = (CITY_OUTPUT if city else DISTRICT_OUTPUT if districts else
                CANAL_OUTPUT if canals else TRIM_OUTPUT if trim else OUTPUT)
    if city and sha256(image).hexdigest() == FRONTAGE_INPUT:
        expected = FRONTAGE_OUTPUT
    if sha256(result).hexdigest() != expected:
        raise ValueError("Unexpected waterfront price display output.")
    return result
