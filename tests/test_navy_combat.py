"""Navy call planning and isolated HE instruction replay. No game process."""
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
from anno1503_overhaul import navy_combat as combat
from anno1503_overhaul import navy_holds
from anno1503_overhaul.navy import HEADER
from anno1503_overhaul.navy_native import LIBRARY, transform
from anno1503_overhaul.world_runtime_build import PE, RuntimeBuildError, STOCK_SHA256


class CallTests(unittest.TestCase):
    def test_sites_and_fail_closed(self):
        image = Mock()
        image.function_table.return_value = set(combat._FUNCTIONS)
        data = {addr: bytes.fromhex(old) for addr, old, *_ in combat._SITES}
        data.update({0x13c60: bytes.fromhex("48895c2408574883ec300f29"),
                     0x114b0: bytes.fromhex("48895c240848897424104889"),
                     0x10e5c: bytes.fromhex("8883e8000000488983f0000000488983f8000000"),
                     0x1096f: bytes.fromhex("8991fc000000"),
                     0x10a01: bytes.fromhex("488983f0000000"),
                     0x1104c: bytes.fromhex("8b86fc000000"),
                     0x1107b: bytes.fromhex("c6466b0283f8020f8573020000"),
                     0x112fb: bytes.fromhex("83f804740983f8010f852b010000"),
                     0x1c5a1: bytes.fromhex("f3410f114650"),
                     0x1c68e: bytes.fromhex("0f829e000000")})
        image.read.side_effect = lambda addr, n: data[addr][:n]
        edits = {}
        def edit(addr, before, after):
            self.assertEqual(len(before), len(after))
            self.assertEqual(before, data[addr])
            edits[addr] = after

        targets = {name: 0x200000 + i * 16 for i, name in enumerate(combat.EXPORTS)}
        combat.apply(image, edit, targets.__getitem__)
        self.assertEqual(len(edits), 23)
        for addr, code in edits.items():
            pos = code.index(b"\xe8")
            self.assertIn(addr + pos + 5 + struct.unpack_from("<i", code, pos + 1)[0], targets.values())
        self.assertEqual(0x1c555 + 14 + edits[0x1c555][-1], 0x1c5a1)
        edits.clear()
        with self.assertRaises(RuntimeBuildError):
            combat.apply(image, edit, lambda name: 1 << 35)
        data[0x1c67d] = bytes(17)
        with self.assertRaises(RuntimeBuildError):
            combat.apply(image, edit, targets.__getitem__)
        self.assertFalse(edits)


WORLD, GAME, SIDE = 0x310000000, 0x320000000, 0x330000000
STOP, STACK = 0x41000000, 0x41002ff8
SHIP, TARGET, FIG, OWNER, ENEMY, SHOT, BALL, LIST, AIM, INDEX, MAP = [
    STOP + i * 0x1000 for i in range(4, 15)]
RELATION = OWNER + 0x1da + 3 * 6  # Player 0's stance toward player 3.


