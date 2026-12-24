"""Pure data checks and optional in-memory AMD64 checks using a Food 0.6 copy."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import alcohol_data as alcohol
from anno1503_overhaul.food_artwork import _chunk
from anno1503_overhaul.food_supply import relocation_entries
from anno1503_overhaul.world_native import checksum
from anno1503_overhaul.world_runtime_build import PE

FOOD = Path(os.environ.get("ANNO_ALCOHOL_FOOD", ROOT / ".local/game-copies/Food 0.6 Development"))
ALCOHOL = b"ALKOHOL\0UNUSED\0"
BEER = b"BEER\0UNUSED\0".ljust(15, b"\0")
RUM = b"RUM\0UNUSED\0".ljust(15, b"\0")


def producer(ident, ingredient, unlock, ware=ALCOHOL):
    return _chunk("ENTRY", struct.pack("<II", 0, ident)
                  + _chunk("PRODTYPE", b"HANDWERK\0")
                  + _chunk("INFRAMIN", b"INFRA_STUFE_" + unlock + b"\0")
                  + _chunk("WARE", ware)
                  + _chunk("ROHSTOFF", ingredient + b"\0UNUSED\0"))


def archive(entries):
    return _chunk("ANLAGEN", b"".join(entries))


class ProductionTests(unittest.TestCase):
    def test_only_two_named_recipes_change(self):
        fixed = [producer(i, b"OTHER", b"1B") for i in (809, 1335, 1336, 3857, 3872)]
        source = archive([*fixed, producer(1013, b"ZUCKER", b"3B"),
                          producer(1014, b"HOPFEN", b"2G")])
        expected = archive([*fixed, producer(1013, b"ZUCKER", b"3B", RUM),
                            producer(1014, b"HOPFEN", b"2G", BEER)])
        self.assertEqual(len(source), len(expected))
        self.assertEqual(alcohol._buildings(source), expected)

    def test_reject_ambiguous_or_mismatched_recipes(self):
        brewery = producer(1014, b"HOPFEN", b"2G")
        distillery = producer(1013, b"ZUCKER", b"3B")
        for entries in ([distillery], [brewery, distillery, brewery],
                        [brewery, producer(1013, b"HOPFEN", b"3B")],
                        [brewery, producer(1013, b"ZUCKER", b"2G")],
                        [brewery, producer(1013, b"ZUCKER", b"3B", BEER)]):
            with self.assertRaises(ValueError):
                alcohol._buildings(archive(entries))

    def test_region_pins_match_the_preserved_archive_recipe(self):
        recipe = json.loads((ROOT / "legacy/food_overhaul/food_patch.json").read_bytes())
        self.assertEqual(alcohol.OUTPUT_REGION_SHA256.keys(), {r["name"] for r in recipe["archives"]})
        for item in recipe["archives"]:
            name = item["name"]
            self.assertEqual(alcohol.FOOD_FILES[name]["offset"], item["region_offset"])
            self.assertEqual(alcohol._FOOD_REGIONS[name], (item["region_size"], item["after_sha256"]))

    def test_distinct_drink_prices_keep_modifiers_and_resident_needs(self):
        block = (b"  Id:       ALKOHOL\r\n  BauFirst: INFRA_STUFE_1C\r\n"
                 b"  Preis:    50\r\n  Bonus: 5, STEPPE\r\n  PreisLevel: 0,5,10\r\n\r\n")
        tail = b"  Id:       WIRTSHAUS\r\n[BGRUPPE]\r\n  Ware: WIRTSHAUS\r\n[BAUSTUFEN]\r\n"
        source = block + tail
        expected = (block + block.replace(b"ALKOHOL", b"BEER").replace(b"1C", b"2G").replace(b"50", b"55")
                    + block.replace(b"ALKOHOL", b"RUM").replace(b"1C", b"3B").replace(b"50", b"60") + tail)
        with self.assertRaisesRegex(ValueError, "base price"):
            alcohol._prices(source.replace(b"50", b"51"))
        name = "Data/BGruppen.dat"
        pin = {"after_size": len(source), "after_sha256": sha256(source).hexdigest()}
        with patch.dict(alcohol.FOOD_FILES, {name: pin}):
            with self.assertRaisesRegex(ValueError, "derivative"):
                alcohol.transform(name, source)
            with patch.dict(alcohol.OUTPUT_SHA256, {name: sha256(expected).hexdigest()}):
                self.assertEqual(alcohol.transform(name, source), expected)
                with self.assertRaises(ValueError):
                    alcohol.transform(name, source.replace(b"50", b"51"))

    def test_refuse_mutable_unknown_or_unverified_data(self):
        for name, value in (("AnnoGame.dll", bytearray(1)), ("Other.dll", b""),
                            ("Anlagen.classic", b"short"), ("View.dll", b"")):
            with self.assertRaises(ValueError):
                alcohol.transform(name, value)


def original(name):
    path = FOOD / name
    if not path.is_file():
        raise unittest.SkipTest("The optional local Food 0.6 copy is unavailable.")
    return path.read_bytes()


def parse_drink_prices(vm, base, stack, frame, game, goods, names):
    """Run the WAREN parser on the actual three new-world price definitions.

    Start after the native reader clears the price table. Emulate only the
    C library imports for ASCII classification, equality and decimal numbers.
    """
    import unicorn as U
    from unicorn import x86_const as X

    def crt(machine, address, size, context):
        first = machine.reg_read(X.UC_X86_REG_RCX)
        second = machine.reg_read(X.UC_X86_REG_RDX)
        if address == 0x3100D290:  # isalpha
            result = bytes([first & 255]).isalpha()
        elif address == 0x3100D298:  # isalnum
            result = bytes([first & 255]).isalnum()
        elif address == 0x3100D280:  # strcmp
            result = machine.mem_read(first, 32).split(b"\0")[0] != machine.mem_read(second, 32).split(b"\0")[0]
        else:  # strtol
            token = re.match(rb"\d+", machine.mem_read(first, 32)).group()
            result = int(token)
            machine.mem_write(second, struct.pack("<Q", first + len(token)))
        machine.reg_write(X.UC_X86_REG_RAX, int(result))

    for slot in (0x280, 0x290, 0x298, 0x198):
        pointer = 0x3100D000 + slot
        vm.mem_write(base + 0x1F000 + slot, struct.pack("<Q", pointer))
        vm.mem_write(pointer, b"\xc3")
    vm.hook_add(U.UC_HOOK_CODE, crt, begin=0x3100D000, end=0x3100DFFF)
    filename = "Data/BGruppen.dat"
    data = alcohol.transform(filename, original(filename))
    records = data[data.index(b"  Id:       ALKOHOL"):data.index(b"  Id:       SALZ")]
    vm.mem_write(names, records + b"[BGRUPPE]\r\n")
    vm.mem_write(goods, bytes(96 * 26))
    vm.mem_write(frame + 0x7C8, struct.pack("<Q", game))
    vm.mem_write(frame - 0x58, struct.pack("<Q", goods))
    for register, value in (
        (X.UC_X86_REG_RSP, stack), (X.UC_X86_REG_RBP, frame), (X.UC_X86_REG_RBX, names),
        (X.UC_X86_REG_R13, game), (X.UC_X86_REG_R12, goods), (X.UC_X86_REG_R14, 0x200000002000801),
    ):
        vm.reg_write(register, value)
    vm.emu_start(base + 0x1B252, base + 0x1BC7D, count=500000)
    if vm.reg_read(X.UC_X86_REG_RIP) != base + 0x1BC7D:
        raise AssertionError("The native price parser did not consume the drink definitions.")


class LocalDataTests(unittest.TestCase):
    def test_reversible_regions_match_complete_derivatives_and_reject_wrong_preimages(self):
        for name, digest in alcohol.OUTPUT_REGION_SHA256.items():
            path = FOOD / name
            if not path.is_file():
                self.skipTest("The optional local Food 0.6 copy is unavailable.")
            offset = alcohol.FOOD_FILES[name]["offset"]
            size, _ = alcohol._FOOD_REGIONS[name]
            with path.open("rb") as source:
                source.seek(offset)
                data = source.read(size)
            result = alcohol.transform_region(name, offset, data)
            self.assertEqual(sha256(result).hexdigest(), digest)
            self.assertEqual(len(result), size)
            for position, payload in ((offset + 1, data), (offset, data[:-1]), (offset, result)):
                with self.assertRaises(ValueError):
                    alcohol.transform_region(name, position, payload)

    def test_real_archives_change_nothing_outside_the_two_output_fields(self):
        # Absolute WARE offsets from independently inspected compiled entries.
        for name, brewery, distillery in (
            ("Anlagen.dat", 1096789, 1087821),
            ("Anlagen.classic", 1076390, 1067422),
            ("Anlagen.addon", 1141984, 1133016),
        ):
            with self.subTest(name=name):
                data = original(name)
                result = alcohol.transform(name, data)
                self.assertEqual(len(data), len(result))
                for pos, expected in ((brewery, BEER), (distillery, RUM)):
                    self.assertEqual(data[pos:pos + 15], ALCOHOL)
                    self.assertEqual(result[pos:pos + 15], expected)
                old, new = memoryview(data), memoryview(result)
                for a, b in ((0, distillery), (distillery + 15, brewery), (brewery + 15, len(data))):
                    self.assertTrue(old[a:b] == new[a:b], f"Unrelated bytes changed in {name}")
                del data, result, old, new

    def test_real_household_sections_unchanged(self):
        name = "Data/BGruppen.dat"
        data = original(name)
        header, residents = alcohol.transform(name, data).split(b"[BGRUPPE]")
        self.assertEqual(residents, data.split(b"[BGRUPPE]")[1])
        for good, stage in ((b"ALKOHOL", b"1C"), (b"BEER", b"2G"), (b"RUM", b"3B")):
            self.assertEqual(header.count(b"Id:       " + good + b"\r\n  BauFirst: INFRA_STUFE_" + stage), 1)
        # Match the two owner unlock flags used by Tavern sales and porters
        # to the actual population thresholds, including the no-Brewery path.
        stages = [line.split()[1:] for line in residents.splitlines() if line.strip().startswith(b"Stufe:")]
        self.assertEqual(stages[10], [b"INFRA_STUFE_2G,", b"1,", b"360"])
        self.assertEqual(stages[12], [b"INFRA_STUFE_3B,", b"2,", b"200"])

    def test_pe_adds_two_relocations_and_preserves_every_instruction(self):
        name = "AnnoGame.dll"
        data = original(name)
        output = alcohol.transform(name, data)
        before, after = PE(data), PE(output)
        self.assertEqual(len(data), len(output))
        self.assertEqual(after.unpack("<I", after.optional + 64), (checksum(output),))
        self.assertEqual(before.image_size, after.image_size)
        self.assertEqual(relocation_entries(after), relocation_entries(before) | {0x22490, 0x22498})
        for section in before.sections:
            if section["flags"] & 0x20000000:
                region = (section["rva"], section["virtual"])
                self.assertEqual(before.read(*region), after.read(*region))

    def test_native_lookup_and_both_resource_readers_under_aslr(self):
        name = "AnnoGame.dll"
        image = PE(alcohol.transform(name, original(name)))
        try:
            import unicorn as U
            from unicorn import x86_const as X
        except ImportError as exc:
            self.skipTest(str(exc))
        preferred, = image.unpack("<Q", image.optional + 24)
        for base in (preferred, preferred + 0x100000000):
            vm = U.Uc(U.UC_ARCH_X86, U.UC_MODE_64)
            vm.mem_map(base, image.image_size)
            for section in image.sections:
                rva = section["rva"]
                vm.mem_write(base + rva, image.read(rva, section["raw_size"]))
            for rva in relocation_entries(image):
                pointer, = struct.unpack("<Q", image.read(rva, 8))
                vm.mem_write(base + rva, struct.pack("<Q", pointer + base - preferred))
            stack, frame, game = 0x31006000, 0x31006400, 0x31008000
            vtable, definition, names, goods = 0x31009000, 0x3100A000, 0x3100B000, 0x3100C000
            vm.mem_map(0x31000000, 0x10000)
            vm.mem_write(definition + 0x10, struct.pack("<Q", game))
            vm.mem_write(game, struct.pack("<Q", vtable))
            vm.mem_write(vtable + 0x98, struct.pack("<Q", base + 0xE3D0))

            def execute(start, end):
                vm.emu_start(base + start, base + end, count=50000)
                self.assertEqual(vm.reg_read(X.UC_X86_REG_RIP), base + end)

            for good, key in ((29, b"ALKOHOL"), (40, b"KART2"), (53, b"KANONESHIP"),
                              (54, b"BEER"), (55, b"RUM"), (76, b"WIRTSHAUS")):
                with self.subTest(base=hex(base), good=good):
                    # The game's public name lookup and two reverse searches.
                    vm.reg_write(X.UC_X86_REG_RSP, stack - 8)
                    vm.mem_write(stack - 8, struct.pack("<Q", base + 0x1000))
                    vm.reg_write(X.UC_X86_REG_EDX, good)
                    execute(0x199E0, 0x1000)
                    pointer = vm.reg_read(X.UC_X86_REG_RAX)
                    self.assertEqual(vm.mem_read(pointer, len(key) + 1), key + b"\0")

                    # BGruppen Id field, after the token has been read.
                    vm.reg_write(X.UC_X86_REG_RSP, stack)
                    vm.reg_write(X.UC_X86_REG_RBP, frame)
                    vm.reg_write(X.UC_X86_REG_R13, game)
                    vm.reg_write(X.UC_X86_REG_R12, goods)
                    vm.mem_write(stack + 0x40, key + b"\0")
                    execute(0x1B390, 0x1B406)
                    self.assertEqual(vm.reg_read(X.UC_X86_REG_R15), goods + 26 * good)
                    self.assertEqual(vm.mem_read(goods + 26 * good, 1), bytes([good]))

                    # ANLAGEN WARE, after reading the two-name chunk.
                    payload = {54: BEER, 55: RUM}.get(good, key + b"\0UNUSED\0")
                    vm.mem_write(names, payload)
                    vm.mem_write(definition + 0x20E, b"\xff\xff")
                    for register, value in (
                        (X.UC_X86_REG_RBX, 0), (X.UC_X86_REG_RSI, definition),
                        (X.UC_X86_REG_R14, names), (X.UC_X86_REG_R12, names + len(payload)),
                        (X.UC_X86_REG_R15, 0), (X.UC_X86_REG_R13, 0xFFFFFFFFFFFFFFFF),
                    ):
                        vm.reg_write(register, value)
                    execute(0x3F50, 0x4193)
                    self.assertEqual(vm.mem_read(definition + 0x20E, 2), bytes([good, 0]))

            parse_drink_prices(vm, base, stack, frame, game, goods, names)
            for good, stage, p in ((29, 3, 50), (54, 10, 55), (55, 12, 60)):
                expected = (good, 0, stage, 255, p, p, p, p+5, p+5, p+5, p, 0, 5, 10, 0)
                self.assertEqual(struct.unpack("<4B11H", vm.mem_read(goods + 26 * good, 26)), expected)


if __name__ == "__main__":
    unittest.main()
