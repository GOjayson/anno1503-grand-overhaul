"""Compile the opt-in single-player city command and verify its offline image."""

from hashlib import sha256
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory
import os

from ..world_native import _align
from ..world_runtime_build import PE
from .culture_menu import _Branches

FRAME = "dfd7c76dfc0b017fa5142c46a2bb084c01fc750a049d85ca70b56dca2f555ccd"
ZIG = "086ce9d47ba42f33a514e1a6e04eb1d4a8fa1d75e0868e0213caad447c91e864"
COMPILED = "09de9bc4c6f9f60917303645e8aa818e01513a0590fc8b951672f26579e1345d"
OUTPUT = "01236e5ce546a10aa80cc29c2e6a059688076d36f9278e67dd148d8936c8a1bb"
ISLAND_COMPILED = "293ebe6bc00f18484777c9a533665a22de8e17e84ead152c7a5392a6d348ecc9"
LEGACY_ISLAND_OUTPUT = "a2a2401d66c79d4b060f69b44bf367443bc7bac40238e5b4c3b3a2580ab69b65"
TRIM_WORLD_OUTPUT = "6b7665c805a6be9dd058148328afc835edf00feb5fd6707bc6543b454ca99162"
CANAL_WORLD_OUTPUT = "85a65bad3606b9d053f77c432fc87ae5b993ae5e66c3d29f7df698d2f0e6041f"
DISTRICT_WORLD_OUTPUT = "ea1558fd64d96c29f434200e1da31d4e1497915b260c533ab2da73a31323ac4e"
LAGOON_OUTPUT = "f1f3265ab9004f0d9f6c83022ef5fed9f375bfdef83a609cd9abc0cc732e1d71"
ARCADE_OUTPUT = "fdb60f9abccb13542bc8053f22cde40b8002aa49c3c054b48407492106cc98f7"
RIALTO_OUTPUT = "41aa1c5c433f0dbbbcc92ae0694bc7f07232055fc192c65941e6126f58db562a"
ISLAND_OUTPUT = "270c6eef443df296c42caa71d1ae01466ec2a8ae36bfebd602e9d1d6f24f20aa"
RIVA_OUTPUT = "c83d07dbe43e3a9380778ce5570ab0111915cb32a45b17967ae4cc9abeee9c78"
BORDER_OUTPUT = "922f6f7e8d824ae86d947ea9890c0bca2c0df1136b1edd7fbf5a4792f0c9212d"
PHASE56_OUTPUT = "636fe983669b7f61dff96664cf88c1ecd61b4b2453c91f75bdd74874477c38e4"
PHASE4_OUTPUT = "b148f8e97c683d269d7dbe0195f215b2d87c07910c8d62cefd83046019314572"
PHASE3_OUTPUT = "9eb40a6a00f3c5ad123df2746bb0c37e3d217a6d698ea951e4340d4de07020a0"
PHASE2_OUTPUT = "d20f6920ae8a4964a401bba08127f19a75e0fcea07d6a4ac29597b835cd13476"
PARENT = (0xa9ee0, 0xaa605, 0x11ca88)
BODY = "2982f074cde2c415602344f117ba906db5a24c0386230ded8d231540ca530b04"
SITE = 0xaa4b4
ORIGINAL = bytes.fromhex("488b4e204181e400000040458bc4498bd7488b01ff90f8000000")


def compile_surface(*, islands=False):
    zig = Path(os.environ.get("ANNO_QUAY_ZIG", ""))
    if not zig.is_file() or sha256(zig.read_bytes()).hexdigest() != ZIG:
        raise ValueError("Set ANNO_QUAY_ZIG to the reviewed Zig 0.16.0 Windows x64 compiler.")
    src = Path(__file__).resolve().parents[1] / "native" / "quay" / "quay.c"
    with TemporaryDirectory() as work:
        for arguments in (
            ["cc", "-target", "x86_64-windows-gnu", "-Oz", "-std=c11", "-ffreestanding",
             "-funwind-tables", "-fno-stack-protector", "-fasynchronous-unwind-tables",
             "-Wall", "-Werror", *(["-DQUAY_ISLANDS"] if islands else []),
             "-c", str(src), "-o", "quay.obj"],
            ["lld-link", "/entry:quay", "/nodefaultlib", "/subsystem:windows", "/machine:x64",
             "/timestamp:0", "/out:quay.bin", "quay.obj"],
        ):
            if run([str(zig.resolve()), *arguments], cwd=work).returncode:
                raise ValueError("Could not compile the live quay command.")
        return (Path(work) / "quay.bin").read_bytes()


