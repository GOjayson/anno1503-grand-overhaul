"""Replay captain orders through the native adapter with two synthetic worlds."""
import os
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys
import tempfile
import unittest

from navy_fixture import fixture_compiler

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".local/toolchain/world-options-validation")]


class NavySyncTests(unittest.TestCase):
    def test_ordered_captain_commands(self):
        self.run_fixture("navy_sync_fixture.c")

    def test_survey_and_watch_respect_ownership(self):
        self.run_fixture("navy_sync_watch_fixture.c")

    def run_fixture(self, name):
        source = Path(__file__).with_name(name).resolve()
        with tempfile.TemporaryDirectory() as temp:
            program = Path(temp) / "navy_sync.exe"
            subprocess.run([*fixture_compiler(), "-std=c11", "-O2", "-Wall", "-Wextra",
                            "-Werror", "-fno-strict-aliasing", str(source), "-o", str(program)],
                           cwd=temp, check=True, timeout=180)
            subprocess.run([program], cwd=temp, check=True, timeout=15)

    def test_history_edition_preserves_navy_command_in_ordered_queue(self):
        """Exercise actual HE client and server instructions up to the two transport boundaries."""
        from anno1503_overhaul.multiplayer_coop_selection import verified_coop_selection_calls
        from anno1503_overhaul.world_runtime_build import PE

        source = Path(os.environ.get("ANNO_MULTIPLAYER_STOCK_FRAME",
                                     ROOT / ".local/game-copies/Grand Overhaul/AnnoFrame.dll"))
        if not source.is_file():
            self.skipTest("Requires a local History Edition Frame fixture.")
        try:
            import unicorn
            from unicorn import x86_const as x
        except ImportError:
            self.skipTest("Requires Unicorn for isolated native instruction checks.")
        raw = source.read_bytes()
        verified_coop_selection_calls("AnnoFrame.dll", raw)
        frame = PE(raw)
        base = frame.unpack("<Q", frame.optional + 24)[0]
        self.assertEqual(unpack("<Q", frame.read(0xA7418 + 0x288, 8))[0], base + 0x80F40)

        # Map just the reviewed instruction ranges. Never link to the game,
        # open a socket, or run its thread, allocator, or file services.
        machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        machine.mem_map(base, 0x100000)
        for start, size in ((0x80F40, 0x74), (0x71FC0, 0x330)):
            machine.mem_write(base+start, frame.read(start, size))
        server, network, client, data, node = (0x40000000 + i*0x2000 for i in range(5))
        stack, stop = 0x4001F008, 0x4001FF00
        machine.mem_map(server, 0x20000)
        machine.mem_write(base+0x98850, b"\xc3")  # already mapped stack
        machine.mem_write(base+0x97930, b"\x48\xb8" + pack("<Q", node) + b"\xc3")
        machine.mem_write(base+0x99BFC, b"\xc3")

        def copy(engine, _address, _size, _context):
            size = engine.reg_read(x.UC_X86_REG_R8)
            self.assertLess(size, 256)
            payload = bytes(engine.mem_read(engine.reg_read(x.UC_X86_REG_RDX), size))
            engine.mem_write(engine.reg_read(x.UC_X86_REG_RCX), payload)

        machine.hook_add(unicorn.UC_HOOK_CODE, copy, begin=base+0x99BFC, end=base+0x99BFC)

        def run(start, until, *args):
            machine.reg_write(x.UC_X86_REG_RSP, stack)
            machine.mem_write(stack, pack("<Q", stop))
            for register, value in zip((x.UC_X86_REG_RCX, x.UC_X86_REG_RDX,
                                        x.UC_X86_REG_R8, x.UC_X86_REG_R9), args):
                machine.reg_write(register, value)
            machine.emu_start(base+start, until, count=200)
            self.assertEqual(machine.reg_read(x.UC_X86_REG_RIP), until)

        # Client vtable +288 passes [8-byte transport prefix, opcode, body].
        command = b"\x99" + bytes(range(36))
        machine.mem_write(data, command)
        machine.mem_write(network+0xB00, pack("<Q", client))
        machine.mem_write(client, pack("<Q", base+0xA6958))
        run(0x80F40, base+0x70C90, network, data, len(command))
        packet = machine.reg_read(x.UC_X86_REG_RDX)
        self.assertEqual(machine.reg_read(x.UC_X86_REG_R8), len(command)+8)
        self.assertEqual(machine.mem_read(packet+8, len(command)), command)

        # Server takes the physical sender separately. Confirm it accepts 99h,
        # retains the whole payload, and presents both headers to our copy hook.
        sender = 1
        machine.mem_write(stack+0x28, pack("<Q", len(command)-1))
        run(0x71FC0, stop, server, sender, command[0], data+1)
        self.assertEqual(unpack("<Q", machine.mem_read(server+0x38, 8))[0], node)
        run(0x72220, base+0x722E7, server)
        payload = machine.reg_read(x.UC_X86_REG_RDX)
        target = machine.reg_read(x.UC_X86_REG_RCX)
        self.assertEqual(machine.mem_read(payload-8, 6), pack("<HHH", 0x99, 36, sender))
        self.assertEqual(machine.mem_read(target-4, 4), pack("<HH", 0x99, 36))
        self.assertEqual(machine.mem_read(payload, 36), command[1:])
        self.assertEqual(machine.reg_read(x.UC_X86_REG_R8), 36)
