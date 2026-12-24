"""Alcohol development build. Only memory owned by the test is executable."""
from __future__ import annotations

import ctypes as C
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import test_food_supply as fixtures
from anno1503_overhaul import alcohol_tavern as tavern, food_supply
from anno1503_overhaul.world_native import checksum
from anno1503_overhaul.world_runtime_build import PE


BEER, RUM = 54, 55
BREWERY, DISTILLERY = 1 << 10, 1 << 12
BOTH = BREWERY | DISTILLERY
VODKA, SERVICE = 29, 76


class TavernGuardTests(unittest.TestCase):
    def test_native_tariffs_and_sales_without_game_files(self):
        if os.name == "nt" and tavern._COMPILER.is_file():
            compiler = [str(tavern._COMPILER), "cc"]
        elif (cc := shutil.which(os.environ.get("CC", "cc"))) and sys.maxsize > 2**32:
            compiler = [cc]
        else:
            self.skipTest("Requires a 64-bit C11 compiler.")
        with tempfile.TemporaryDirectory() as work:
            binary = Path(work) / "tavern-test.exe"
            subprocess.run([*compiler, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fno-strict-aliasing", ROOT / "tests/alcohol_prices_fixture.c",
                            "-o", binary], cwd=work, check=True, timeout=120)
            subprocess.run([binary], cwd=work, check=True, timeout=30)

    def test_incompatible_inputs_refused_before_compiling(self):
        for data in (b"", b"MZ" + bytes(400), bytearray(100), None):
            with self.assertRaisesRegex(ValueError, "housing"):
                tavern.transform_welt(data)


def _read(buf, at, fmt="H"):
    return struct.unpack_from("<" + fmt, buf, at)[0]


def _write(buf, at, value, fmt="H"):
    struct.pack_into("<" + fmt, buf, at, value)


