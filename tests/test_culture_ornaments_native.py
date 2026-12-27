"""Read-only native Ornaments fixtures using local, pre-Culture host copies.

Set ANNO_CULTURE_STOCK and/or ANNO_CULTURE_FOOD to the matching game roots.
Only the AMD64 instruction checks require Unicorn.
"""

import os
from dataclasses import replace
from pathlib import Path
from struct import iter_unpack, pack, unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul import food_world_runtime, world_options_build, world_runtime_build
from anno1503_overhaul.culture_buildings import compose, culture_menu as cm, full_cultures, menu
from anno1503_overhaul.culture_buildings.fountain import entry_fields, read_entries
from anno1503_overhaul.culture_buildings.waterfront import GAME_OUTPUTS
from anno1503_overhaul.food_world_policy import FOOD_FILES
from anno1503_overhaul.world_runtime_build import PE


BASE, STACK, VIEW = 0x181000000, 0x28008000, 0x28010000
# Native flag, table RVA, physical slot count, free link slot, thumbnail slots.
# Classic's last three empty cells have no art before the next group starts.
GRIDS = ((0, 0xCB540, 24, 18, 21), (2, 0xCB040, 32, 30, 32))


def hosts():
    found = False
    for food, variable in ((False, "ANNO_CULTURE_STOCK"), (True, "ANNO_CULTURE_FOOD")):
        if os.environ.get(variable):
            found = True
            root = Path(os.environ[variable])
            key = "after_sha256" if food else "before_sha256"
            yield food, root, menu._verified_source(root / "View.dll", {FOOD_FILES["View.dll"][key]})
    if not found:
        raise unittest.SkipTest("Set ANNO_CULTURE_STOCK or ANNO_CULTURE_FOOD to a local fixture.")


def mapped_view(image):
    try:
        import unicorn as U
        from unicorn import x86_const as X
    except ImportError as error:
        raise unittest.SkipTest(str(error)) from error
    vm = U.Uc(U.UC_ARCH_X86, U.UC_MODE_64)
    vm.mem_map(BASE, image.image_size)
    for section in image.sections:
        vm.mem_write(BASE + section["rva"], image.read(section["rva"], section["raw_size"]))
    vm.mem_map(STACK - 0x8000, 0x30000)
    vm.reg_write(X.UC_X86_REG_RSP, STACK)
    vm.reg_write(X.UC_X86_REG_RSI, VIEW)
    return vm, X


def resume(site):
    offset, preimage = site
    return offset + len(bytes.fromhex(preimage))


