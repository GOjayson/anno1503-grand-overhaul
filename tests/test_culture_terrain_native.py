"""Exercise the licensed engine's height rules for actual culture ornaments."""

from hashlib import sha256
import os
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields
from anno1503_overhaul.culture_buildings.full_cultures import OBJECT_IDS, archive_entries
from anno1503_overhaul.world_runtime_build import PE


# Use explicit art IDs so a regression in the catalogue cannot narrow the test.
STRICT_COAST = (3018, 3314, 3510, 3513, 3712, 3855, 3978, 3989)
PIERS = (3974, 3975, 3976, 3977, 3981, 3982, 3983, 3988, 3994, 3995, 3996)
MIXED_TERRAIN = PIERS + (3955, 3956, 3961, 3990, 3991, 3992, 3993, 3997, 3998, 3959, 3984, 3701, 3706)
LAND_CONTROL = (3971, 3302)
GRID_STRIDE = 16


def terrain(width, height, rotation, kind):
    if kind == "waterline":
        return bytes([32]) * GRID_STRIDE + bytes([16]) * (GRID_STRIDE ** 2 - GRID_STRIDE)
    if kind != "shore":
        levels = {"land": 48, "water": 16, "deep": 0}
        return bytes([levels[kind]]) * GRID_STRIDE ** 2
    if rotation & 1:
        width, height = height, width
    # The native routine works on vertex rows (width+1 by height+1).
    # Give the land-facing edge height 48, then fall through 40 to water 24.
    result = bytearray()
    for y in range(GRID_STRIDE):
        for x in range(GRID_STRIDE):
            distance = (y, x, height - y, width - x)[rotation]
            result.append(48 if distance <= 0 else 40 if distance == 1 else 24)
    return bytes(result)


class NativeTerrainTests(unittest.TestCase):
    def test_native_height_validation_of_culture_ornaments(self):
        stock = os.environ.get("ANNO_CULTURE_STOCK")
        if not stock:
            self.skipTest("Provide a licensed stock Culture source root.")
        try:
            from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
            from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                           UC_X86_REG_R9, UC_X86_REG_RSP, UC_X86_REG_RAX,
                                           UC_X86_REG_RIP)
        except ImportError:
            self.skipTest("Unicorn is required to exercise the exact native instructions.")
        binary = (Path(stock) / "AnnoGame.dll").read_bytes()
        if sha256(binary).hexdigest() != "06af5111316276c73efe9dde355b06c479fa36d617478722a9700c36225b15bf":
            self.skipTest("The licensed AnnoGame profile differs from this reviewed vanilla instruction fixture.")
        # HEAD[28:30] is loaded into the building definition at +0x1a by
        # AnnoGame 0x2b08. Its native +0xd8 virtual method is this function.
        original = PE(binary).read(0x2530, 0x360)
        code, definition, vertices, stack = 0x100000, 0x200000, 0x300000, 0x400000
        rsp, returned = stack + 0x800, code + 0x900

        def native_height(dimensions, flags, rotation, grid):
            emulator = Uc(UC_ARCH_X86, UC_MODE_64)
            for address in (code, definition, vertices, stack):
                emulator.mem_map(address, 0x1000)
            emulator.mem_write(code, original)
            obj = bytearray(0x90)
            obj[0xa:0xc] = bytes(dimensions)
            pack_into("<H", obj, 0x1a, flags)
            emulator.mem_write(definition, bytes(obj))
            emulator.mem_write(vertices, grid)
            emulator.mem_write(rsp, pack("<Q", returned))
            emulator.mem_write(rsp + 0x28, bytes(8))  # No external build-mode override.
            for reg, value in ((UC_X86_REG_RCX, definition), (UC_X86_REG_RDX, vertices),
                               (UC_X86_REG_R8, GRID_STRIDE), (UC_X86_REG_R9, rotation),
                               (UC_X86_REG_RSP, rsp)):
                emulator.reg_write(reg, value)
            emulator.emu_start(code, returned, count=100000)
            self.assertEqual(emulator.reg_read(UC_X86_REG_RIP), returned)
            return emulator.reg_read(UC_X86_REG_RAX) & 0xffffffff

        hosts = [Path(stock)]
        food = os.environ.get("ANNO_CULTURE_FOOD")
        if food:
            hosts.append(Path(food))
        groups = ((STRICT_COAST, 0x2087, {"shore"}),
                  (MIXED_TERRAIN, 0x4087, {"land", "shore", "waterline", "water", "deep"}),
                  (LAND_CONTROL, 0x0084, {"land"}))
        for host in hosts:
            for archive in ("Anlagen.dat", "Anlagen.classic", "Anlagen.addon"):
                entries = {_entry_id(entry): entry for entry in archive_entries(host / archive)}
                for sources, expected_flags, allowed in groups:
                    for source in sources:
                        fields = entry_fields(entries[OBJECT_IDS[source]])
                        with self.subTest(host=host.name, archive=archive, source=source):
                            self.assertEqual(fields[b"PRODTYPE"], b"ZIERDE\0")
                            dimensions = tuple(fields[b"HEAD"][:2])
                            flags, = unpack_from("<H", fields[b"HEAD"], 28)
                            self.assertEqual(flags, expected_flags)
                            cases = [("land", 0), ("waterline", 0), ("water", 0), ("deep", 0)]
                            cases.extend(("shore", rotation) for rotation in range(4))
                            for kind, rotation in cases:
                                with self.subTest(terrain=kind, rotation=rotation):
                                    result = native_height(dimensions, flags, rotation,
                                                           terrain(*dimensions, rotation, kind))
                                    # AnnoWelt 0x3b696 rejects negative results; 0x3b69d–0x3b6cf
                                    # permits height <32 for the 0x2000 and 0x4000 surface modes.
                                    accepted = result < 0x80000000 and (
                                        (flags & 0x7000) in (0x2000, 0x4000) or result >= 32)
                                    self.assertEqual(accepted, kind in allowed, hex(result))
                            if source in STRICT_COAST:
                                # A strict shoreline plot cannot be built facing the wrong way.
                                wrong = native_height(dimensions, flags, 0, terrain(*dimensions, 2, "shore"))
                                self.assertEqual(wrong, 0xffffffff)


if __name__ == "__main__":
    unittest.main()
