"""Exercise the quickload pipe with standalone Windows readers, without Anno."""

from pathlib import Path
import subprocess
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.quay_pipe import serve, validate_profile


# The client has the same access, sharing and anonymous security flags as View.
# Multiple reads simulate separate quickloads, each opening a new connection.
READER = r"""
import _winapi as win
import sys

name = sys.stdin.buffer.read().decode("ascii")
for _ in range(int(sys.argv[1])):
    win.WaitNamedPipe(name, 2000)
    handle = win.CreateFile(name, win.GENERIC_READ, 1, win.NULL,
                            win.OPEN_EXISTING, 0x100000, win.NULL)
    try:
        data, _ = win.ReadFile(handle, 8)
        sys.stdout.buffer.write(data)
    except OSError as exc:
        if exc.winerror not in (109, 232, 233):  # broken, closing or disconnected
            raise
    finally:
        win.CloseHandle(handle)
"""


@unittest.skipUnless(sys.platform == "win32", "Requires Windows named pipes.")
class QuayPipeTests(unittest.TestCase):
    def test_profile_bounds(self):
        validate_profile("a" * 31)
        for profile in ("", "a" * 32, r"Test\slot", "Test/slot", "x ", " x", "船"):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                validate_profile(profile)

    def test_only_owned_process_can_request_replies_and_exit_stops_server(self):
        profile = "Test Player-1_2"
        ready = threading.Event()
        errors, calls = [], []

        def respond():
            calls.append(1)
            if len(calls) == 2:
                raise ValueError("Test failure")
            return b"Q1234567"

        def server():
            try:
                serve(child, profile, respond, lambda message: ready.set())
            except Exception as exc:
                errors.append(exc)

        reader = [sys.executable, "-I", "-c", READER]
        flags = subprocess.CREATE_NO_WINDOW
        with subprocess.Popen([*reader, "3"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, creationflags=flags) as child:
            name = rf"\\.\pipe\GO_Quay_{child.pid:08X}_{profile}".encode("ascii")
            thread = threading.Thread(target=server, daemon=True)
            thread.start()
            try:
                self.assertTrue(ready.wait(5), errors)
                foreign = subprocess.run([*reader, "1"], input=name, capture_output=True,
                                         timeout=5, creationflags=flags)
                self.assertEqual(foreign.returncode, 0, foreign.stderr)
                self.assertEqual(foreign.stdout, b"")
                self.assertFalse(calls)
                replies, stderr = child.communicate(name, timeout=5)
                self.assertEqual(child.returncode, 0, stderr)
                self.assertEqual(replies, b"Q1234567" + b"00000000" + b"Q1234567")
                self.assertEqual(len(calls), 3)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(5)
                thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertFalse(errors)
