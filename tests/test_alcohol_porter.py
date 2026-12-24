"""Walk real Tavern porter jobs through an isolated, in-memory city."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_alcohol_farm as farm
import test_alcohol_stock as stock


WORLD, STOP, STACK = farm.WORLD, farm.STOP, farm.STACK
TAVERN, DEFINITION, WORKER, MAP = farm.FARM, farm.DEFINITION, farm.WORKER, farm.MAP
CITY, OWNER, MARKET, FIGURE, ROUTE, JOB = (STOP + i * 0x1000 for i in range(8, 14))
VODKA, BEER, RUM, SERVICE = 29, 54, 55, 76
TON, FULL = 256, 20 * 256
BREWERY, DISTILLERY = 1 << 10, 1 << 12


@unittest.skipUnless(stock.U, "Native porter checks require Unicorn.")
class PorterTests(unittest.TestCase):
    # Use the same exact Food 0.6 housing input and native VM as the farm.
    setUpClass = classmethod(farm.FarmTests.setUpClass.__func__)
    put, get, stub, call = (farm.FarmTests.put, farm.FarmTests.get,
                            farm.FarmTests.stub, farm.FarmTests.call)

    def virtual(self, obj, slot, *args):
        table, = self.get(obj, "Q")
        address, = self.get(table + slot, "Q")
        return self.call(address, obj, *args)

    def tavern(self, slot, *args):
        return self.virtual(TAVERN, slot, *args)

    def fixture(self, obj, methods):
        self.put(obj, "Q", obj + 0x100)
        for offset, callback in methods.items():
            address = (STOP + 0xE000 if obj == CITY + 0x1B0 else obj) + 0x400 + 3 * offset
            self.put(obj + 0x100 + offset, "Q", address)
            if isinstance(callback, bytes):
                self.vm.mem_write(address, callback)
            else:
                self.stub(address, callback)

    def setUp(self):
        u, x = stock.U, stock.X
        self.vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        self.args = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)
        stock.map_image(self.vm, self.world, WORLD)
        self.vm.mem_map(STOP, 0x10000)
        self.put(TAVERN, "Q", WORLD + 0xF9A28)
        self.put(TAVERN + 0x18, "QQ", CITY, DEFINITION)
        self.put(CITY, "Q", WORLD + 0xFC678)
        self.put(CITY + 0x20, "QQ", MAP, OWNER)
        self.put(MARKET, "Q", WORLD + 0xF7A40)
        self.put(MARKET + 0xA, "HH", 23, 45)
        self.put(MARKET + 0x18, "Q", CITY)
        self.put(WORKER, "Q", WORLD + 0xED820)
        self.put(WORKER + 0x20, "Q", FIGURE)
        self.put(WORKER + 0xC0, "Q", WORLD + 0xED1E0)

        self.unlocked = BREWERY | DISTILLERY
        self.hires = []
        self.destination = MARKET

        def profile(owner, key, result, _):
            self.assertEqual((owner, key), (OWNER, 0x21))
            self.put(result + 8, "Q", self.unlocked)

        def create(_, point, figure, kind):
            rsp = self.vm.reg_read(x.UC_X86_REG_RSP)
            tick, out = self.get(rsp + 0x28, "I4xQ")
            self.hires.append((figure, tick))
            self.put(out, "Q", WORKER)

        self.fixture(OWNER, {0x98: profile})
        self.fixture(FIGURE, {0x110: lambda *_: 3 * TON})
        self.put(FIGURE + 8, "I", 204)
        self.fixture(DEFINITION, {
            0xA8: lambda *_: 2, 0xB0: lambda *_: 2, 0xF8: lambda *_: 16,
            0x138: lambda *_: 1, 0x160: lambda *_: 0,
            0x170: lambda *_: FIGURE, 0x178: lambda *_: 1,
        })
        # Keep the native hire, attach, 0x33 job allocation and cargo methods.
        # Substitute the city factory, geometry and route to one reachable tile.
        self.fixture(MAP, {
            0: create, 0x30: lambda *_: 0xF00, 0x38: lambda *_: MAP,
            0x148: lambda *_: MAP, 0x2E8: lambda obj, row, col, tile: self.put(tile, "HH", 23, 45),
        })
        self.stub(WORLD + 0xE46BC, lambda *_: JOB)
        self.vm.mem_write(WORLD + 0xC980, b"\xc3")  # omit base job registration
        self.stub(WORLD + 0x12F30, lambda *_: ROUTE)
        self.stub(WORLD + 0xB0C0, lambda *_: 1)
        self.stub(WORLD + 0x843B0, lambda *_: 1)
        self.fixture(CITY + 0x1B0, {
            # Pass the context and market to WalkWare's candidate callback.
            8: bytes.fromhex("488b4c2428 48ba") + struct.pack("<Q", MARKET) + bytes.fromhex("41ffe1"),
            0x10: lambda *_: self.destination,
        })
        self.fixture(ROUTE, {
            0x100: bytes.fromhex("ffe2"),  # run native scoring callback
            0x118: lambda *_: 0, 0x120: lambda *_: 0, 0x128: lambda *_: 0,
            0x138: bytes.fromhex("0f57c0 c3"), 0x140: bytes.fromhex("0f57c0 c3"),
            0x168: lambda *_: 0,
        })

    def ledger(self, good, supply=None, removed=0):
        at = CITY + 0x478 + 12 * good
        if supply is not None:
            self.put(at, "IHxxH", supply, 0, removed)
        return self.get(at, "IHxxH")

    def cargo(self):
        return self.get(WORKER + 0xC8, "BxH")

    def tick(self):
        last, = self.get(TAVERN + 0xE)
        self.tavern(0x120, last + 5000)

    def dispatch(self, good):
        self.tick()
        self.assertEqual(self.get(TAVERN + 0x30, "QQ"), (WORKER, 0))
        self.assertEqual(self.get(WORKER + 0xD8, "Q"), (TAVERN,))
        self.assertEqual(self.get(WORKER + 0x38, "Q"), (JOB,))
        self.assertEqual(self.get(JOB + 0x88, "Q8xQ8xQ"),
                         (WORLD + 0xECEB0, WORLD + 0xED230, WORLD + 0xECC98))
        self.assertEqual(self.cargo(), (good, 0))
        self.assertEqual(self.virtual(JOB + 0x88, 0x18, WORKER), 1)
        self.assertEqual(self.get(JOB + 0x90, "HH"), (23, 45))
        self.assertEqual(self.cargo(), (good, 0))
        # Simulate the walk completing at the selected coordinates.
        self.put(JOB + 0xA0, "HH", 23, 45)

    def pickup(self):
        self.assertEqual(self.virtual(JOB + 0x98, 0x20, WORKER), 1)

    def home(self):
        self.assertEqual(self.virtual(JOB + 0xA8, 0x20, WORKER), 1)
        self.tavern(0x60, WORKER)
        self.put(WORKER + 0xC8, "Q", 0)  # recycle the worker allocation

    def test_native_warehouse_walk_pickup_and_return_for_each_drink(self):
        # The production figure uses the same slot for every index.
        for index in range(3):
            self.assertEqual(self.virtual(WORKER, 0x110, index), WORKER + 0xC0)
        for good in (VODKA, BEER, RUM):
            self.ledger(good, 25 * TON)
        for i, good in enumerate((VODKA, BEER, RUM), 1):
            with self.subTest(good=good):
                if good == BEER:
                    self.put(MARKET, "Q", WORLD + 0xFC2A0)  # combined market
                self.dispatch(good)
                self.assertEqual(self.hires[-1], (FIGURE, i * 10000 - 5000))
                self.assertEqual(self.ledger(good), (25 * TON, 0, 0))
                self.pickup()
                self.assertEqual(self.cargo(), (good, FULL))
                self.assertEqual(self.ledger(good), (5 * TON, 0, FULL))
                self.tick()
                self.assertEqual(len(self.hires), i)
                self.assertEqual(self.tavern(0x180, good), 0)
                self.home()
                self.assertEqual(self.ledger(good), (5 * TON, 0, FULL))
                self.assertEqual(self.tavern(0x180, good), FULL)
        self.tick()
        self.assertEqual(len(self.hires), 3)
        self.assertEqual(self.get(TAVERN + 0x28, "4H"), (FULL, 0, FULL, FULL))

    def test_city_sales_use_only_delivered_drinks_and_never_debit_twice(self):
        for good in (VODKA, BEER, RUM):
            self.ledger(good, FULL + TON)
        # A Citizen can buy only what has reached the Tavern at each step.
        # Beer in transit leaves a 20-unit Vodka sale. While Rum is in
        # transit, the next order draws 20 Vodka and 80 Beer.
        for good, available, served in ((VODKA, 0, 0), (BEER, FULL, 20),
                                        (RUM, 2 * FULL - 20, 100)):
            self.dispatch(good)
            self.pickup()
            self.assertEqual(self.tavern(0x150, SERVICE), available)
            self.assertEqual(self.tavern(0x160, SERVICE, 100, 2), served)
            self.assertEqual(self.ledger(good), (TON, 0, FULL))
            self.assertEqual(self.tavern(0x180, good), 0)
            self.home()
        self.assertEqual(tuple(self.ledger(g)[1] for g in (VODKA, BEER, RUM)), (40, 80, 0))
        self.assertEqual(self.tavern(0x160, SERVICE, 100, 3), 100)
        for good, share in ((VODKA, 60), (BEER, 120), (RUM, 40)):
            self.assertEqual(self.ledger(good), (TON, share, FULL))
            self.assertEqual(self.tavern(0x180, good), FULL - share)

    def test_round_robin_skips_no_drink_when_vodka_sells_out(self):
        for good in (VODKA, BEER, RUM):
            self.ledger(good, 3 * FULL)
        for expected in (VODKA, BEER, RUM, VODKA):
            self.dispatch(expected)
            self.pickup()
            self.home()
            self.put(TAVERN + 0x28, "H", 0)  # high Vodka demand
        self.assertEqual(self.get(TAVERN + 0x2C, "HH"), (FULL, FULL))

    def test_paused_clock_gates_and_limited_city_stock(self):
        self.ledger(BEER, TON - 1)
        self.ledger(RUM, FULL)
        self.unlocked = BREWERY
        self.tick()
        self.ledger(BEER, FULL)
        self.unlocked = 0
        self.tick()
        self.unlocked = DISTILLERY
        for paused in (0x10, 0x20):
            self.put(TAVERN + 0x10, "B", paused)
            self.tick()
        self.put(TAVERN + 0x10, "B", 0)
        self.put(TAVERN + 0xE, "H", 65000)
        self.tavern(0x120, (65000 + 4999) & 0xFFFF)
        self.assertEqual(self.hires, [])
        self.dispatch(RUM)
        self.assertEqual(self.get(TAVERN + 0xE), ((65000 + 5000) & 0xFFFF,))
        self.assertEqual(self.ledger(RUM), (FULL, 0, 0))
        self.ledger(RUM, 357)  # another building used most of it on the walk
        self.pickup()
        self.assertEqual(self.cargo(), (RUM, 357))
        self.assertEqual(self.ledger(RUM), (0, 0, 357))
        self.home()
        self.assertEqual(self.tavern(0x180, RUM), 357)

    def test_pickup_rechecks_source_and_gate_after_the_walk(self):
        self.ledger(BEER, FULL)
        self.dispatch(BEER)
        for case in ("another city", "producer", "gate closed", "empty"):
            with self.subTest(case=case):
                self.put(MARKET + 0x18, "Q", OWNER if case == "another city" else CITY)
                self.destination = TAVERN if case == "producer" else MARKET
                self.unlocked = 0 if case == "gate closed" else BREWERY
                supply = 0 if case == "empty" else FULL
                self.ledger(BEER, supply)
                self.assertEqual(self.tavern(0x1B0, self.destination, 0), 0xFFFFFFFF)
                self.pickup()
                self.assertEqual(self.ledger(BEER), (supply, 0, 0))
                self.assertEqual(self.cargo(), (BEER, 0))
        self.home()
        self.assertEqual(self.get(TAVERN + 0x28, "4H"), (0,) * 4)

    def test_request_respects_free_space_and_activity(self):
        self.ledger(VODKA, 2 * FULL)
        self.put(TAVERN + 0x28, "HH", 1000, 1000)
        self.tick()
        self.assertEqual(self.get(TAVERN + 0x2A), (968,))
        self.assertEqual(self.hires, [])
        self.put(TAVERN + 0x2A, "H", 4096)
        self.dispatch(VODKA)
        self.pickup()
        self.assertEqual(self.cargo(), (VODKA, FULL - 1000))
        self.home()
        self.assertEqual(self.tavern(0x180, VODKA), FULL)
        self.assertEqual(self.ledger(VODKA), (FULL + 1000, 0, FULL - 1000))

    def test_large_tavern_brings_thirty_tonnes_per_drink_and_only_tops_up_free_space(self):
        self.put(DEFINITION + 8, "H", 1336)
        for good in (VODKA, BEER, RUM):
            self.ledger(good, 40 * TON)
        for good in (VODKA, BEER, RUM):
            self.dispatch(good)
            self.pickup()
            self.assertEqual(self.cargo(), (good, 30 * TON))
            self.home()
            self.assertEqual(self.tavern(0x180, good), 30 * TON)
            self.assertEqual(self.ledger(good), (10 * TON, 0, 30 * TON))
        self.put(TAVERN + 0x2C, "H", 29 * TON - 17)
        self.put(TAVERN + 0x2A, "H", 60 * TON)  # high enough demand for another trip
        self.dispatch(BEER)
        self.pickup()
        self.assertEqual(self.cargo(), (BEER, TON + 17))
        self.home()
        self.assertEqual(self.tavern(0x180, BEER), 30 * TON)

    def test_warehouse_removal_statistics_do_not_cap_a_city_at_255_tons(self):
        self.ledger(VODKA, 16 * FULL)
        for i in range(1, 17):
            self.dispatch(VODKA)
            self.pickup()
            self.assertEqual(self.cargo(), (VODKA, FULL))
            self.home()
            self.assertEqual(self.tavern(0x160, SERVICE, FULL, 0), FULL)
            # Native income processing clears sales. The warehouse's
            # independent 16-bit withdrawal statistic rolls over normally.
            self.call(WORLD + 0x1473C0, CITY, STOP + 0xE800, 0, 0)
            self.assertEqual(self.ledger(VODKA), ((16 - i) * FULL, 0, (i * FULL) & 0xFFFF))

    def test_inbound_save_is_exact_without_early_or_double_credit(self):
        self.check_inbound_save(1335, 4273)

    def test_large_inbound_save_loads_thirty_tonnes_without_a_second_warehouse_charge(self):
        self.check_inbound_save(1336, 30 * TON - 17)

    def check_inbound_save(self, definition, shipment):
        self.put(DEFINITION + 8, "H", definition)
        stream = STOP + 0xF000
        record = bytearray()

        written = stream + 0x80

        def write(_, src, size, count_ptr):
            self.assertEqual(size, 10)
            self.assertEqual(count_ptr, written)
            self.put(count_ptr, "I", size)
            record[:] = self.vm.mem_read(src, size)
            return 1

        def read(_, dst, size, count_ptr):
            self.assertEqual(size, 10)
            self.assertEqual(count_ptr, written)
            self.put(count_ptr, "I", size)
            self.vm.mem_write(dst, bytes(record))
            return 1

        self.fixture(stream, {0: write, 8: read})
        self.ledger(BEER, shipment)
        self.put(TAVERN + 0x2C, "H", 17)
        self.dispatch(BEER)
        self.assertEqual(self.tavern(0x108, stream, 0, written), 1)
        self.assertEqual(struct.unpack_from("<3H", record, 2), (0, 17, 0))
        self.pickup()
        self.put(written, "I", 0)
        self.assertEqual(self.tavern(0x108, stream, 0, written), 1)
        self.assertEqual(self.get(written, "I"), (10,))
        self.assertEqual(struct.unpack_from("<3H", record, 2), (0, shipment + 17, 0))
        inbound = bytes(record)
        self.assertEqual(self.tavern(0x180, BEER), 17)
        self.assertEqual(self.cargo(), (BEER, shipment))
        self.assertEqual(self.ledger(BEER), (0, 0, shipment))
        self.assertEqual(self.virtual(JOB + 0xA8, 0x20, WORKER), 1)
        self.assertEqual(self.cargo(), (0, 0))
        self.assertEqual(self.tavern(0x180, BEER), shipment + 17)
        # Save during teardown, while the porter is still linked.
        self.assertEqual(self.tavern(0x108, stream, 0, written), 1)
        self.assertEqual(struct.unpack_from("<3H", record, 2), (0, shipment + 17, 0))
        self.tavern(0x60, WORKER)
        self.put(TAVERN + 0x28, "4H", 0, 0, 0, 0)
        record[:] = inbound
        self.put(written, "I", 0)
        self.put(STACK + 0x28, "Q", written)
        self.assertEqual(self.tavern(0x100, stream, 0, 10), 1)
        self.assertEqual(self.get(written, "I"), (10,))
        self.assertEqual(self.tavern(0x180, BEER), shipment + 17)
        self.assertEqual(self.get(TAVERN + 0x17, "B"), (2,))
        self.assertEqual(self.ledger(BEER), (0, 0, shipment))

    def test_shared_takeware_job_keeps_native_capacity_for_other_buildings(self):
        self.ledger(VODKA, FULL)
        self.dispatch(VODKA)
        self.put(WORKER + 0xD8, "Q", MARKET)
        self.pickup()
        self.assertEqual(self.cargo(), (VODKA, 3 * TON))
        self.assertEqual(self.ledger(VODKA), (FULL - 3 * TON, 0, 3 * TON))


if __name__ == "__main__":
    unittest.main()
