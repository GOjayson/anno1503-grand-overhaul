"""Build Tavern logistics and purchases from the exact Food 0.6 housing DLL.

The ten-byte Tavern record carries the three local amounts, sales activity,
rounding and refill order. No resident need or object changes size.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import struct
import tempfile

from .compiler import compile_dll
from .compiler_diagnostics import compilation_error
from .food_household import _compiler
from .city_statistics import FOOD06_GUARDED_WELT_SHA256
from .food_supply import FOOD_PROGRESSION_WELT_SHA256, relocation_entries
from .frozen_runner import source_directory
from .world_native import _align, _pe, checksum
from .world_runtime_build import PE, normalize_pe_metadata


_SOURCE = source_directory() / "native/alcohol_tavern.c"
_COMPILER = Path(__file__).resolve().parents[2] / ".local/toolchain/ziglang/zig.exe"
_PAYLOAD_SHA256 = "87826039852c8bc1de978d90bb0ddce687d6466327671d8ee7d19803bde9f98e"
WELT_SHA256 = "d35bb918ade309e54114804af8fdac36f43f276ab916e64acde8f4b23b0b5887"
GUARDED_WELT_SHA256 = "6e43167fcc23081e75cba009aa6383ca19c925d18c07d34cbe7a89cae30d1c6f"
_TAVERN = 0xF9A28
_UNIVERSAL = 0xF8688
_STOCK = 0x878A0
_SERVE = 0x879E0
_INCOME_GOODS = bytes(range(26, 41)) + bytes((24, 25, 45))


def _compile(compiler_path: Path, source_path: Path = _SOURCE) -> bytes:
    compiler, options = _compiler(compiler_path.resolve())
    with tempfile.TemporaryDirectory(prefix="anno-tavern-") as name:
        folder = Path(name)
        source = folder / source_path.name
        source.write_bytes(source_path.read_bytes())
        if source_path == _SOURCE:
            header = _SOURCE.with_name("alcohol_porter.h")
            (folder / header.name).write_bytes(header.read_bytes())
        elif source_path.name == "alcohol_house.c":
            header = source_path.with_name("alcohol_nearby.h")
            (folder / header.name).write_bytes(header.read_bytes())
        if source_path.name in ("alcohol_house.c", "alcohol_tavern.c"):
            header = source_path.with_name("alcohol_fulfillment.h")
            (folder / header.name).write_bytes(header.read_bytes())
        if source_path.name in ("alcohol_tavern.c", "alcohol_panel.c"):
            header = source_path.with_name("alcohol_prices.h")
            (folder / header.name).write_bytes(header.read_bytes())
        output = source.with_suffix(".dll")
        command = [str(compiler), "cc", "-target", "x86_64-windows-gnu", "-std=c11",
                   "-shared", "-nostdlib", "-O2", "-g0", "-fno-builtin",
                   "-fno-stack-protector", "-Wall", "-Wextra", "-Werror",
                   str(source), "-o", str(output)]
        result = compile_dll(command, cwd=folder, label="Tavern", timeout=120, **options)
        if result.returncode:
            raise ValueError(compilation_error("Tavern", result.stdout, result.returncode))
        data, _ = normalize_pe_metadata(output.read_bytes())
    return data


def _rel(site: int, opcode: bytes, target: int) -> bytes:
    return opcode + struct.pack("<i", target - site - len(opcode) - 4)


def _adapter(start: int, generic: int, stock: int, *, chooser: bool) -> bytes:
    """Tail-dispatch a stock query without touching any other production type.

    Both stock-selection sites have the residence in R13 and the seller's
    vtable in R8. At both pickup sites the vtable is in RAX, and 0x8bc32
    already resolved the tier for the subsequent sale call. The extra CALL
    return puts that tier at 0x70 instead of 0x68.
    """
    code = _rel(start, b"\x4c\x8d\x15", generic)      # lea r10,[rip+generic]
    if chooser:
        compare = bytes.fromhex("4d399050010000")   # cmp [r8+150h],r10
        delegate = bytes.fromhex("41ffa050010000")  # jmp [r8+150h]
        tier = bytes.fromhex("4d8b4d48 450fb609 4d89e8")  # tier, R8 = R13 (house)
    else:
        compare = bytes.fromhex("4c399050010000")   # cmp [rax+150h],r10
        delegate = bytes.fromhex("ffa050010000")    # jmp [rax+150h]
        tier = bytes.fromhex("448b4c2470 4d89f8")   # tier, R8 = R15 (house)
    code += compare + bytes((0x74, len(delegate))) + delegate + tier
    return code + _rel(start + len(code), b"\xe9", stock)


def _bind_helpers(helpers: PE, start: int, entries: set, *,
                  export_count: int = 16) -> tuple[bytearray, dict[str, int]]:
    """Embed the pinned import-free functions with their original RIP spacing."""
    text, rdata = helpers.sections[:2]
    if (text["name"], rdata["name"], text["rva"]) != (".text", ".rdata", 0x1000):
        raise ValueError("Unexpected Tavern helper layout.")
    delta = start - text["rva"]
    payload = bytearray(rdata["rva"] + rdata["raw_size"] - text["rva"])
    for section in (text, rdata):
        rva, size = section["rva"], section["raw_size"]
        offset = rva - text["rva"]
        payload[offset:offset+size] = helpers.read(rva, size)

    functions = helpers.function_table()
    for begin, end, unwind in functions:
        if (not helpers.executable(begin, end - begin)
                or not rdata["rva"] <= unwind < rdata["rva"] + rdata["virtual"]
                or helpers.read(unwind, 1) != b"\x01"):
            raise ValueError("Unexpected Tavern unwind record.")
        entries.add((begin + delta, end + delta, unwind + delta))

    # Bind each virtual by its exported name. Even a small compiler change
    # can move several functions without changing their order.
    directory, _ = helpers.directory(0)
    count, named, addresses, names, ordinals = struct.unpack("<5I", helpers.read(directory + 20, 20))
    if count != named or count != export_count:
        raise ValueError("Unexpected Tavern helper export count.")
    exports = {}
    for i in range(named):
        key, = struct.unpack("<I", helpers.read(names + 4*i, 4))
        name = helpers.read(key, 32).split(b"\0", 1)[0].decode("ascii")
        ordinal, = struct.unpack("<H", helpers.read(ordinals + 2*i, 2))
        target, = struct.unpack("<I", helpers.read(addresses + 4*ordinal, 4))
        if (ordinal >= count or name in exports
                or target not in {begin for begin, _, _ in functions}):
            raise ValueError("Invalid Tavern helper export.")
        exports[name] = target + delta
    return payload, exports


def _construct(data: bytes, authored: bytes) -> bytes:
    if sha256(authored).hexdigest() != _PAYLOAD_SHA256:
        raise ValueError("The compiled Tavern helpers differ from the inspected build.")
    pe, helpers, info = PE(data), PE(authored), _pe(data)
    if any(helpers.directory(i) != (0, 0) for i in (1, 5, 13)):
        raise ValueError("Tavern helpers must be import-free and position-independent.")
    base = info["image_base"]
    section_align, file_align = struct.unpack_from("<II", data, pe.optional + 32)
    start = _align(pe.image_size, section_align)
    result = bytearray(data)
    relocations = relocation_entries(pe)

    def edit(at: int, before: bytes, after: bytes):
        if len(after) > len(before) or pe.read(at, len(before)) != before:
            raise ValueError(f"Tavern native preimage differs at {at:#x}.")
        offset = pe.offset(at, len(before))
        result[offset:offset + len(before)] = after.ljust(len(before), b"\x90")

    entries = pe.function_table()
    payload, exports = _bind_helpers(helpers, start, entries)
    stock = exports["tavern_stock"]

    def append(block: bytes) -> int:
        at = start + len(payload)
        payload.extend(block)
        return at

    def redirect(at: int, original: int, target: int):
        if at not in relocations:
            raise ValueError("A Tavern virtual is missing its DIR64 entry.")
        edit(at, struct.pack("<Q", base + original), struct.pack("<Q", base + target))

    # Generic +150h is the household service. +180h queries one local good.
    generic = append(bytes.fromhex("41b9ff000000"))  # mov r9d,255
    append(_rel(start + len(payload), b"\xe9", stock))
    redirect(_TAVERN + 0x150, _STOCK, generic)
    redirect(_TAVERN + 0x160, _SERVE, exports["tavern_serve"])
    redirect(_TAVERN + 0x180, _STOCK, exports["tavern_input"])
    redirect(_TAVERN + 0x120, 0x878B0, exports["porter_tick"])
    redirect(_TAVERN + 0x188, 0x879D0, exports["porter_deliver"])
    redirect(_TAVERN + 0x1B0, 0x84110, exports["porter_source"])
    redirect(_UNIVERSAL + 0x120, 0x80280, exports["farm_tick"])
    redirect(_UNIVERSAL + 0x188, 0x80640, exports["farm_deliver"])
    for chooser, sites, before in (
        (True, (0x88CCE, 0x88D68), "41ff9050010000"),
        (False, (0x8BCC9, 0x8BDA8), "ff9050010000"),
    ):
        adapter = append(_adapter(start + len(payload), generic, stock, chooser=chooser))
        for at in sites:
            edit(at, bytes.fromhex(before), _rel(at, b"\xe8", adapter))

    # Only intercept the two resident purchases from a Tavern. The native
    # seller and amount stay in RCX/R8. R15 owns the house, and the cargo
    # pointer is in RDI for the first basket and RBX for the second.
    for at, cargo in ((0x8BD2E, "4889fa"), (0x8BE06, "4889da")):
        adapter = append(_rel(start + len(payload), b"\x4c\x8d\x15", exports["tavern_serve"]))
        append(bytes.fromhex("4c399060010000 7406 ffa060010000"))  # delegate non-Taverns
        append(bytes.fromhex(cargo + " 4d89f9"))  # RDX = cargo, R9 = R15
        append(_rel(start + len(payload), b"\xe9", exports["resident_buy"]))
        edit(at, bytes.fromhex("ff9060010000"), _rel(at, b"\xe8", adapter))

    # Three 16-byte tWare slots in tBewohnerZivilist. Clear their padding
    # together with the original ID and count. R14 is zero at construction.
    for at, offset in ((0xC377B, 0xC8), (0xC3791, 0xD8), (0xC37A7, 0xE8)):
        edit(at, bytes.fromhex(f"c683{offset:02x}00000000 664489b3{offset+2:02x}000000"),
             bytes.fromhex(f"4c89b3{offset:02x}000000"))

    # tJobWalkHomeZivilist uses RBX for the cargo. Only the original house
    # receiver consumes its split. Leave the production porter untouched.
    receive = append(_rel(start + len(payload), b"\x4c\x8d\x15", 0x88AA0))
    append(bytes.fromhex("4d399188010000 7407 41ffa188010000 4989d9"))
    append(_rel(start + len(payload), b"\xe9", exports["resident_deliver"]))
    edit(0x8D651, bytes.fromhex("41ff9188010000"), _rel(0x8D651, b"\xe8", receive))

    # House +14h is the four-byte gap between flags and city. Preserve the
    # original eight-byte stream header (residents, count and format at
    # bytes 1..3), using its zero padding for a tag and the delivered mix.
    # Both native stream branches converge at the same header read/write.
    clear_house = append(bytes.fromhex("33c0 48894628 894614 c3"))
    edit(0xA69B7, bytes.fromhex("33c0 48894628"), _rel(0xA69B7, b"\xe8", clear_house))
    pack = append(bytes.fromhex("884d32 c6453302 c64530d5 448b5614 44895534 c3"))
    edit(0x896BD, bytes.fromhex("884d32 c6453302"), _rel(0x896BD, b"\xe8", pack))
    unpack = append(bytes.fromhex("33c0 807d30d5 7509 807d3302 7503 8b4534 "
                                  "894714 8b4550 410106 c3"))
    edit(0x892CD, bytes.fromhex("8b4550 410106"), _rel(0x892CD, b"\xe8", unpack))

    # RCX is zero at construction. Clear the reviewed four-byte gap before
    # the city pointer, all four 16-bit words and both worker pointers.
    clear = append(bytes.fromhex("894e14 48894e28 48894e30 48894e38 c3"))
    edit(0xA6FDE, bytes.fromhex("33c0 48894630 48894638 894e28"),
         _rel(0xA6FDE, b"\xe8", clear))

    # Keep the native stream, size and error paths. Both callers have the
    # standard shadow space, and their ten-byte record lives at RSP + 30h.
    load = bytes.fromhex("4889f9 488d542430")  # RCX = RDI, RDX = record
    edit(0x87AB4, bytes.fromhex("0fb7442432 66894728 0fb7442438 6689472a"),
         load + _rel(0x87AB4 + len(load), b"\xe8", exports["tavern_load"]))
    # The stream's fourth argument is the caller's bytes-written pointer.
    # Spill R9 before C can clobber it. At entry the return address shifts
    # the caller's RSP + 28h to RSP + 30h. Both stream branches need it.
    snapshot = append(bytes.fromhex("4c894c2430"))
    append(_rel(start + len(payload), b"\xe9", exports["tavern_save"]))
    save = bytes.fromhex("4889542440 488d542430")  # preserve stream above record
    save += _rel(0x87B34 + len(save), b"\xe8", snapshot)
    save += bytes.fromhex("488b542440 4c8bd2 41b80a000000")
    edit(0x87B34, bytes.fromhex("33c0 4c8bd2 4889442430 41b80a000000 0fb74128 6689442432 0fb7412a"), save)
    edit(0x87B58, bytes.fromhex("6689442438"), bytes.fromhex("4c8b4c2428"))

    # TakeWare resolves its source again on arrival. Pass the worker in R9
    # so the hook can identify the owning Tavern or forward unchanged.
    pickup = append(bytes.fromhex("4989f1"))  # mov r9,rsi
    append(_rel(start + len(payload), b"\xe9", exports["porter_pickup"]))
    edit(0x8A5D5, bytes.fromhex("ff9358010000"), _rel(0x8A5D5, b"\xe8", pickup))

    # Admit exactly 24..40, 45, 54..55. Retain native stock and sales.
    gate = 0x147390
    checks = bytearray()
    for compare, jump in (("8d42e8 83f810", 0x86), ("83fa2d", 0x84), ("8d42ca 83f801", 0x86)):
        checks.extend(bytes.fromhex(compare))
        checks.extend(_rel(gate + len(checks), bytes((0x0F, jump)), 0xB4FB8))
    checks.extend(_rel(gate + len(checks), b"\xe9", 0xB4FEF))
    edit(gate, bytes.fromhex("83fa18 0f841fdcf6ff 83fa19 0f8416dcf6ff "
                             "83fa2d 0f840ddcf6ff 8d42e6 83f80e 0f8601dcf6ff e933dcf6ff"), checks)
    if pe.read(0x14743E, len(_INCOME_GOODS)) != _INCOME_GOODS:
        raise ValueError("The Food income list differs.")
    # Enter the new sum/clear helper before the original function prologue.
    # The caller continues to own rounding, treasury and maintenance.
    edit(0x1473C0, bytes.fromhex("5356574154"), _rel(0x1473C0, b"\xe9", exports["tavern_income"]))

    # tStadt allocation/free size, followed by its last four-byte member.
    # Clear the four bytes of tail padding too when constructing a city.
    if (pe.read(0x5CCEF, 5) != bytes.fromhex("b960320000")
            or pe.read(0xB85E9, 5) != bytes.fromhex("ba60320000")
            or pe.read(0xB567A, 7) != bytes.fromhex("83b9583200000a")):
        raise ValueError("Unexpected city sales layout.")
    clear_sales = append(bytes.fromhex("4889b758320000 c3"))
    edit(0xB8EEC, bytes.fromhex("89b758320000"), _rel(0xB8EEC, b"\xe8", clear_sales))

    # The stock writer uses R15 (city) and EDI (good). Prepare its eight
    # bytes in place, then reconstruct the original stream arguments.
    write = bytes.fromhex("4c89f9 89fa")
    write += _rel(0xB70B0 + len(write), b"\xe8", exports["city_stock_save"])
    write += bytes.fromhex("4889442450 4c8d4c2430 488d542450 41b808000000 488b03 31c9")
    edit(0xB70B0, bytes.fromhex("8b064c8d4c2430c1e808488d54245048894c245041b8080000006689442452488b0366897c2450"), write)
    # Read only after the game's ID translation has resolved the good
    # into CX. Both the original and extended records have the same size.
    read = bytes.fromhex("0fb7d1 4889f1 4c8b442478")
    read += _rel(0xB61AC + len(read), b"\xe8", exports["city_stock_load"])
    edit(0xB61AC, bytes.fromhex("0fb754247a0fb7c1c1e208488d0c4089948e78040000"), read)

    functions = sorted(entries)
    if any(a[1] > b[0] for a, b in zip(functions, functions[1:])):
        raise ValueError("Tavern unwind ranges overlap.")
    payload.extend(bytes(-len(payload) % 4))
    pdata = append(b"".join(struct.pack("<III", *item) for item in functions))
    header = info["table"] + 40 * len(pe.sections)
    if header + 40 > pe.header_size or data[header:header + 40] != bytes(40):
        raise ValueError("No free Tavern section header.")
    raw, size = _align(len(data), file_align), _align(len(payload), file_align)
    struct.pack_into("<8sIIIIIIHHI", result, header, b".tavern", len(payload), start,
                     size, raw, 0, 0, 0, 0, 0x60000020)
    struct.pack_into("<H", result, pe.pe + 6, len(pe.sections) + 1)
    struct.pack_into("<I", result, pe.optional + 4, pe.unpack("<I", pe.optional + 4)[0] + size)
    struct.pack_into("<I", result, pe.optional + 56, _align(start + len(payload), section_align))
    struct.pack_into("<II", result, pe.optional + 112 + 24, pdata, len(entries) * 12)
    result.extend(bytes(raw - len(data)) + payload + bytes(size - len(payload)))
    struct.pack_into("<I", result, pe.optional + 64, checksum(bytes(result)))
    output = bytes(result)
    checked = PE(output)
    if (checked.function_table() != entries or relocation_entries(checked) != relocations
            or any(checked.directory(i) != pe.directory(i) for i in range(16) if i != 3)):
        raise ValueError("Tavern composition altered unrelated PE metadata.")
    return output


def transform_welt(data: bytes, *, compiler_path: Path | None = None, city_statistics_guard=False) -> bytes:
    """Accept only the reviewed housing derivative. Never touch an installation."""
    expected = FOOD06_GUARDED_WELT_SHA256 if city_statistics_guard else FOOD_PROGRESSION_WELT_SHA256
    if not isinstance(data, bytes) or sha256(data).hexdigest() != expected:
        raise ValueError("The Tavern requires the matching Food 0.6 housing build.")
    output = _construct(data, _compile(_COMPILER if compiler_path is None else Path(compiler_path)))
    if sha256(output).hexdigest() != (GUARDED_WELT_SHA256 if city_statistics_guard else WELT_SHA256):
        raise ValueError("The Tavern World DLL differs from its reviewed fingerprint.")
    return output
