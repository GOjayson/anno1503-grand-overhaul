"""Reproduce the two uses of a producer's player mask in History Edition."""

import os
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import producer_ownership as owner, waterfront
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.full_cultures import WORK_IDS, archive_entries
from anno1503_overhaul.culture_buildings.quay_world import GAME_INPUTS as WORLD_INPUTS
from anno1503_overhaul.world_runtime_build import PE


FOOD = {2769, 2898, 2913, 2972}
MEAT = {2843, 2853, 2928, 2931}
# Native type and ware lookups at AnnoGame +0x19470 and +0x199E0.
TYPES = {b"FISCHER": 6, b"STEINMETZ": 8, b"UNIVERSAL": 9, b"PLANTAGE": 2, b"ZIERDE": 0x123}
OUTPUTS = {b"NAHRUNG": 26, b"FLEISCH": 12, b"ALKOHOL": 29, b"KART2": 40, b"UNUSED": 0, b"": 0}


class ProducerOwnershipTests(unittest.TestCase):
    def test_only_the_designated_alternate_recipes_are_excluded(self):
        for expected, groups in ((FOOD, owner.FOOD), (MEAT, owner.MEAT)):
            ids = [WORK_IDS[source] for _, _, _, sources in groups for source in sources]
            self.assertCountEqual(ids, expected)

    def test_native_scan_twice_then_remove_warehouse(self):
        stock = os.environ.get("ANNO_CULTURE_STOCK")
        food = os.environ.get("ANNO_CULTURE_FOOD")
        if not stock or not food:
            self.skipTest("Provide both licensed Culture source roots.")
        try:
            from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
            from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBP, UC_X86_REG_RBX,
                                           UC_X86_REG_RDI, UC_X86_REG_RIP, UC_X86_REG_RSI,
                                           UC_X86_REG_RSP)
        except ImportError:
            self.skipTest("Unicorn is required to exercise the exact native instructions.")

        # Replay the stock territory branch on both profiles' loaded
        # definitions. The Food runtime and full simulation are separate tests.
        original = (Path(stock) / "AnnoWelt.dll").read_bytes()
        self.assertEqual(waterfront._identity(original), WORLD_INPUTS[False])
        world = PE(original)
        game_base, world_base, obj, table, stack = 0x100000, 0x200000, 0x300000, 0x301000, 0x304000
        stops = {game_base + 0xD72D: "eligible", game_base + 0xD820: "skip",
                 world_base + 0xABFE5: "keep", world_base + 0xAC074: "remove"}

        def stop(vm, address, size, data):
            if address in stops:
                vm.emu_stop()

        def run(start):
            vm.reg_write(UC_X86_REG_RSP, stack)
            vm.emu_start(start, 0, count=160)
            self.assertEqual(vm.reg_read(UC_X86_REG_RSP), stack)
            return stops[vm.reg_read(UC_X86_REG_RIP)]

        def scan(ident, head, kind, goods, *, restore):
            vm.mem_write(obj+8, pack("<H", ident))
            vm.mem_write(obj+0x18, pack("<H", kind))
            vm.mem_write(obj+0x20E, goods)
            # Load the real HEAD player mask, then run property 0x1C and
            # the producer-registration gate from the composed image.
            vm.mem_write(stack+0x40, head)
            vm.reg_write(UC_X86_REG_RSP, stack)
            vm.reg_write(UC_X86_REG_RSI, obj)
            vm.emu_start(game_base+0x2AFE, game_base+0x2B08, count=2)
            self.assertEqual(vm.mem_read(obj+0x1E0, 4), head[12:16])
            before = bytearray(vm.mem_read(obj, 0x300))
            if restore:
                before[0x1E0] |= 2
            for _ in range(2):
                vm.reg_write(UC_X86_REG_RBX, obj)
                self.assertEqual(run(game_base+0xD70C), "eligible" if head[12] & 2 else "skip")
                self.assertEqual(vm.mem_read(obj, 0x300), before)
            # This decision follows the territory recount. Slot 15 is
            # unowned ground. Normal demolition must still work there.
            for slot in (0, 15):
                vm.reg_write(UC_X86_REG_RBP, stack+0x300)
                vm.reg_write(UC_X86_REG_RDI, slot)
                vm.reg_write(UC_X86_REG_RAX, 1)  # ordinary player faction
                keep = slot != 15 and before[0x1E0] & 2
                self.assertEqual(run(world_base+0xABFB0), "keep" if keep else "remove")

        for enabled, root in ((False, Path(stock)), (True, Path(food))):
            raw = (root / "AnnoGame.dll").read_bytes()
            old = waterfront._construct(raw, food_overhaul=enabled, restore_producers=False)
            self.assertEqual(waterfront._identity(old), waterfront.LEGACY_GAME_OUTPUTS[enabled])
            game = PE(waterfront.derive_game(raw, food_overhaul=enabled))
            vm = Uc(UC_ARCH_X86, UC_MODE_64)
            vm.mem_map(game_base, 0x210000)
            for section in game.sections:
                if section["name"] in (".text", ".cwater"):
                    address = section["rva"]
                    vm.mem_write(game_base+address, game.read(address, section["virtual"]))
            vm.mem_write(world_base+0xABFB0, world.read(0xABFB0, 0xABFE5-0xABFB0))
            vm.mem_write(obj, pack("<Q", table))
            vm.mem_write(table+0x98, pack("<Q", game_base+0x45F0))
            vm.hook_add(UC_HOOK_CODE, stop)
            excluded = MEAT if enabled else MEAT | FOOD
            for name in ("Anlagen.addon", "Anlagen.classic", "Anlagen.dat"):
                path = root / name
                added = {_entry_id(b): entry_fields(b) for b in archive_entries(path)}
                self.assertEqual({i for i, b in added.items() if not b[b"HEAD"][12] & 2}, excluded)
                added[810] = entry_fields(read_entries(path)[810])
                for ident in sorted(FOOD | MEAT | {810, 2314}):
                    with self.subTest(food=enabled, archive=name, building=ident):
                        fields = added[ident]
                        kind = TYPES[fields[b"PRODTYPE"].rstrip(b"\0")]
                        goods = bytes(OUTPUTS[g] for g in fields[b"WARE"].split(b"\0")[:2])
                        scan(ident, fields[b"HEAD"], kind, goods, restore=ident in excluded)
            # Near misses must never receive the ordinary player flag.
            scan(2843, bytes(56), 6, bytes([12, 0]), restore=False)
            scan(2843, bytes(56), 2, bytes([26, 0]), restore=False)
            scan(2844, bytes(56), 2, bytes([12, 0]), restore=False)
            scan(2843, bytes(12)+pack("<I", 0x100)+bytes(40), 2, bytes([12, 0]), restore=False)


if __name__ == "__main__":
    unittest.main()
