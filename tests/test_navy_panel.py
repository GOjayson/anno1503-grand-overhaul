"""Exercise the compiled Captain tab and native HE mouse handling in isolation.

The eight existing ship pages are blank substitutes. Graphics, text resources
and most world services are doubles. Controller tests run the full Navy DLL.
The Watch case also runs HE's diplomacy lookup and player ID method.
No game process or user saves are opened.
"""
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".local/toolchain/world-options-validation")]
from anno1503_overhaul.world_runtime_build import STOCK_SHA256
from anno1503_overhaul.navy_native import transform

VIEW, NAVY = 0x310000000, 0x320000000
STOP, STACK = 0x40000000, 0x4000eff8
PANEL, FACTORY, SHEET, FONT, FRAME, PLAYER, SHIP, LAYOUT = [
    STOP + 0x10000 + i * 0x1000 for i in range(8)
]
# Native control order. Screen position and persistent skill ID are distinct.
CATEGORY, ARROW, PAINT, BADGE, BAR, NAME, PROGRESS = 1, 9, 17, 23, 29, 32, 33
TITLE, NOTE, SUMMARY, BONUS = 34, 35, 36, 37
YARD_TITLE, DESTINATION, ACTION, RESET, CAPTION, PREVIOUS, NEXT = 40, 41, 42, 43, 44, 50, 51
FIRST_CLICK, YARD_CLICK, TAB_CLICK, BACK_CLICK, NEXT_CLICK = 52, 58, 61, 69, 70
ACTION_CLICK, RESET_CLICK = YARD_CLICK+1, YARD_CLICK+2
GOLD = PLAYER + 0x98
PAGES = [(0,1,3,2,4,5), (None,39,None,None,40,None), (6,8,9,7,10,42),
         (11,12,13,14,15,16), (17,18,19,None,20,38), (21,23,24,22,41,25),
         (26,27,31,28,29,30), (32,33,34,35,36,37)]
OVERLAY = 1614
CLEAR = OVERLAY + 26
SPRITES = {b"VIEWINFOPIELERTAB": 1196, b"FORSCHUNGMILITAR2": 1068,
           b"FORSCHUNGMILITAR1": 1039, b"FORSCHUNGMILITAR1_GRAU": 1052,
           b"FORSCHUNGZIVIL": 1106, b"FORSCHUNGZIVIL_GRAU": 1117,
           b"THUMBNAILDIVERSES": 159, b"THUMBNAILHANDWERK": 282, b"THUMBNAILSEEFAHRT": 360,
           b"WARENICONS_ROHSTOFF": 690, b"WARENICONS_ROHSTOFF_GREY": 711,
           b"FORSCHUNGMILITAR2_GRAU": 1077, b"FORSCHUNGSCHIFFE": 1087,
           b"FORSCHUNGSCHIFFE_GRAU": 1096, b"NAVY_CAPTAIN": 1614,
           b"INFOUNTERGRUND_LEER": 37, b"DIPLISTE_UNTERGRUND": 1133}
HOOKS = {
    0xC8: ("navy_panel_input", 0x5F430),
    0xE0: ("navy_panel_set", 0x5F370),
    0xF0: ("navy_panel_layout", 0x5F5A0),
    0x128: ("navy_panel_create", 0x5F7C0),
    0x148: ("navy_panel_update", 0x5EBF0),
}


class NavyPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pefile
            import unicorn as u
            from unicorn import x86_const as x
        except ImportError:
            raise unittest.SkipTest("Requires optional PE and Unicorn tools.")
        cls.u, cls.x = u, x
        view = ROOT / ".local/game-copies/World Settings/View.dll"
        zig = ROOT / ".local/toolchain/ziglang/zig.exe"
        if not view.is_file() or not zig.is_file():
            raise unittest.SkipTest("Requires stock HE View and local Zig compiler.")
        data = view.read_bytes()
        if hashlib.sha256(data).hexdigest() != STOCK_SHA256["View.dll"]:
            raise AssertionError("Unexpected View.dll fixture")
        with tempfile.TemporaryDirectory() as work:
            Path(work, "ui.c").write_text("""
                #include "navy.h"
                __declspec(dllexport) unsigned commands[20+NAVY_NODES];
                __declspec(dllexport) unsigned cancellations;
                void navy_cancel(void) { ++cancellations; }
                int navy_ui(void *ship, int command, NavyPanel *p) {
                    if (!ship || !p || command < 0 || command >= 20+NAVY_NODES) return 0;
                    commands[command]++;
                    p->name[0]='A';
                    p->progress[0]='B';
                    p->heading="Learned bonuses";
                    p->destination[0]='I';
                    p->action[0]='J';
                    p->reset[0]='K';
                    p->can_act=p->can_cycle=p->can_reset=1;
                    int n=0;
                    for (int i=0; i<NAVY_NODES; i++) {
                        p->state[i]=commands[i+20] ? NAVY_LEARNED : NAVY_LEARN;
                        if (commands[i+20] && n < NAVY_POINTS) {
                            p->bonus_node[n] = i+1;
                            p->bonus[n++] = navy_tree[i].effect;
                        }
                    }
                    return 1;
                }
            """, encoding="ascii")
            panel = ROOT / "src/anno1503_overhaul/native/navy/panel.c"
            subprocess.run([zig, "cc", "-target", "x86_64-windows-gnu", "-O2",
                            "-shared", "-I", panel.parent, panel, panel.with_name("tree.c"),
                            "ui.c", "-o", "panel.dll"], cwd=work, check=True)
            side = pefile.PE(data=Path(work, "panel.dll").read_bytes())
            cls.cmp_iat = NAVY + next(sym.address for entry in side.DIRECTORY_ENTRY_IMPORT
                                      for sym in entry.imports if sym.name == b"strcmp"
                                      ) - side.OPTIONAL_HEADER.ImageBase
            cls.exports = {e.name.decode(): NAVY + e.address for e in side.DIRECTORY_ENTRY_EXPORT.symbols}
            linked = pefile.PE(data=transform("View.dll", data))
            cls.panel_iat = {
                sym.name.decode(): VIEW + sym.address - linked.OPTIONAL_HEADER.ImageBase
                for entry in linked.DIRECTORY_ENTRY_IMPORT if entry.dll == b"NavyOverhaul.dll"
                for sym in entry.imports
            }
            cls.images = {VIEW: linked.get_memory_mapped_image(ImageBase=VIEW),
                          NAVY: side.get_memory_mapped_image(ImageBase=NAVY)}

    def put(self, at, fmt, *values):
        self.vm.mem_write(at, struct.pack("<" + fmt, *values))

    def get(self, at, fmt="Q"):
        return struct.unpack("<" + fmt, self.vm.mem_read(at, struct.calcsize("<" + fmt)))[0]

    def hook(self, at, fn):
        def dispatch(vm, *args):
            result = fn(*(vm.reg_read(r) for r in self.args))
            vm.reg_write(self.x.UC_X86_REG_RAX, result or 0)
        self.vm.mem_write(at, b"\xc3")
        self.vm.hook_add(self.u.UC_HOOK_CODE, dispatch, begin=at, end=at)

    def call(self, entry, *args):
        self.put(STACK, "Q", STOP)
        self.vm.reg_write(self.x.UC_X86_REG_RSP, STACK)
        for reg, value in zip(self.args, args):
            self.vm.reg_write(reg, value)
        if len(args) > 4:
            self.put(STACK + 40, "Q", args[4])
        try:
            self.vm.emu_start(entry, STOP, count=200000)
        except self.u.UcError as error:
            pc = self.vm.reg_read(self.x.UC_X86_REG_RIP)
            sp = self.vm.reg_read(self.x.UC_X86_REG_RSP)
            self.fail(f"{error} at {pc:#x}, stack {self.get(sp):#x}")
        self.assertEqual(self.vm.reg_read(self.x.UC_X86_REG_RIP), STOP)
        return self.vm.reg_read(self.x.UC_X86_REG_RAX)

    def send(self, slot, *args):
        return self.call(self.get(self.get(PANEL) + slot), PANEL, *args)

    def allocate(self, size, *_):
        start = self.heap
        self.heap += (size + 31) & ~15
        self.assertLess(self.heap, STOP + 0x200000)
        return start

    def fake(self, obj, functions):
        table = self.allocate(0x400)
        self.put(obj, "Q", table)
        for slot, function in functions.items():
            address = self.allocate(16)
            self.put(table + slot, "Q", address)
            self.hook(address, function)
        return obj

    def setUp(self):
        u, x = self.u, self.x
        self.vm = u.Uc(u.UC_ARCH_X86, u.UC_MODE_64)
        self.args = (x.UC_X86_REG_RCX, x.UC_X86_REG_RDX, x.UC_X86_REG_R8, x.UC_X86_REG_R9)
        for base, image in self.images.items():
            self.vm.mem_map(base, (len(image) + 4095) & ~4095)
            self.vm.mem_write(base, image)
        self.vm.mem_map(STOP, 0x200000)
        self.heap = STOP + 0x20000
        for offset, (name, original) in HOOKS.items():
            at = VIEW + 0xad7e8 + offset
            stub = self.get(at)
            self.assertNotEqual(stub, VIEW + original)
            self.assertEqual(self.vm.mem_read(stub, 2), b"\xff\x25")
            self.assertEqual(stub + 6 + self.get(stub + 2, "i"), self.panel_iat[name])
            self.put(self.panel_iat[name], "Q", self.exports[name])
        # Instantiate the original parent but substitute tViewInfoNix for
        # the eight old pages so trade, repair, etc. need no simulation.
        table = VIEW + 0x21d4c - 0xa06
        for kind in [*range(0xa49, 0xa50), 0xa5a]:
            self.put(table + kind, "B", self.get(table + 0xa1b, "B"))
        self.hook(VIEW + 0x9df9c, self.allocate)
        self.hook(VIEW + 0x9df94, lambda *_: 0)
        self.hook(VIEW + 0x1f3c0, lambda *_: 0)  # screen fitting
        self.tips = []
        def tooltip(p, *_):
            if p:
                self.tips.append(bytes(self.vm.mem_read(p, 128)).split(b"\0")[0])
        self.hook(VIEW + 0x1d4f0, tooltip)
        self.hook(VIEW + 0x9ef60, lambda size, *_: self.vm.reg_read(self.x.UC_X86_REG_RAX))
        self.hook(VIEW + 0x9eee1, lambda dst, value, n, _: self.vm.mem_write(dst, bytes([value])*n))
        self.put(self.cmp_iat, "Q", STOP + 384)
        def compare(a, b, *_):
            read = lambda p: bytes(self.vm.mem_read(p, 64)).split(b"\0")[0]
            return int(read(a) != read(b))
        self.hook(STOP + 384, compare)
        self.put(VIEW + 0xa1050, "Q", STOP + 256)
        self.put(VIEW + 0xa1110, "Q", STOP + 256)
        self.hook(STOP + 256, lambda *_: 0)
        self.put(VIEW + 0xa13e0, "Q", STOP + 320)
        self.hook(STOP + 320, lambda dst, n, src, _: self.vm.mem_write(dst, bytes(self.vm.mem_read(src, n))))
        def resize(obj, n, *_):
            old, end = self.get(obj), self.get(obj+8)
            start = self.allocate(n)
            keep = min(n, end-old)
            if keep:
                self.vm.mem_write(start, bytes(self.vm.mem_read(old, keep)))
            self.put(obj, "QQQ", start, start+n, start+n)
        self.hook(VIEW + 0x9d330, resize)
        self.hook(VIEW + 0x14ab0, lambda obj, *_: resize(obj, 8*12))
        for rva in (0xda20, 0xeb30):
            self.hook(VIEW + rva, lambda obj, n, *_: resize(obj, 8*n))
        self.frames, self.labels = [], []
        def surface(*_):
            # Graphics backend only. Native widgets choose their own frame,
            # make the draw call, and submit their own text to these methods.
            callbacks = {s: lambda *_: 0 for s in (0x20, 0xb0, 0xd0, 0xe8, 0xf0,
                                                    0x100, 0x108, 0x120)}
            callbacks[0] = lambda obj, tex, *_: self.frames.append((obj, tex))
            callbacks[0x10] = lambda obj, p, *_: self.labels.append(
                (obj, bytes(self.vm.mem_read(p, 64)).split(b"\0")[0]))
            layer = self.fake(self.allocate(48), callbacks)
            offset = self.allocate(8)
            self.put(offset + 4, "i", -8)
            self.put(layer + 8, "Q", offset)
            return layer
        self.hook(VIEW + 0x9efb1, lambda obj, *_: obj)
        self.put(VIEW + 0xcf0c0, "Q", self.fake(FACTORY, {0x28: surface}))
        def asset(obj, key, out, _):
            self.assertEqual(key, 10)
            name = bytes(self.vm.mem_read(out+8, 64)).split(b"\0")[0]
            self.put(out+8, "I", SPRITES.get(name, 123))
            return 1
        self.fake(SHEET, {0x30: lambda *_: 0x300, 0x98: asset, 0xa8: lambda obj, index, *_: index})
        self.fake(FONT, {0x30: lambda *_: 0xe00})
        self.fake(FRAME, {0x30: lambda *_: 0x900, 0x120: lambda *_: FRAME,
                          0xa0: lambda *_: 0, 0xc0: lambda *_: FRAME, 0x10: lambda *_: STOP+512,
                          0x48: lambda *_: FRAME, 0x160: lambda *_: 0, 0x100: lambda *_: 0})
        self.put(VIEW + 0xcdff8, "Q", FRAME)
        self.fake(PLAYER, {0x30: lambda *_: 0x1000})
        self.owner = PLAYER
        self.fake(SHIP, {0x30: lambda *_: 0x1500, 0x40: lambda *_: self.owner,
                         0x120: lambda *_: 0, 0xf8: lambda *_: SHIP,
                         0xa8: lambda *_: 0x71, 0x190: lambda *_: 0})
        self.call(VIEW + 0x60110, PANEL, surface())
        for at, ptr in ((0x710, SHEET), (0x730, FONT), (0x738, FONT),
                        (0x7e8, FRAME), (0x7c8, PLAYER)):
            self.put(PANEL + at, "Q", ptr)
        # tViewInfo binds the display through 0xA8 at View+0x3f4ab.
        # The real 0x1f130 then dispatches the patched 0x128 slot.
        self.assertEqual(self.send(0xa8, FRAME), 0)
        self.tabs = self.get(self.get(PANEL + 0x750) + 24)
        self.last = self.get(self.get(self.tabs + 0x98) + 64)
        self.page = self.get(self.get(PANEL + 0x768) + 64)
        self.widgets = self.get(self.page + 0x750)
        self.send(0xe0, SHIP)
        self.move(500)

    def move(self, x):
        self.put(LAYOUT, "ffffff", x, 200, 0, 245, 524, 0)
        self.send(0xf0, LAYOUT, LAYOUT+12)

    def click(self, x, y):
        for event, flags in ((0, 0), (1, 1), (2, 0)):
            self.send(0xc8, event, flags, x, y)

    def press(self, slot):
        target = self.widget(slot)
        x, y, w, h = [self.get(target + n, "i") for n in (24, 28, 32, 36)]
        self.click(x + w//2, y + h//2)

    def label(self, slot):
        ptr = self.get(self.widget(slot)+0xa8)
        return bytes(self.vm.mem_read(ptr, 80)).split(b"\0")[0] if ptr else b""

    def controller(self, binary):
        import pefile
        import re
        lib = pefile.PE(data=binary)
        imports = {s.name: NAVY+s.address-lib.OPTIONAL_HEADER.ImageBase
                   for entry in lib.DIRECTORY_ENTRY_IMPORT for s in entry.imports}
        self.exports = {e.name.decode(): NAVY+e.address for e in lib.DIRECTORY_ENTRY_EXPORT.symbols}
        self.cmp_iat = imports[b"strcmp"]
        self.images = {VIEW: self.images[VIEW], NAVY: lib.get_memory_mapped_image(ImageBase=NAVY)}
        self.setUp()

        def shim(name, fn):
            stub = self.allocate(16)
            self.hook(stub, fn)
            self.put(imports[name], "Q", stub)

        def string(p):
            return bytes(self.vm.mem_read(p, 96)).split(b"\0")[0]

        def copy(dst, src, *_):
            self.vm.mem_write(dst, string(src)+b"\0")
            return dst

        def fmt(_, dst, length, template):
            # Supply only the external C runtime formatting service.
            pattern = string(template)
            args = self.get(self.vm.reg_read(self.x.UC_X86_REG_RSP)+48)
            values = []
            for match in re.finditer(rb'%[.\d]*([uds])', pattern):
                value = self.get(args)
                args += 8
                values.append(string(value) if match[1]==b's' else value & 0xffffffff)
            out = pattern % tuple(values)
            self.assertLess(len(out), length)
            self.vm.mem_write(dst, out+b"\0")
            return len(out)
        # A simulated game never opens a real notification window.
        self.alerts = []

        def snapshot(_, size, procedure, packet):
            self.assertTrue(procedure >= NAVY)
            self.assertEqual(self.get(packet + 8), 42)
            self.alerts.append((self.get(PANEL + 0x7f8), string(packet+16)))
            return 77
        shim(b"GetForegroundWindow", lambda *_: 42)
        shim(b"GetWindowThreadProcessId", lambda hwnd, pid, *_: self.put(pid, "I", 42) or 7)
        shim(b"GetCurrentProcessId", lambda *_: 42)
        shim(b"CreateThread", snapshot)
        shim(b"CloseHandle", lambda *_: 1)
        shim(b"strcpy", copy)
        shim(b"__stdio_common_vsprintf", fmt)
        welt, frame = 0x330000000, 0x340000000
        self.vm.mem_map(welt, 0x150000)
        self.vm.mem_map(frame, 0xd0000)
        shim(b"GetModuleHandleW", lambda p,*_: {b'AnnoWelt.dll':welt, b'AnnoFrame.dll':frame}[
            bytes(self.vm.mem_read(p, 32))[::2].split(b"\0")[0]])
        # Fake the services of a yard and two idle hulls. The actual Navy
        # controller still intersects the results and validates their owner.
        world, table, a, b, second, yard = [self.allocate(0x400) for _ in range(6)]
        self.put(world, "Q", welt+0xff650)
        self.put(world+0x210, "Q", table)
        self.put(table,"QQ",welt+0xfdbc0,PLAYER)
        # Keep the ship and player methods needed by View's periodic update
        # when moving the mock vtables to the addresses verified by Navy.
        for obj, offset in ((PLAYER, 0xfabe0), (SHIP, 0xee000)):
            self.vm.mem_write(welt+offset, bytes(self.vm.mem_read(self.get(obj), 0x400)))
        self.put(PLAYER,"Q",welt+0xfabe0)
        self.put(PLAYER+0x10,"Q",world)
        self.put(PLAYER+0x2e8,"QQ",a,b)
        self.put(a,"QQQ",0,b,SHIP)
        self.put(b,"QQQ",a,0,second)
        # View forwards the yard to the blank repair page. It only needs
        # to know that the yard is not a player.
        self.fake(yard,{0x30:lambda *_: 0, 0x40:lambda *_: PLAYER})

        def query(obj, selector, out, _):
            if selector != 2:
                return 0
            self.put(out,"Q",yard)
            return 1
        for offset, fn in {0xf8:lambda obj,*_:obj, 0x148:lambda *_:0, 0x190:query}.items():
            stub = self.allocate(16)
            self.hook(stub,fn)
            self.put(welt+0xee000+offset,"Q",stub)
        for obj in (SHIP,second):
            self.put(obj,"Q",welt+0xee000)
            self.put(obj+0x20,"Q",world)
            self.put(obj+0x270,"Q",PLAYER)
            self.put(obj+0xc0,"H",9000)
            self.put(obj+0xce,"B",6)
        self.vm.mem_write(second+0x298,b"Voyager\0")
        return second

    def test_staged_captain_commands(self):
        """Use the verified full DLL, including its real controller and XP hooks."""
        from anno1503_overhaul import navy
        root = navy.DEFAULT
        if not (root / navy.LIBRARY).is_file():
            self.skipTest("An independent Navy development build is required.")
        navy.verify(root)
        self.check_captain_commands((root/navy.LIBRARY).read_bytes())

    def test_compiled_captain_commands(self):
        """Check the newest skills before creating a playable development copy."""
        self.check_captain_commands(self.compiled())

    @classmethod
    def compiled(cls):
        from anno1503_overhaul import navy
        if not hasattr(cls, "_build"):
            cls._build = navy.compile_navy()
        return cls._build

    def check_captain_commands(self, binary):
        second = self.controller(binary)
        press, label = self.press, self.label
        self.put(GOLD, "i", 20000)
        self.click(499,642)
        self.assertEqual(label(ACTION), b"Recruit 5,000 gold")
        self.assertFalse(label(RESET))
        self.assertEqual(self.icon(BAR+2), CLEAR)
        self.assertFalse(self.enabled(RESET_CLICK))
        press(ACTION_CLICK)
        self.assertEqual(label(ACTION), b"Confirm 5,000 gold")
        self.assertEqual(self.get(GOLD, "i"), 20000)
        self.send(0x148,1)
        self.assertEqual(label(ACTION), b"Confirm 5,000 gold")
        press(ACTION_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 15000)
        self.assertIn(b"Mara", label(NAME))
        self.assertIn(b"Voyager", label(DESTINATION))
        self.assertEqual(label(ACTION), b"Transfer 2,500 gold")
        self.assertFalse(self.enabled(RESET_CLICK))
        self.assertNotEqual(self.icon(BAR+2), CLEAR)
        self.assertEqual(self.icon(BADGE), 1615)     # gold plus
        self.assertEqual(self.icon(BADGE+1), 1614)   # prerequisite lock
        press(FIRST_CLICK+1)
        self.assertIn(b"Points 1", label(PROGRESS))
        press(FIRST_CLICK)
        self.assertEqual(label(BONUS), b"Reload -5%")
        self.assertTrue(self.enabled(RESET_CLICK))
        self.assertEqual(label(RESET), b"Reset skills 10,000 gold")
        self.assertEqual(self.icon(BADGE), 1616)     # learned tick
        self.assertEqual(self.icon(ARROW), 1619)    # Drill to Damage
        self.assertEqual(self.icon(ARROW+3), 1621)  # Drill to Gunners
        # Spending the final point must replace old lock and plus frames.
        # HE can retain them if the widget is merely marked invisible.
        self.frames.clear()
        self.send(0xd8)
        for i, plain in [(1,1082), (3,1083)]:
            self.assertEqual(self.icon(PAINT+i), plain)
            self.assertEqual(self.icon(BADGE+i), plain)
            self.assertIn((self.get(self.widget(BADGE+i)+8), plain), self.frames)
        self.assertEqual(self.icon(BADGE+5), 1614)   # Volley still requires Gunners
        press(TAB_CLICK+3)
        self.assertEqual(self.icon(BADGE+4), 1614)   # Hull still needs Rudder
        press(TAB_CLICK+7)
        self.assertTrue(all(self.icon(BADGE+i)==1614 for i in range(6)))
        press(FIRST_CLICK)
        self.assertEqual(label(BONUS), b"Reload -5%")
        press(TAB_CLICK)
        self.put(SHIP+0xce, "B", 0)
        self.send(0x148,1)
        self.assertIn(b"no guns", label(BONUS))
        self.assertEqual(self.icon(BADGE), 1617)
        self.put(SHIP+0xce, "B", 6)
        def sail(ship, tiles):
            self.put(ship+0x34, "f", 0.036)
            self.put(ship+0x54, "H", 1)
            for _ in range(tiles):
                self.put(ship+0x40, "f", 1)
                self.vm.reg_write(self.x.UC_X86_REG_XMM1, 0x3f800000)
                self.call(self.exports["navy_travel"], ship)
            self.put(ship+0x34, "f", 0)
            self.put(ship+0x54, "H", 0)
            self.send(0x148,1)

        sail(SHIP, 15)
        self.assertIn(b"0/200 XP",label(PROGRESS))
        sail(SHIP, 1)
        self.assertIn(b"1/200 XP",label(PROGRESS))
        sail(SHIP, 8)
        press(ACTION_CLICK)
        self.assertIn(b"1/200 XP",label(PROGRESS))
        self.assertEqual(label(ACTION), b"Confirm 2,500 gold")
        self.assertEqual(self.get(GOLD, "i"), 15000)
        press(ACTION_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 12500)
        self.assertFalse(label(RESET))
        self.assertFalse(self.enabled(RESET_CLICK))
        self.assertEqual(self.icon(BAR+2), CLEAR)
        self.assertIn(b"Recruit", label(ACTION))
        self.put(PANEL+0x7f8,"Q",second)
        self.click(499,596)
        self.click(499,642)
        self.assertIn(b"Mara", label(NAME))
        self.assertEqual(label(BONUS), b"Reload -5%")
        self.assertEqual(self.icon(BADGE), 1616)
        self.assertIn(b"1/200 XP",label(PROGRESS))
        sail(second, 7)
        self.assertIn(b"1/200 XP",label(PROGRESS))
        sail(second, 1)
        self.assertIn(b"2/200 XP",label(PROGRESS))

        # Load the other ship with a level 9 captain, one XP from Admiral.
        # An exchange costs one transfer fee even though both officers move.
        self.load_career(self.career(3, 5399, 1))
        self.send(0x148,1)
        self.assertEqual(label(ACTION), b"Swap Ines 2,500 gold")
        press(ACTION_CLICK)
        self.assertEqual(label(ACTION), b"Confirm 2,500 gold")
        self.assertEqual(self.get(GOLD, "i"), 12500)
        press(ACTION_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 10000)
        self.assertEqual(label(ACTION), b"Swap Mara 2,500 gold")
        self.assertIn(b"Ines  Lv 9", label(NAME))
        self.assertEqual(label(PROGRESS), b"999/1000 XP   Points 8")

        # Sailing no longer promotes a Commodore. Damage an enemy via the
        # production impact hook, simulating just diplomacy and the HP loss.
        sail(second, 32)
        self.assertEqual(label(PROGRESS), b"999/1000 XP   Points 8")
        welt = self.get(SHIP) - 0xee000
        enemy, target, shot = (self.allocate(0x400) for _ in range(3))
        self.put(enemy, "QI4xQ", self.get(PLAYER), 1, self.get(PLAYER+0x10))
        self.put(target, "Q", self.get(SHIP))
        self.put(target+0x270, "Q", enemy)
        self.put(target+0xc0, "H", 9000)
        self.put(shot+0x88, "Q", PLAYER)
        self.put(shot+0x108, "Q", second)
        relation = self.allocate(16)
        self.hook(relation, lambda *_: 2)
        self.put(self.get(PLAYER)+0x100, "Q", relation)
        self.hook(welt+0x114b0, lambda _, obj, damage, __:
                  self.put(obj+0xc0, "H", self.get(obj+0xc0, "H") - damage))
        self.call(self.exports["navy_impact"], shot, target, 300)
        self.assertEqual(self.get(target+0xc0, "H"), 8700)
        press(TAB_CLICK+7)
        self.assertIn(b"Admiral", label(NAME))
        self.assertIn(b"Lv 10", label(NAME))
        self.assertIn(b"Points 9 + 1 legend", label(PROGRESS))
        self.assertTrue(all(self.icon(BADGE+i)==1615 for i in range(6)))
        press(FIRST_CLICK+5)
        press(FIRST_CLICK+2)
        self.assertEqual(self.icon(BADGE+5), 1616)
        self.assertEqual(self.icon(BADGE+2), 1614)
        self.assertEqual(label(TITLE), b"Legendary  1/1")
        self.assertIn(b"Points 9", label(PROGRESS))

        # High bits beyond Wolfpack are regular skills. The unlocked ship
        # accuracy is shown even before the first point is spent on Aim.
        press(TAB_CLICK+1)
        self.assertEqual(label(TITLE), b"Accuracy 70%  0/2")
        self.assertEqual(self.icon(BADGE+4), OVERLAY)
        press(FIRST_CLICK+4)
        self.assertIn(b"Points 9", label(PROGRESS))
        press(FIRST_CLICK+1)
        self.assertEqual(label(TITLE), b"Accuracy 80%  1/2")
        self.assertEqual(self.icon(ARROW+1), OVERLAY+5)
        self.assertEqual(label(BONUS+2), b"Ship hit chance 80%")
        press(FIRST_CLICK+4)
        self.assertEqual(label(TITLE), b"Accuracy 90%  2/2")
        self.assertEqual(label(BONUS+2), b"Ship hit chance 90%")
        self.assertEqual(label(SUMMARY), b"Learned bonuses")
        self.put(second+0xce, "B", 0)
        self.send(0x148,1)
        self.assertEqual(self.icon(BADGE+4), OVERLAY+3)
        self.assertEqual(label(BONUS+2), b"Ship aim 90% (no guns)")
        self.put(second+0xce, "B", 6)
        press(TAB_CLICK+4)
        press(FIRST_CLICK+5)
        self.assertIn(b"Points 7", label(PROGRESS))
        press(FIRST_CLICK)    # Rigging
        press(FIRST_CLICK+1)  # Helm unlocks both Pilot and Pursuit
        self.assertEqual(self.icon(ARROW+7), OVERLAY+9)
        self.assertEqual(self.icon(BADGE+5), OVERLAY+1)
        press(FIRST_CLICK+5)
        self.assertEqual(self.icon(BADGE+5), OVERLAY+2)
        self.assertEqual(label(TITLE), b"Seamanship  3/5")
        self.assertEqual(label(SUMMARY), b"Bonuses  2/2")
        self.assertEqual(label(BONUS+1), b"Pursuit speed +15%")
        self.assertEqual(label(BONUS+2), b"Ship hit chance 90%")
        self.assertIn(b"Points 4", label(PROGRESS))

        # A page turn must cancel a pending payment. On confirmation, all
        # training, even the legendary choice, returns to the same Admiral.
        press(RESET_CLICK)
        self.assertEqual(label(RESET), b"Confirm 10,000 gold")
        press(NEXT_CLICK)
        self.assertEqual(label(RESET), b"Reset skills 10,000 gold")
        press(RESET_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 10000)
        self.assertEqual(label(RESET), b"Confirm 10,000 gold")
        press(RESET_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 0)
        self.assertIn(b"Admiral Ines  Lv 10", label(NAME))
        self.assertEqual(label(PROGRESS), b"Points 10 + 1 legend")
        self.assertEqual(label(SUMMARY), b"Captain training")
        self.assertFalse(self.enabled(RESET_CLICK))
        self.assertEqual(label(TITLE), b"Seamanship  0/5")
        press(TAB_CLICK+1)
        self.assertEqual(label(TITLE), b"Accuracy 70%  0/2")
        press(TAB_CLICK+7)
        self.assertTrue(all(self.icon(BADGE+i)==OVERLAY+1 for i in range(6)))

    def test_new_skills_and_live_berth_layout(self):
        self.controller(self.compiled())
        self.put(GOLD, "i", 20000)
        self.load_career(self.career(3, 5400, 0))
        self.click(499, 642)
        figure = self.allocate(0x200)
        self.put(SHIP + 0x10, "Q", figure)
        self.put(figure + 8, "I", 1506)
        self.put(figure + 0xfa, "H", 50*256)
        self.put(figure + 0xfe, "B", 2)
        for i in range(2):
            self.put(SHIP + 0x148 + i*24, "Q", self.get(SHIP)+0x320)
        # Recreate the cargo page identity only. Record each native layout request.
        page = self.get(self.get(PANEL + 0x768))
        self.put(page, "Q", VIEW + 0xaf328)
        calls = []
        self.hook(VIEW + 0x6d650, lambda cargo, ship, *_: calls.append((cargo, ship)))
        self.press(TAB_CLICK + 2)
        self.press(FIRST_CLICK + 1)
        self.press(FIRST_CLICK + 5)
        self.assertEqual(calls, [(page, SHIP)])
        self.assertEqual(self.icon(BADGE+5), OVERLAY+2)
        self.press(TAB_CLICK + 5)
        for cell in (0, 3, 4):
            self.press(FIRST_CLICK + cell)
        self.assertEqual(self.label(TITLE), b"Commerce  3/6")
        self.assertEqual(self.icon(BADGE+4), OVERLAY+2)
        self.assertEqual(self.label(BONUS), b"Cargo +10t per slot")
        self.put(SHIP + 0x152, "H", 60*256)
        self.send(0x148, 1)
        self.assertEqual(self.label(RESET), b"Unload excess cargo")
        self.assertFalse(self.enabled(RESET_CLICK))
        self.assertFalse(self.enabled(ACTION_CLICK))
        self.put(SHIP + 0x152, "H", 50*256)
        self.send(0x148, 1)
        self.press(RESET_CLICK)
        self.press(RESET_CLICK)
        self.assertEqual(calls, [(page, SHIP)] * 2)
        self.assertEqual(self.get(GOLD, "i"), 10000)

    def test_paid_actions_cancel_and_recheck(self):
        """A new order, panel, skill tab or loss of funds invalidates a prior click."""
        second = self.controller(self.compiled())
        self.click(499,642)

        def balance(amount):
            self.put(GOLD, "i", amount)
            self.send(0x148,1)

        for amount in (-1, 0, 4999):
            balance(amount)
            self.assertEqual(self.label(DESTINATION), b"Need 5,000 gold")
            self.assertEqual(self.label(ACTION), b"Recruit 5,000 gold")
            self.assertEqual(self.icon(BAR+1), SPRITES[b"DIPLISTE_UNTERGRUND"])
            self.assertFalse(self.enabled(YARD_CLICK))
            self.assertFalse(self.enabled(ACTION_CLICK))
            self.assertFalse(self.enabled(RESET_CLICK))
            self.press(ACTION_CLICK)
            self.press(ACTION_CLICK)
            self.assertEqual(self.get(GOLD, "i"), amount)
            self.assertFalse(self.label(RESET))
        balance(15000)
        self.assertTrue(self.enabled(ACTION_CLICK))
        self.assertEqual(self.icon(BAR+1), SPRITES[b"DIPLISTE_UNTERGRUND"]+1)
        self.press(ACTION_CLICK)
        self.assertEqual(self.label(ACTION), b"Confirm 5,000 gold")
        # Navigate to Accuracy and back, then leave Captain entirely.
        self.press(TAB_CLICK+1)
        self.press(TAB_CLICK)
        self.assertEqual(self.label(ACTION), b"Recruit 5,000 gold")
        self.press(ACTION_CLICK)
        self.click(499,596)
        self.click(499,642)
        self.assertEqual(self.label(ACTION), b"Recruit 5,000 gold")
        # A temporary selection change cannot leave a pending purchase.
        self.press(ACTION_CLICK)
        for ship in (second,SHIP):
            self.put(PANEL+0x7f8, "Q", ship)
            self.send(0x148,1)
            self.assertEqual(self.label(ACTION), b"Recruit 5,000 gold")
        self.press(ACTION_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 15000)
        self.press(ACTION_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 10000)
        self.assertEqual(self.label(RESET), b"No skills to reset")
        self.assertFalse(self.enabled(YARD_CLICK))  # only one destination
        self.assertFalse(self.enabled(RESET_CLICK))
        self.press(FIRST_CLICK)
        self.assertTrue(self.enabled(RESET_CLICK))
        self.press(RESET_CLICK)
        self.assertEqual(self.label(RESET), b"Confirm 10,000 gold")
        balance(9999)
        self.assertEqual(self.label(RESET), b"Reset needs 10,000 gold")
        self.assertEqual(self.icon(BAR+2), SPRITES[b"DIPLISTE_UNTERGRUND"])
        self.assertFalse(self.enabled(RESET_CLICK))
        self.press(RESET_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 9999)
        balance(10000)
        self.assertEqual(self.icon(BAR+2), SPRITES[b"DIPLISTE_UNTERGRUND"]+1)
        self.assertEqual(self.label(RESET), b"Reset skills 10,000 gold")
        self.press(RESET_CLICK)
        self.put(SHIP+0x54, "H", 1)
        self.put(SHIP+0x34, "f", 0.036)
        self.send(0x148,1)
        self.assertFalse(self.enabled(RESET_CLICK))
        self.assertFalse(self.enabled(ACTION_CLICK))
        self.assertEqual(self.label(BONUS), b"Reload -5%")
        self.put(SHIP+0x54, "H", 0)
        self.put(SHIP+0x34, "f", 0)
        self.send(0x148,1)
        self.assertEqual(self.label(RESET), b"Reset skills 10,000 gold")
        self.assertTrue(self.enabled(RESET_CLICK))
        self.press(RESET_CLICK)
        self.assertEqual(self.get(GOLD, "i"), 10000)
        # A transfer is a different command, so each action must
        # start from its own first click with the correct button text.
        self.press(ACTION_CLICK)
        self.assertIn(b"Confirm", self.label(ACTION))
        self.assertEqual(self.label(RESET), b"Reset skills 10,000 gold")
        self.press(RESET_CLICK)
        self.assertNotIn(b"Confirm", self.label(ACTION))
        self.assertEqual(self.label(RESET), b"Confirm 10,000 gold")
        self.assertEqual(self.get(GOLD, "i"), 10000)
        self.assertEqual(self.label(BONUS), b"Reload -5%")

    def test_move_fee_rechecked_on_release(self):
        """A balance change after the first click cancels an unaffordable move."""
        for swap in (False, True):
            with self.subTest(swap=swap):
                second = self.controller(self.compiled())
                if swap:
                    self.load_career(self.career(3, 500, 1))
                self.put(PANEL+0x7f8, "Q", second)
                self.put(GOLD, "i", 7500)
                self.click(499,642)
                self.press(ACTION_CLICK)
                self.press(ACTION_CLICK)
                captain = self.label(NAME)
                action = b"Swap Ines 2,500 gold" if swap else b"Transfer 2,500 gold"
                for amount in (2499, -1):
                    self.assertTrue(self.enabled(ACTION_CLICK))
                    self.assertEqual(self.label(ACTION), action)
                    self.press(ACTION_CLICK)
                    self.assertEqual(self.label(ACTION), b"Confirm 2,500 gold")
                    self.assertEqual(self.get(GOLD, "i"), 2500)
                    # No intervening redraw. The old button is still live.
                    self.put(GOLD, "i", amount)
                    self.press(ACTION_CLICK)
                    self.assertEqual(self.get(GOLD, "i"), amount)
                    self.assertEqual(self.label(NAME), captain)
                    self.assertEqual(self.label(ACTION), b"Need 2,500 gold")
                    self.assertFalse(self.enabled(ACTION_CLICK))
                    self.put(GOLD, "i", 2500)
                    self.send(0x148,1)
                self.press(ACTION_CLICK)
                self.assertEqual(self.get(GOLD, "i"), 2500)
                self.press(ACTION_CLICK)
                self.assertEqual(self.get(GOLD, "i"), 0)
                self.assertNotEqual(self.label(NAME), captain)
                self.assertFalse(self.enabled(ACTION_CLICK))
                if swap:
                    self.assertIn(b"Ines  Lv 3", self.label(NAME))
                    self.assertEqual(self.label(PROGRESS), b"0/400 XP   Points 2")
                self.put(PANEL+0x7f8, "Q", SHIP)
                self.send(0x148,1)
                self.assertEqual(self.label(NAME), captain)
                self.assertEqual(self.label(ACTION), b"Need 2,500 gold")

    @staticmethod
    def career(version, xp, mask):
        body = struct.pack("<6I20s", version, 3, xp, mask, 757, 0, b"Ines") + b"\xff"*18 + bytes(2)
        check = 2166136261
        for byte in body:
            check = ((check ^ byte) * 16777619) & 0xffffffff
        return b"NAVY\0\0\x44\0" + body + struct.pack("<I", check)

    def load_career(self, record):
        """Use the shipping PRIVAT hooks with a simulated HE stream."""
        pending = bytearray(record)
        saved = bytearray()

        def read(_, buf, n, actual):
            self.vm.mem_write(buf, bytes(pending[:n]))
            del pending[:n]
            self.put(actual, "I", n)
            return 1

        def write(_, buf, n, actual):
            saved.extend(self.vm.mem_read(buf, n))
            self.put(actual, "I", n)
            return 1

        def native_read(_, stream, context, size):
            self.assertEqual(size, 8)
            self.put(self.get(self.vm.reg_read(self.x.UC_X86_REG_RSP)+40), "I", size)
            return 1

        stream = self.fake(self.allocate(16), {0: write, 8: read})
        used = self.allocate(4)
        for offset, fn in ((0x260, native_read), (0x268, lambda *_: 1)):
            address = self.allocate(16)
            self.hook(address, fn)
            self.put(self.get(SHIP)+offset, "Q", address)
        size = len(pending) + 8
        self.assertEqual(self.call(self.exports["navy_read_private"], SHIP, stream, 0, size, used), 1)
        self.assertEqual(self.get(used, "I"), size)
        return stream, used, saved

    def test_watch_on_moving_trader(self):
        """Migrate an older career, then learn Watch and check the live report."""
        import pefile
        stock = ROOT / ".local/game-copies/World Settings/AnnoWelt.dll"
        if not stock.is_file():
            self.skipTest("Requires the local HE stock world fixture.")
        data = stock.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), STOCK_SHA256["AnnoWelt.dll"])
        self.controller(self.compiled())
        welt = self.get(SHIP) - 0xee000
        world = self.get(SHIP + 0x20)
        table = self.get(world + 0x210)
        self.vm.mem_write(SHIP + 0x298, b"Silkassona\0")
        self.put(SHIP + 0x28, "f4xff", 148.5, 490.5, 0.036)
        self.put(SHIP + 0x54, "H", 1)
        self.put(SHIP + 0xce, "B", 10)

        # Gun Drill, Cargo, Rigging, Helm and Pilot. Pilot replaces Rigging.
        skills = (1 << 0) | (1 << 2) | (1 << 18) | (1 << 19) | (1 << 20)
        stream, used, saved = self.load_career(self.career(2, 585, skills))

        self.click(499, 642)
        self.press(TAB_CLICK + 4)
        self.assertIn(b"Ines  Lv 6", self.label(NAME))
        self.assertEqual(self.label(PROGRESS), b"595/700 XP   Points 1")
        self.assertEqual(self.icon(BADGE+4), OVERLAY+1)
        self.press(FIRST_CLICK + 4)
        self.assertEqual(self.label(TITLE), b"Seamanship  4/5")
        self.assertEqual(self.icon(BADGE+4), OVERLAY+2)
        self.assertEqual(self.label(SUMMARY), b"Bonuses  2/2")
        self.assertEqual(self.label(BONUS+1), b"Cargo drag -50%")

        # Deliberately leave world+208 null. Only the ship roster is ready.
        enemy, node, other = (self.allocate(0x400) for _ in range(3))
        self.put(table + 16, "Q", enemy)
        self.put(enemy, "QI4xQ", self.get(PLAYER), 1, world)
        self.put(enemy + 0x2e8, "QQ", node, node)
        self.put(node, "QQQ", 0, 0, other)
        self.put(other, "Q", self.get(SHIP))
        self.put(other + 0x20, "Qf4xf", world, 169.5, 490.5)
        self.put(other + 0x270, "Q", enemy)
        self.put(other + 0xc0, "H", 9000)
        # Use the game's two player methods on the simulated fleet. Leave
        # the mock display and ship services in their own vtables intact.
        image = pefile.PE(data=data).get_memory_mapped_image(ImageBase=welt)
        for slot, rva in [(0x88, 0x8d00), (0x100, 0x9a6d0)]:
            method, = struct.unpack_from("<Q", image, 0xfabe0 + slot)
            self.assertEqual(method, welt + rva)
            self.vm.mem_write(method, image[rva:rva + 0x100])
            self.put(self.get(PLAYER) + slot, "Q", method)
        ticks = []
        self.hook(welt + 0x1c5d0, lambda ship, tick, *_: ticks.append((ship, tick)))
        clear, contact = b"Watch: 0 hostiles", b"Watch: 1 hostile"
        # A ship crosses the 20-tile boundary. Re-evaluate the relationship
        # and hull at the same position, including an opponent sinking.
        steps = [(21, 2, 1, clear), (20, 2, 1, contact), (19, 2, 1, contact),
                 (19, 0, 1, clear), (19, 3, 1, contact), (19, 3, 2, clear),
                 (21, 2, 1, clear), (19, 2, 1, contact)]
        for i, (distance, relation, flags, report) in enumerate(steps, 1):
            tick = i * 500
            self.put(world + 0x1fc, "I", tick)
            self.put(PLAYER + 0x1da + 6, "B", relation)
            self.put(other + 0x54, "H", flags)
            self.put(SHIP + 0x28, "f", 148.5 + i * 0.5)
            self.put(other + 0x28, "f", 148.5 + i * 0.5 + distance)
            self.put(PANEL + 0x7f8, "Q", 0)  # ship not selected during the simulation
            self.call(self.exports["navy_update"], SHIP, tick)
            self.put(PANEL + 0x7f8, "Q", SHIP)
            self.send(0x148, 1)
            self.assertEqual(self.label(BONUS), report)
        self.assertEqual(ticks, [(SHIP, i * 500) for i in range(1, len(steps) + 1)])
        self.press(BACK_CLICK)
        self.assertEqual(self.label(SUMMARY), b"Bonuses  1/2")
        self.press(FIRST_CLICK + 4)
        self.assertEqual(self.label(BONUS), b"Watch: 1 hostile")
        self.assertIn(b"Points 0", self.label(PROGRESS))
        self.assertEqual(self.alerts, [(0, b"Silkassona   |   Watch spotted 1 hostile ship")])
        self.assertEqual(self.call(self.exports["navy_write_private"], SHIP, stream, 0, used), 1)
        self.assertEqual(saved, self.career(3, 2595, skills | (1 << 21)))

    def widget(self, slot):
        return self.get(self.widgets + 8*slot)

    def enabled(self, slot):
        return self.get(self.widget(slot)+0x60, "I") == 1

    def icon(self, slot):
        return self.get(self.widget(slot) + 0xa0, "I")

    def test_tab_and_commands(self):
        self.assertEqual(self.get(self.tabs + 0x24, "I"), 414)
        self.assertEqual(self.get(self.last + 0xa0, "I"), 1198)
        self.assertEqual(self.get(self.page), VIEW + 0xab6f0)
        self.assertEqual(self.get(self.last + 0x18, "i"), 483)
        self.assertEqual(self.get(self.last + 0x1c, "i"), 627)
        self.assertEqual(self.get(self.last + 0x60, "I"), 1)
        self.click(499, 642)
        self.assertEqual(self.get(PANEL + 0x780, "i"), 8)
        self.assertTrue(any(t.startswith(b"Captain - ") and b"16 tiles for 1 XP until level 5" in t
                            for t in self.tips))
        self.send(0x148, 1)
        self.move(650)
        self.assertEqual(self.get(self.last + 0x18, "i"), 633)
        groups = [b"Gunnery", b"Accuracy", b"Naval Warfare", b"Survival", b"Seamanship",
                  b"Commerce", b"Exploration", b"Legendary"]
        # Rows contain only actual prerequisites. From left to right, the
        # first three possible edges point down, the next four point right,
        # and the elbow leads from Gunners to Volley or Helm to Pursuit.
        paths = [[0,3,4,5,7], [1], [0,1,4,7], [3,4,5,6], [3,4,7], [0,2,4,5], [0,3,4,5,6], []]
        frames = set()
        for tab, page in enumerate(PAGES):
            self.press(TAB_CLICK+tab)
            self.assertTrue(self.label(TITLE).startswith(groups[tab]))
            self.assertIn(groups[tab], [tip.split(b" - ")[0] for tip in self.tips])
            self.assertEqual(self.icon(CATEGORY+tab), OVERLAY+11+2*tab)
            self.assertEqual(self.label(NOTE), b"Choose one at Lv 10" if tab==7 else b"")
            self.assertEqual([self.icon(ARROW+i)-OVERLAY for i in range(8)],
                             [(4 if i<3 else 6 if i<7 else 8) if i in paths[tab] else 26
                              for i in range(8)])
            for cell, skill in enumerate(page):
                self.press(FIRST_CLICK+cell)
                if skill is None:
                    self.assertEqual(self.icon(PAINT+cell), CLEAR)
                    self.assertEqual(self.icon(BADGE+cell), CLEAR)
                    self.assertEqual(self.label(CAPTION+cell), b"")
                    self.assertEqual(self.get(self.widget(FIRST_CLICK+cell)+0x60,"I"),0)
                    continue
                self.assertEqual(self.get(self.exports["commands"]+4*(20+skill), "I"), 1)
                self.assertEqual(self.icon(BADGE+cell), OVERLAY+2)
                self.assertTrue(self.label(CAPTION+cell))
                frames.add(self.icon(PAINT+cell))
            for path in paths[tab]:
                self.assertEqual(self.icon(ARROW+path), OVERLAY+(5 if path<3 else 7 if path<7 else 9))
        # Unused cells and tab switches never issue training commands.
        self.assertEqual(len(frames), 43)
        self.assertEqual([self.get(self.exports["commands"]+4*i,"I") for i in range(20,63)], [1]*43)
        for i in range(3):
            self.press(YARD_CLICK+i)
            self.assertEqual(self.get(self.exports["commands"]+4*(8+i), "I"), 1)
        for tip in (b"Gun Drill", b"Experienced Gunners", b"Master Cannoneers", b"Cargo Organization",
                    b"Reinforced Rudder", b"Watertight Compartments", b"Select another",
                    b"Recruit a captain for 5,000 gold", b"Reset skills for 10,000 gold",
                    b"Bounty Hunter", b"Master Navigator", b"Trade Magnate", b"Signal Flags",
                    b"Deep Holds", b"Troop Quarters", b"Island Survey", b"Pioneer Crew",
                    b"Admiral's Flagship", b"Wolfpack Commander", b"Aim", b"Marksman", b"Pursuit"):
            self.assertTrue(any(t.startswith(tip) for t in self.tips), tip)
        self.click(644, 596)
        self.assertEqual(self.get(PANEL + 0x780, "i"), 7)
        self.click(644, 276)
        self.assertEqual(self.get(PANEL + 0x780, "i"), 0)

    def test_summary_wraps_without_spending(self):
        self.click(499,642)
        # The mocked controller returns 11 distinct bonuses. Press the
        # previous/next buttons after learning across several disciplines.
        for tab, cells in [(0, range(6)), (2, range(4)), (7, [0])]:
            self.press(TAB_CLICK + tab)
            for cell in cells:
                self.press(FIRST_CLICK + cell)
        self.assertEqual(self.label(SUMMARY), b"Bonuses  4/4")
        self.assertTrue(self.label(BONUS+1))
        self.assertFalse(self.label(BONUS+2))
        self.press(NEXT_CLICK)
        rows = []
        for n in range(4):
            self.assertEqual(self.label(SUMMARY), f"Bonuses  {n+1}/4".encode())
            rows += [self.label(BONUS+i) for i in range(3)]
            self.press(NEXT_CLICK)
        self.assertEqual(len(set(rows)-{b""}), 11)
        self.press(BACK_CLICK)
        self.assertEqual(self.label(SUMMARY), b"Bonuses  4/4")
        self.assertEqual(sum(self.get(self.exports["commands"]+4*i,"I") for i in range(20,63)),11)

    def test_navigation_cancels_but_redraws_preserve_confirmation(self):
        events = self.exports["cancellations"]
        self.assertGreater(self.get(events, "I"), 0)  # new page
        self.click(499,642)
        before = self.get(events, "I")
        self.press(ACTION_CLICK)
        self.send(0x148,1)
        self.assertEqual(self.get(events, "I"), before)
        self.press(TAB_CLICK+1)
        self.assertGreater(self.get(events, "I"), before)
        before = self.get(events, "I")
        self.click(499,596)
        self.assertGreater(self.get(events, "I"), before)
        self.click(499,642)
        before = self.get(events, "I")
        # An ownership change leaves HE's active ship object intact while
        # invalidating the Captain selection.
        self.owner = PLAYER + 256
        self.send(0x148,1)
        self.assertGreater(self.get(events, "I"), before)
        for row in (YARD_CLICK, ACTION_CLICK, RESET_CLICK):
            self.assertFalse(self.enabled(row))

    def test_native_tiles_in_all_installed_sheets(self):
        """Resolve the 43 logical paintings and their grey versions by name."""
        from anno1503_overhaul import food_artwork as art, navy_atlas
        stock = ROOT / ".local/game-copies/Grand Overhaul"
        if not (stock/"ToolGfx/fenster.inc").is_file():
            self.skipTest("Requires local HE artwork.")
        self.click(499, 642)
        paintings, labels = [], []
        for tab, page in enumerate(PAGES):
            self.press(TAB_CLICK + tab)
            for cell, skill in enumerate(page):
                if skill is None:
                    continue
                labels.append((self.label(CAPTION+cell), self.get(self.widget(CAPTION+cell)+0x20, "i")))
                frame = self.icon(PAINT+cell)
                base, name = max((i, k) for k, i in SPRITES.items() if i <= frame)
                key, offset = name.decode("ascii"), frame-base
                paintings.append((key, offset))
                if key.startswith("THUMBNAIL"):
                    self.assertEqual(offset % 3, 0)
                    paintings.append((key, offset+2))
                else:
                    paintings.append((key+("_GREY" if key.startswith("WAREN") else "_GRAU"), offset))
        self.assertEqual(len(set(paintings)), 86)
        for name in navy_atlas.names(stock):
            if not name.endswith(".inc"):
                continue
            with self.subTest(sheet=name):
                actual = dict(art._access((stock/name).read_bytes()))
                frames = art._frames((stock/(name[:-4]+".tex")).read_bytes())
                size = 39 if name.endswith("fenster8.inc") else 50
                for key, offset in paintings:
                    w, h, pixels = art._decode(frames[actual[key]+offset])
                    # In fenster8 the last of eight adjacent 50px tiles
                    # absorbs the final pixel of the scaled strip (313px).
                    width = 40 if size == 39 and offset == 7 else size
                    self.assertEqual((w, h), (width, size))
                    self.assertGreater(len(set(pixels)), 15)
        # Dutch History Edition draws Captain labels with this width table.
        font = stock/"Languages/Nl/MainMedium.zei"
        if font.is_file():
            data = font.read_bytes()
            self.assertTrue(data.startswith(b"CHARSET"))
            for label, available in labels:
                width = sum(struct.unpack_from("<H", data, 48+8*c)[0] for c in label)
                self.assertLessEqual(width, available, label)
                if width > 70:
                    self.assertEqual(label, b"Marksman")
                    self.assertEqual(PAGES[1][3:], (None, 40, None))
            for label in (b"Recruit 5,000 gold", b"Confirm 5,000 gold", b"Reset skills 10,000 gold",
                          b"Transfer 2,500 gold", b"Swap Raffaele 2,500 gold", b"Need 2,500 gold",
                          b"Confirm 2,500 gold", b"999/1000 XP   Points 9", b"595/700 XP   Points 1",
                          b"Confirm 10,000 gold", b"No skills to reset", b"Reset needs 10,000 gold"):
                width = sum(struct.unpack_from("<H", data, 48+8*c)[0] for c in label)
                self.assertLessEqual(width, 210, label)

    def test_foreign_ship_denied(self):
        self.owner = PLAYER + 256
        self.send(0xe0, SHIP)
        self.assertEqual(self.get(self.last + 0x60, "I"), 0)
        self.click(499, 642)
        self.assertNotEqual(self.get(PANEL + 0x780, "i"), 8)

    def test_draw_calls(self):
        self.send(0xd8)
        self.assertIn((self.get(self.last + 8), 1198), self.frames)
        self.frames.clear()
        self.labels.clear()
        self.click(499, 642)
        self.press(FIRST_CLICK)
        self.send(0xd8)
        self.assertIn((self.get(self.last + 8), 1199), self.frames)
        for i, frame in enumerate([1072, 1073, 348, 1074, 1076, 1046]):
            self.assertIn((self.get(self.widget(PAINT+i) + 8), frame), self.frames)
            self.assertIn((self.get(self.widget(BADGE+i) + 8), 1615 if i else 1616), self.frames)
        for slot, s in [(SUMMARY, b"Learned bonuses"), (BONUS, b"Reload -5%"),
                        (CAPTION, b"Gun Drill"), (CAPTION+5, b"Volley")]:
            self.assertIn((self.get(self.widget(slot)+8), s), self.labels)
            self.assertEqual(self.get(self.widget(slot)+0xa0, "I"), 2)

    def test_arrows_and_tiles_follow_the_panel(self):
        def rect(slot):
            return tuple(self.get(self.widget(slot)+j, "i") for j in (24, 28, 32, 36))
        self.click(499, 642)
        for origin in (500, 880):
            self.move(origin)
            for i in range(8):
                for slot in (CATEGORY+i, TAB_CLICK+i):
                    self.assertEqual(rect(slot), (origin+31+26*i, 304, 26, 28))
            for i, (x, y) in enumerate([(39,174), (109,174), (179,174), (39,248),
                                        (109,248), (179,248)]):
                tile = (origin+x, 200+y, 50, 50)
                for slot in (PAINT+i, BADGE+i, FIRST_CLICK+i):
                    self.assertEqual(rect(slot), tile)
            self.assertEqual(rect(ARROW), (origin+57,424,15,24))
            self.assertEqual(rect(ARROW+3), (origin+89,392,20,15))
            self.assertEqual(rect(ARROW+7), (origin+127,424,85,24))
            self.assertEqual(rect(YARD_TITLE), (origin+29,605,210,20))
            for i, y in enumerate((429,460,491)):
                for slot in (BAR+i, YARD_CLICK+i):
                    self.assertEqual(rect(slot), (origin+30,200+y,210,28))
                self.assertEqual(rect(DESTINATION+i), (origin+30,204+y,210,20))
            self.click(origin+64, 436)  # arrow, outside both click targets
            for i in range(20, 63):
                self.assertEqual(self.get(self.exports["commands"]+4*i,"I"),0)

    def test_drag_out_and_ownership_change(self):
        self.click(499, 642)
        row = self.widget(FIRST_CLICK)
        x, y = self.get(row + 0x18, "i") + 5, self.get(row + 0x1c, "i") + 5
        self.send(0xc8, 0, 0, x, y)
        self.send(0xc8, 1, 1, x, y)
        self.send(0xc8, 2, 0, x + 215, y)
        self.assertEqual(self.get(self.exports["commands"] + 80, "I"), 0)
        self.owner = PLAYER + 256
        self.click(x, y)
        self.assertEqual(self.get(self.exports["commands"] + 80, "I"), 0)
        self.assertEqual(self.get(self.last + 0x60, "I"), 0)
