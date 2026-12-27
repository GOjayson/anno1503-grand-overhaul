"""Replay ship construction, destruction and PRIVAT streams in an isolated CPU.

No game process or saves. This exercises the compiled captain codec and
wrappers, HE dispatchers and native ship and route methods.
"""
import hashlib
from io import BytesIO
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".local/toolchain/world-options-validation")]
from anno1503_overhaul import navy_native
from anno1503_overhaul.world_runtime_build import STOCK_SHA256

WORLD, GAME, SIDE = 0x310000000, 0x320000000, 0x330000000
STOP, STACK = 0x41000000, 0x41002ff8
SHIP, DEFINITION, OWNER, STREAM, COUNT, MAPPING = [STOP + i * 0x1000 for i in range(4, 10)]
SCENE, CAREER, FRAME = STOP + 0xc000, STOP + 0xd000, 0x340000000


def captain_record(version, xp, mask=7, status=b"\xff"*18 + bytes(2)):
    # Independent wire encoding. Preserve partial sailing distance in every version.
    body = struct.pack("<6I20s", version, 987, xp, mask & 0xffffffff, 2345, mask >> 32, b"Lucia")
    if version != 1:
        body += status
    total = 2166136261
    for byte in body:
        total = ((total ^ byte) * 16777619) & 0xffffffff
    return body + struct.pack("<I", total)


PAYLOAD = captain_record(3, 600)
NAVY = b"NAVY\0\0\x44\0" + PAYLOAD


def replace_captain(blob, record):
    child = b"NAVY\0\0" + struct.pack("<H", len(record)) + record
    result = bytearray(blob.replace(NAVY, child, 1))
    offset = result.index(b"PRIVAT") + 6
    size, = struct.unpack_from("<H", result, offset)
    struct.pack_into("<H", result, offset, size + len(child) - len(NAVY))
    return bytes(result)


class NavySaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pefile
            import unicorn as u
            from unicorn import x86_const as x
        except ImportError:
            raise unittest.SkipTest("The optional PE and Unicorn tools are required.")
        cls.u, cls.x = u, x
        stock = ROOT / ".local/game-copies/World Settings"
        zig = ROOT / ".local/toolchain/ziglang/zig.exe"
        if not all(path.is_file() for path in (zig, stock / "AnnoWelt.dll", stock / "AnnoGame.dll")):
            raise unittest.SkipTest("Requires stock HE modules and the local Zig compiler.")
        cls.images = {}
        for address, name in ((WORLD, "AnnoWelt.dll"), (GAME, "AnnoGame.dll")):
            raw = (stock / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != STOCK_SHA256[name]:
                raise AssertionError(f"Unexpected HE fixture for {name}")
            cls.images[address] = pefile.PE(data=raw).get_memory_mapped_image(ImageBase=address)
            if address == WORLD:
                # Exercise the actual import descriptors, CALLs and thunks.
                mod = pefile.PE(data=navy_native.transform(name, raw))
                library = next(entry for entry in mod.DIRECTORY_ENTRY_IMPORT
                               if entry.dll.decode() == navy_native.LIBRARY)
                cls.bindings = {WORLD + sym.address - mod.OPTIONAL_HEADER.ImageBase: sym.name.decode()
                                for sym in library.imports}
                cls.modified = mod.get_memory_mapped_image(ImageBase=WORLD)
        with tempfile.TemporaryDirectory() as tmp:
            src = ROOT / "src/anno1503_overhaul/native/navy"
            # Only the test DLL exposes these accessors.
            Path(tmp, "codec.c").write_text("""
                #include "navy.h"
                __declspec(dllexport) int assign_record(void *ship, const unsigned char *buf) {
                    return navy_decode(ship, buf, NAVY_SAVE_BYTES);
                }
                __declspec(dllexport) int read_record(void *ship, unsigned char *buf) {
                    return navy_encode(ship, buf);
                }
                __declspec(dllexport) int holds_fit(void *ship, uint64_t skills) {
                    return navy_holds_fit(ship, skills);
                }
                __declspec(dllexport) void survey_tick(void *ship) {
                    navy_watch(ship, navy_skills(ship));
                }
            """, encoding="ascii")
            subprocess.run([zig, "cc", "-target", "x86_64-windows-gnu", "-O2", "-shared",
                            "-I", src, src / "save.c", src / "captains.c", src / "combat.c",
                            src / "merchant.c", src / "watch.c", src / "tree.c", src / "holds.c",
                            src / "quarters.c", "codec.c", "-luser32", "-lgdi32",
                            "-o", "fixture.dll"], cwd=tmp, check=True)
            side = pefile.PE(data=Path(tmp, "fixture.dll").read_bytes())
            cls.exports = {sym.name.decode(): SIDE + sym.address for sym in side.DIRECTORY_ENTRY_EXPORT.symbols}
            imports = (sym for entry in side.DIRECTORY_ENTRY_IMPORT for sym in entry.imports)
            handle = next(sym.address for sym in imports if sym.name == b"GetModuleHandleW")
            cls.module_handle = SIDE + handle - side.OPTIONAL_HEADER.ImageBase
            cls.images[SIDE] = side.get_memory_mapped_image(ImageBase=SIDE)

    def put(self, at, fmt, *args):
        self.vm.mem_write(at, struct.pack("<" + fmt, *args))

    def get(self, at, fmt):
        return struct.unpack("<" + fmt, self.vm.mem_read(at, struct.calcsize("<" + fmt)))[0]

    def stub(self, address, callback):
        def dispatch(vm, pc, length, user):
            result = callback(*(vm.reg_read(reg) for reg in self.args))
            vm.reg_write(self.x.UC_X86_REG_RAX, result or 0)

        self.vm.mem_write(address, b"\xc3")
        self.vm.hook_add(self.u.UC_HOOK_CODE, dispatch, begin=address, end=address)

    def call(self, entry, *args):
        x = self.x
        self.put(STACK, "Q", STOP)
        self.vm.reg_write(x.UC_X86_REG_RSP, STACK)
        for reg, value in zip(self.args, args):
            self.vm.reg_write(reg, value)
        if len(args) > 4:
            self.put(STACK + 0x28, "Q", args[4])
        self.vm.emu_start(entry, STOP, count=30000)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), STOP)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RSP), STACK + 8)
        return self.vm.reg_read(x.UC_X86_REG_RAX)

    def machine(self, direct=False, patched=True):
        u, x = self.u, self.x
        self.vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        self.args = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)
        for base, image in self.images.items():
            if patched and base == WORLD:
                image = self.modified
            self.vm.mem_map(base, (len(image) + 4095) & ~4095)
            self.vm.mem_write(base, image)
        self.vm.mem_map(STOP, 0x10000)
        if patched:
            for address, name in self.bindings.items():
                self.put(address, "Q", self.exports[name])
        # Single player with the client's and server's pointers both null.
        self.vm.mem_map(FRAME + 0xc6000, 0x1000)
        self.put(self.module_handle, "Q", STOP + 0x100)

        def module(name, *_):
            dll = bytes(self.vm.mem_read(name, 28)).decode("utf-16le").split("\0")[0]
            return {"AnnoWelt.dll": WORLD, "AnnoFrame.dll": FRAME, "AnnoGame.dll": GAME}[dll]

        def move_bytes(dst, src, n, _):
            if n:
                self.vm.mem_write(dst, bytes(self.vm.mem_read(src, n)))
            return dst

        self.stub(STOP + 0x100, module)
        # Two empty 12-pointer vectors, a trade job and its linked list node.
        self.alloc = iter((STOP + 0xa000, STOP + 0xb000, STOP + 0xe000, STOP + 0xf000))
        self.stub(WORLD + 0xe46bc, lambda *_: next(self.alloc))
        self.stub(WORLD + 0xe46f8, lambda *_: 0)
        self.stub(WORLD + 0xe62f6, move_bytes)
        self.stub(WORLD + 0xe58ea, lambda dst, val, n, _: self.vm.mem_write(dst, bytes([val]) * n))
        self.put(WORLD + 0xea288, "Q", STOP + 0x200)
        self.stub(STOP + 0x200, lambda dst, n, src, _: self.vm.mem_write(dst, bytes(self.vm.mem_read(src, n))))
        self.stub(STOP + 0x300, lambda *_: DEFINITION)
        self.construct()
        self.stream(direct)

    def construct(self):
        x = self.x
        # Execute the single factory call, stopping after the real constructor.
        self.vm.reg_write(x.UC_X86_REG_RSP, STACK - 8)
        self.vm.reg_write(x.UC_X86_REG_RCX, SHIP)
        self.vm.emu_start(WORLD + 0xc3480, WORLD + 0xc3485, count=5000)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), WORLD + 0xc3485)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RAX), SHIP)
        self.assertEqual(self.get(SHIP, "Q"), WORLD + 0xee000)
        self.put(SHIP + 0x10, "Q", DEFINITION)
        self.put(DEFINITION, "Q", GAME + 0x21038)
        self.put(DEFINITION + 0xf2, "H", 6000)
        self.put(DEFINITION + 0xfa, "H", 50 * 256)
        self.put(DEFINITION + 0xfe, "BBB", 4, 2, 6)
        # Use the same native +0x58 binding calls as tBewohnerTab creation
        # and player registration, before dispatching the resident reader.
        self.put(SCENE, "Q", WORLD + 0xff650)
        self.put(SCENE + 0x200, "Q", SCENE + 0x300)
        self.put(SCENE + 0x300, "Q", SCENE + 0x400)
        self.put(SCENE + 0x4e0, "Q", STOP + 0x300)
        self.put(OWNER, "Q8xQ", WORLD + 0xfabe0, SCENE)
        self.put(OWNER + 0x9e, "H", 1)
        bind = self.get(WORLD + 0xee058, "Q")
        self.assertEqual(self.call(bind, SHIP, SCENE), 0)
        self.assertEqual(self.call(bind, SHIP, OWNER), 0)
        self.assertEqual(self.get(SHIP + 0x20, "Q"), SCENE)
        self.assertEqual(self.get(SHIP + 0x270, "Q"), OWNER)
        self.put(SHIP + 0xc0, "H", 3000)
        self.put(SHIP + 0xce, "B", 3)
        self.put(SHIP + 0x150, "BxH", 42, 17 * 256)
        self.put(SHIP + 0x168, "BxH", 41, 50 * 256)
        self.put(MAPPING + 2 * 41, "H", 41)
        self.put(MAPPING + 2 * 42, "H", 42)
        self.vm.mem_write(SHIP + 0x298, b"Meridian\0")

    def stream(self, direct):
        self.data = BytesIO()
        self.short = False
        write, read, seek = STREAM + 0x200, STREAM + 0x220, STREAM + 0x240
        self.put(STREAM, "QQ", WORLD + 0xffb58 if direct else STREAM + 0x80, STREAM + 0x100)
        self.put(STREAM + 0x80, "QQQ", write, read, seek)
        self.put(WORLD + 0xea078, "Q", write)
        self.put(WORLD + 0xea028, "Q", read)
        self.put(WORLD + 0xea070, "Q", seek)

        def output(obj, buf, size, actual):
            data = self.vm.mem_read(buf, size)
            if self.short and data.startswith(b"NAVY"):
                data = data[:-1]
            self.put(actual, "I", self.data.write(data))
            return 1

        def load(obj, buf, size, actual):
            data = self.data.read(size)
            if data:
                self.vm.mem_write(buf, data)
            self.put(actual, "I", len(data))
            return 1

        def move(obj, amount, third, fourth):
            origin = fourth if direct else third
            self.assertEqual(origin, 1)
            return self.data.seek((amount ^ 0x80000000) - 0x80000000, origin)

        self.stub(write, output)
        self.stub(read, load)
        self.stub(seek, move)

    def assign(self):
        self.vm.mem_write(CAREER, PAYLOAD)
        self.assertEqual(self.call(self.exports["assign_record"], SHIP, CAREER), 1)

    def captain(self):
        self.vm.mem_write(CAREER, bytes(68))
        length = self.call(self.exports["read_record"], SHIP, CAREER)
        self.assertIn(length, (0, 68))
        return bytes(self.vm.mem_read(CAREER, length))

    def save(self):
        self.data = BytesIO()
        self.assertEqual(self.call(WORLD + 0x8150, SHIP, STREAM, 0, COUNT), 1)
        self.assertEqual(self.get(COUNT, "I"), len(self.data.getvalue()))
        return self.data.getvalue()

    def load(self, blob):
        self.vm.mem_write(SHIP + 0x298, bytes(32))
        self.put(SHIP + 0x150, "I", 0)
        self.put(SHIP + 0x168, "I", 0)
        self.data = BytesIO(blob)
        result = self.call(WORLD + 0x7af0, SHIP, STREAM, MAPPING, len(blob), COUNT)
        self.assertEqual(result, 1)
        self.assertEqual(self.get(COUNT, "I"), len(blob))
        self.assertEqual(self.data.tell(), len(blob))
        self.assertEqual(self.vm.mem_read(SHIP + 0x298, 9), b"Meridian\0")
        self.assertEqual(self.get(SHIP + 0x152, "H"), 17 * 256)
        self.assertEqual(self.get(SHIP + 0x16a, "H"), 50 * 256)

    def round_trip(self, direct):
        self.machine(direct, patched=False)
        # Real tRouteSchiff::add, with a tJobTakeWareTrader (type 10).
        self.call(WORLD + 0x93150, SHIP + 0x100, COUNT, 10, 0)
        job = self.get(self.get(COUNT, "Q") + 0x10, "Q")
        self.assertEqual(self.get(job, "Q"), WORLD + 0xfa190)
        self.put(job + 8, "HH2xHBBBB", 55, 72, 17, 42, 0, 1, 1)
        vanilla = self.save()
        self.assertIn(b"ROUTE\0", vanilla)
        self.assertIn(b"TRADE\0", vanilla)
        self.machine(direct)
        self.load(vanilla)
        self.assertEqual(self.save(), vanilla)
        self.assertEqual(self.captain(), b"")
        self.assertAlmostEqual(self.get(SHIP + 0x50, "f"), 0.79)
        self.assign()
        decorated = self.save()
        offset = vanilla.index(b"PRIVAT") + 6
        length, = struct.unpack_from("<H", vanilla, offset)
        self.assertEqual(decorated, vanilla[:offset] + struct.pack("<H", length + len(NAVY)) +
                         NAVY + vanilla[offset + 2:])
        self.machine(direct)
        self.put(SHIP + 8, "I", 12345)  # A load can reassign the resident ID.
        self.load(decorated)
        self.assertEqual(self.captain(), PAYLOAD)
        # At 50% health and 67 t aboard, the restored cargo perk changes
        # the very first speed recalculation (0x7dec) from 79% to 80%.
        self.assertAlmostEqual(self.get(SHIP + 0x50, "f"), 0.80)
        self.assertEqual(self.save(), decorated)
        self.machine(direct, patched=False)
        self.load(decorated)
        self.assertEqual(self.captain(), b"")
        self.assertAlmostEqual(self.get(SHIP + 0x50, "f"), 0.79)
        self.assertEqual(self.save(), vanilla)

    def test_legacy_rank_and_fraction_upgrade_once(self):
        self.machine()
        self.assign()
        decorated = self.save()
        # 225 old XP was 25% of level 3. That is now 500 + 100 XP.
        for version, before, after in ((1, 225, 600), (1, 300, 900), (2, 225, 600),
                                       (2, 585, 2595), (2, 645, 3060), (2, 899, 5390)):
            with self.subTest(version=version, xp=before):
                old = replace_captain(decorated, captain_record(version, before))
                expected = captain_record(3, after)
                self.machine()
                self.load(old)
                self.assertEqual(self.captain(), expected)
                upgraded = self.save()
                self.assertEqual(upgraded, replace_captain(decorated, expected))
                self.machine()
                self.load(upgraded)
                self.assertEqual(self.save(), upgraded)

    def test_v2_admiral_keeps_legend_training_and_combat_state(self):
        self.machine()
        self.assign()
        decorated = self.save()
        # Drill, Gunners, Damage, Double, Volley, Rigging, Helm, Pursuit,
        # Aim, Marksman and Admiral. Double has fired and combat is active.
        mask = sum(1 << bit for bit in (0, 1, 5, 7, 8, 18, 19, 38, 39, 40, 32))
        status = struct.pack("<9HBB", 52, *([65535] * 8), 2, 148)
        old = replace_captain(decorated, captain_record(2, 900, mask, status))
        expected = captain_record(3, 5400, mask, status)
        self.machine()
        self.load(old)
        self.assertEqual(self.captain(), expected)
        upgraded = self.save()
        self.assertEqual(upgraded, replace_captain(decorated, expected))
        self.machine()
        self.load(upgraded)
        self.assertEqual(self.save(), upgraded)

    def test_terrain_callback_uses_loaded_career_and_only_its_hull(self):
        self.machine()
        self.assign()
        decorated = self.save()
        # A combined career with both new capacity skills, plus an explorer.
        # The World renderer resolves this exact DLL export by name.
        for bits, expected in (((), 48), ((26,), 56), ((26, 27), 64),
                               ((26, 27, 35, 2, 22, 41, 11, 42), 72)):
            record = captain_record(3, 5400, sum(1 << bit for bit in bits))
            self.machine()
            self.load(replace_captain(decorated, record))
            radius = self.exports["navy_chart_radius"]
            self.assertEqual(self.call(radius, SHIP), expected)
            self.assertEqual(self.call(radius, SHIP + 0x500), 48)
            self.assertEqual(self.captain(), record)
            self.assertEqual(self.save(), replace_captain(decorated, record))

    def test_version_specific_xp_and_skill_limits(self):
        self.machine()
        self.assign()
        decorated = self.save()
        for version, xp, mask in ((1, 301, 7), (2, 901, 7), (3, 5401, 7), (4, 600, 7),
                                  (3, 225, 7), (2, 899, 1 << 32), (3, 5399, 1 << 32)):
            with self.subTest(version=version, xp=xp):
                # Valid checksum. A v3 record with 225 XP has only two points.
                bad = replace_captain(decorated, captain_record(version, xp, mask))
                self.machine()
                self.data = BytesIO(bad)
                self.assertEqual(self.call(WORLD + 0x7af0, SHIP, STREAM, MAPPING, len(bad), COUNT), 0)
                self.assertEqual(self.captain(), b"")

    def test_file_round_trip(self):
        self.round_trip(True)

    def test_virtual_round_trip(self):
        self.round_trip(False)

    def test_world_settings_starting_careers_survive_ship_reload(self):
        from anno1503_overhaul.world_captain import captain_record as starting_captain

        for direct in (False, True):
            self.machine(direct)
            self.assign()
            original = self.save()
            for level in range(1, 11):
                with self.subTest(direct=direct, level=level):
                    child = starting_captain(level)
                    scene = original.replace(NAVY, child, 1)
                    self.machine(direct)
                    self.load(scene)
                    self.assertEqual(self.captain(), child[8:])
                    self.assertEqual(self.save(), scene)

    def test_deleting_destructor(self):
        self.machine()
        self.assign()
        self.assertEqual(self.captain(), PAYLOAD)
        # Last reference release enters the deleting destructor. The VM's
        # operator delete keeps the backing memory mapped for this check.
        self.call(WORLD + 0x19610, SHIP)
        self.assertEqual(self.captain(), b"")

    def test_constructor_clears_a_reused_address(self):
        self.machine()
        self.assign()
        self.assertEqual(self.captain(), PAYLOAD)
        # Force address reuse without a release notification. The world,
        # owner and name also match, so only the factory hook can clear it.
        self.vm.mem_write(SHIP, bytes(0x2c0))
        self.construct()
        self.assertEqual(self.captain(), b"")

    def test_invalid_length_or_payload_aborts_load(self):
        self.machine()
        self.assign()
        data = self.save()
        self.machine()
        for bad in (data.replace(NAVY, NAVY[:6] + b"\x2f\0" + PAYLOAD),
                    data.replace(NAVY, NAVY[:-1] + bytes([PAYLOAD[-1] ^ 1])),
                    data[:data.index(NAVY) + len(NAVY) - 3]):
            self.data = BytesIO(bad)
            self.assertEqual(self.call(WORLD + 0x7af0, SHIP, STREAM, MAPPING, len(data), COUNT), 0)
            self.assertEqual(self.captain(), b"")

    def test_base_ship_private_methods_pass_through(self):
        self.machine()
        self.assign()
        self.put(SHIP, "Q", WORLD + 0xedbb0)
        self.assertEqual(self.call(self.exports["navy_write_private"], SHIP, STREAM, 0, COUNT), 1)
        self.assertEqual(self.get(COUNT, "I"), 0)
        self.assertEqual(self.data.getvalue(), b"")
        # The base type skips its opaque PRIVAT instead of interpreting any
        # children, even if it happens to contain a malformed NAVY prefix.
        self.data = BytesIO(b"NAVY\0\0\xff\xff")
        read = self.exports["navy_read_private"]
        self.assertEqual(self.call(read, SHIP, STREAM, MAPPING, 8, COUNT), 1)
        self.assertEqual(self.get(COUNT, "I"), 8)
        self.assertEqual(self.data.tell(), 8)

    def test_short_write_aborts_save(self):
        self.machine()
        self.short = True
        self.assign()
        self.assertEqual(self.call(WORLD + 0x8150, SHIP, STREAM, 0, COUNT), 0)
