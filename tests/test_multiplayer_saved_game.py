"""Offline History Edition LAN save-selection and two-player lobby checks."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from anno1503_overhaul.multiplayer_native_images import _derive_imports
from anno1503_overhaul.multiplayer_saved_game import saved_game_arguments, verified_saved_game_calls
from anno1503_overhaul.world_runtime_build import PE


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "src/anno1503_overhaul/native/multiplayer_menu"
FIXTURE = ROOT / "tests/fixtures/multiplayer_saved_game.c"


def build_fixture(directory, zig):
    profile = directory / "SaveGame/Native_1"
    profile.mkdir(parents=True)
    (profile / "roundtrip.sav").write_bytes(b"ANNO".ljust(16, b"\0"))
    (profile / "expansion.sav").write_bytes(b"ANNOADDON1".ljust(16, b"\0"))
    (profile / "invalid.sav").write_bytes(b"ANNO")
    exe = directory / "resume.exe"
    subprocess.run([str(zig), "cc", "-target", "x86_64-windows-gnu", "-std=c11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-DANNO_DIRECT_TRIAL", "-DANNO_MANAGED_MENU_WORKER",
                    "-DANNO_PAIRED_LAN_PORT=41503", "-I", str(NATIVE), str(FIXTURE), "-o", str(exe),
                    "-lws2_32", "-luser32", "-lgdi32", "-lbcrypt"], check=True, timeout=180)
    return exe


class MultiplayerSavedGameTests(unittest.TestCase):
    def test_requires_the_reviewed_build(self):
        with self.assertRaisesRegex(ValueError, "image changed"):
            verified_saved_game_calls(b"unrecognized")
        self.assertEqual(saved_game_arguments(0x3C087), bytes.fromhex("488bcf8bd6"))
        self.assertEqual(saved_game_arguments(0x561FF), bytes.fromhex("488d55a8"))
        self.assertEqual(saved_game_arguments(0x4DE04), b"")
        self.assertEqual(saved_game_arguments(0x4BB49), b"")
        for site in (0x56116, 0x56153, 0x56183):
            self.assertEqual(saved_game_arguments(site), bytes.fromhex("488bcb488d55c8"))

    @unittest.skipUnless(os.environ.get("ANNO_MULTIPLAYER_STOCK_GAME"), "Requires reviewed licensed inputs.")
    def test_replaces_only_the_confirmed_instructions(self):
        frame = (Path(os.environ["ANNO_MULTIPLAYER_STOCK_GAME"]) / "AnnoFrame.dll").read_bytes()
        calls = verified_saved_game_calls(frame)
        self.assertEqual(len(calls), 6)
        original, candidate = PE(frame), PE(_derive_imports(frame, calls))
        for site, before, _ in calls:
            prefix = saved_game_arguments(site)
            data = candidate.read(site, len(before))
            self.assertTrue(data.startswith(prefix + b"\xff\x15"))
            self.assertEqual(data[len(prefix) + 6:], b"\x90" * (len(data) - len(prefix) - 6))
            self.assertEqual(candidate.read(site + len(before), 2), original.read(site + len(before), 2))
        for site, size in ((0x4B880, 0x1A2), (0x4BB46, 0x1AB), (0x560E3, 0x33), (0x56296, 0x1F)):
            self.assertEqual(candidate.read(site, size), original.read(site, size))

    @unittest.skipUnless(os.name == "nt", "The production adapter uses Winsock and Win32.")
    def test_two_player_resume(self):
        zig = Path(os.environ.get("ANNO_MULTIPLAYER_TEST_ZIG", ROOT / ".local/toolchain/ziglang/zig.exe"))
        if not zig.is_file():
            self.skipTest("The Windows Zig toolchain is unavailable.")
        with TemporaryDirectory(prefix="anno-save-") as directory:
            folder = Path(directory)
            exe = build_fixture(folder, zig)
            subprocess.run([str(exe)], cwd=folder, check=True, timeout=15)
