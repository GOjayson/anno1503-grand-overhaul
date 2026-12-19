"""Execute the small farm, harvest, return, production and save code in a private VM."""
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from anno1503_overhaul import alcohol_data, alcohol_tavern, food_supply
from anno1503_overhaul.world_runtime_build import PE
import test_alcohol_stock as stock


WORLD, GAME = 0x310000000, 0x320000000
FARM, DEFINITION, WORKER, MAP = 0x41004000, 0x41005000, 0x41006000, 0x41007000
STACK, STOP = 0x41002FF8, 0x41000000
FIELD, GRASS, CANE = 68, 69, 60
VODKA, POTATOES = 29, 40


@unittest.skipUnless(stock.U, "Native farm instruction checks require Unicorn.")
class FarmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        food = Path(os.environ.get("ANNO_ALCOHOL_FOOD", ROOT / ".local/game-copies/Food 0.6 Development"))
        source = ROOT / ".local/baselines/world_settings/native/AnnoWelt.source.dll"
        if not source.is_file() or not (food / "AnnoGame.dll").is_file() or not alcohol_tavern._COMPILER.is_file():
            raise unittest.SkipTest("The local Food and World fixtures and offline compiler are required.")
        housing, _ = food_supply.build_progression_welt(source.read_bytes())
        cls.world = PE(alcohol_tavern.transform_welt(housing))
        cls.game = PE(alcohol_data.transform("AnnoGame.dll", (food / "AnnoGame.dll").read_bytes()))

    def put(self, at, fmt, *values):
        self.vm.mem_write(at, struct.pack("<" + fmt, *values))

    def get(self, at, fmt="H"):
        return struct.unpack("<" + fmt, self.vm.mem_read(at, struct.calcsize("<" + fmt)))

    def stub(self, address, callback):
        def dispatch(vm, pc, size, context):
            result = callback(*(vm.reg_read(reg) for reg in self.args))
            vm.reg_write(stock.X.UC_X86_REG_RAX, result or 0)

        self.vm.mem_write(address, b"\xc3")
        self.vm.hook_add(stock.U.UC_HOOK_CODE, dispatch, begin=address, end=address)

    def call(self, address, *args):
        x = stock.X
        self.put(STACK, "Q", STOP)
        self.vm.reg_write(x.UC_X86_REG_RSP, STACK)
        for reg, value in zip(self.args, args):
            self.vm.reg_write(reg, value)
        self.vm.emu_start(address, STOP, count=5000)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), STOP)
        return self.vm.reg_read(x.UC_X86_REG_EAX)

    def farm(self, slot, *args):
        method, = self.get(WORLD + 0xF8688 + slot, "Q")
        return self.call(method, FARM, *args)

    def setUp(self):
        u, x = stock.U, stock.X
        self.vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        self.args = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)
        stock.map_image(self.vm, self.world, WORLD)
        stock.map_image(self.vm, self.game, GAME)
        self.vm.mem_map(STOP, 0x10000)
        self.put(FARM, "Q", WORLD + 0xF8688)
        self.put(FARM + 0x20, "Q", DEFINITION)
        self.put(FARM + 0x3F, "BB", 1, 1)
        # Native tAnlage getters, with the shared 809/2972 recipe and PROD3
        # rates from AnnoGame 0x2d62..0x2ea9. One complete harvest is 256.
        self.put(DEFINITION, "Q", GAME + 0x1F888)
        self.put(DEFINITION + 0x208, "BBHHBBH", FIELD, GRASS, 128, 50, VODKA, POTATOES, 1024)
        self.put(DEFINITION + 0x218, "HH", 13, 4)
        self.jobs = []

        def hire(farm, job, kind, now):
            self.jobs.append((farm, job, kind, now))
            return WORKER

        # Substitute city notifications, worker allocation and field availability.
        # Leave the actual 0x800e0 production calculation and cargo methods intact.
        for rva in (0x773C0, 0x842E0, 0x848C0):
            self.vm.mem_write(WORLD + rva, b"\xc3")
        self.stub(GAME + 0x4200, lambda definition, slot, index, _: 100 + 10 * slot + index)
        self.stub(WORLD + 0x84500, hire)
        self.put(WORKER, "Q", WORLD + 0xED820)
        self.put(WORKER + 0x28, "Q", MAP)
        self.put(WORKER + 0xC0, "Q", WORLD + 0xED1E0)
        self.put(WORKER + 0xD8, "Q", FARM)
        self.put(MAP, "Q", MAP + 0x100)
        self.harvestable = False
        for offset, callback in ((0x120, lambda *_: MAP), (0x188, lambda *_: 0),
                                 (0x228, lambda *_: int(self.harvestable))):
            self.put(MAP + 0x100 + offset, "Q", MAP + 0x400 + offset)
            self.stub(MAP + 0x400 + offset, callback)

    def harvest(self, available, count=1):
        # tJobErnte reads field availability and fills the worker's cargo.
        # tJobWalkHomeProd hands this actual payload to the farm's +0x188.
        self.harvestable = available
        self.assertEqual(self.get(WORKER + 0xC8, "BxH"), (FIELD, 0))
        for _ in range(count):
            self.assertEqual(self.call(WORLD + 0x89C80, MAP + 0x800, WORKER), int(available))
        self.assertEqual(self.get(WORKER + 0xC8, "BxH"), (FIELD, 256 * count if available else 0))
        self.assertEqual(self.call(WORLD + 0x8D530, MAP + 0x800, WORKER), 1)

    def test_native_worker_searches_for_potato_fields_only(self):
        # Instantiate the real job selected by the farm. Let its map query
        # return no matching tiles and verify that it asked for crop 68.
        self.farm(0x120, 500)
        job, requests = MAP + 0x1000, []
        self.stub(WORLD + 0xE46BC, lambda *_: job)
        self.vm.mem_write(WORLD + 0xC980, b"\xc3")  # omit base job registration
        self.assertEqual(self.call(WORLD + 0x13460, WORKER, self.jobs[0][1]), job)
        self.assertEqual(self.get(job + 0x88, "Q"), (WORLD + 0xECA78,))
        self.assertEqual(self.get(job + 0x98, "Q"), (WORLD + 0xECC40,))
        self.assertEqual(self.get(job + 0xA8, "Q"), (WORLD + 0xECC98,))
        self.put(FARM + 0x18, "Q", MAP)
        self.put(MAP + 0x100 + 0x38, "Q", MAP + 0x438)
        self.stub(MAP + 0x438, lambda *_: MAP)
        self.put(MAP + 0x100 + 0x220, "Q", MAP + 0x620)
        self.stub(MAP + 0x620, lambda obj, area, flags, raw: requests.append(raw))
        self.vm.reg_write(stock.X.UC_X86_REG_GS_BASE, STOP)  # stack limit for __chkstk
        search, = self.get(WORLD + 0xECA78 + 0x18, "Q")
        self.assertEqual(self.call(search, job + 0x88, WORKER), 0)
        self.assertEqual(requests, [FIELD])
        self.assertEqual(self.get(WORKER + 0xC8, "BxH"), (FIELD, 0))

    def test_no_harvest_or_pasture_means_no_production(self):
        self.farm(0x120, 499)
        self.assertEqual(self.jobs, [])
        self.farm(0x120, 500)
        self.assertEqual(self.jobs, [(FARM, 0x2A, 100, 500)])
        self.harvest(False)
        for raw, amount in ((GRASS, 256), (CANE, 256), (POTATOES, 256), (FIELD, 0), (FIELD, 65536)):
            self.assertEqual(self.farm(0x188, raw, amount), 0)
        self.put(FARM + 0x3A, "B", 1)
        for now in range(1000, 8001, 500):
            self.farm(0x120, now)
        self.assertEqual(len(self.jobs), 1)
        self.assertEqual(self.get(FARM + 0x28, "8H"), (0,) * 8)

    def test_one_field_harvest_supplies_both_at_their_native_rates(self):
        self.farm(0x120, 500)
        self.harvest(True)
        self.assertEqual(self.get(FARM + 0x34, "HH"), (256, 256))
        self.farm(0x120, 1000)
        self.assertEqual(self.get(FARM + 0x28, "8H"), (13, 4, 208, 64, 0, 0, 128, 206))
        self.farm(0x120, 1500)
        self.assertEqual(self.get(FARM + 0x34, "HH"), (0, 156))
        self.assertEqual(len(self.jobs), 1)
        self.farm(0x120, 2000)
        self.assertEqual(self.jobs[-1], (FARM, 0x2A, 100, 2000))
        self.assertEqual(self.farm(0x150, VODKA), 26)
        self.assertEqual(self.farm(0x150, POTATOES), 12)
        # Native collection and reservation operate on the outputs separately.
        self.assertEqual(self.farm(0x170, POTATOES, 5), 5)
        self.assertEqual(self.farm(0x158, POTATOES, 12), 7)
        self.assertEqual(self.farm(0x150, VODKA), 26)
        self.assertEqual(self.get(FARM + 0x28, "HH"), (26, 5))

    def test_full_three_harvest_trip_cannot_sustain_output_after_crop_runs_out(self):
        self.farm(0x120, 500)
        self.harvest(True, count=3)
        self.assertEqual(self.get(FARM + 0x34, "HH"), (768, 768))
        for step in range(1, 21):
            self.farm(0x120, (step + 1) * 500)
            self.assertEqual(self.get(FARM + 0x28, "HH"), (13 * min(step, 6), 4 * min(step, 15)))
        # The last 18 are less than half of the 50 needed for a potato batch.
        self.assertEqual(self.get(FARM + 0x34, "HH"), (0, 18))
        self.assertEqual(self.jobs[1], (FARM, 0x2A, 100, 4000))
        self.assertTrue(all(job == 0x2A for _, job, _, _ in self.jobs))

    def test_output_toggles_keep_the_other_field_worker_active(self):
        self.farm(0x198, VODKA, 0)
        self.farm(0x120, 500)
        self.assertEqual(self.jobs, [(FARM, 0x2A, 100, 500)])
        self.harvest(True)
        self.assertEqual(self.get(FARM + 0x34, "HH"), (0, 256))
        self.farm(0x120, 1000)
        self.assertEqual(self.get(FARM + 0x28, "HH"), (0, 4))
        self.farm(0x198, POTATOES, 0)
        self.farm(0x120, 1500)
        self.assertEqual(self.farm(0x188, FIELD, 256), 0)
        self.assertEqual(len(self.jobs), 1)
        self.farm(0x198, VODKA, 1)
        self.farm(0x120, 2000)
        self.assertEqual(self.jobs[-1], (FARM, 0x2A, 100, 2000))
        self.assertEqual(self.farm(0x188, FIELD, 256), 256)
        self.farm(0x120, 2500)
        self.assertEqual(self.get(FARM + 0x28, "HH"), (13, 4))
        self.assertEqual(self.get(FARM + 0x34, "HH"), (128, 206))

    def test_full_output_cannot_block_its_sibling_or_accumulate_input(self):
        for initial, buffers, outputs in (((1024, 0), (0, 256), (1024, 4)),
                                          ((0, 1024), (256, 0), (13, 1024))):
            with self.subTest(initial=initial):
                self.put(FARM + 0x28, "HH", *initial)
                self.put(FARM + 0x34, "HH", 0, 0)
                now, = self.get(FARM + 0xE)
                self.farm(0x120, now + 500)
                self.assertEqual(self.jobs[-1], (FARM, 0x2A, 100, now + 500))
                self.assertEqual(self.farm(0x188, FIELD, 256), 256)
                self.assertEqual(self.get(FARM + 0x34, "HH"), buffers)
                self.farm(0x120, now + 1000)
                self.assertEqual(self.get(FARM + 0x28, "HH"), outputs)
        self.put(FARM + 0x28, "HH", 1024, 1024)
        self.farm(0x120, 2500)
        self.assertEqual(self.farm(0x188, FIELD, 256), 0)
        self.assertEqual(len(self.jobs), 2)

    def test_native_queue_limits_and_saturating_delivery(self):
        self.put(FARM + 0x34, "HH", 30 * 128, 97 * 50)
        self.assertEqual(self.farm(0x188, FIELD, 256), 0)
        self.put(FARM + 0x34, "HH", 29 * 128, 96 * 50)
        self.assertEqual(self.farm(0x188, FIELD, 65535), 65535 - 29 * 128)
        self.assertEqual(self.get(FARM + 0x34, "HH"), (65535, 65535))

    def test_paused_farm_and_tick_wrap_preserve_buffers(self):
        self.put(FARM + 0xE, "H", 65500)
        self.put(FARM + 0x2C, "HH", 256, 512)
        self.put(FARM + 0x34, "HH", 128, 50)
        for flag, now in ((0x10, 464), (0x20, 964)):
            self.put(FARM + 0x10, "B", flag)
            self.farm(0x120, now)
            self.assertEqual(self.get(FARM + 0xE), (now,))
            self.assertEqual(self.get(FARM + 0x34, "HH"), (128, 50))
        self.assertEqual(self.get(FARM + 0x2C, "HH"), (254, 508))
        self.put(FARM + 0x10, "B", 0)
        self.farm(0x120, 1464)
        self.assertEqual(self.get(FARM + 0x28, "HH"), (13, 4))
        self.assertEqual(self.jobs, [])

    def test_npc_sugarcane_farm_keeps_original_delivery_and_tick(self):
        # ID 3872 shares the production class but uses ALKOHOL/NAHRUNG.
        self.put(DEFINITION + 0x208, "B", CANE)
        self.put(DEFINITION + 0x20F, "B", 26)
        self.assertEqual(self.farm(0x188, CANE, 256), 256)
        self.assertEqual(self.get(FARM + 0x34, "HH"), (256, 0))
        self.assertEqual(self.farm(0x188, GRASS, 75), 75)
        self.farm(0x198, 26, 0)
        self.farm(0x120, 500)
        self.assertEqual(self.get(FARM + 0x34, "HH"), (128, 75))
        self.assertEqual(self.get(FARM + 0x28, "HH"), (13, 0))

    def test_native_farm_save_reload_preserves_outputs_inputs_and_switches(self):
        record = bytearray()

        def transfer(stream, buffer, length, _):
            self.assertEqual(length & 0xFFFFFFFF, 14)
            if record:
                self.vm.mem_write(buffer, bytes(record))
            else:
                record.extend(self.vm.mem_read(buffer, length))
            return 1

        stream, callback = MAP + 0x900, MAP + 0xA00
        self.put(stream, "QQQ", stream + 8, callback, callback)
        self.stub(callback, transfer)
        self.farm(0x188, FIELD, 256)
        self.farm(0x120, 500)
        self.farm(0x198, VODKA, 0)
        self.assertEqual(self.farm(0x108, stream), 1)
        self.assertEqual(len(record), 14)
        self.vm.mem_write(FARM + 0x28, bytes(0x19))
        self.assertEqual(self.farm(0x100, stream, 0, 14), 1)
        self.assertEqual(self.get(FARM + 0x28, "8H"), (13, 4, 208, 64, 0, 0, 128, 206))
        self.assertEqual(self.get(FARM + 0x3F, "BB"), (0, 1))
        self.farm(0x120, 1000)
        self.assertEqual(self.get(FARM + 0x28, "HH"), (13, 8))


if __name__ == "__main__":
    unittest.main()
