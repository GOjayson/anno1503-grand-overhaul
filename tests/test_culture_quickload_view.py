"""Execute the View quickload detour against a synthetic Win64 call frame."""

from pathlib import Path
from struct import pack, unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.culture_menu import _Branches
from anno1503_overhaul.culture_buildings.quay_quickload import emit


START, EXIT, LITERAL = 0x110000, 0x86907, 0xB2458
STACK = 0x201000
PROFILE = STACK + 0xA0 + 0x68
PATH = STACK + 0xA0 + 0x170
SAVE = rb"C:\LastGame.sav\Player\LastGame.sav"
PIPE, ORIGINAL, SIBLING = 0x100000011, 0x100000022, 0x100000033
INVALID = (1 << 64) - 1


class QuickloadViewTests(unittest.TestCase):
    def exercise(self, *, manual=False, profile=b"Player", path=SAVE, reply=b"Q1234567",
                 pipe=True, read=True, sibling=True, expect="original"):
        try:
            import unicorn
            from unicorn import x86_const as X
        except ImportError as error:
            raise unittest.SkipTest(str(error)) from error

        code = _Branches(START)
        emit(code)
        vm = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        vm.mem_map(0x10000, 0x110000)
        vm.mem_map(STACK - 0x1000, 0x2000)
        vm.mem_write(START, code.close())
        vm.mem_write(LITERAL, b"LastGame.sav\0")
        # A manually selected save may have the same spelling as the literal.
        vm.mem_write(LITERAL + 32, b"LastGame.sav\0")
        vm.mem_write(PROFILE, profile + b"\0")
        buffer = (path + b"\0").ljust(260, b"\xcc")
        vm.mem_write(PATH, buffer)
        for reg, value in ((X.UC_X86_REG_RSP, STACK), (X.UC_X86_REG_RBP, STACK + 0xA0),
                           (X.UC_X86_REG_RAX, ORIGINAL), (X.UC_X86_REG_R15, 0),
                           (X.UC_X86_REG_RBX, LITERAL + 32 if manual else LITERAL)):
            vm.reg_write(reg, value)

        calls = []
        pipe_name = rb"\\.\pipe\GO_Quay_0000ABCD_" + profile
        redirected = path[:-12] + reply + b".sav"
        stubs = {0x128D0: "format"}
        for offset, name in ((0xA1180, "pid"), (0xA1120, "open"),
                             (0xA10F0, "read"), (0xA1100, "close")):
            address = 0x50000 + offset
            stubs[address] = name
            vm.mem_write(offset, pack("<Q", address))
        for address in stubs:
            vm.mem_write(address, b"\xc3")

        def string(pointer):
            return bytes(vm.mem_read(pointer, 260)).split(b"\0", 1)[0]

        def api(machine, address, *_):
            name = stubs[address]
            args = (X.UC_X86_REG_RCX, X.UC_X86_REG_RDX, X.UC_X86_REG_R8, X.UC_X86_REG_R9)
            a, b, c, d = map(machine.reg_read, args)
            sp = machine.reg_read(X.UC_X86_REG_RSP)
            self.assertEqual(sp, STACK - 8)
            result = 1
            if name == "pid":
                result = 0xABCD
            elif name == "format":
                self.assertEqual(string(b), rb"\\.\pipe\GO_Quay_%08X_%.31s")
                self.assertEqual((c, d, string(d)), (0xABCD, PROFILE, profile))
                machine.mem_write(a, pipe_name + b"\0")
                result = len(pipe_name)
            elif name == "open":
                self.assertEqual((b, c, d), (0x80000000, 1, 0))
                mode, flags, template = unpack("<I4xI4xQ", machine.mem_read(sp + 0x28, 24))
                self.assertEqual((mode, template), (3, 0))
                if a == PATH:
                    self.assertEqual((string(a), flags), (redirected, 0x80))
                    calls.append("open sibling")
                    result = SIBLING if sibling else INVALID
                else:
                    self.assertEqual((string(a), flags), (pipe_name, 0x100000))
                    calls.append("open pipe")
                    result = PIPE if pipe else INVALID
            elif name == "read":
                self.assertEqual((a, c), (PIPE, 8))
                self.assertEqual(machine.mem_read(sp + 0x28, 8), bytes(8))
                machine.mem_write(b, reply)
                machine.mem_write(d, pack("<I", len(reply)))
                calls.append("read")
                result = int(read)
            else:
                calls.append(("close", a))
            for reg in (*args, X.UC_X86_REG_R10, X.UC_X86_REG_R11):
                machine.reg_write(reg, 0xDEADBEEF)
            machine.reg_write(X.UC_X86_REG_RAX, result)

        for address in stubs:
            vm.hook_add(unicorn.UC_HOOK_CODE, api, begin=address, end=address)
        vm.emu_start(START, EXIT, count=5000)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), EXIT)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RSP), STACK)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_R15), 0)
        self.assertEqual(string(PROFILE), profile)
        expected = []
        if not manual and len(profile) <= 31:
            expected.append("open pipe")
            if pipe:
                expected.extend(["read", ("close", PIPE)])
        if expect in ("redirect", "restore"):
            expected.append("open sibling")
            if expect == "redirect":
                expected.append(("close", SIBLING))
                buffer = redirected + buffer[len(path):]
        self.assertEqual(calls, expected + [("close", ORIGINAL)])
        self.assertEqual(vm.mem_read(PATH, len(buffer)), buffer)

    def test_only_final_stem_changes(self):
        self.exercise(expect="redirect")
        self.exercise(profile=b"A" * 31, reply=b"Q0099000", expect="redirect")

    def test_manual_load_and_long_profile_bypass_pipe(self):
        self.exercise(manual=True)
        self.exercise(profile=b"A" * 32)

    def test_unavailable_pipe_or_failed_read(self):
        self.exercise(pipe=False)
        self.exercise(read=False)
        self.exercise(reply=b"Q123456")

    def test_reject_invalid_stems(self):
        for reply in (b"X1234567", b"Q/234567", b"Q123:567", b"Q123456\0"):
            with self.subTest(reply=reply):
                self.exercise(reply=reply)

    def test_reject_unexpected_path(self):
        for path in (b"LastGame.sav", rb"C:\xLastGame.sav", rb"C:\LastGame.bak",
                     rb"C:\SaveGame.sav", b"A" * 247 + b"\\LastGame.sav"):
            with self.subTest(path=path):
                self.exercise(path=path)

    def test_failed_sibling_open_restores_original(self):
        self.exercise(sibling=False, expect="restore")