class NativeOrnamentsTests(unittest.TestCase):
    selector = cm._selector(full_cultures.categories())

    def select(self, vm, X, flags, size, art, tooltip):
        # Execute the native mode selection and stop before the grid builder.
        vm.reg_write(X.UC_X86_REG_EAX, flags)
        vm.emu_start(BASE + 0x35D6E, BASE + 0x35DC8, count=200)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), BASE + 0x35DC8)
        entries = vm.reg_read(X.UC_X86_REG_RBX)
        self.assertEqual(vm.reg_read(X.UC_X86_REG_EDI), size)
        self.assertEqual(unpack("<QI", vm.mem_read(STACK + 0x20, 12)), (entries, size))
        for reg, key in ((X.UC_X86_REG_RDX, art), (X.UC_X86_REG_R8, tooltip)):
            self.assertEqual(vm.mem_read(vm.reg_read(reg), len(key) + 1), key.encode("ascii") + b"\0")
        return entries

    def test_native_selection_and_empty_slots(self):
        for food, _, source in hosts():
            vm, X = mapped_view(PE(source))
            for flags, table, count, slot, _ in GRIDS:
                with self.subTest(food=food, flags=flags):
                    suffix = "_ADDON" if flags else ""
                    address = self.select(vm, X, flags, count, "THUMBNAILZIERDE" + suffix,
                                          "TOOLTIP:BAUMENU_WIGWAMS" + suffix)
                    self.assertEqual(address, BASE + table)
                    rows = list(iter_unpack("<II", vm.mem_read(address, count * 8)))
                    self.assertTrue(all(art == 0 for _, art in rows))
                    self.assertTrue(all(ident != 1 for ident, _ in rows[:slot]))
                    tail = (1, 1) if flags else (1, 1330, 2564, 1, 1, 1)
                    self.assertEqual(tuple(ident for ident, _ in rows[slot:]), tail)

    def test_three_art_states_per_physical_slot(self):
        for food, root, _ in hosts():
            for path in menu.INDEX_HASHES:
                with self.subTest(food=food, atlas=path):
                    key = "after_sha256" if food else "before_sha256"
                    source = menu._verified_source(root / path, {FOOD_FILES[path.as_posix()][key]})
                    index = dict(menu.formats._access(source))
                    changes = set()
                    for flags, _, _, slot, covered in GRIDS:
                        first = index["THUMBNAILZIERDE_ADDON" if flags else "THUMBNAILZIERDE"]
                        limit = min(offset for offset in index.values() if offset > first)
                        self.assertEqual(limit - first, covered * 3)
                        self.assertLess(slot, covered)
                        changes.update(first + slot * 3 + n for n in range(3))
                    atlas = path.with_suffix(".tex")
                    tex = menu._verified_source(root / atlas, {FOOD_FILES[atlas.as_posix()][key]})
                    _, output = cm._texture_selector(source, tex, self.selector)
                    original = menu.formats._frames(tex)
                    patched = menu.formats._frames(output)
                    self.assertEqual({i for i in original if original[i] != patched[i]}, changes)

    def test_all_navigation_definitions_are_available_in_every_world(self):
        for food, root, _ in hosts():
            for archive in compose.ARCHIVES:
                with self.subTest(food=food, archive=archive):
                    definitions = read_entries(root / archive)
                    for ident in {*self.selector.navigation_ids, cm.PREVIOUS_ID, cm.NEXT_ID}:
                        fields = entry_fields(definitions[ident])
                        self.assertEqual(fields[b"INFRAMIN"], b"INFRA_EVER\0")
                        self.assertIn(fields[b"PRODTYPE"], (b"PIONIER\0", b"SIEDLER\0", b"BUERGER\0"))

    def test_single_player_world_settings_preserves_imports_and_food_hooks(self):
        header = "developer/source/engine_resume/ai_loader/visibility_native_pins.h"
        for food, root, source in hosts():
            with self.subTest(food=food):
                pins = food_world_runtime.HOST_SHA256 if food else world_runtime_build.STOCK_SHA256
                images = {"View.dll": source, "AnnoScene.dll": (root / "AnnoScene.dll").read_bytes()}
                imports = world_options_build.verify_import_visibility_preimages(images, pins)
                proof = dict(visibility_runtime_module_pins=pins, visibility_import_dispatch=imports)
                names = ("View.dll", "AnnoGame.dll")
                files = {header: b"\n".join(world_runtime_build._c_digest(pins[name]) for name in names)}
                world_options_build._culture_visibility(files, proof, root, food_overhaul=food)
                expected = {"View.dll": compose.CULTURE_VIEW_SHA256[food], "AnnoGame.dll": GAME_OUTPUTS[food][1]}
                self.assertEqual(files[header], b"\n".join(world_runtime_build._c_digest(expected[name]) for name in names))
                self.assertEqual(proof["visibility_runtime_module_pins"], {**pins, **expected})
                self.assertEqual(proof["visibility_import_dispatch"]["import_dispatch_preimages"],
                                 imports["import_dispatch_preimages"])
                self.assertIs(proof["culture_view_coexistence"]["preserved_food_household"],
                              True if food else None)
                self.assertEqual(proof["culture_game_coexistence"], dict(base_sha256=pins["AnnoGame.dll"],
                                  composed_sha256=expected["AnnoGame.dll"]))
                with self.assertRaisesRegex(ValueError, "exact base View"):
                    compose.derive_view(source, food_overhaul=not food)

    def test_unknown_grid_is_rejected_even_if_the_link_is_still_empty(self):
        for food, _, source in hosts():
            for flags, table, *_ in GRIDS:
                with self.subTest(food=food, flags=flags):
                    damaged = bytearray(source)
                    damaged[PE(source).offset(table, 1)] ^= 1
                    with self.assertRaisesRegex(ValueError, "Ornaments grid"):
                        cm._build_view(bytes(damaged), self.selector.grids, selector=self.selector)

    def test_open_every_page_and_return_to_the_correct_native_grid(self):
        for food, _, source in hosts():
            image = PE(compose.derive_view(source, food_overhaul=food))
            self.replay_menu(food, source, image, self.selector)

    def test_reload_and_submenu_changes_detach_each_old_button_once(self):
        for food, _, source in hosts():
            image = PE(compose.derive_view(source, food_overhaul=food))
            vm, X = mapped_view(image)
            from unicorn import UC_HOOK_CODE
            state = BASE + next(section["rva"] for section in image.sections if section["name"] == ".venvars")
            grid, layer, slots, buttons, table, reset, detach, release = (
                VIEW + i * 0x1000 for i in range(1, 9))
            vm.mem_write(BASE + 0xA1050, pack("<Q", BASE + 0x1600))  # Native trace callback.
            vm.mem_write(VIEW + 0x750, pack("<QQ", grid, grid + 8))
            vm.mem_write(VIEW + 0x6C8, pack("<Q", layer))
            vm.mem_write(grid, pack("<Q", grid))
            vm.mem_write(layer, pack("<Q", layer))
            # Run native CLEAR_GRID, including child enumeration and removal.
            # The UI and allocator callbacks only record their arguments.
            for address, target in (
                (grid + 0x48, BASE + 0xD530), (grid + 0x60, BASE + 0xD350),
                (grid + 0x70, BASE + 0xD270), (grid + 0x160, BASE + 0xD4B0),
                (table + 0x30, BASE + 0x3620), (table + 0x60, BASE + 0x1600),
                (table + 0x100, BASE + 0x3640), (grid + 0x140, reset),
                (layer + 0x108, detach), (table + 0x18, release),
            ):
                vm.mem_write(address, pack("<Q", target))
            events = []
            for callback, register in ((reset, X.UC_X86_REG_R8), (detach, X.UC_X86_REG_RDX),
                                       (release, X.UC_X86_REG_RCX)):
                vm.mem_write(callback, b"\xc3")
                vm.hook_add(UC_HOOK_CODE, lambda cpu, addr, size, reg: events.append((addr, cpu.reg_read(reg))),
                            register, begin=callback, end=callback)

            def rebind(world, *, submenu=False):
                # Direct calls enter with a return address. FLUSH starts in
                # the dispatcher's already aligned frame and makes that call.
                vm.reg_write(X.UC_X86_REG_RSP, STACK if submenu else STACK - 8)
                if submenu:
                    vm.mem_write(state, pack("<QQii", VIEW, world, 0, 1))
                    vm.reg_write(X.UC_X86_REG_RBX, VIEW)
                    start = cm.FLUSH[0]
                else:
                    vm.reg_write(X.UC_X86_REG_RCX, VIEW)
                    vm.reg_write(X.UC_X86_REG_RDX, world)
                    start = cm.REBUILD_GRID
                # Stop before binding the new world, or on native teardown's return.
                stop = BASE + 0x35D22
                vm.mem_write(STACK - 8, pack("<Q", stop))
                vm.emu_start(BASE + start, stop, count=20000)
                self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), stop)

            rebind(VIEW)  # First construction has no children.
            self.assertEqual(events, [])
            for count, world, submenu in ((32, VIEW, False), (24, VIEW, True), (32, 0, False)):
                with self.subTest(food=food, count=count, world=world, submenu=submenu):
                    children = [buttons + i * 16 for i in range(count)]
                    vm.mem_write(grid + 0x98, pack("<QQ", slots, slots + count * 8))
                    vm.mem_write(slots, b"".join(pack("<Q", child) for child in children))
                    for child in children:
                        vm.mem_write(child, pack("<QQ", table, child + 8))
                    rebind(world, submenu=submenu)
                    self.assertEqual(vm.mem_read(slots, count * 8), bytes(count * 8))
                    expected = [(reset, 4)]
                    for child in children:
                        expected.extend(((detach, child + 8), (release, child)))
                    self.assertEqual(events, expected)
                    events.clear()
                    rebind(VIEW)  # An empty retained vector must not be freed again.
                    self.assertEqual(events, [])

    def test_native_well_cursor_substitution(self):
        # AnnoFrame adjusts the virtual base and stores the command word at
        # -0x1c20 - 0x2c. Research 52 replaces BRUNNEN clicks with ID 1342.
        for food, root, _ in hosts():
            frame = PE((root / "AnnoFrame.dll").read_bytes())
            for rva, expected in (
                (0xD664, "486341fc482bc8e950f3ffff"),
                (0xC9C0, "83fa05740c4881c1e0e3ffffe99fb6ffff"),
                (0x8070, "40534883ec20488bd985d27422"),
                (0x809F, "410fb7d0668951d4"),
                (0x80C5, "83f8417529"),
                (0x80D7, "ba34000000488bc84c8b0041ff5010a8027409b83e050000668943d4"),
            ):
                with self.subTest(food=food, rva=hex(rva)):
                    self.assertEqual(frame.read(rva, len(expected) // 2).hex(), expected)

    def test_only_substituted_cultural_well_clicks_restore_their_model(self):
        wells = tuple(full_cultures.WORK_IDS[i] for i in (3007, 3507, 3708, 3962, 3971))
        for food, root, source in hosts():
            vm, X = mapped_view(PE(compose.derive_view(source, food_overhaul=food)))
            definition, cursor, table, thunk = (VIEW + i for i in (0x2000, 0x6000, 0x7000, 0x8000))
            setter = PE((root / "AnnoFrame.dll").read_bytes()).read(0xD664, 12)
            command = cursor - 16 - 0x1C4C
            vm.reg_write(X.UC_X86_REG_RDI, definition)
            vm.mem_write(VIEW + 0x818, pack("<Q", cursor))
            vm.mem_write(cursor - 4, pack("<iQ", 16, table))
            vm.mem_write(table + 0xC8, pack("<Q", thunk))

            def check(ident, expected, *, selected=1342, kind=0x41, mismatch=None):
                with self.subTest(food=food, ident=ident, selected=selected, kind=kind, mismatch=mismatch):
                    vm.mem_write(definition + 8, pack("<H", ident))
                    vm.mem_write(definition + 0x18, pack("<H", kind))
                    vm.mem_write(thunk, setter)
                    if mismatch is not None:
                        vm.mem_write(thunk + mismatch, b"\x90")
                    # Preserve the neighboring command flags as well as the cursor pointer.
                    vm.mem_write(command, pack("<HH", selected, 0xA55A))
                    vm.reg_write(X.UC_X86_REG_RAX, 0)
                    vm.emu_start(BASE + cm.CURSOR[0], BASE + resume(cm.CURSOR), count=100)
                    self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), BASE + resume(cm.CURSOR))
                    self.assertEqual(vm.reg_read(X.UC_X86_REG_RAX), cursor)
                    self.assertEqual(vm.mem_read(command, 4), pack("<HH", expected, 0xA55A))

            for ident in wells:
                check(ident, ident)
            for ident in (1341, 1342, 3007, 3507, 3708, 3962, 3971):
                check(ident, 1342)
            check(wells[0], 1341, selected=1341)
            check(wells[0], 1342, kind=0x40)
            for offset in (0, 4, 8):
                check(wells[0], 1342, mismatch=offset)

    def test_paginated_modes_and_context_specific_navigation(self):
        first, second, *_ = full_cultures.categories()
        prototype = first.buildings[0]
        # The emulation checks routing and selection without placing the
        # synthetic buildings.
        items = tuple(replace(prototype, ident=2910 + i, alternate_ids=()) for i in range(61))
        functional = tuple(replace(prototype, ident=3100 + i, alternate_ids=()) for i in range(61))
        selector = cm._selector((replace(first, buildings=items, functional=functional), second))
        for food, _, source in hosts():
            image = PE(cm._build_view(source, selector.grids, selector=selector))
            self.replay_menu(food, source, image, selector)

    def replay_menu(self, food, source, image, selector):
        vm, X = mapped_view(image)
        state = BASE + next(section["rva"] for section in image.sections if section["name"] == ".venvars")
        vm.mem_write(VIEW, pack("<Q", BASE + cm.ORNAMENTS_VTABLE))
        # Exercise page routing independently of the native rebuild tested above.
        vm.mem_write(BASE + cm.REBUILD_GRID, b"\xc3")

        def execute(site, end):
            vm.emu_start(BASE + site[0], BASE + end, count=200)
            self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), BASE + end)

        def click(ident, page=None, *, right=False, view=VIEW):
            vm.reg_write(X.UC_X86_REG_RBX, view)
            vm.reg_write(X.UC_X86_REG_RDI, 2 if right else 1)
            vm.mem_write(STACK + 0x38, pack("<I", ident))
            if page is None:
                execute(cm.CLICK, resume(cm.CLICK))  # Ordinary construction.
                self.assertEqual(unpack("<i", vm.mem_read(state + 20, 4))[0], -1)
                return
            execute(cm.CLICK, cm.EXIT_CLICK)
            if right:
                self.assertEqual(unpack("<i", vm.mem_read(state + 20, 4))[0], -1)
                return
            self.assertEqual(unpack("<i", vm.mem_read(state + 20, 4))[0], page)
            execute(cm.FLUSH, resume(cm.FLUSH))
            self.assertEqual(unpack("<ii", vm.mem_read(state + 16, 8)), (page, -1))
            if page:
                grid = selector.grids[page - 1]
                # A partial final row clips the Back button's hit area.
                # Check all eight rows, including transitions back to Modes.
                address = self.select(vm, X, flags, 32, grid.art, grid.tooltip)
                slots = list(iter_unpack("<II", vm.mem_read(address, 32 * 8)))
                active = [(cell.ident, 0) for cell in grid.cells]
                self.assertEqual(slots[:len(active)], active)
                self.assertEqual(slots[len(active):], [(1, 0)] * (32 - len(active)))

        for flags, table, count, slot, _ in GRIDS:
            with self.subTest(food=food, flags=flags):
                vm.reg_write(X.UC_X86_REG_RBX, VIEW + 0x8000 + flags * 8)
                execute(cm.CAPTURE, resume(cm.CAPTURE))
                self.assertEqual(unpack("<ii", vm.mem_read(state + 16, 8)), (0, -1))
                expected = bytearray(PE(source).read(table, count * 8))
                expected[slot * 8:slot * 8 + 4] = pack("<I", cm.SELECTOR_ID)
                self.assertEqual(image.read(table, count * 8), expected)
                for ident, _ in iter_unpack("<II", expected):
                    if ident not in (1, cm.SELECTOR_ID):
                        click(ident)
                click(cm.SELECTOR_ID, view=VIEW + 0x4000)
                click(cm.DECORATIVE_ID)
                click(cm.SELECTOR_ID, 1)
                modes = selector.grids[0]
                for mode in modes.cells[:-1]:
                    index_page = selector.routes[(1, mode.ident)]
                    click(mode.ident, index_page, right=True)
                    click(mode.ident, index_page)
                    index = selector.grids[index_page - 1]
                    click(cm.ORNAMENTS_ID)  # Back to native Ornaments is absent on a culture index.
                    for link in index.cells[:-1]:
                        page = selector.routes[(index_page, link.ident)]
                        click(link.ident, page)
                        visited = []
                        while True:
                            visited.append(page)
                            grid = selector.grids[page - 1]
                            for cell in grid.cells:
                                if (page, cell.ident) not in selector.routes:
                                    click(cell.ident)
                                elif cell.ident in (cm.HOUSING_ID, cm.TRADE_ID):
                                    subpage = selector.routes[page, cell.ident]
                                    click(cell.ident, subpage)
                                    for choice in selector.grids[subpage - 1].cells[:-1]:
                                        click(choice.ident)
                                    click(cm.SELECTOR_ID, page)
                            if (page, cm.NEXT_ID) not in selector.routes:
                                break
                            next_page = selector.routes[(page, cm.NEXT_ID)]
                            click(cm.NEXT_ID, next_page)
                            page = next_page
                        for previous_page in reversed(visited[:-1]):
                            click(cm.PREVIOUS_ID, previous_page)
                        click(cm.SELECTOR_ID, index_page)
                    click(cm.SELECTOR_ID, 1)
                click(cm.ORNAMENTS_ID, 0)
                suffix = "_ADDON" if flags else ""
                address = self.select(vm, X, flags, count, "THUMBNAILZIERDE" + suffix,
                                      "TOOLTIP:BAUMENU_WIGWAMS" + suffix)
                self.assertEqual(address, BASE + table)
                click(cm.SELECTOR_ID, 1)  # The next world must start on its own native grid.