class NativeTests(unittest.TestCase):
    """Run real ship, scheduler, damage, movement and launch instructions.

    Only game-independent callbacks and external system calls are doubled.
    Synthetic actor fields avoid any dependency on user save files.
    """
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
        for address, name in ((WORLD, "AnnoWelt.dll"), (GAME, "AnnoGame.dll")):
            data = (stock / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != STOCK_SHA256[name]:
                raise AssertionError(f"Unexpected HE fixture for {name}")
            if address == WORLD:
                cls.host = PE(data)
                cls.unmodified = pefile.PE(data=data).get_memory_mapped_image(ImageBase=WORLD)
                data = transform(name, data)
            image = pefile.PE(data=data)
            if address == WORLD:
                cls.slots = {symbol.name.decode(): symbol.address - image.OPTIONAL_HEADER.ImageBase
                             for entry in image.DIRECTORY_ENTRY_IMPORT if entry.dll == LIBRARY.encode()
                             for symbol in entry.imports}
            cls.images[address] = image.get_memory_mapped_image(ImageBase=address)
        src = ROOT / "src/anno1503_overhaul/native/navy"
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "captain.c").write_text("""
                void navy_trial(const char *format, ...) {}
                void navy_combat_forget(void *ship);
                __declspec(dllexport) void release_hull(void *s) {navy_combat_forget(s);}
                __declspec(dllexport) unsigned long long navy_skills(void *s) {return 0;}
                __declspec(dllexport) unsigned long long navy_chart_skills(void *s) {return 0;}
                __declspec(dllexport) unsigned long long navy_allies(void *s, unsigned r) {return 0;}
                __declspec(dllexport) unsigned navy_volley(void *s) {return 0;}
                __declspec(dllexport) int navy_cooldown(void *s, unsigned long long bit, unsigned ms) {return 0;}
                __declspec(dllexport) void navy_battle(void *s) {}
                __declspec(dllexport) unsigned navy_now(void *s) {return 0;}
                __declspec(dllexport) int navy_credit(void *s, unsigned n) {return 0;}
                float navy_sail(void *s,float x) {return x;}
                __declspec(dllexport) int navy_singleplayer(void *w) {return 0;}
                __declspec(dllexport) void navy_xp(void *s, unsigned n) {}
                __declspec(dllexport) void navy_miles(void *s, unsigned n) {}
            """, encoding="ascii")
            subprocess.run([zig, "cc", "-target", "x86_64-windows-gnu", "-O2", "-shared",
                            src / "combat.c", src / "holds.c", "captain.c", "-o", "fixture.dll"],
                           cwd=tmp, check=True)
            side = pefile.PE(data=Path(tmp, "fixture.dll").read_bytes())
            cls.exports = {sym.name.decode(): SIDE + sym.address for sym in side.DIRECTORY_ENTRY_EXPORT.symbols}
            cls.module_handle = SIDE + next(sym.address for entry in side.DIRECTORY_ENTRY_IMPORT
                                            for sym in entry.imports if sym.name == b"GetModuleHandleW"
                                            ) - side.OPTIONAL_HEADER.ImageBase
            cls.images[SIDE] = side.get_memory_mapped_image(ImageBase=SIDE)

    def put(self, at, fmt, *values):
        self.vm.mem_write(at, struct.pack("<" + fmt, *values))

    def get(self, at, fmt):
        return struct.unpack("<" + fmt, self.vm.mem_read(at, struct.calcsize("<" + fmt)))[0]

    def stub(self, address, callback):
        def dispatch(vm, pc, length, user):
            value = callback(vm.reg_read(self.x.UC_X86_REG_RCX), vm.reg_read(self.x.UC_X86_REG_RDX))
            vm.reg_write(self.x.UC_X86_REG_RAX, value or 0)
        self.vm.mem_write(address, b"\xc3")
        self.vm.hook_add(self.u.UC_HOOK_CODE, dispatch, begin=address, end=address)

    def setUp(self):
        self.reset_world()

    def reset_world(self, stock=False):
        self.skills, self.single, self.xp, self.miles = {}, True, [], []
        self.auras, self.volley, self.credits, self.cooldowns = {}, {}, [], {}
        self.vm = self.u.Uc(self.u.UC_ARCH_X86, self.u.UC_MODE_64)
        for base, image in self.images.items():
            if stock and base == WORLD:
                image = self.unmodified
            self.vm.mem_map(base, (len(image) + 4095) & ~4095)
            self.vm.mem_write(base, image)
        self.vm.mem_map(STOP, 0x20000)
        # Bind the actual Navy import slots used by the builder's jump thunks.
        if not stock:
            for name in combat.EXPORTS + navy_holds.WORLD_EXPORTS:
                self.put(WORLD + self.slots[name], "Q", self.exports[name])
        self.put(self.module_handle, "Q", STOP + 0x100)
        self.stub(STOP + 0x100, lambda *_: WORLD)
        self.stub(self.exports["navy_skills"], lambda ship, _: self.skills.get(ship, 0) if self.single else 0)
        self.stub(self.exports["navy_chart_skills"], lambda ship, _: self.skills.get(ship, 0) if self.single else 0)
        self.stub(self.exports["navy_singleplayer"], lambda world, _: int(world == MAP and self.single))
        self.stub(self.exports["navy_xp"], lambda ship, n: self.xp.append((ship, n)))
        self.stub(self.exports["navy_miles"], lambda ship, n: self.miles.append((ship, n)))
        self.stub(self.exports["navy_now"], lambda ship, _: self.get(MAP + 0x1fc, "I") * 2)
        self.stub(self.exports["navy_credit"], lambda ship, gold: self.credits.append((ship, gold)))
        self.stub(self.exports["navy_allies"], lambda ship, radius: self.auras.get((ship, radius), 0))
        def volley(ship, _):
            self.volley[ship] = self.volley.get(ship, 0) + 1
            return self.volley[ship] - 1
        def cooldown(ship, skill):
            now = self.get(MAP + 0x1fc, "I") * 2
            if self.cooldowns.get((ship, skill), 0) > now:
                return 0
            self.cooldowns[ship, skill] = now + self.vm.reg_read(self.x.UC_X86_REG_R8D)
            return 1
        self.stub(self.exports["navy_volley"], volley)
        self.stub(self.exports["navy_cooldown"], cooldown)
        self.put(MAP, "Q", WORLD + 0xff650)
        self.put(MAP + 0x1d8, "II", 512, 512)
        self.put(MAP + 0x1fc, "I", 1500)
        self.put(MAP + 0x1ea, "H", 16)
        self.put(FIG, "QII", GAME + 0x21038, 1505, 0x71)
        self.put(FIG + 0x18, "f", 8)
        self.put(FIG + 0x38, "f", 7.2)
        self.put(FIG + 0xf2, "HH", 9000, 300)
        self.put(FIG + 0xfa, "H", 50 * 256)
        self.put(FIG + 0xfe, "BBB", 6, 2, 4)
        for ship, owner in ((SHIP, OWNER), (TARGET, ENEMY)):
            self.put(ship, "Q", WORLD + 0xee000)
            self.put(ship + 0x10, "Q", FIG)
            self.put(ship + 0x20, "Q", MAP)
            self.put(ship + 0xc0, "H", 9000)
            self.put(ship + 0x270, "Q", owner)
            self.put(owner, "Q", WORLD + 0xfabe0)
            self.put(owner + 0x10, "Q", MAP)
            self.put(owner + 0x9e, "H", 1)
            self.put(owner + 0x1c6, "B", 128)
            for i in range(6):
                self.put(ship + 0x148 + i * 24, "QBBH", WORLD + 0xee320, 1, 0, 0)
        self.put(ENEMY + 8, "I", 3)
        self.put(RELATION, "B", 2)
        self.put(SHOT, "Q", WORLD + 0xec090)
        self.put(SHOT + 0x48, "QQ", MAP, BALL)
        self.put(SHOT + 0x108, "Q", SHIP)
        self.put(SHOT + 0x88, "Q", OWNER)
        self.put(SHOT + 0xf8, "I", 300)

    def run_code(self, start, end=STOP, *, args=(), registers=None):
        x = self.x
        self.put(STACK, "Q", STOP)
        entry = end == STOP or start in (0x15f40, 0xc3410)
        self.vm.reg_write(x.UC_X86_REG_RSP, STACK if entry else STACK - 8)
        for reg, value in zip((x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9), args):
            self.vm.reg_write(reg, value)
        for reg, value in (registers or {}).items():
            self.vm.reg_write(getattr(x, "UC_X86_REG_" + reg), value)
        self.vm.emu_start(WORLD + start, end, count=50000)
        self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), end)
        if end == STOP:
            self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RSP), STACK + 8)

    def test_reload_and_wait_clock(self):
        self.put(SHIP + 0xce, "B", 8)
        self.put(STACK + 0x28, "Q", 2)
        for skill, delay in ((0, 900), (1, 855), (3, 810)):
            self.skills[SHIP] = skill
            self.run_code(0x15f40, WORLD + 0x15fe0, args=(SHIP, 2))
            self.assertEqual(self.get(SHIP + 0xc6, "H"), 1500 + delay)

    def test_volley_cycle_and_flagship(self):
        self.put(SHIP + 0xce, "B", 8)
        self.skills[SHIP] = 1 << 8
        for delay in (675, 675, 1080, 675):
            self.run_code(0x15f40, WORLD + 0x15fe0, args=(SHIP, 2))
            self.assertEqual(self.get(SHIP + 0xc6, "H"), 1500 + delay)
        self.skills[SHIP] = 0
        self.auras[SHIP, 8] = 1 << 32
        self.run_code(0x15f40, WORLD + 0x15fe0, args=(SHIP, 2))
        self.assertEqual(self.get(SHIP + 0xc6, "H"), 2355)
        self.assertEqual(self.volley[SHIP], 4)

    def test_double_shot_allocates_two_balls_but_one_reload(self):
        self.prepare_shot((100, 100), (104, 100), (0, 0))
        self.put(SHIP + 0x28, "fff", 100, 1, 100)
        self.put(SHIP + 0xce, "B", 8)
        self.put(FIG + 0xf6, "B", 1)
        self.put(FIG + 0x3c, "f", 4)
        self.put(AIM, "fff", 104, 1, 100)
        self.put(STACK - 8 + 0x20, "Q", 0)
        self.skills[SHIP] = (1 << 7) | (1 << 8)
        self.stub(GAME + 0x14930, lambda *_: BALL)
        shots = []
        def allocate(*_):
            # Supply a free projectile. HE still performs every muzzle
            # calculation, ownership assignment, reload and launch.
            address = STOP + 0x12000 + len(shots) * 0x200
            shots.append(address)
            self.put(address, "Q", WORLD + 0xec090)
            self.put(address + 0x48, "QQ", MAP, BALL)
            self.put(address + 0x14, "fff", 100, 1, 100)
            sp = self.vm.reg_read(self.x.UC_X86_REG_RSP)
            self.put(self.get(sp + 0x30, "Q"), "Q", address)
            return 2
        self.put(LIST + 0x100, "Q", STOP + 0x1d0)
        self.stub(STOP + 0x1d0, allocate)
        # Skip smoke and sound after launch, retain the native epilogue.
        self.vm.hook_add(self.u.UC_HOOK_CODE,
                         lambda vm,*_: vm.reg_write(self.x.UC_X86_REG_RIP, WORLD + 0x166cf),
                         begin=WORLD + 0x16357, end=WORLD + 0x16357)
        for tick, site, count in ((1500, 0x1b1e7, 2), (3500, 0xd9bc6, 3), (11500, 0xdb0c2, 5)):
            self.put(MAP + 0x1fc, "I", tick)
            self.run_code(site, WORLD + site + (5 if site == 0x1b1e7 else 7),
                          args=(SHIP, 2, INDEX, AIM))
            self.assertEqual(len(shots), count)
        self.assertEqual(self.volley[SHIP], 3)
        for shot in shots:
            self.assertEqual(self.get(shot + 0x108, "Q"), SHIP)
            self.assertEqual(self.get(shot + 0xf0, "Q"), TARGET)
            self.assertEqual(self.get(shot + 0xf8, "I"), 300)

    def test_wolfpack_only_buffs_small_warships(self):
        self.prepare_shot((100, 100), (104, 100), (0, 0))
        self.put(AIM, "fff", 104, 1, 100)
        self.auras[SHIP, 8] = 1 << 37
        for number, damage in ((1501, 300), (1504, 345), (1505, 300)):
            self.put(FIG + 8, "I", number)
            self.put(SHOT + 0xf8, "I", 300)
            self.run_code(0x16351, WORLD + 0x16357, args=(SHOT, 2, INDEX, AIM))
            self.assertEqual(self.get(SHOT + 0xf8, "I"), damage)

    def test_only_hostile_pirate_bonus_and_one_bounty(self):
        self.stub(WORLD + 0x1dc20, lambda *_: 0)
        self.stub(WORLD + 0x9a440, lambda *_: 0)
        self.skills[SHIP] = (1 << 9) | (1 << 10)
        self.put(ENEMY + 0x9c, "HH", 15, 11)
        self.put(ENEMY + 0x68, "8s", b"PIRAT01")
        for relation, pirate_type, expected in ((0, 15, 300), (2, 16, 300), (2, 15, 330)):
            self.put(RELATION, "B", relation)
            self.put(ENEMY + 0x9c, "H", pirate_type)
            self.put(TARGET + 0xc0, "H", 9000)
            self.run_code(0x11129, WORLD + 0x1112e, args=(SHOT, TARGET, 300))
            self.assertEqual(self.get(TARGET + 0xc0, "H"), 9000 - expected)
        self.put(TARGET + 0xc0, "H", 330)
        for _ in range(2):
            self.run_code(0x112d1, WORLD + 0x112d6, args=(SHOT, TARGET, 300))
        self.assertEqual(self.credits, [(SHIP, 150)])
        self.assertEqual(self.xp, [(SHIP, 5), (SHIP, 5), (SHIP, 25)])

    def test_chain_shot_and_helmsman_preserve_native_wait_clock(self):
        self.skills[SHIP] = 1 << 6
        self.skills[TARGET] = 1 << 19
        self.put(RELATION, "B", 3)
        for _ in range(2):
            self.run_code(0x11129, WORLD + 0x1112e, args=(SHOT, TARGET, 300))
        # No stacking, no change to stationary waits. Test route and
        # attack turns separately, then move exactly at chain expiry.
        for tick, action, flags, vx, step in (
                (1500, 8, 1, .04, .32), (1500, 4, 0, 0, .4),
                (1500, 3, 0x201, 0, .48), (1500, 3, 0, 0, .48),
                (5500, 8, 1, .04, .4)):
            self.put(MAP + 0x1fc, "I", tick)
            self.put(TARGET + 0x54, "HH", flags, tick - 50)
            self.put(TARGET + 0x34, "f", vx)
            self.put(TARGET + 0x40, "ffI", 1, .04, action)
            self.run_code(0x1c5d0, args=(TARGET, tick))
            self.assertAlmostEqual(self.get(TARGET + 0x40, "f"), 1 - step)

    def test_two_independent_rescues_and_sinking(self):
        self.stub(WORLD + 0x1dc20, lambda *_: 0)
        self.stub(WORLD + 0x9a440, lambda *_: 0)
        self.skills[TARGET] = (1 << 17) | (1 << 33)
        self.put(TARGET + 0xc0, "H", 300)
        for expected in (900, 1, 0):
            self.run_code(0x11129, WORLD + 0x1112e, args=(SHOT, TARGET, 1000))
            self.assertEqual(self.get(TARGET + 0xc0, "h"), expected)
        self.assertEqual(self.cooldowns, {(TARGET, 1 << 33):93000, (TARGET, 1 << 17):123000})
        self.assertEqual(self.xp, [(SHIP, 5), (SHIP, 25)])

    def test_shore_damage_and_tower_filter(self):
        island, tiles = STOP + 0x17000, STOP + 0x18000
        self.put(island, "QHHHHQ", WORLD + 0xf37a0, 80, 90, 8, 8, tiles)
        self.stub(WORLD + 0x49590, lambda *_: 5000)
        self.skills[SHIP] = (1 << 11) | (1 << 13)
        for building, loss in ((2227,420), (2229,420), (2230,420), (2228,345)):
            self.put(tiles + 8 * (8*2+1), "H", building)
            self.run_code(0x113b6, WORLD + 0x113da,
                          registers={"RSI":SHOT, "R12":island, "RBP":81, "R15":92})
            self.assertEqual(self.vm.reg_read(self.x.UC_X86_REG_EBX), 5000 - loss)
        self.assertEqual(self.xp, [])

    def test_siege_bonus_scoped_to_coast_aim_and_approach(self):
        # Stand in for a map containing a given shore tile. The two
        # outer calls still run through the HE import sites. From each,
        # dispatch the actual HE distance query and owner range routine,
        # then return before HE asks the island to find paths.
        observed = []
        def distance_probe(vm, pc, length, user):
            x = self.x
            vm.reg_write(x.UC_X86_REG_RCX, OWNER)
            vm.reg_write(x.UC_X86_REG_RDX, FIG)
            vm.reg_write(x.UC_X86_REG_R9, FIG)
            vm.reg_write(x.UC_X86_REG_RSP, vm.reg_read(x.UC_X86_REG_RSP) - 0x28)
            vm.reg_write(x.UC_X86_REG_RIP, WORLD + user)
        def finish(vm, pc, length, user):
            x = self.x
            value = vm.reg_read(x.UC_X86_REG_XMM0) & 0xffffffff
            observed.append(struct.unpack("<f", struct.pack("<I", value))[0])
            vm.reg_write(x.UC_X86_REG_RSP, vm.reg_read(x.UC_X86_REG_RSP) + 0x28)
            vm.reg_write(x.UC_X86_REG_RAX, 2)
        for start, query, end in ((0xdacc0, 0xdb129, 0xdb12f), (0xd4d50, 0xd43b1, 0xd43bd)):
            self.vm.hook_add(self.u.UC_HOOK_CODE, distance_probe, user_data=query,
                             begin=WORLD + start, end=WORLD + start)
            self.vm.mem_write(WORLD + end, b"\xc3")
            self.vm.hook_add(self.u.UC_HOOK_CODE, finish, begin=WORLD + end, end=WORLD + end)
        for skill in (0, 1 << 12):
            self.skills[SHIP] = skill
            for mode in (2,4):
                self.put(STACK - 8 + 0x20, "QQQQ", 3, 0, 0, 0)
                self.run_code(0x1b9c7, WORLD + 0x1b9cd, args=(MAP, LIST, mode, SHIP + 0x280))
            self.put(STACK - 8 + 0x20, "QQQ", FIG, OWNER, AIM)
            self.run_code(0x15ed6, WORLD + 0x15edd, args=(MAP, 32, 32, SHIP + 0x28))
        self.assertEqual(observed, [8, 8, 8, 8, 9, 9])
        self.assertEqual(self.get(FIG + 0x18, "f"), 8)

    def test_speed_and_defense(self):
        for i in range(6):
            self.put(SHIP + 0x152 + i * 24, "H", 50 * 256)
        self.put(SHIP + 0xc0, "H", 4500)
        for skill, factor in ((0, .72), (4, .77), (8, .80), (12, .85)):
            self.skills[SHIP] = skill
            self.run_code(0x1c430, args=(SHIP,))
            self.assertAlmostEqual(self.get(SHIP + 0x50, "f"), factor)
        self.skills[SHIP] = 16
        self.put(OWNER + 0x1c6, "B", 96)
        for start, loss in ((2700, 225), (2699, 180)):
            self.put(SHIP + 0xc0, "H", start)
            self.run_code(0x1a480, args=(SHIP, 300))
            self.assertEqual(self.get(SHIP + 0xc0, "H"), start - loss)

    def test_warship_sailing_speed_both_owners_and_unchanged_trade(self):
        for ship in (SHIP, TARGET):
            for number, old, new in ((1504,3.6,4.6), (1506,3,4.3), (1501,3.2,3.9),
                                     (1502,3.6,3.6), (1505,4.2,4.2), (1503,4.8,4.8),
                                     (1507,3.1,3.1), (1508,3.2,3.2), (1511,3,3)):
                self.put(FIG + 8, "I", number)
                self.put(ship + 0x4c, "f", old/100)
                for self.single in (False, True):
                    for hp, drag in ((9000,1.0), (4500,.82)):
                        self.put(ship + 0xc0, "H", hp)
                        self.run_code(0x1c430, args=(ship,))
                        base = self.get(ship + 0x4c, "f") * 100
                        self.assertAlmostEqual(base,old,places=5)
                        self.assertAlmostEqual(base * self.get(ship + 0x50, "f"),
                                               (new if self.single else old)*drag,places=5)

    def test_distance_excludes_wait_turn_and_sinking(self):
        for flags, motion in ((0, .04), (0x201, .04), (2, .04), (1, 0), (1, .04)):
            self.put(SHIP + 0x54, "HH", flags, 0)
            self.put(SHIP + 0x34, "f", motion)
            self.put(SHIP + 0x40, "ff", 1, .04)
            self.run_code(0x1c5d0, args=(SHIP, 50))
            self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), .6)
        self.assertEqual(self.miles, [(SHIP, 102)])

    def test_sixteen_tiles_split_across_updates_report_one_xp_of_distance(self):
        # Use the real HE movement loop, with fractional steps that cross
        # route nodes. The captain callback receives 256 units per tile.
        node = LIST + 0x300
        self.put(SHIP + 0x34, "f", .04)
        self.put(SHIP + 0x40, "ff", 1, .04)
        self.put(SHIP + 0x4c, "ff", 1, 1)
        self.put(SHIP + 0x54, "HH", 1, 0)
        self.put(SHIP + 0x98, "Q", node)
        self.put(SHIP + 0xc8, "B", 8)
        self.put(node + 0x10, "fffffI", .04, 0, 0, 20, .04, 8)
        self.stub(WORLD + 0x1b6d0, lambda *_: 0)
        self.stub(WORLD + 0x6ae0, lambda *_: 8)
        for tick in range(50, 2001, 50):
            self.run_code(0x1c5d0, args=(SHIP, tick))
            if tick % 500 == 0:
                self.assertEqual(sum(n for ship, n in self.miles if ship == SHIP),
                                 tick // 500 * 1024)

    def test_long_route_is_split_into_single_tile_steps(self):
        # 17520 dispatches movement route records to 1771d..17856.
        # A long route's untraveled portion stays queued in the record.
        node = LIST + 0x300
        self.put(SHIP + 0x98, "Q", node)
        self.put(SHIP + 0x34, "f", .05)
        self.put(SHIP + 0x44, "f", .05)
        self.put(node + 0x1c, "f", 10.25)
        for i in range(11):
            self.run_code(0x17783, WORLD + 0x17856, registers={"RBX": node, "RDI": SHIP})
            self.assertEqual(self.get(SHIP + 0x40, "f"), 1 if i < 10 else .25)
            self.assertEqual(self.get(SHIP + 0x98, "Q"), node if i < 10 else 0)
        self.assertAlmostEqual(self.get(SHIP + 0xa8, "f"), 10.25)

    def test_only_hostile_damage_and_sinking_earn_xp_once(self):
        for owner, relation in ((OWNER, 2), (ENEMY, 0), (ENEMY, 1), (ENEMY, 2), (ENEMY, 3)):
            with self.subTest(owner=owner, relation=relation):
                self.reset_world()
                # Suppress the external sinking notification, leaving HP and
                # the two native ship-loss counters active.
                self.stub(WORLD + 0x1dc20, lambda *_: 0)
                self.stub(WORLD + 0x9a440, lambda *_: 0)
                self.put(TARGET + 0x270, "Q", owner)
                self.put(RELATION, "B", relation)
                self.put(TARGET + 0xc0, "H", 600)
                for rva in (0x11129, 0x112d1, 0x112d1):
                    self.run_code(rva, WORLD + rva + 5, args=(SHOT, TARGET, 300))
                self.assertEqual(self.get(TARGET + 0xc0, "H"), 0)
                hostile = owner == ENEMY and relation in (2, 3)
                self.assertEqual(self.xp, [(SHIP, 5), (SHIP, 25)] if hostile else [])

    def prepare_shot(self, muzzle, position, velocity):
        self.put(BALL, "QII", GAME + 0x21038, 1539, 0)
        self.put(BALL + 0x14, "ff", .019, .875)
        self.put(BALL + 0x3c, "f", 1)
        self.put(MAP + 0x208, "Q", LIST)
        self.put(LIST, "Q", LIST + 0x100)
        self.put(LIST + 0x110, "Q", WORLD + 0xc1390)
        self.put(LIST + 0x18, "QQ", LIST + 0x200, LIST + 0x240)
        self.put(LIST + 0x238, "Q", TARGET)
        self.put(INDEX, "I", 1)
        self.put(SHOT + 0x14, "fff", muzzle[0], 1, muzzle[1])
        self.put(SHOT + 0xe4, "f", 4)
        self.put(TARGET + 0x28, "ffffff", position[0], 1, position[1], velocity[0], 0, velocity[1])
        self.put(TARGET + 0x54, "H", 1)

    def prepare_engagement(self, *, stock=False, distance=5, speed=.048, flags=1, job=10,
                           relation=2, deadline=0, guns=8, target_id=1, single=True,
                           candidate=None, no_route=False):
        """Set up an armed pursuer and a merchant for both firing paths."""
        self.reset_world(stock=stock)
        self.single = single
        self.prepare_shot((100, 100), (100 + distance, 100), (speed, 0))
        # Slot 1 is the retreating merchant. Slot 2 is the armed pursuer.
        merchant = STOP + 0x15000
        self.vm.mem_write(merchant, bytes(self.vm.mem_read(FIG, 0x200)))
        self.put(TARGET + 0x10, "Q", merchant)
        self.put(TARGET + 8, "I", target_id)
        self.put(TARGET + 0x54, "H", flags)
        self.put(LIST + 0x20, "Q", LIST + 0x260)
        self.put(LIST + 0x258, "Q", SHIP)
        self.put(FIG + 8, "I", 1501)
        self.put(FIG + 0xf6, "B", 1)
        self.put(FIG + 0x3c, "f", 4)
        self.put(SHIP + 8, "I", 2)
        self.put(SHIP + 0x28, "fff", 100, 1, 100)
        self.put(SHIP + 0xc6, "HB", deadline, 8)
        self.put(SHIP + 0xce, "B", guns)
        self.put(SHIP + 0x279, "B", job)
        self.put(SHIP + 0x280, "I", 1)
        self.put(RELATION, "B", relation)
        self.stub(GAME + 0x14930, lambda *_: BALL)
        # Both ships head east. The target is dead ahead, off broadside.
        self.stub(WORLD + 0x6ae0, lambda *_: 8)

        def allocate(*_):
            sp = self.vm.reg_read(self.x.UC_X86_REG_RSP)
            self.put(self.get(sp + 0x30, "Q"), "Q", SHOT)
            return 2
        self.put(LIST + 0x100, "Q", STOP + 0x1d0)
        self.stub(STOP + 0x1d0, allocate)
        checks = []
        if candidate is not None:
            self.probe_approach(checks, candidate, no_route)

        def trace(vm, pc, length, user):
            if pc == WORLD + 0xd5640:
                # Observe the real HE gun solution's flags, including lead.
                sp = vm.reg_read(self.x.UC_X86_REG_RSP)
                checks.append(self.get(sp + 0x30, "I"))
            elif pc == WORLD + 0xdb3e7:
                # Only continue to the planner when probing a candidate tile.
                checks.append("move")
                if candidate is None:
                    vm.reg_write(self.x.UC_X86_REG_RIP, WORLD + 0xdb34b)
            else:
                # Skip smoke and sound after the projectile has launched.
                vm.reg_write(self.x.UC_X86_REG_RIP, WORLD + 0x166cf)
        for site in (0xd5640, 0xdb3e7, 0x16357):
            self.vm.hook_add(self.u.UC_HOOK_CODE, trace, begin=WORLD + site, end=WORLD + site)
        return checks

    def probe_approach(self, checks, candidate, no_route):
        # Test one candidate synchronously when HE registers its ship
        # callback (db445). Keep the original +250 context and d38d0
        # ship test. The planner need not search or allocate a route.
        planner = STOP + 0x18000
        self.put(planner, "Q", planner)
        self.stub(WORLD + 0xd8de0, lambda *_: planner)
        self.stub(WORLD + 0xd92a0, lambda *_: -2 if no_route else 3)
        self.put(planner + 0x100, "Q", WORLD + 0xd38d0)

        def coordinate(axis):
            def read(_, node):
                self.assertEqual(node, WORLD + 0xd38d0)
                bits, = struct.unpack("<I", struct.pack("<f", candidate[axis]))
                self.vm.reg_write(self.x.UC_X86_REG_XMM0, bits)
            return read

        for slot, method in ((0x138, coordinate(0)), (0x140, coordinate(1)),
                             (0x128, lambda *_: 1), (0x168, lambda *_: checks.append("accept")),
                             (0xf0, lambda *_: 0)):
            self.put(planner + slot, "Q", planner + 0x200 + slot)
            self.stub(planner + 0x200 + slot, method)

    def manual_attack(self, **kwargs):
        checks = self.prepare_engagement(**kwargs)
        return self.ordered_step(checks)

    def ordered_step(self, checks, ship=SHIP):
        # HE puts the actor at rbp-49h, path at rbp+7 and aim at path+0xc.
        self.run_code(0x1b956, WORLD + 0x1b9cd, registers={
            "RBX": 0x1000000, "RSI": ship, "RBP": INDEX + 0x49, "R14": 0})
        return checks, self.get(ship + 0x48, "I"), self.get(SHOT + 0xf0, "Q")

    def auto_attack(self, *, rejected=False, **kwargs):
        checks = self.prepare_engagement(job=0, **kwargs)
        # Start with HE's resolved candidate in RSI and its index in the
        # automatic target list. Stop at rejection or the end of firing.
        frame = INDEX + 0x100
        self.put(frame + 0x1c68, "I", 1)
        self.run_code(0x1b0d4, WORLD + (0x1b10b if rejected else 0x1b681),
                      registers={"RDI": SHIP, "RSI": TARGET, "RBP": frame})
        if rejected:
            self.assertEqual(self.vm.reg_read(self.x.UC_X86_REG_EAX), 0)
        return checks, self.get(SHIP + 0x48, "I"), self.get(SHOT + 0xf0, "Q")

    def test_automatic_fire_retries_without_bypassing_reload(self):
        self.assertEqual(self.auto_attack(stock=True, rejected=True), ([3], 0, 0))
        self.assertEqual(self.auto_attack(), ([3, 1], 4, TARGET))
        self.assertEqual(self.get(SHIP + 0xc6, "H"), 2400)
        self.assertEqual(self.auto_attack(deadline=1660), ([3, 1], 0, 0))
        self.assertEqual(self.auto_attack(speed=0), ([3], 3, 0))
        self.assertEqual(self.auto_attack(relation=0, rejected=True), ([3], 0, 0))
        self.assertEqual(self.auto_attack(distance=16, rejected=True), ([3, 1], 0, 0))

    def test_pursuit_retries_range_and_fires_without_turning(self):
        self.assertEqual(self.manual_attack(stock=True), ([3, "move"], 0, 0))
        self.assertGreater(self.get(INDEX + 0x5c, "f"), 115)
        self.assertEqual(self.manual_attack(), ([3, 1], 4, TARGET))
        self.assertEqual(self.get(INDEX + 0x5c, "f"), 105)
        self.assertEqual(self.get(SHIP + 0xc6, "H"), 2400)
        self.assertEqual(self.get(SHIP + 0xc8, "B"), 8)
        # The same ship and aim cannot skip another turn outside this order.
        self.run_code(self.exports["navy_bearing"] - WORLD, args=(SHIP, INDEX + 0x5c, 1))
        self.assertNotEqual(self.vm.reg_read(self.x.UC_X86_REG_EAX), 0)
        self.assertEqual(self.manual_attack(deadline=1660), ([3, 1], 4, 0))
        self.assertEqual(self.get(SHIP + 0xc6, "H"), 1660)

    def test_repeated_firing_decisions_during_one_pursuit(self):
        checks = self.prepare_engagement(distance=3, speed=.036)
        # Keep the ship and its reload clock across calls. Supply successive
        # separations, a completed action and a fresh projectile slot.
        for tick, distance, next_ready, target in (
                (1500, 3, 2400, TARGET), (1750, 4, 2400, 0),
                (2400, 5, 3300, TARGET), (2700, 6, 3300, 0),
                (3300, 7, 4200, TARGET), (4200, 16, 4200, 0)):
            with self.subTest(tick=tick, distance=distance):
                checks.clear()
                self.put(MAP + 0x1fc, "I", tick)
                self.put(SHIP + 0x48, "I", 0)
                self.put(TARGET + 0x28, "f", 100 + distance)
                self.put(SHOT + 0xf0, "Q", 0)
                result = self.ordered_step(checks)
                if distance < 16:
                    self.assertEqual(result, ([3, 1], 4, target))
                else:
                    self.assertEqual(result, ([3, 1, "move"], 0, target))
                self.assertEqual(self.get(SHIP + 0xc6, "H"), next_ready)

    def test_pursuit_preserves_successful_lead_and_failed_approach_point(self):
        self.assertEqual(self.manual_attack(stock=True, speed=-.048), ([3], 3, 0))
        lead = self.get(INDEX + 0x5c, "f")
        self.assertEqual(self.manual_attack(speed=-.048), ([3], 4, TARGET))
        self.assertEqual(self.get(INDEX + 0x5c, "f"), lead)
        self.assertEqual(self.manual_attack(stock=True, distance=16), ([3, "move"], 0, 0))
        approach = self.get(INDEX + 0x5c, "f")
        self.assertEqual(self.manual_attack(distance=16), ([3, 1, "move"], 0, 0))
        self.assertEqual(self.get(INDEX + 0x5c, "f"), approach)

    def test_pursuit_requires_an_armed_order_and_live_hostile_sailing_target(self):
        for case in (dict(relation=0), dict(job=11), dict(guns=0), dict(target_id=4),
                     dict(flags=0x201), dict(single=False)):
            with self.subTest(case=case):
                self.assertEqual(self.manual_attack(**case), ([3, "move"], 0, 0))
        # Stock may accept the aim, but ordinary turning must still occur.
        for case in (dict(speed=0), dict(flags=0), dict(speed=-.048, relation=0)):
            with self.subTest(case=case):
                self.assertEqual(self.manual_attack(**case), ([3], 3, 0))
        self.assertEqual(self.manual_attack(flags=2), ([], 0, 0))
        self.assertEqual(self.vm.reg_read(self.x.UC_X86_REG_EAX), 3)

    def test_receding_ship_approach_candidates_and_scope(self):
        # The merchant is at (116, 100). A seven-tile gap would normally
        # stop the search, even though the merchant is still moving.
        original = [3, "move", 0, "accept"]
        tested = [3, 1, "move", 0]
        for case in (dict(stock=True), dict(single=False), dict(speed=0),
                     dict(job=11), dict(relation=0)):
            with self.subTest(case=case):
                result = self.manual_attack(distance=16, candidate=(109, 100), **case)
                self.assertEqual(result, (original, 0, 0))
        self.assertEqual(self.manual_attack(distance=16, speed=-.036, candidate=(109, 100)),
                         (tested + ["accept"], 0, 0))
        for x, z, accepted in ((109, 100, False), (111.49, 100, False), (111.5, 100, True),
                               (112, 104, False), (113, 103, False)):
            with self.subTest(x=x, z=z):
                checks, action, victim = self.manual_attack(distance=16, candidate=(x, z))
                self.assertEqual(checks, tested + (["accept"] if accepted else []))
                self.assertEqual((action, victim), (0, 0))
        # After the order returns, a fresh path check has the full HE range.
        self.put(AIM, "fff", 109, 1, 100)
        self.put(STACK + 0x28, "QQQ", OWNER, 0, AIM + 0x40)
        self.run_code(self.exports["navy_approach"] - WORLD, args=(MAP, TARGET, AIM, FIG))
        self.assertNotEqual(self.vm.reg_read(self.x.UC_X86_REG_EAX), 0)

    def test_receding_ship_prefers_parallel_approach_when_already_near_track(self):
        # All of these tiles are inside 4.5 tiles of the target. For a
        # pursuer starting at (100, 100), keep the current lateral offset
        # when within three tiles of the track. The drift allowance is
        # sqrt(.18) tiles, independent of heading and target speed.
        cases = (
            ((116, 102), (.036, 0), (113, 100), True),
            ((116, 102), (.036, 0), (113, 101), False),
            ((116, 102), (.048, 0), (113, 100.42), True),
            ((116, 102), (.048, 0), (113, 100.43), False),
            ((116, 102), (.022, 0), (113, 99.57), False),
            ((116, 103), (.03125, 0), (113, 101), False),
            ((116, 103.01), (.03125, 0), (113, 101), True),
            ((98, 116), (0, .036), (100, 113), True),
            ((98, 116), (0, .036), (99, 113), False),
            ((112, 112), (.025, .025), (109, 109), True),
            ((112, 112), (.025, .025), (109, 110), False),
        )
        for (x, z), (vx, vz), candidate, accepted in cases:
            with self.subTest(target=(x, z), velocity=(vx, vz), candidate=candidate):
                checks = self.prepare_engagement(candidate=candidate)
                self.put(TARGET + 0x28, "ffffff", x, 1, z, vx, 0, vz)
                expected = [3, 1, "move", 0] + (["accept"] if accepted else [])
                self.assertEqual(self.ordered_step(checks), (expected, 0, 0))

    def squadron(self, positions, *, reverse=False, **kwargs):
        # A registered fleet of armed ships without captains. Each actual
        # attack order sees the same target, resident slots and owner list.
        cell = [112, 100]
        checks = self.prepare_engagement(distance=16, candidate=cell, **kwargs)
        table, nodes = STOP + 0x19000, STOP + 0x19400
        self.put(MAP + 0x210, "Q", table)
        self.put(table, "5Q", WORLD + 0xfdbc0, OWNER, 0, 0, ENEMY)
        ships = [SHIP] + [STOP + 0x1a000 + i*0x500 for i in range(len(positions)-1)]
        for i, (ship, (x, z)) in enumerate(zip(ships, positions)):
            self.vm.mem_write(ship, bytes(self.vm.mem_read(SHIP, 0x300)))
            self.put(ship + 8, "I", 2+i)
            self.put(ship + 0x28, "fff", x, 1, z)
            self.put(LIST + 0x258 + 32*i, "Q", ship)
        self.put(LIST + 0x20, "Q", LIST + 0x240 + 32*len(ships))
        tail = nodes + (len(ships)-1)*24
        self.put(OWNER + 0x2e8, "QQ", nodes, tail)
        for i, ship in enumerate(reversed(ships) if reverse else ships):
            node = nodes + 24*i
            self.put(node, "3Q", node-24 if i else 0, node+24 if node != tail else 0, ship)

        def accepts(ship, x, z):
            cell[:] = x, z
            checks.clear()
            self.ordered_step(checks, ship)
            self.assertEqual(checks[:4], [3, 1, "move", 0])
            return "accept" in checks
        return ships, accepts, checks

    def test_fleet_in_column_leader_keeps_course_wings_split_and_fire(self):
        for reverse in (False, True):
            ships, accepts, checks = self.squadron([(100, 100), (104, 100), (96, 100)], reverse=reverse)
            for i, ship in enumerate(ships):
                choices = [z for z in range(96, 105) if accepts(ship, 112, z)]
                self.assertEqual(choices, [[103], [100], [97]][i])
            # Everyone is in range now. Even an off-lane shot should
            # launch immediately, with one unmodified reload per ship.
            for i, ship in enumerate(ships):
                self.put(ship+0x28, "fff", 111, 1, 98+i*2)
            for ship in ships:
                checks.clear()
                self.put(SHOT+0xf0, "Q", 0)
                self.assertEqual(self.ordered_step(checks, ship), ([3, 1], 4, TARGET))
                self.assertEqual(self.get(ship+0xc6, "H"), 2400)

    def test_fleet_wings_follow_target_heading_and_keep_their_side(self):
        ships, accepts, _ = self.squadron([(102, 98), (100, 100), (98, 102)])
        self.put(TARGET + 0x28, "6f", 112, 1, 112, .025, 0, .025)
        for i, ship in enumerate(ships):
            self.assertEqual([j for j in range(-3, 4) if accepts(ship, 110-j, 110+j)], [i*2-2])
        self.put(TARGET + 0x28, "6f", 100, 1, 116, 0, 0, .036)
        for i, ship in enumerate(ships):
            self.assertEqual([x for x in (97, 100, 103) if accepts(ship, x, 112)], [103-i*3])

    def test_larger_squadrons_spread_and_stagger_inside_native_range(self):
        for size, slots in ((2, [-2, 2]), (4, [-5, -2, 2, 5]), (5, [-6, -3, 0, 3, 6]),
                            (6, [-6, -3, 0, 0, 3, 6]), (8, [-6, -3, -3, 0, 0, 3, 3, 6])):
            ships, accepts, _ = self.squadron([(100, 100+i-size//2) for i in range(size)])
            for i, ship in enumerate(ships):
                rear = i > 0 and slots[i] == slots[i-1]
                with self.subTest(size=size, slot=i):
                    self.assertTrue(accepts(ship, 110 if rear else 113, 100+slots[i]))
                    self.assertFalse(accepts(ship, 113 if rear else 110, 100+slots[i]))
                    self.assertFalse(accepts(ship, 113, 101))

    def test_fleet_lane_fallback_and_reassignment(self):
        ships, accepts, checks = self.squadron([(100, 100), (102, 100), (96, 100)], no_route=True)
        self.assertTrue(accepts(SHIP, 112, 100))
        self.assertEqual(checks, [3, 1, "move", 0]*2 + ["accept"])
        self.assertTrue(accepts(SHIP, 112, 103))
        self.assertEqual(checks, [3, 1, "move", 0, "accept"])
        # One ship changes target. The remaining two choose new lanes.
        self.put(ships[2]+0x280, "I", 3)
        self.assertTrue(accepts(SHIP, 112, 102))
        self.assertEqual(checks.count("move"), 1)
        # A broken roster or a single attacker keeps the old solo logic.
        tail = self.get(OWNER+0x2f0, "Q")
        for at, fmt, value in ((tail, "Q", 0), (tail+8, "Q", tail), (OWNER+0x2f0, "Q", 0),
                               (ships[1]+0x279, "B", 0), (ships[1]+0xce, "B", 0),
                               (ships[1]+0x54, "H", 2), (ships[1]+0x270, "Q", ENEMY),
                               (ships[1]+0x28, "f", 20), (ships[1]+0x28, "f", 120)):
            old = self.get(at, fmt)
            self.put(at, fmt, value)
            self.assertTrue(accepts(SHIP, 112, 100))
            self.assertEqual(checks.count("move"), 1)
            self.put(at, fmt, old)

    def test_receding_ship_no_route_retries_only_restricted_searches_once(self):
        checked = [3, 1, "move", 0]
        for candidate, expected in (((109, 100), checked * 2 + ["accept"]),  # too far
                                    ((113, 101), checked * 2 + ["accept"]),  # off track
                                    ((105, 100), checked),                   # out of HE range
                                    ((113, 100), checked + ["accept"])):     # on track
            with self.subTest(candidate=candidate):
                result = self.manual_attack(distance=16, candidate=candidate, no_route=True)
                self.assertEqual(result, (expected, 0, 0))

    def test_receding_ship_wait_and_gun_deadlines_across_warships(self):
        # Navy Chase has a 7-by-2 opening offset. Replay the three gun
        # counts, HE reload values and captain reload skills in that save.
        for hull, guns, seconds, skills, ready in ((1504, 6, 7.5, 1, 2687),
                                                   (1506, 8, 7.2, 1, 2355),
                                                   (1501, 10, 7.1, 3, 2139)):
            with self.subTest(hull=hull):
                checks = self.prepare_engagement(distance=7, speed=.036, guns=guns)
                self.put(FIG + 8, "I", hull)
                self.put(FIG + 0x38, "f", seconds)
                self.put(TARGET + 0x30, "f", 102)
                self.skills[SHIP] = skills
                self.assertEqual(self.ordered_step(checks), ([3, 1], 4, TARGET))
                self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), .2)
                self.assertEqual(self.get(SHIP + 0xc6, "H"), ready)
                # The ship can reconsider its course after 100 ticks, but
                # the guns cannot fire again before the original deadline.
                self.put(MAP + 0x1fc, "I", 1600)
                self.put(TARGET + 0x28, "f", 107.72)
                self.put(SHIP + 0x48, "I", 0)
                self.put(SHOT + 0xf0, "Q", 0)
                checks.clear()
                self.assertEqual(self.ordered_step(checks), ([3, 1], 4, 0))
                self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), .2)
                self.assertEqual(self.get(SHIP + 0xc6, "H"), ready)

    def parked_hunter(self):
        checks = self.prepare_engagement(distance=8, speed=0, flags=0, guns=3)
        table = STOP + 0x11000
        self.put(MAP + 0x210, "Q", table)
        self.put(table, "5Q", WORLD + 0xfdbc0, OWNER, 0, 0, ENEMY)
        self.put(SHIP + 0x278, "B", 10)
        self.put(SHIP + 0x56, "H", 1500)
        # Native wait after the opening shot with Ines's three guns.
        delay, = struct.unpack("<I", struct.pack("<f", 4.26))
        self.run_code(0x13c60, args=(SHIP, 0, 1), registers={"XMM1": delay})
        return checks

    def test_departure_during_reload_restarts_pursuit_but_keeps_gun_clock(self):
        checks = self.parked_hunter()
        ready = self.get(SHIP + 0xc6, "H")
        self.assertEqual(ready, 3630)
        self.run_code(0x1c5d0, args=(SHIP, 1550))
        self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), 4.16, places=5)
        self.put(TARGET + 0x54, "H", 1)
        self.put(TARGET + 0x34, "f", .036)
        self.run_code(0x1c5d0, args=(SHIP, 1600))
        self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), .1, places=5)
        self.assertEqual(self.get(SHIP + 0xc6, "H"), ready)
        for tick, target in ((ready-1, 0), (ready, TARGET)):
            self.put(MAP + 0x1fc, "I", tick)
            self.put(SHIP + 0x48, "I", 0)
            checks.clear()
            self.assertEqual(self.ordered_step(checks), ([3, 1], 4, target))

    def test_leave_unrelated_waits_and_close_or_invalid_targets_alone(self):
        for addr, fmt, value in (
                (SHIP+0x278, "B", 0), (SHIP+0x279, "B", 0), (SHIP+0x98, "Q", LIST),
                (SHIP+0xce, "B", 0), (SHIP+0x48, "I", 3), (SHIP+0x280, "I", 77),
                (TARGET+0x54, "H", 0x201), (TARGET+0x54, "H", 3), (TARGET+8, "I", 42),
                (TARGET+0xc0, "H", 0), (TARGET+0x34, "f", -.036), (TARGET+0x28, "f", 104),
                (RELATION, "B", 0), (MAP+0x210, "Q", 0), (None, None, False)):
            with self.subTest(addr=addr, value=value):
                self.parked_hunter()
                self.put(TARGET+0x54, "H", 1)
                self.put(TARGET+0x34, "f", .036)
                if addr is None:
                    self.single = value
                else:
                    self.put(addr, fmt, value)
                self.run_code(0x1c5d0, args=(SHIP, 1550))
                self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), 4.16, places=5)

    def test_shorter_wait_only_for_manual_retreat_beyond_close_range(self):
        for case, wait in ((dict(distance=5), .2), (dict(distance=4.99), 1.8),
                           (dict(speed=-.048), 1.8), (dict(deadline=1550), .1)):
            with self.subTest(case=case):
                self.manual_attack(**case)
                self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), wait, places=5)
        self.assertEqual(self.auto_attack(), ([3, 1], 4, TARGET))
        self.assertAlmostEqual(self.get(SHIP + 0x40, "f"), 1.8, places=5)

    def approaching_ship(self, distance=9, speed=.048):
        self.prepare_shot((100, 100), (100+distance, 100), (-speed, 0))
        # Reproduce the original five-pass exhaustion and its fallback.
        self.put(AIM, "fff", 100+distance, 1, 100)
        self.put(STACK - 8 + 0x20, "fff", 100, 1, 100)
        self.put(STACK + 0x100 + 0x77, "I", 3)
        self.run_code(0xd58b2, WORLD + 0xd5a8d, registers={
            "RBP": STACK + 0x100, "R13": BALL, "R14": TARGET, "R15": 0, "RBX": AIM})
        self.assertAlmostEqual(self.get(AIM, "f"), 100+distance-speed*100, places=4)

    def test_launch_correction_and_preserved_aim(self):
        self.approaching_ship()
        self.skills[SHIP] = 32
        for single, flags, aim, expected in (
                (False, 1, 104.2, 104.2), (True, 0, 104.2, 104.2),
                (True, 1, 103.37, 103.37), (True, 1, 104.2, 100 + (9 - 490*.0096)*.019/.0286)):
            self.single = single
            self.put(TARGET + 0x54, "H", flags)
            self.put(AIM, "f", aim)
            self.put(SHOT + 0xf8, "I", 300)
            self.run_code(0x16351, WORLD + 0x16357, args=(SHOT, 2, INDEX, AIM))
            self.assertAlmostEqual(self.get(SHOT + 8, "f"), expected, places=4)
            self.assertEqual(self.get(SHOT + 0xf0, "Q"), TARGET)
            self.assertEqual(self.get(SHOT + 0xf8, "I"), 345 if single else 300)
            self.assertAlmostEqual(self.get(SHOT + 0x98, "f"), 1.9)

    def test_close_fallback_and_shot_specific_windup(self):
        self.approaching_ship(distance=6.7)
        # 100 clocks of flight. With a 400-clock activation delay and
        # 90 clocks of scheduling uncertainty the predicted gap is .864.
        original = self.get(AIM, "f")
        for wait, expected in ((4, original), (0, original),
                               (5, 100 + (6.7 - 590*.0096)*.019/.0286)):
            self.put(SHOT + 0xe4, "f", wait)
            self.run_code(0x16351, WORLD + 0x16357, args=(SHOT, 2, INDEX, AIM))
            self.assertAlmostEqual(self.get(SHOT + 8, "f"), expected, places=4)

    def test_native_figure_loader_and_muzzle_setup(self):
        source = ROOT / ".local/game-copies/World Settings/FigurenHeader.dat"
        if not source.is_file():
            self.skipTest("Requires the local HE figure header.")
        data = source.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), HEADER)
        sp = STACK - 8
        x = self.x
        # Both pirate records use the same SHIP type as the player
        # merchant. Resolve the name with HE's type table, then verify
        # that the entity factory calls the player-ship constructor.
        self.put(STACK, "Q", STOP)
        self.vm.reg_write(x.UC_X86_REG_RSP, STACK)
        self.vm.reg_write(x.UC_X86_REG_RDX, 0x71)
        self.vm.emu_start(GAME + 0x197d1, STOP, count=20)
        name = bytes(self.vm.mem_read(self.vm.reg_read(x.UC_X86_REG_RAX), 5))
        self.assertEqual(name, b"SHIP\0")
        for number in (1505, 1507, 1508):
            p = data.index(struct.pack("<II", 0, number) + b"VERSION2")
            type_pos = data.index(b"BEWOHNTYPE", p, p + 512) + 16
            self.assertEqual(data[type_pos:type_pos + 5], name)
            self.put(FIG + 8, "II", number, 0x71)
            self.run_code(0xc3410, WORLD + 0xc346f, args=(LIST, FIG))
            self.assertEqual(self.host.read(0xc3480, 5), bytes.fromhex("e8dbabf5ff"))
        # Replay the HE HEAD and LOGIC field assignments immediately
        # following the two stock ReadFile calls. The input is unmodified.
        for actor, number in ((FIG, 1505), (BALL, 1539)):
            marker = b"ENTRY" + bytes(7)
            pos = data.index(struct.pack("<II", 0, number) + b"VERSION2") - 16
            self.assertEqual(data[pos:pos + 12], marker)
            entry = data[pos+24:pos+16 + struct.unpack_from("<I", data, pos + 12)[0]]
            self.put(actor, "QII", GAME + 0x21038, number, 0x71 if actor == FIG else 0)
            for label, offset, start, end in ((b"HEAD", 0x40, 0x14d3b, 0x14d7a),
                                              (b"LOGIC", 0x60, 0x14f9e, 0x15140)):
                p = entry.index(label.ljust(12, b"\0")) + 16
                size = struct.unpack_from("<I", entry, p - 4)[0]
                self.vm.mem_write(sp + offset, entry[p:p+size])
                self.vm.reg_write(x.UC_X86_REG_RSP, sp)
                self.vm.reg_write(x.UC_X86_REG_RBP, sp + 0x100)
                self.vm.reg_write(x.UC_X86_REG_RSI, actor)
                self.vm.emu_start(GAME + start, GAME + end, count=200)
                self.assertEqual(self.vm.reg_read(x.UC_X86_REG_RIP), GAME + end)
        self.assertEqual(self.get(FIG + 0x18, "f"), 8)
        self.assertEqual(self.get(FIG + 0x3c, "f"), 4)
        self.assertEqual(self.get(BALL + 0x18, "f"), .875)
        self.assertAlmostEqual(self.get(BALL + 0x14, "f"), .019)
        self.assertEqual(self.get(BALL + 0x3c, "f"), 1)

        # Begin before allocation. Only supply the free entity slot and
        # empty shot allocation, omitting registration in the spatial list.
        self.vm.mem_write(SHOT + 8, bytes(0x108))
        self.put(MAP + 0x208, "Q", LIST)
        self.put(LIST, "Q", LIST + 0x100)
        self.put(LIST + 0x18, "QQ", LIST + 0x200, LIST + 0x260)
        self.put(LIST + 0x48, "Q", MAP)
        self.put(LIST + 0x100, "Q", WORLD + 0xc0010)
        self.put(LIST + 0x1c0, "Q", STOP + 0x200)
        self.put(LIST + 0x170, "IIQ", 32, 32, STOP + 0x18000)
        self.stub(WORLD + 0xbf7a0, lambda *_: 2)
        self.stub(STOP + 0x200, lambda *_: SHOT)
        self.stub(WORLD + 0xbfb20, lambda *_: 0)
        self.put(sp + 0x40, "fff", 103, 1, 202)
        self.run_code(0x16225, WORLD + 0x16351, registers={
            "RBP": sp + 0x200, "RDI": SHIP, "RDX": MAP, "RBX": BALL, "R12": INDEX})
        self.assertEqual(self.get(SHOT + 0x14, "f"), 103)
        self.assertEqual(self.get(SHOT + 0x1c, "f"), 202)
        self.assertEqual(self.get(SHOT + 0xe4, "f"), 4)
        self.assertEqual(self.get(SHOT + 0xf8, "I"), 300)
        self.assertEqual(self.get(SHOT + 0x108, "Q"), SHIP)
        self.assertEqual(self.get(SHOT + 0x50, "Q"), BALL)
        self.assertEqual(self.get(SHOT + 0x48, "Q"), MAP)

    def test_accuracy_thresholds_and_moving_target(self):
        # Select one clock value per possible draw, so every point of the
        # 0..99 interval is checked even when speed or the arc changes.
        def clock(serial, wanted):
            for tick in range(1500, 10000):
                x = (0x9e3779b9 * serial + tick) & 0xffffffff
                x = ((x ^ (x >> 16)) * 0x7feb352d) & 0xffffffff
                x = ((x ^ (x >> 15)) * 0x846ca68b) & 0xffffffff
                if ((x ^ (x >> 16)) * 100) >> 32 == wanted:
                    return tick
            self.fail("No suitable simulation tick")

        self.prepare_shot((100, 100), (105, 100), (.048, 0))
        serial = 0
        for skills, chance in ((0, 70), (1 << 39, 80), (3 << 39, 90)):
            hits = 0
            for roll in range(100):
                serial += 1
                self.skills[SHIP] = skills
                self.put(MAP + 0x1fc, "I", clock(serial, roll))
                self.put(TARGET + 0xc0, "H", 9000)
                self.put(TARGET + 0x28, "fff", 105, 1, 100)
                self.put(AIM, "fff", 105, 1, 100)
                self.run_code(0x16351, WORLD + 0x16357, args=(SHOT, 2, INDEX, AIM))
                self.assertEqual(self.get(TARGET + 0xc0, "H"), 9000)
                # The skill tier is locked in at launch. A sharp turn takes
                # the target well outside the original radius before impact.
                self.skills[SHIP] = 0
                self.put(TARGET + 0x28, "fff", 105, 1, 104)
                self.put(ENEMY + 0x1c6, "B", 96)
                self.resolve()
                loss = 9000 - self.get(TARGET + 0xc0, "H")
                self.assertEqual(loss, 225 if roll < chance else 0)
                if loss:
                    self.assertEqual(self.get(SHOT + 0x34, "f"), 104)
                    hits += 1
                self.resolve()  # A consumed round cannot award a second hit.
                self.assertEqual(9000 - self.get(TARGET + 0xc0, "H"), loss)
            self.assertEqual(hits, chance)
        self.assertEqual(self.xp, [(SHIP, 5)] * 240)

    def resolve(self):
        self.run_code(0x10fab, WORLD + 0x10fb4, registers={
            "RSI": SHOT, "RCX": BALL, "RDX": 0x4bd, "R8": STACK + 0x170})

    def test_disappearing_and_reused_targets(self):
        for case in ("sinking", "missing", "replaced", "changed owner", "recycled",
                     "other world", "missing figure", "recycled shot"):
            with self.subTest(case=case):
                self.reset_world()
                self.prepare_shot((100, 100), (105, 100), (0, 0))
                self.put(AIM, "fff", 105, 1, 100)
                self.run_code(0x16351, WORLD + 0x16357, args=(SHOT, 2, INDEX, AIM))
                if case == "sinking":
                    self.put(TARGET + 0x54, "H", 2)
                elif case == "missing":
                    self.put(LIST + 0x238, "Q", 0)
                elif case == "replaced":
                    self.put(LIST + 0x238, "Q", 0xdeadbeef)
                elif case == "changed owner":
                    self.put(TARGET + 0x270, "Q", OWNER)
                elif case == "recycled":
                    self.run_code(self.exports["release_hull"] - WORLD, args=(TARGET,))
                elif case == "other world":
                    self.put(TARGET + 0x20, "Q", 0)
                elif case == "missing figure":
                    self.put(TARGET + 0x10, "Q", 0)
                elif case == "recycled shot":
                    self.put(SHOT + 0xfc, "I", 2)
                self.resolve()
                self.assertEqual(self.get(TARGET + 0xc0, "H"), 9000)
                self.assertEqual(self.xp, [])

    def test_ai_fire_and_a_miss_that_would_have_connected(self):
        # Both AIs and humans use the same draw. Force the ship to sail to
        # the miss coordinates before it lands. Native splash must not
        # turn it back into a hit. Repeat with a successful draw.
        for tick, loss in ((1501, 0), (1500, 300)):
            self.reset_world()
            self.prepare_shot((100, 100), (105, 100), (0, 0))
            self.put(OWNER + 8, "I", 1)
            self.put(AIM, "fff", 105, 1, 100)
            self.put(MAP + 0x1fc, "I", tick)
            self.run_code(0x16351, WORLD + 0x16357, args=(SHOT, 2, INDEX, AIM))
            self.put(TARGET + 0x28, "fff", self.get(SHOT + 8, "f"), 1,
                     self.get(SHOT + 0x10, "f"))
            self.put(SHOT + 0x6b, "B", 1)
            self.put(SHOT + 0xe4, "f", 0.)
            self.vm.reg_write(self.x.UC_X86_REG_GS_BASE, STOP)
            self.put(LIST + 0x108, "Q", STOP + 0x200)
            self.stub(STOP + 0x200, lambda *_: 0)
            self.run_code(0x10e90, args=(SHOT, tick + 500))
            self.assertEqual(self.get(SHOT + 0x6b, "B"), 2)
            self.assertEqual(9000 - self.get(TARGET + 0xc0, "H"), loss)

    def test_real_flight_and_splash_against_straight_sailing(self):
        # A 10-unit interval alone masks the extra impact update. Replay
        # ordinary slower cadences, two merchant speeds and several ranges.
        # Each reset repeats draw 32, a hit at every accuracy tier.
        hits = [0, 0]
        for distance in (7, 8, 9):
            for speed in (.042, .048):
                for interval in (10, 40, 45, 50, 55, 60):
                    with self.subTest(distance=distance, speed=speed, interval=interval):
                        for i in (0,1):
                            self.reset_world(stock=(i == 0))
                            self.approaching_ship(distance, speed)
                            damage = self.check_flight(speed, interval)
                            hits[i] += damage > 0
                            if i:
                                self.assertGreater(damage, 0)
                                self.assertEqual(self.xp, [(SHIP,5)])
                            else:
                                self.assertFalse(self.xp)
        self.assertEqual(hits, [4,36])

    def test_round_robin_entity_budget(self):
        # c43c4 processes elapsed * slot_count / 50, clamped to [1,count].
        # Use 100 empty slots to measure progress without calling any actor.
        slots = STOP + 0x10000
        self.put(LIST + 0x18, "QQ", slots, slots + 100*32)
        for elapsed, expected in ((0, 1), (3, 6), (49, 98), (50, 100), (55, 100)):
            self.put(LIST + 0x30, "II", 1500, 0)
            self.run_code(0xc43c4, WORLD + 0xc447f, registers={
                "RSI": LIST, "R12": 1500 + elapsed, "R15": 1})
            self.assertEqual(self.vm.reg_read(self.x.UC_X86_REG_RCX), expected)

    def test_observed_launches_with_staggered_updates(self):
        # Muzzle X/Z, target X and original aim X observed on three reloads
        # of the straight-pass trial. Replay both launch implementations with
        # ship and projectile visits in sync, then vary the phase of each.
        samples = (
            (500.63000, 372.70001, 493.40082, 498.20081),
            (500.63000, 371.52499, 493.42963, 498.22961),
            (500.62500, 372.12500, 493.42004, 498.22003),
        )
        regular = [(step, 0, step) for step in range(1, 61)]
        staggered = [(step, lag, first) for step in range(45, 56)
                     for lag in (0, step//2, step-1) for first in (1, step//2, step)
                     if lag or first != step]
        # With the same successful draw even the last staggered approach
        # must land, regardless of the ship's location at splash time.
        for schedules, expected in ((regular, [85, 180]), (staggered, [21, 264])):
            hits = [0, 0]
            for mx, mz, x, aim in samples:
                for step, lag, first in schedules:
                    with self.subTest(x=x, step=step, lag=lag, first=first):
                        for i in (0, 1):
                            self.reset_world(stock=(i == 0))
                            self.prepare_shot((mx, mz), (x, 371.5), (.048, 0))
                            self.put(AIM, "fff", aim, 1, 371.5)
                            self.put(FIG + 8, "I", 1501)
                            self.put(FIG + 0x18, "f", 7.1)
                            merchant = STOP + 0x14000
                            self.put(merchant, "QII", GAME + 0x21038, 1503, 0x71)
                            self.put(merchant + 0xf2, "HH", 12000, 300)
                            self.put(TARGET + 0x10, "Q", merchant)
                            self.put(TARGET + 0xc0, "H", 12000)
                            damage = self.check_flight(.048, step, lag, first)
                            hits[i] += damage > 0
                            if not i:
                                stock_damage = damage
                            else:
                                if stock_damage:
                                    self.assertGreater(damage, 0)
                                self.assertEqual(self.xp, [(SHIP, 5)] if damage else [])
            self.assertEqual(hits, expected)

    def check_flight(self, speed, interval, lag=0, first=None):
        # A single spatial cell contains the ship. Use HE's actual radius
        # query (c1680), falloff, movement and projectile updates. Stub
        # removal because the fixture owns the shot allocation.
        cell = STOP + 0x18000
        self.put(LIST + 0x108, "Q", STOP + 0x200)
        self.stub(STOP + 0x200, lambda *_: 0)
        self.put(LIST + 0x128, "Q", WORLD + 0xc1680)
        self.put(LIST + 0x3c, "II", 512, 512)
        column = int(self.get(AIM, "f")) // 16
        row = int(self.get(AIM + 8, "f")) // 16
        self.put(LIST + 0x170, "IIQ", 32, 32, cell - 80 * (column + row * 32))
        self.put(cell + 0x10, "Q", WORLD + 0xfce88)
        self.put(cell + 0x38, "Q", cell + 0x100)
        self.put(cell + 0x118, "Q", TARGET)
        self.vm.reg_write(self.x.UC_X86_REG_GS_BASE, STOP)
        self.put(SHOT + 0x64, "HH", 0, 1500)
        hp = self.get(TARGET + 0xc0, "H")
        # Queue a straight course. Exercise 1c5d0 carrying leftover movement
        # into each subsequent tile via 17520. No obstacles or new orders.
        node = LIST + 0x300
        vx = self.get(TARGET + 0x34, "f")
        heading = 8 if vx > 0 else 0
        self.put(TARGET + 0x40, "ff", 1 - (self.get(TARGET + 0x28, "f") - .5) % 1, speed)
        self.put(TARGET + 0x4c, "ff", 1, 1)
        self.put(TARGET + 0x98, "Q", node)
        self.put(TARGET + 0xc8, "B", heading)
        self.put(node + 0x10, "fffffI", vx, 0, 0, 15, speed, 8)
        self.stub(WORLD + 0x1b6d0, lambda *_: 0)
        self.stub(WORLD + 0x6ae0, lambda *_: heading)
        self.put(TARGET + 0x56, "H", 1500 - lag)
        self.run_code(0x16351, WORLD + 0x16357, args=(SHOT, 2, INDEX, AIM),
                      registers={"RAX":self.get(SHOT, "Q")})
        next_move = 1500 + interval - lag
        for time in range(1500 + (first or interval), 2600, interval):
            while next_move <= time:
                self.put(MAP + 0x1fc, "I", next_move)
                self.run_code(0x1c5d0, args=(TARGET, next_move))
                next_move += interval
            self.put(MAP + 0x1fc, "I", time)
            self.run_code(0x10e90, args=(SHOT, time))
            if self.get(SHOT + 0x6b, "B") == 2:
                break
        self.assertEqual(self.get(SHOT + 0x6b, "B"), 2)
        self.assertLess(self.get(node + 0x1c, "f"), 15)
        return hp - self.get(TARGET + 0xc0, "H")


if __name__ == "__main__":
    unittest.main()