def add_command(pe, rva, payload, entries, compiled, *, islands=False):
    if (PARENT not in entries or pe.read(SITE, len(ORIGINAL)) != ORIGINAL
            or sha256(pe.read(0xa9e70, 0xaa66a-0xa9e70)).hexdigest() != BODY
            or sha256(compiled).hexdigest() != (ISLAND_COMPILED if islands else COMPILED)):
        raise ValueError("Unexpected city command or live quay build.")
    linked = PE(compiled)
    if (any(linked.directory(i) != (0, 0) for i in range(16) if i != 3)
            or [s["name"] for s in linked.sections] != [".text", ".rdata", ".pdata"]):
        raise ValueError("Expected a self-contained quay command without imports or relocations.")
    # Keep text and read-only data at their linked distance. The only
    # address-bearing metadata is the leaf-unwind table, relocated below.
    start = rva + len(payload)
    code = _Branches(start)
    # 1479 may become a free survey. Other sizes are live-only, so a
    # declined request must never leave a marker in an ordinary save.
    if islands:
        from .quay import CANAL, DISTRICT_TOOLS, DRAW, TRIM
        for ident in (TRIM, DRAW, CANAL, *DISTRICT_TOOLS):
            code.emit("6641813f")
            code.data.extend(pack("<H", ident))
            code.branch("84", "plan")
    code.emit("410fb707 2dc7050000 83f802")  # (unsigned)(id-1479) <= 2
    code.branch("86", "plan")
    code.emit("83e808 83f802")               # (unsigned)(id-1487) <= 2
    code.branch("87", "stock")
    code.label("plan")
    code.reference("488d0d", 0)             # module base
    code.emit("488bd6 4d8bc7")              # city, validated command
    code.emit("4c8b8c24c8010000")           # native caller after push*5 + 1a0
    code.call("entry")
    if islands:
        # A stock 1479 marker is legal only for an explicitly waiting,
        # all-water historical survey. Never cover land or a road when a
        # review fails, the player lacks supplies, or the pipe is absent.
        code.emit("83f802")
        code.branch("85", "handled")
    else:
        code.emit("85c0")
        code.branch("85", "handled")
    code.emit("6641813fc705")
    code.branch("84", "stock")
    code.label("handled")
    code.emit("4181e400000040")             # native nonvolatile R12D result
    code.jump(SITE+len(ORIGINAL))
    code.label("stock")
    code.data.extend(ORIGINAL)
    code.jump(SITE+len(ORIGINAL))
    end = code.at
    align = _align(end, 4)
    code.data.extend(bytes(align-end) + bytes.fromhex("21000000") + pack("<III", *PARENT))
    entries.append((start, end, align))
    base = _align(code.at, 16) - 0x1000
    entry, = linked.unpack("<I", linked.optional+16)
    code.labels["entry"] = base + entry
    for s in linked.sections[:2]:
        code.data.extend(bytes(base+s["rva"]-code.at))
        code.data.extend(linked.read(s["rva"], s["virtual"]))
    for a, b, info in sorted(linked.function_table()):
        if linked.read(info, 1) != b"\x01" or not linked.executable(a, b-a):
            raise ValueError("Unsupported live command unwind data.")
        entries.append((base+a, base+b, base+info))
    code.data.extend(bytes(_align(code.at, 4)-code.at))
    payload.extend(code.close())
    return start, code.labels["entry"]
