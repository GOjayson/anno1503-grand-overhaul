"""Verify LAN save formatting without opening a game or writing a save."""

import os
from pathlib import Path
from struct import unpack
import unittest

from anno1503_overhaul.multiplayer_native_images import FRAME, _derive_imports
from anno1503_overhaul.multiplayer_save_paths import save_profile_arguments, verified_frame_save_paths
from anno1503_overhaul.world_runtime_build import PE


# Each original format LEA is followed by a different destination LEA.
# The two calls at +3ea18 and +4bc1f have no spare byte after the CALL.
DESTINATIONS = {
    0x3E36B: "488d4d90",
    0x3EA0A: "488d8da0060000",
    0x4005B: "488d8c2490000000",
    0x43CEE: "488d4c2460",
    0x4BC14: "488d4db0",
    0x55B7C: "488d8d00030000",
    0x5A653: "488d8d20090000",
    0x5A7DE: "488d8dc0050000",
}


class FrameSavePathTests(unittest.TestCase):
    def test_only_reviewed_calls_keep_their_destination_and_shorten_the_format_load(self):
        for site, raw in DESTINATIONS.items():
            destination = bytes.fromhex(raw)
            before = bytes(7) + destination + bytes(5)
            self.assertEqual(save_profile_arguments(site, before), b"\x49\x8d\x51\xf0" + destination)
            with self.assertRaises(ValueError):
                save_profile_arguments(site, before[:-1])
        for other in (0x38B1D, 0x3E400, 0x400A2, 0x48F19, 0x55C10, 0x5A6ED, 0x5A874):
            self.assertEqual(save_profile_arguments(other), b"")

    def test_stock_and_food_paths_preserve_arguments_continuations_and_unwind_tables(self):
        inputs = [Path(os.environ[key]) / FRAME for key in
                  ("ANNO_MULTIPLAYER_STOCK_GAME", "ANNO_MULTIPLAYER_COMPOSED_GAME") if os.environ.get(key)]
        if not inputs:
            self.skipTest("Reviewed History Edition Frame inputs unavailable.")
        for path in inputs:
            with self.subTest(path=path):
                data = path.read_bytes()
                calls = verified_frame_save_paths(data)
                self.assertEqual([site for site, _, _ in calls], list(DESTINATIONS))
                original, result = PE(data), PE(_derive_imports(data, calls))
                self.assertEqual(original.function_table(), result.function_table())
                for site, before, name in calls:
                    self.assertEqual(name, "AnnoMenuSavePath")
                    end = site + len(before)
                    self.assertEqual(site + 7 + unpack("<i", before[3:7])[0], 0xA3010)
                    self.assertEqual(end + unpack("<i", before[-4:])[0], 0x13A0)
                    # Check R9 was loaded with SaveGame before the new LEA RDX,[R9-16].
                    start = site - 32
                    setup = result.read(start, 32)
                    self.assertEqual(setup, original.read(start, 32))
                    # The lobby also uses R9 to stage the filename before loading the directory.
                    r9 = setup.rindex(b"\x4c\x8d\x0d")
                    self.assertEqual(start + r9 + 7 + unpack("<i", setup[r9 + 3:r9 + 7])[0], 0xA3020)
                    output = result.read(site, len(before))
                    self.assertEqual(output[:-8], b"\x49\x8d\x51\xf0" + bytes.fromhex(DESTINATIONS[site]))
                    self.assertEqual(output[-8:-6], b"\xff\x15")
                    slot = end - 2 + unpack("<i", output[-6:-2])[0]
                    symbol = unpack("<Q", result.read(slot, 8))[0] + 2
                    self.assertEqual(result.read(symbol, len(name) + 1), name.encode("ascii") + b"\0")
                    self.assertEqual(output[-2:], b"\x90\x90")
                    self.assertEqual(result.read(end, 8), original.read(end, 8))

                for address in (0x13A0, 0x52D0D, 0x4FB99, 0x5482C, 0x5784A, 0xA3010, 0xA3020,
                                0x43CDB, 0x4BBDE, 0x5A7CB, *DESTINATIONS):
                    changed = bytearray(data)
                    changed[original.offset(address, 1)] ^= 1
                    with self.assertRaises(ValueError):
                        verified_frame_save_paths(bytes(changed))