class NativeWorld:
    """Supply game-owned interfaces. Stock, worker and accounting code stay native."""
    def __init__(self, base):
        self.base = base
        self.objects = []
        self.gates = BOTH
        self.profile = self.object(16, {0x98: self.property})
        self.city = self.object(0x3260, {0x40: lambda *_: C.addressof(self.profile),
                                       0x118: 0xB4FB0})
        self.definition = self.object(0x240, {
            0xC0: lambda *_: 0,
            0x160: lambda this, index, *_: SERVICE if index & 255 == 0 else 0,
            0x168: lambda *_: VODKA,
        })
        self.pub = C.create_string_buffer(0x40)
        _write(self.pub, 0, base + 0xF9A28, "Q")
        _write(self.pub, 0x18, C.addressof(self.city), "Q")
        _write(self.pub, 0x20, C.addressof(self.definition), "Q")

    def property(self, owner, prop, result, *_):
        if owner == C.addressof(self.profile) and prop == 0x21:
            C.c_uint32.from_address(result + 8).value = self.gates
            return 1
        return 0

    def object(self, size, methods):
        obj, table = C.create_string_buffer(size), C.create_string_buffer(0x220)
        self.objects.extend((obj, table))
        _write(obj, 0, C.addressof(table), "Q")
        for key, value in methods.items():
            if isinstance(value, int):
                target = self.base + value
            else:
                callback = C.CFUNCTYPE(C.c_size_t, *([C.c_size_t] * 4))(value)
                self.objects.append(callback)
                target = C.cast(callback, C.c_void_p).value
            _write(table, key, target, "Q")
        return obj

    @staticmethod
    def call(address, *args):
        method = C.CFUNCTYPE(C.c_uint32, *([C.c_size_t] * len(args)))(address)
        return method(*(n if isinstance(n, int) else C.addressof(n) for n in args))

    def virtual(self, offset, *args):
        method = C.c_size_t.from_address(self.base + 0xF9A28 + offset).value
        return self.call(method, self.pub, *args)

    def sale(self, tier, requested):
        return self.virtual(0x160, SERVICE, requested, tier)

    def supply(self, vodka=0, beer=0, rum=0):
        for at, count in ((0x28, vodka), (0x2C, beer), (0x2E, rum)):
            _write(self.pub, at, count)

    def sold(self):
        return tuple(self.ledger(good)[1] for good in (VODKA, BEER, RUM))

    def local(self):
        return tuple(self.virtual(0x180, good) for good in (VODKA, BEER, RUM))

    def ledger(self, good):
        return struct.unpack_from("<IHxxH", self.city, 0x478 + 12 * good)

    def visit(self, tier, *, vodka=300, beer=300, rum=300, other_market=False,
              population=64, residents=1, reserve=0, mix=0, capacity=32):
        """Run selection, pickup, and the actual civilian's three-slot return."""
        if other_market:
            # A different building must keep using its own getter and sale.
            self.pub = self.object(0x40, {
                0xF0: lambda *_: C.addressof(self.definition),
                0x148: lambda _, index, *rest: 0 if index else SERVICE,
                0x150: lambda *_: 44, 0x160: lambda *args: 3, 0x190: lambda *_: 1})
        collection = self.object(16, {0x10: lambda *_: C.addressof(self.pub)})
        # Use the normal city's object lookup fallback, with one accessible Tavern.
        self.city = self.object(0x3260, {
            0x40: lambda *_: C.addressof(self.profile),
            0x118: 0xB4FB0, 0xC8: lambda *_: C.addressof(collection)})
        _write(self.pub, 0x18, C.addressof(self.city), "Q")
        self.supply(vodka, beer, rum)
        need, records = C.create_string_buffer(0x120), C.create_string_buffer(26 * 96)
        need[0], need[2], need[0x64] = tier, 1, SERVICE
        _write(need, 0x66, 20)
        _write(need, 0x118, C.addressof(records), "Q")
        house = self.object(0x100, {0x38: lambda *_: C.addressof(self.city),
                                     0x118: 0x1FA50, 0x150: 0x88A60, 0x188: 0x88AA0, 0x1B0: 0x147190})
        _write(house, 0x48, C.addressof(need), "Q")
        _write(house, 0x14, mix, "I")
        _write(house, 0x50, 64 * residents)
        _write(house, 0x52, population)
        _write(house, 0x54, reserve)
        job = self.object(16, {0x118: lambda *_: 1, 0x110: lambda *_: capacity})
        slots = [self.object(16, {0: 0x5990, 8: 0xC8E0, 0x10: 0xC8F0, 0x18: 0x59A0})
                 for _ in range(3)]
        cargo = slots[0]
        worker = self.object(0x80, {
            0x40: lambda *_: C.addressof(house),
            0xF8: lambda *_: C.addressof(job),
            0x110: lambda _, index, *rest: C.addressof(slots[index])})
        _write(house, 0x28, C.addressof(worker), "Q")
        site = C.create_string_buffer(16)
        result = self.call(self.base + 0x8BB50, site, worker)
        good, amount = _read(cargo, 8, "B"), _read(cargo, 10)
        self.before_return = _read(house, 0x54), _read(house, 0x14, "I")
        self.call(self.base + 0x8D5D0, site, worker)
        self.mix = _read(house, 0x14, "I")
        return result, good, amount, _read(house, 0x54)


@unittest.skipUnless(os.name == "nt" and C.sizeof(C.c_void_p) == 8,
                     "Execution requires Windows AMD64.")
class TavernNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / ".local/baselines/world_settings/native/AnnoWelt.source.dll"
        if not path.is_file() or not tavern._COMPILER.is_file():
            raise unittest.SkipTest("The private Food baseline and offline compiler are required.")
        cls.before, _ = food_supply.build_progression_welt(path.read_bytes())
        cls.after = tavern.transform_welt(cls.before, compiler_path=tavern._COMPILER)

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.image, self.pe = stack.enter_context(fixtures.OriginalSupplyTests.mapped(self, self.after))
        self.world = NativeWorld(self.image.base)

    def test_pe_input_output_and_native_preimages(self):
        old = PE(self.before)
        self.assertEqual(self.after, tavern.transform_welt(self.before))
        self.assertEqual(sha256(self.after).hexdigest(), tavern.WELT_SHA256)
        self.assertEqual(self.pe.unpack("<I", self.pe.optional + 64)[0], checksum(self.after))
        self.assertEqual(self.pe.sections[:-1], old.sections)
        self.assertEqual(self.pe.sections[-1]["flags"], 0x60000020)
        self.assertEqual(food_supply.relocation_entries(self.pe), food_supply.relocation_entries(old))
        self.assertTrue(old.function_table() < self.pe.function_table())
        helpers = PE(tavern._compile(tavern._COMPILER))
        self.assertEqual(len(self.pe.function_table() - old.function_table()), len(helpers.function_table()))
        for site in (0x88CCE, 0x88D68, 0x8BCC9, 0x8BDA8, 0x87ABC, 0x87B3E, 0x8A5D5, 0xA6FDE,
                    0x8BD2E, 0x8BE06, 0x8D651, 0xA69B7, 0x892CD, 0x896BD,
                    0xB8EEC, 0xB70B5, 0xB61B7):
            self.assertEqual(self.pe.read(site, 1), b"\xe8")
            target = site + 5 + struct.unpack("<i", self.pe.read(site + 1, 4))[0]
            self.assertTrue(self.pe.executable(target, 1))
            self.assertGreaterEqual(target, old.image_size)
        with self.assertRaises(ValueError):
            tavern.transform_welt(self.after)
        damaged = bytearray(self.before)
        damaged[old.offset(0x87B44, 1)] ^= 1
        with self.assertRaisesRegex(ValueError, "preimage"):
            tavern._construct(bytes(damaged), tavern._compile(tavern._COMPILER))

    def test_household_mixes_and_missing_optional_sales(self):
        for tier, gates, stock, expected in (
                (0, BOTH, (100, 100, 100), (100, 0, 0)),
                (1, 0, (100, 100, 100), (80, 0, 0)),
                (1, BOTH, (100, 100, 100), (80, 20, 0)),
                (1, BOTH, (100, 0, 100), (80, 0, 0)),
                (1, BOTH, (100, 7, 100), (80, 7, 0)),
                (2, BREWERY, (100, 0, 100), (20, 0, 0)),
                (2, BOTH, (100, 100, 0), (20, 80, 0)),
                (2, BOTH, (100, 0, 100), (20, 0, 80)),
                (2, BOTH, (100, 30, 50), (20, 30, 50)),
                (2, BOTH, (100, 100, 150), (20, 0, 80)),
                (3, BOTH, (100, 100, 0), (20, 40, 0)),
                (3, BOTH, (100, 0, 100), (20, 0, 40)),
                (3, BOTH, (100, 100, 100), (20, 40, 40)),
                (3, BOTH, (100, 7, 100), (20, 7, 40))):
            with self.subTest(tier=tier, gates=gates, stock=stock):
                w = NativeWorld(self.image.base)
                w.gates = gates
                w.supply(*stock)
                self.assertEqual(w.sale(tier, 100), 100)
                self.assertEqual(w.sold(), expected)
                self.assertEqual(w.local(), tuple(count - paid for count, paid in zip(stock, expected)))
                self.assertEqual(_read(w.pub, 0x2A), sum(expected))

    def test_no_drinks_from_warehouse_or_other_tavern_and_no_double_debit(self):
        w = self.world
        for good in (VODKA, BEER, RUM):
            _write(w.city, 0x478 + 12 * good, 20000, "I")
        other = NativeWorld(self.image.base)
        other.supply(500, 300, 240)
        _write(other.pub, 0x18, C.addressof(w.city), "Q")
        for tier in range(4):
            self.assertEqual(w.sale(tier, 100), 0)
        self.assertEqual(w.virtual(0x150, SERVICE), 0)
        self.assertEqual(other.sale(3, 100), 100)
        self.assertEqual(other.local(), (480, 260, 200))
        self.assertEqual(w.sold(), (20, 40, 40))
        for good in (VODKA, BEER, RUM):
            self.assertEqual(w.ledger(good)[::2], (20000, 0))

    def test_mandatory_drinks_and_partial_service(self):
        w = self.world
        w.supply(0, 500, 500)
        for tier in (0, 1, 3):
            self.assertEqual(w.sale(tier, 100), 0)
        self.assertEqual(w.sale(2, 100), 80)
        self.assertEqual(w.sold(), (0, 80, 0))
        w.supply(500, 0, 0)
        self.assertEqual(w.sale(2, 100), 20)
        self.assertEqual(w.sale(3, 100), 0)
        w.supply(10, 100, 100)
        self.assertEqual(w.sale(2, 100), 90)
        self.assertEqual(w.local(), (0, 20, 100))
        self.assertEqual(w.sale(2, 100), 80)
        self.assertEqual(w.local(), (0, 20, 20))
        self.assertEqual(w.sale(0, 65536), 0)

    def test_rounding_is_independent_for_small_interleaved_orders(self):
        w = self.world
        w.supply(2000, 1900, 800)
        for _ in range(100):
            for tier in (3, 0, 2, 1):
                self.assertEqual(w.sale(tier, 1), 1)
        self.assertEqual(w.sold(), (220, 140, 40))
        self.assertEqual(w.local(), (1780, 1760, 760))

    def test_skip_brewery_until_distillery_unlock_then_deliver_rum(self):
        w = self.world
        w.gates = BREWERY
        w.supply(500)
        self.assertEqual(w.sale(1, 100), 100)
        self.assertEqual(w.sale(2, 100), 100)
        self.assertEqual(w.sold(), (100, 0, 0))
        w.gates |= DISTILLERY
        self.assertEqual(w.sale(2, 100), 20)
        self.assertEqual(w.virtual(0x188, RUM, 80), 80)
        self.assertEqual(w.sale(2, 100), 100)
        self.assertEqual(w.sold(), (140, 0, 80))
        self.assertEqual(w.sale(2, 100), 20)

    def test_merchants_keep_service_and_pay_more_with_both_drinks(self):
        prices = C.create_string_buffer(26 * 96)
        for good in (VODKA, BEER, RUM):
            _write(prices, good * 26 + 4 + 2 * 3, 10)
        for beer, rum, units in ((100, 0, 60), (0, 100, 60), (100, 100, 100)):
            w = NativeWorld(self.image.base)
            w.supply(100, beer, rum)
            for amount in (7, 2, 1, 19, 71):
                self.assertEqual(w.sale(3, amount), amount)
            self.assertEqual(sum(w.sold()), units)
            v, b, r = w.sold()
            self.assertEqual(w.call(self.image.base + 0x1473C0, w.city, prices, 3, 2), 128 + v*10 + b*15 + r*20)
            self.assertEqual(w.sold(), (0, 0, 0))

    def tavern_stream(self):
        record = C.create_string_buffer(10)

        def copy(dst, src, count):
            if count == 10:
                C.memmove(dst, src, count)
            return int(count == 10)

        stream = self.world.object(16, {
            0: lambda _, src, count, unused: copy(record, src, count),
            8: lambda _, dst, count, unused: copy(dst, record, count)})
        return record, stream

    def test_ten_byte_save_load_preserves_all_stocks_rounding_activity_and_rotation(self):
        w = self.world
        w.supply(5120, 2800, 2400)
        for tier, count in ((1, 4), (2, 2), (3, 3)):
            self.assertEqual(w.sale(tier, count), count)
        _write(w.pub, 0x17, 2, "B")
        saved = bytes(w.pub)
        record, stream = self.tavern_stream()
        self.assertEqual(w.virtual(0x108, stream), 1)
        self.assertEqual(bytes(record), struct.pack("<5H", 0xa000 | (2 << 9) | 4 | 2 << 3 | 3 << 6, *w.local(), 9))
        C.memset(C.addressof(w.pub) + 0x28, 0, 8)
        C.memset(C.addressof(w.pub) + 0x14, 0, 4)
        self.assertEqual(w.virtual(0x100, stream, 0, 10, 0), 1)
        self.assertEqual(bytes(w.pub), saved)
        for tier, count in ((1, 1), (2, 3), (3, 2)):
            self.assertEqual(w.sale(tier, count), count)
        self.assertEqual(w.sold(), (6, 7, 2))
        # Never interpret a dev.1/dev.2 sales remainder as delivered Beer.
        struct.pack_into("<5H", record, 0, 0, 60, 4, 0, 7)
        w.virtual(0x100, stream, 0, 10, 0)
        self.assertEqual(w.local(), (60, 0, 0))
        self.assertEqual(_read(w.pub, 0x14, "I"), 0)
        struct.pack_into("<5H", record, 0, 0xa000, 65535, 65535, 65535, 7)
        w.virtual(0x100, stream, 0, 10, 0)
        self.assertEqual(w.local(), (5120, 5120, 5120))

    def test_existing_taverns_keep_stock_and_only_large_can_save_above_twenty(self):
        w = self.world
        record, stream = self.tavern_stream()
        for definition, tonnes in ((1335, 20), (1336, 30), (2957, 20)):
            with self.subTest(definition=definition):
                _write(w.definition, 8, definition)
                # dev.7.4 saved only the goods already delivered. An upgrade
                # must never fill the extra space with unpaid goods.
                prior = struct.pack("<5H", 0xa000 | (2 << 9) | 3, 5120, 333, 444, 7)
                record.raw = prior
                self.assertEqual(w.virtual(0x100, stream, 0, 10, 0), 1)
                self.assertEqual(w.local(), (5120, 333, 444))
                self.assertEqual(w.virtual(0x108, stream), 1)
                self.assertEqual(record.raw, prior)
                struct.pack_into("<3H", record, 2, 7680, 5601, 7453)
                self.assertEqual(w.virtual(0x100, stream, 0, 10, 0), 1)
                expected = tuple(min(tonnes * 256, n) for n in (7680, 5601, 7453))
                self.assertEqual(w.local(), expected)
                self.assertEqual(w.virtual(0x108, stream), 1)
                self.assertEqual(record.raw, prior[:2] + struct.pack("<3H", *expected) + prior[-2:])

    @unittest.skipUnless(os.environ.get("ANNO_TEST_TAVERN_SAVES"), "Optional read-only three-drink saves.")
    def test_existing_three_drink_save_entries_round_trip_byte_exactly(self):
        # Native ENTRY has a six-byte name, a word length, two coordinates
        # and a building-specific payload. Replay tagged Tavern records only.
        w = self.world
        record, stream = self.tavern_stream()
        tested = 0
        for path in Path(os.environ["ANNO_TEST_TAVERN_SAVES"]).rglob("*.sav"):
            with path.open("rb") as file:
                if b"\x36\0BEER\0\x37\0RUM\0" not in file.read(2048):
                    continue
                body = file.read()
            for block in body.split(b"ENTRY\0\x0e\0")[1:]:
                original = block[4:14]
                if int.from_bytes(original[:2], "little") & 0xf800 != 0xa000:
                    continue
                # ENTRY holds coordinates and stock, not the building ID.
                # Only a Large Tavern can own a record above 20 tonnes.
                amounts = struct.unpack_from("<3H", original, 2)
                self.assertLessEqual(max(amounts), 30 * 256)
                definitions = (1336,) if max(amounts) > 20 * 256 else (1335, 1336, 2957)
                for definition in definitions:
                    _write(w.definition, 8, definition)
                    record.raw = original
                    self.assertEqual(w.virtual(0x100, stream, 0, 10, 0), 1)
                    self.assertEqual(w.local(), amounts)
                    record.raw = bytes(10)
                    self.assertEqual(w.virtual(0x108, stream), 1)
                    self.assertEqual(record.raw, original)
                tested += 1
        self.assertGreater(tested, 0)

    def test_mixed_taverns_credit_actual_drinks_sold_at_each_price_once(self):
        prices = C.create_string_buffer(26 * 96)
        credit = self.image.base + 0x1473C0
        for legacy, climate_bonus, level_bonus in ((True, 5, 10), (False, 0, 0), (False, 5, 5)):
            with self.subTest(legacy=legacy, climate=climate_bonus, level=level_bonus):
                for good, rate in ((VODKA, 50), (BEER, 55), (RUM, 60)):
                    _write(prices, good * 26 + 4 + 2 * 3, (50 if legacy else rate) + climate_bonus)
                    _write(prices, good * 26 + 18 + 2 * 2, level_bonus)
                small, large, pirate, other = (NativeWorld(self.image.base) for _ in range(4))
                for w, definition in ((small, 1335), (large, 1336), (pirate, 2957), (other, 1335)):
                    _write(w.definition, 8, definition)
                    if w is not other:
                        _write(w.pub, 0x18, C.addressof(small.city), "Q")
                    w.supply(256, 512, 512)
                    self.assertEqual(w.sale(3, 1280), 1280)
                    self.assertEqual(w.local(), (0, 0, 0))
                self.assertEqual(small.sold(), (768, 1536, 1536))
                normal = (50 + 2 * 55 + 2 * 60 + 5 * (climate_bonus + level_bonus)) * 256
                self.assertEqual(other.call(credit, other.city, prices, 3, 2), 128 + normal)
                self.assertEqual(small.call(credit, small.city, prices, 3, 2), 128 + 3 * normal + 5 * 1280)
                self.assertEqual(small.call(credit, small.city, prices, 3, 2), 128)
                self.assertEqual(small.sold(), (0, 0, 0))

    def test_no_premium_for_missing_portions_of_large_tavern_service(self):
        w = self.world
        _write(w.definition, 8, 1336)
        w.supply(20, 40, 0)
        self.assertEqual(w.sale(3, 100), 100)
        self.assertEqual(w.sold(), (20, 40, 0))
        prices = C.create_string_buffer(26 * 96)
        _write(prices, VODKA * 26 + 4, 50)
        self.assertEqual(w.call(self.image.base + 0x1473C0, w.city, prices, 0, 0),
                         128 + 20 * 55 + 40 * 60)

    def test_city_income_counts_pending_drinks_exactly_once(self):
        w = self.world
        w.supply(600, 800, 700)
        self.assertEqual(w.sale(2, 400), 400)
        self.assertEqual(w.sale(0, 100), 100)
        prices = C.create_string_buffer(26 * 96)
        expected = 128
        for good in (*range(24, 41), 45, 54, 55):
            if good not in (VODKA, BEER, RUM):
                _write(w.city, 0x47C + good * 12, 3)
            _write(prices, good * 26 + 4 + 2 * 3, 40 + good)
            _write(prices, good * 26 + 18 + 2 * 2, 5)
            price = {BEER: 45 + VODKA + 5, RUM: 45 + VODKA + 10}.get(good, 45 + good)
            expected += w.ledger(good)[1] * price
        credit = self.image.base + 0x1473C0
        self.assertEqual(w.call(credit, w.city, prices, 3, 2), expected)
        self.assertEqual(w.call(credit, w.city, prices, 3, 2), 128)
        self.assertEqual(w.sold(), (0, 0, 0))
        self.assertEqual(w.local(), (420, 480, 700))
        for good in (0, 23, 41, 44, 46, 53, 56, 76, 65535):
            before = bytes(w.city)
            w.call(self.image.base + 0xB4FB0, w.city, good, 7, 2, 1)
            self.assertEqual(bytes(w.city), before)

    def test_pending_sale_counters_do_not_wrap(self):
        w = self.world
        w.supply(100, 100, 100)
        _write(w.city, 0x47C + BEER * 12, 65532)
        _write(w.city, 0x480 + RUM * 12, 65534)
        self.assertEqual(w.sale(3, 100), 100)
        self.assertEqual(w.ledger(BEER), (0, 65535, 0))
        self.assertEqual(w.ledger(RUM), (0, 40, 65534))
        self.assertEqual(w.local(), (80, 97, 60))

    def test_supply_and_paid_sales_conserve_stock_across_tiers(self):
        rng = random.Random(93893)
        for _ in range(120):
            w = NativeWorld(self.image.base)
            w.gates = rng.choice((0, BREWERY, BOTH))
            stock = tuple(rng.randrange(5121) for _ in range(3))
            w.supply(*stock)
            for _ in range(8):
                request, tier = rng.randrange(1, 2000), rng.randrange(4)
                self.assertLessEqual(w.sale(tier, request), request)
            for count, paid, left in zip(stock, w.sold(), w.local()):
                self.assertEqual(count, paid + left)
            for good in (VODKA, BEER, RUM):
                self.assertEqual(w.ledger(good)[::2], (0, 0))

    def test_actual_household_worker_delivers_a_single_tavern_service(self):
        for tier, sold in enumerate(((7, 0, 0), (6, 1, 0), (2, 5, 0), (2, 3, 2))):
            w = NativeWorld(self.image.base)
            self.assertEqual(w.visit(tier), (1, SERVICE, 7, 112))
            self.assertEqual(w.sold(), sold)

    def test_worker_filters_at_selection_and_at_pickup(self):
        for tier, gates, stock, expected in (
                (0, BOTH, (0, 100, 100), False),
                (1, BOTH, (100, 0, 100), True),
                (2, BREWERY, (100, 0, 0), True),
                (2, BOTH, (0, 0, 0), False),
                (2, BOTH, (100, 100, 0), True),
                (2, BOTH, (100, 0, 100), True),
                (3, BOTH, (100, 0, 0), False),
                (3, BOTH, (100, 0, 100), True),
                (3, BOTH, (100, 100, 0), True),
                (3, BOTH, (0, 100, 100), False)):
            with self.subTest(tier=tier, stock=stock):
                w = NativeWorld(self.image.base)
                w.gates = gates
                result = w.visit(tier, vodka=stock[0], beer=stock[1], rum=stock[2])
                self.assertEqual(result, (1, SERVICE, 7, 112) if expected else (0, 0, 0, 0))

    def test_partial_citizen_baskets_use_actual_deliveries_and_one_shared_middle_budget(self):
        # A smoothed population of 960 and rate 20 need 100 worker units.
        for stock, sold, split in (
                ((5120, 0, 0), (20, 0, 0), (1000, 0, 0)),
                ((0, 5120, 0), (0, 80, 0), (0, 1000, 0)),
                ((0, 0, 5120), (0, 0, 80), (0, 0, 1000)),
                ((0, 40, 40), (0, 40, 40), (0, 500, 500)),
                ((5120, 300, 0), (20, 80, 0), (200, 800, 0)),
                ((5120, 0, 300), (20, 0, 80), (200, 0, 800)),
                ((5120, 40, 40), (20, 40, 40), (200, 400, 400))):
            with self.subTest(stock=stock):
                w = NativeWorld(self.image.base)
                v, b, r = stock
                visit = dict(vodka=v, beer=b, rum=r, residents=8, population=960, capacity=100)
                units = sum(sold)
                self.assertEqual(w.visit(2, **visit), (1, SERVICE, units, units * 16))
                self.assertEqual(w.before_return, (0, 0))
                self.assertEqual(w.sold(), sold)
                self.assertEqual(w.local(), tuple(a - b for a, b in zip(stock, sold)))
                self.assertEqual(w.mix, 0x80000000 | split[0] | split[1] << 10 | split[2] << 20)
                # Replenishing the same Tavern cannot fill a different share.
                self.assertEqual(w.visit(2, **visit, reserve=units * 16, mix=w.mix),
                                 (0, 0, 0, units * 16))
                self.assertEqual(w.sold(), (0, 0, 0))

    def test_vodka_alone_keeps_citizen_growth_negative_and_no_promotion_until_resupply(self):
        # Carry the actual worker's result into the real Citizen rating tables.
        # All other goods and services are fully satisfied throughout.
        _, groups = fixtures.reviewed_tier_groups()
        for middle in ("beer", "rum"):
            with self.subTest(middle=middle):
                w = NativeWorld(self.image.base)
                h = fixtures.Residence(groups, 2)
                index = h.maps[0][SERVICE]
                self.assertEqual(_read(h.needs, 0x66 + index * 4), 20)
                options = dict(residents=9, population=h.POPULATION, capacity=125)
                def rating(reserve):
                    _write(h.data, 0x54 + 2 * index, reserve)
                    growth = C.c_int32(w.call(w.base + 0x88380, h.data, h.unlocked)).value
                    return growth, w.call(w.base + 0x881B0, h.data, h.unlocked)

                self.assertEqual(w.visit(2, vodka=5120, beer=0, rum=0, **options),
                                 (1, SERVICE, 25, 400))
                self.assertEqual(w.sold(), (25, 0, 0))
                self.assertEqual(rating(400), (-1, 0))
                # A second Tavern can supply the missing part independently.
                other = NativeWorld(self.image.base)
                stock = dict(vodka=0, beer=0, rum=0)
                stock[middle] = 5120
                reserve, mix = 400, w.mix
                for _ in range(5):
                    result = other.visit(2, **stock, **options, reserve=reserve, mix=mix)
                    if not result[0]:
                        break
                    self.assertEqual(other.before_return, (reserve, mix))
                    self.assertEqual(other.sold()[0], 0)
                    self.assertEqual(other.sold()[1 if middle == "beer" else 2], result[2])
                    reserve, mix = result[3], other.mix
                self.assertGreaterEqual(reserve, 1800)
                self.assertLessEqual(reserve, 2000)
                self.assertEqual(rating(reserve), (2, 777))

    def test_repeated_vodka_sales_during_shortage_cannot_rebuild_full_service(self):
        # 28 residents like the live test. Start fully supplied and allow the
        # native 127/128 decay between visits. Keep the same household balance.
        w = self.world
        reserve, mix = 5973, 0x80000000 | 200 | (800 << 10)
        visits = 0
        for tick in range(120):
            for _ in range(5):
                reserve = reserve * 127 // 128
            ok, good, units, after = w.visit(2, vodka=5120, beer=0, rum=0, residents=28,
                                             population=28 * 128, reserve=reserve, mix=mix)
            self.assertEqual(w.sold(), (units, 0, 0))
            self.assertEqual(after, reserve + 16 * units)
            self.assertEqual(good, SERVICE if ok else 0)
            visits += ok
            reserve, mix = after, w.mix
            if tick > 90:
                self.assertLess(reserve * 100 / 5973, 25)
        self.assertGreater(visits, 10)
        self.assertLess(visits, 120)
        self.assertGreater(reserve * 100 / 5973, 16)

    def test_citizens_keep_buying_beer_or_rum_until_vodka_returns(self):
        for middle in ("beer", "rum"):
            with self.subTest(middle=middle):
                w = NativeWorld(self.image.base)
                stock = dict(vodka=0, beer=0, rum=0)
                stock[middle] = 5120
                reserve = mix = 0
                for vodka in (0, 5120):
                    stock["vodka"] = vodka
                    purchases = [0, 0, 0]
                    for tick in range(90):
                        for _ in range(5):
                            reserve = reserve * 127 // 128
                        _, _, units, after = w.visit(2, **stock, residents=28, population=28 * 128,
                                                     reserve=reserve, mix=mix)
                        self.assertEqual(sum(w.sold()), units)
                        self.assertEqual(after, reserve + 16 * units)
                        reserve, mix = after, w.mix
                        if tick >= 60:
                            for i, sold in enumerate(w.sold()):
                                purchases[i] += sold
                            percent = reserve * 100 / 5973
                            if vodka:
                                self.assertGreater(percent, 90)
                            else:
                                self.assertTrue(70 < percent <= 81)
                    self.assertEqual(purchases[0] > 0, bool(vodka))
                    self.assertEqual(purchases[1] > 0, middle == "beer")
                    self.assertEqual(purchases[2] > 0, middle == "rum")

    def test_stock_adapters_delegate_other_sellers(self):
        w = self.world
        self.assertEqual(w.visit(2, other_market=True), (1, SERVICE, 3, 48))
        self.assertEqual(w.sold(), (0, 0, 0))
        self.assertEqual(w.ledger(RUM), (0, 0, 0))
