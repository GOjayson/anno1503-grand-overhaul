"""Replay actual HE route, market, repair, and cargo instructions off line."""
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".local/toolchain/world-options-validation")]
from anno1503_overhaul import navy_merchant as merchant
from anno1503_overhaul import navy_holds
from anno1503_overhaul.navy_native import LIBRARY, transform
from anno1503_overhaul.world_runtime_build import RuntimeBuildError, STOCK_SHA256


class MerchantSites(unittest.TestCase):
    def test_bad_preimage_does_not_apply_partial_changes(self):
        image = Mock()
        image.function_table.return_value = set(merchant._FUNCTIONS)
        spans = {a: bytes.fromhex(b) for a, b, *_ in (*merchant._SITES, *merchant._GUARDS)}
        image.read.side_effect = lambda a, n: spans[a][:n]
        edit = Mock()
        for address, original in spans.items():
            spans[address] = bytes(len(original))
            with self.assertRaises(RuntimeBuildError):
                merchant.apply(image, edit, lambda name: 0x200000)
            spans[address] = original
        with self.assertRaises(RuntimeBuildError):
            merchant.apply(image, edit, lambda name: 1 << 35)
        edit.assert_not_called()


W, G, DLL = 0x310000000, 0x320000000, 0x330000000
STOP, STACK = 0x41000000, 0x41002ff8
SHIP, TARGET, FIG, OWNER, FOREIGN, MAP, CITY, ORDER, ASK, TABLE, LIST = [
    STOP + i * 0x1000 for i in range(4, 15)]
TON = 256
CARPENTER, EMERGENCY, MASTER, LOADING, BUY, SELL, MAGNATE, ROYAL, WRIGHT = [
    1 << n for n in (14, 15, 16, 22, 23, 24, 25, 34, 36)]


class MerchantReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pefile
            import unicorn
            from unicorn import x86_const
        except ImportError:
            raise unittest.SkipTest("Requires optional PE and Unicorn tools.")
        cls.u, cls.x = unicorn, x86_const
        stock = ROOT / ".local/game-copies/World Settings"
        zig = ROOT / ".local/toolchain/ziglang/zig.exe"
        if not all(p.is_file() for p in (zig, stock/"AnnoWelt.dll", stock/"AnnoGame.dll")):
            raise unittest.SkipTest("Requires the local HE stock fixture and Zig.")
        cls.images = {}
        for address, name in ((W, "AnnoWelt.dll"), (G, "AnnoGame.dll")):
            data = (stock / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != STOCK_SHA256[name]:
                raise AssertionError(f"Unexpected HE fixture for {name}")
            pe = pefile.PE(data=transform(name, data) if address == W else data)
            if address == W:
                cls.slots = {sym.name.decode(): address + sym.address - pe.OPTIONAL_HEADER.ImageBase
                             for entry in pe.DIRECTORY_ENTRY_IMPORT if entry.dll == LIBRARY.encode()
                             for sym in entry.imports}
            cls.images[address] = pe.get_memory_mapped_image(ImageBase=address)
        src = ROOT / "src/anno1503_overhaul/native/navy"
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "captain.c").write_text("""
                #include <stdint.h>
                void navy_merchant_tick(void *, uint64_t);
                int navy_credit(void *, unsigned);
                #define F __declspec(dllexport)
                F uint64_t navy_skills(void *s) {return 0;}
                F uint64_t navy_chart_skills(void *s) {return 0;}
                F int navy_singleplayer(void *w) {return 0;}
                F int navy_cooldown(void *s, uint64_t bit, uint32_t ms) {return 0;}
                F uint32_t navy_elapsed(void *s, uint64_t bit) {return 0;}
                F uint32_t navy_now(void *s) {return 0;}
                F int navy_peace(void *s) {return 0;}
                F int navy_near(void *s, void *target, unsigned r) {return 0;}
                F void tick(void *s,uint64_t m) {navy_merchant_tick(s,m);}
                F int credit(void *s,unsigned gold) {return navy_credit(s,gold);}
            """, encoding="ascii")
            subprocess.run([zig, "cc", "-target", "x86_64-windows-gnu", "-O2", "-shared",
                            src / "merchant.c", src / "holds.c", "captain.c", "-o", "fixture.dll"],
                           cwd=tmp, check=True, timeout=120)
            pe = pefile.PE(data=Path(tmp, "fixture.dll").read_bytes())
            cls.exports = {sym.name.decode(): DLL + sym.address for sym in pe.DIRECTORY_ENTRY_EXPORT.symbols}
            cls.getmodule = DLL + next(sym.address for entry in pe.DIRECTORY_ENTRY_IMPORT
                                      for sym in entry.imports if sym.name == b"GetModuleHandleW"
                                      ) - pe.OPTIONAL_HEADER.ImageBase
            cls.images[DLL] = pe.get_memory_mapped_image(ImageBase=DLL)

    def put(self, at, fmt, *values):
        self.vm.mem_write(at, struct.pack("<" + fmt, *values))

    def get(self, at, fmt):
        return struct.unpack("<" + fmt, self.vm.mem_read(at, struct.calcsize("<" + fmt)))[0]

    def stub(self, address, fn):
        def dispatch(vm, *unused):
            value = fn(*(vm.reg_read(getattr(self.x, "UC_X86_REG_" + r)) for r in ("RCX", "RDX", "R8")))
            vm.reg_write(self.x.UC_X86_REG_RAX, value or 0)
        self.vm.mem_write(address, b"\xc3")
        self.vm.hook_add(self.u.UC_HOOK_CODE, dispatch, begin=address, end=address)

    def run_code(self, start, *args, end=STOP, **regs):
        self.put(STACK, "Q", STOP)
        if len(args) == 5:
            self.put(STACK + 0x28, "Q", args[4])
        regs["RSP"] = STACK if end == STOP else STACK - 8
        regs.update(zip(("RCX", "RDX", "R8", "R9"), args))
        for reg, value in regs.items():
            self.vm.reg_write(getattr(self.x, "UC_X86_REG_" + reg), value)
        self.vm.emu_start(start, end, count=100000)
        self.assertEqual(self.vm.reg_read(self.x.UC_X86_REG_RIP), end)
        if end == STOP:
            self.assertEqual(self.vm.reg_read(self.x.UC_X86_REG_RSP), STACK + 8)
        return self.vm.reg_read(self.x.UC_X86_REG_EAX)

    def setUp(self):
        self.skills, self.cooldowns, self.now = 0, {}, 100000
        self.combat, self.near = set(), True
        self.vm = self.u.Uc(self.u.UC_ARCH_X86, self.u.UC_MODE_64)
        for base, image in self.images.items():
            self.vm.mem_map(base, (len(image) + 4095) & ~4095)
            self.vm.mem_write(base, image)
        self.vm.mem_map(STOP, 0x20000)
        for name in merchant.EXPORTS + navy_holds.WORLD_EXPORTS:
            self.put(self.slots[name], "Q", self.exports[name])
        self.put(self.getmodule, "Q", STOP + 0x100)
        self.stub(STOP + 0x100, lambda *_: W)
        self.stub(self.exports["navy_skills"], lambda ship, *_: self.skills if ship == SHIP else 0)
        self.stub(self.exports["navy_chart_skills"], lambda ship, *_: self.skills if ship == SHIP else 0)
        self.stub(self.exports["navy_singleplayer"], lambda world, *_: int(world == MAP))
        self.stub(self.exports["navy_now"], lambda *_: self.now)
        self.stub(self.exports["navy_peace"], lambda ship, *_: int(ship not in self.combat))
        self.stub(self.exports["navy_near"], lambda ship, other, r: int(self.near and r == 6))

        def elapsed(ship, bit, *_):
            return self.now - self.cooldowns.get((ship, bit), 0)

        def cooldown(ship, bit, ms):
            if elapsed(ship, bit) < ms:
                return 0
            self.cooldowns[ship, bit] = self.now
            return 1
        self.stub(self.exports["navy_elapsed"], elapsed)
        self.stub(self.exports["navy_cooldown"], cooldown)
        # Recalculation has its own integration tests in test_navy_combat.
        self.stub(W + 0x1c430, lambda *_: 0)
        self.put(MAP, "Q", W + 0xff650)
        self.put(FIG, "QII", G + 0x21038, 1505, 0x71)
        self.put(FIG + 0x34, "f", 4)
        self.put(FIG + 0xf2, "HH", 9000, 300)
        self.put(FIG + 0xfa, "H", 50 * TON)
        self.put(FIG + 0xfe, "BBB", 6, 2, 4)
        self.put(OWNER, "QQQ", W + 0xfabe0, 0, MAP)
        self.put(FOREIGN, "QQQ", W + 0xfabe0, 1, MAP)
        self.put(OWNER + 0x2e8, "QQ", LIST, LIST + 32)
        self.put(LIST, "QQQ", 0, LIST + 32, SHIP)
        self.put(LIST + 32, "QQQ", LIST, 0, TARGET)
        for number, ship in enumerate((SHIP, TARGET)):
            self.put(ship, "QQQ", W + 0xee000, number, FIG)
            self.put(ship + 0x20, "Q", MAP)
            self.put(ship + 0xc0, "H", 9000)
            self.put(ship + 0x270, "Q", OWNER)
            for i in range(6):
                self.put(ship + 0x148 + i * 24, "QBBH4xQ", W + 0xee320, 0, 0, 0, ship)

    def wood(self, amount):
        self.put(SHIP + 0x150, "BxH", 42, amount)

    def test_loading_and_yard_native_order_timers(self):
        for self.skills, duration in ((0, 4), (LOADING, 3)):
            self.run_code(W + 0x8a9be, RDI=SHIP, RBP=1234, end=W + 0x8a9ff)
            self.assertEqual(self.get(SHIP + 0x40, "f"), duration)
            self.assertEqual(self.get(SHIP + 0xc4, "H"), 1234)
        for self.skills, duration in ((0, 0.5), (CARPENTER, 0.45)):
            self.put(SHIP + 0x279, "B", 24)
            self.put(SHIP + 0x54, "H", 0x101)
            self.assertEqual(self.run_code(W + 0x1b890, SHIP), 1)
            self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), duration)
            self.assertEqual(self.get(SHIP + 0x54, "H"), 0x100)
            self.put(SHIP + 0xc0, "H", 4500)
            self.put(SHIP + 0x282, "H", 9000)
            self.run_code(W + 0x1bd70, SHIP)
            self.assertEqual(self.get(SHIP + 0xc0, "H"), 4950)

    def test_emergency_crew_and_carpenter_use_only_unreserved_timber(self):
        hp = SHIP + 0xc0
        self.put(hp, "H", 2200)
        self.combat.add(SHIP)
        self.run_code(self.exports["tick"], SHIP, EMERGENCY)
        self.assertEqual(self.get(hp, "H"), 2200)
        self.combat.clear()
        self.run_code(self.exports["tick"], SHIP, EMERGENCY)
        self.assertEqual(self.get(hp, "H"), 2250)
        self.now += 10000
        self.run_code(self.exports["tick"], SHIP, EMERGENCY)
        self.assertEqual(self.get(hp, "H"), 2250)
        self.wood(2 * TON)
        for offset in (0x128, 0x138, 0x98, 0x278):
            self.put(SHIP + offset, "B", 1)
            self.run_code(self.exports["tick"], SHIP, MASTER)
            self.put(SHIP + offset, "B", 0)
        self.assertEqual(self.get(SHIP + 0x152, "H"), 2 * TON)
        self.put(hp, "H", 3900)
        for expected in (4350, 4350, 4500):
            self.run_code(self.exports["tick"], SHIP, MASTER)
            self.assertEqual(self.get(hp, "H"), expected)
            self.now += 5000
        self.assertEqual(self.get(SHIP + 0x150, "B"), 0)
        self.assertEqual(self.get(SHIP + 0x152, "H"), 0)

    def test_shipwright_consumes_one_ton_and_guards_recipient(self):
        self.put(TARGET + 0xc0, "H", 8500)
        self.wood(2 * TON)
        self.near = False
        self.run_code(self.exports["tick"], SHIP, WRIGHT)
        self.near = True
        self.combat.add(TARGET)
        self.run_code(self.exports["tick"], SHIP, WRIGHT)
        self.combat.clear()
        self.put(TARGET + 0x270, "Q", FOREIGN)
        self.run_code(self.exports["tick"], SHIP, WRIGHT)
        self.put(TARGET + 0x270, "Q", OWNER)
        self.assertEqual(self.get(SHIP + 0x152, "H"), 2 * TON)
        for expected in (8950, 8950, 9000):
            self.cooldowns.clear()  # second shipwright must still wait
            self.run_code(self.exports["tick"], SHIP, WRIGHT)
            self.assertEqual(self.get(TARGET + 0xc0, "H"), expected)
            self.now += 7500
        self.assertEqual(self.get(SHIP + 0x152, "H"), 0)

    def test_no_overflow_or_foreign_credit(self):
        self.put(OWNER + 0x98, "i", 2147483640)
        self.assertFalse(self.run_code(self.exports["credit"], SHIP, 10))
        self.assertTrue(self.run_code(self.exports["credit"], SHIP, 7))
        self.put(SHIP + 0x270, "Q", FOREIGN)
        self.assertFalse(self.run_code(self.exports["credit"], SHIP, 10))

    def market(self, sale, price=20, stock=5):
        """Actual ddd80 routine. Only diplomacy, offer lookup and ledgers
        are doubled. Native steps decide the fill and debit both accounts."""
        for player in (OWNER, FOREIGN):
            self.put(player + 0x98, "i", 10000)
        self.put(CITY, "Q", W + 0xfc678)
        self.put(CITY + 0x28, "Q", FOREIGN)
        self.put(CITY + 0x768, "I", 100 * TON)
        self.put(CITY + 0x478 + 42*12, "I", stock * TON)
        self.put(CITY + 0x120, "Q", TABLE)
        self.put(CITY + 0x50, "Q", TABLE)
        self.put(TABLE + 0x10, "Q", STOP + 0x110)
        self.stub(STOP + 0x110, lambda *_: ASK)
        self.put(ASK, "QH2xI", W + 0xfc850, price, 100 * TON if sale else 0)
        self.put(ORDER, "BBHHB", 42, 0, 20, price, 0)
        self.wood(10 * TON if sale else 0)
        self.stub(W + 0x9a6d0, lambda *_: 3)
        self.stub(W + 0xb5250, lambda *_: 0)
        self.stub(W + 0x9a960, lambda *_: 0)
        self.stub(W + 0x9a8e0, lambda *_: 0)

        def owner_info(player, key, out):
            if key == 0x1c:
                self.put(out + 8, "I", 0)
            return 0
        self.stub(W + 0xa28e0, owner_info)

    def transfer(self, sale):
        return self.run_code(self.get(W + 0xff858, "Q"), MAP, ORDER, SHIP, int(sale), CITY)

    def test_foreign_purchase_only_actual_payment_is_rebated(self):
        self.market(False)
        self.skills = BUY | SELL | ROYAL
        self.assertEqual(self.transfer(False), 5 * TON)
        self.assertEqual(self.get(OWNER + 0x98, "i"), 9905)
        self.assertEqual(self.get(FOREIGN + 0x98, "i"), 10100)
        self.assertEqual(self.get(SHIP + 0x152, "H"), 5 * TON)
        self.assertEqual(self.transfer(False), 0)
        self.assertEqual(self.get(OWNER + 0x98, "i"), 9905)

    def test_deep_holds_native_purchase_clamps_before_payment(self):
        self.market(False, stock=100)
        # Ask for 20 t with 50 t already in the nominated hold.
        self.wood(50 * TON)
        self.skills = 1 << 41
        self.assertEqual(self.transfer(False), 10 * TON)
        self.assertEqual(self.get(SHIP + 0x152, "H"), 60 * TON)
        self.assertEqual(self.get(OWNER + 0x98, "i"), 9800)
        self.assertEqual(self.get(FOREIGN + 0x98, "i"), 10200)
        self.assertEqual(self.get(CITY + 0x478 + 42*12, "I"), 90 * TON)

    def test_deep_holds_route_tops_up_only_the_trained_ship(self):
        self.market(False, stock=100)
        # Keep the five remaining slots occupied by a different good.
        self.wood(50 * TON)
        for i in range(1, 6):
            self.put(SHIP + 0x150 + 24 * i, "BxH", 41, 5 * TON)
        # Join the native route job after it has resolved the port, offer
        # and requested total. Run the entire fill loop and actual purchase.
        rbp = STACK - 8 + 0xc9
        self.put(rbp + 0x77, "QQ", CITY, MAP)
        self.put(ORDER + 0x10, "B", 42)
        for self.skills, added in ((0, 0), (1 << 41, 10), (1 << 41, 10)):
            self.run_code(W + 0x8b1aa, RBP=rbp, R13=ORDER, R12=SHIP, R14=ASK,
                          R15=FIG, EBX=60 * TON, end=W + 0x8b452)
            self.assertEqual(self.get(SHIP + 0x152, "H"), (50 + added) * TON)
            self.assertEqual(self.get(OWNER + 0x98, "i"), 10000 - 20 * added)
            self.assertEqual(self.get(FOREIGN + 0x98, "i"), 10000 + 20 * added)
            self.assertEqual(self.get(CITY + 0x478 + 42*12, "I"), (100 - added) * TON)

    def test_settled_sales_and_royal_supplement(self):
        self.market(True)
        for self.skills, extra in ((BUY, 0), (SELL, 10), (SELL | ROYAL, 30)):
            self.wood(10 * TON)
            self.put(OWNER + 0x98, "i", 10000)
            self.put(FOREIGN + 0x98, "i", 10000)
            self.assertEqual(self.transfer(True), 10 * TON)
            self.assertEqual(self.get(OWNER + 0x98, "i"), 10200 + extra)
            self.assertEqual(self.get(FOREIGN + 0x98, "i"), 9800)
            self.assertEqual(self.get(SHIP + 0x152, "H"), 0)

    def test_route_credit_no_internal_sale_bonus_or_failed_payment(self):
        self.market(True)
        self.skills = MAGNATE | BUY | SELL | ROYAL
        self.put(CITY + 0x28, "Q", OWNER)
        self.assertEqual(self.transfer(True), 10 * TON)
        self.assertEqual(self.get(OWNER + 0x98, "i"), 10000)
        self.put(SHIP + 0x279, "B", 3)
        self.assertEqual(self.transfer(True), 0)
        for gold in (10005, 10005, 10010):
            self.wood(10 * TON)
            self.assertEqual(self.transfer(True), 10 * TON)
            self.assertEqual(self.get(OWNER + 0x98, "i"), gold)
            self.now += 15000
