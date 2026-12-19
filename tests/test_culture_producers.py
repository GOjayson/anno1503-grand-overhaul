"""Protect the native five-slot producer table in all Culture Building profiles."""

from collections import defaultdict
from hashlib import sha256
import os
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.fountain import _chunk, _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.full_cultures import WORK_IDS, archive_entries
from anno1503_overhaul.culture_buildings.functional import FUNCTIONAL
from anno1503_overhaul.world_runtime_build import PE


# AnnoGame type lookup at 0x19470: the two ranges examined during native
# producer registration (0xd740–0xd757) are 1–32 and 225–256 inclusive.
PRODUCER_TYPES = frozenset(b"""
    HANDWERK PLANTAGE MINE WEIDETIER JAGDHAUS FISCHER WERFT STEINMETZ UNIVERSAL
    SCHAFFARM KANONENBAU HANDWERKDUAL STEINBRUCH EISLOCH WALFAENGER PELZJAEGER
    HANDWERKWAFFEN ROHSTOFF ROHSTWACHS ROHSTDUERR
""".split())
# Native raw-material slots 56-75 retain only their first indexed producer.
# Names come from AnnoGame's ware lookup at 0x199e0; the registration branches
# at 0xd790 and 0xd7f0 check these numeric IDs separately.
SINGLETON_WARES = frozenset(b"""
    GETREIDE TABAKBAUM GEWUERZBAUM FLACHSBAUM ZUCKERROHR BAUMWOLLE WEINTRAUBEN
    KAKAOBAUM HOPFENBAUM SEIDENRAUPE FARBBAUM KR\xc4UTER KARTOFFEL GRAS BAUM FISCH EISFISCH
""".split())
REGISTERED_WARES = SINGLETON_WARES | frozenset(b"""
    EISENERZ GOLD SALZSTEIN EDELSTEINE STEINE MAMORSTEIN WOLLE ZUCKER TABAK
    FLEISCH KORN MEHL EISEN FLACHS HOPFEN TIERHAEUTE SEILE SEIDE FARBSTOFFE
    WALSPECK HOLZKOHLE NAHRUNG LEDER SALZ ALKOHOL TABAKWAREN GEWUERZE
    HEILKRAEUTER STOFFE SEIDESTOFFE LAMPENOEL KLEIDUNG SCHMUCK PELZE WEIN
    WERKZEUG HOLZ ZIEGEL MAMOR SCHWERT BOGEN ARMBRUST MUSKETE RUESTUNG LANZE
    AXT KANONESHIP WIRTSHAUS BADEHAUS THEATER KLINIK SCHULE HOCHSCHULE KAPELLE
    KIRCHE KATHETRALE PARK BIBLIOTHEK FEUERWEHR GERICHT GALGEN
    WILD2 BROT2 KART2 MEAT2
""".split())
PLAYER_MASK = 0x2
RECORD_SIZE = 0xa8
SLOT_SIZE = 0x20
COUNT_OFFSET = 0xa0
MAX_PRODUCERS = COUNT_OFFSET // SLOT_SIZE


def producers_by_ware(entries):
    """Mirror the native output-ware scan for ordinary player producers."""
    outputs = defaultdict(list)
    for ident, entry in sorted(entries.items()):
        fields = entry_fields(entry)
        if fields[b"PRODTYPE"].rstrip(b"\0") not in PRODUCER_TYPES:
            continue
        if not unpack_from("<I", fields[b"HEAD"], 12)[0] & PLAYER_MASK:
            continue
        # Native registration reads both consecutive output byte fields.
        # EMPTY/UNUSED encodes zero and never enters a producer row.
        for ware in fields[b"WARE"].split(b"\0")[:2]:
            if ware not in REGISTERED_WARES:
                continue
            if ware in SINGLETON_WARES and outputs[ware]:
                continue
            outputs[ware].append(ident)
    return dict(outputs)


def overfull_wares(entries):
    return {ware: ids for ware, ids in producers_by_ware(entries).items()
            if len(ids) > MAX_PRODUCERS}


def synthetic_entry(ident, wares, *, allowed=True, producer=True):
    head = bytearray(56)
    pack_into("<I", head, 12, PLAYER_MASK if allowed else 0)
    return _chunk(b"ENTRY", pack("<II", 0, ident)
                  + _chunk(b"HEAD", bytes(head))
                  + _chunk(b"PRODTYPE", b"FISCHER\0" if producer else b"ZIERDE\0")
                  + _chunk(b"WARE", b"\0".join(wares) + b"\0"))


class ProducerCapacityTests(unittest.TestCase):
    def test_sixth_producer_is_detected_including_a_secondary_output(self):
        entries = {ident: synthetic_entry(ident, (b"NAHRUNG", b"UNUSED"))
                   for ident in range(1, 6)}
        entries[6] = synthetic_entry(6, (b"ALKOHOL", b"NAHRUNG"))
        entries[7] = synthetic_entry(7, (b"NAHRUNG", b"UNUSED"), producer=False)
        self.assertEqual(overfull_wares(entries), {b"NAHRUNG": list(range(1, 7))})
        entries[6] = synthetic_entry(6, (b"ALKOHOL", b"NAHRUNG"), allowed=False)
        self.assertFalse(overfull_wares(entries))

    def test_raw_material_outputs_use_only_their_first_producer(self):
        entries = {ident: synthetic_entry(ident, (b"BAUM", b"GRAS"))
                   for ident in range(1, 7)}
        self.assertEqual(producers_by_ware(entries), {b"BAUM": [1], b"GRAS": [1]})
        self.assertFalse(overfull_wares(entries))

    def test_licensed_stock_and_food_archives_keep_all_producer_rows_bounded(self):
        hosts = {
            "stock": os.environ.get("ANNO_CULTURE_STOCK"),
            "food": os.environ.get("ANNO_CULTURE_FOOD"),
        }
        if not all(hosts.values()):
            self.skipTest("Provide both licensed Culture source roots for the six-archive check.")
        stock_food_ids = {805, 809, 810, 1004, 1018}
        for profile, host in hosts.items():
            for name in ("Anlagen.dat", "Anlagen.classic", "Anlagen.addon"):
                with self.subTest(profile=profile, archive=name):
                    archive = Path(host) / name
                    base = read_entries(archive)
                    before = producers_by_ware(base)
                    self.assertEqual(set(before[b"NAHRUNG"]), stock_food_ids if profile == "stock" else {810})
                    if profile == "food":
                        for ware, producer in ((b"WILD2", 805), (b"KART2", 809),
                                               (b"BROT2", 1004), (b"MEAT2", 1018)):
                            self.assertIn(producer, before[ware])
                    self.assertFalse(overfull_wares(base))
                    added = {_entry_id(entry): entry for entry in archive_entries(archive)}
                    for source in FUNCTIONAL:
                        self.assertIn(WORK_IDS[source], added)
                    self.assertEqual(overfull_wares({**base, **added}), {})


class NativeProducerRegistrationTests(unittest.TestCase):
    def test_native_first_and_second_output_appends_have_five_safe_slots(self):
        host = os.environ.get("ANNO_CULTURE_STOCK")
        if not host:
            self.skipTest("Provide a licensed stock Culture source root.")
        try:
            from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
            from unicorn.x86_const import UC_X86_REG_RBX, UC_X86_REG_RDX, UC_X86_REG_R15
        except ImportError:
            self.skipTest("Unicorn is required to exercise the exact native instructions.")
        image = (Path(host) / "AnnoGame.dll").read_bytes()
        if sha256(image).hexdigest() != "06af5111316276c73efe9dde355b06c479fa36d617478722a9700c36225b15bf":
            self.skipTest("The licensed AnnoGame profile differs from this reviewed vanilla instruction fixture.")
        pe = PE(image)
        snippets = (
            (0xd79e, 0xd7bd, 0,
             "486382a0000000488bc848c1e105ffc08982a000000048891c1144897c110c"),
            (0xd7fe, 0xd820, 1,
             "486382a0000000488bc848c1e105ffc08982a000000048891c11c744110c01000000"),
        )
        fake_definition = 0x550000
        code = 0x100000
        record = 0x300000
        for start, end, output, preimage in snippets:
            original = pe.read(start, end - start)
            self.assertEqual(original, bytes.fromhex(preimage))
            for count in (MAX_PRODUCERS - 1, MAX_PRODUCERS):
                with self.subTest(output=output, count=count):
                    emulator = Uc(UC_ARCH_X86, UC_MODE_64)
                    emulator.mem_map(code, 0x1000)
                    emulator.mem_write(code, original)
                    emulator.mem_map(record, 0x1000)
                    emulator.mem_write(record, bytes([0xcd]) * RECORD_SIZE * 2)
                    emulator.mem_write(record + COUNT_OFFSET, pack("<I", count))
                    emulator.reg_write(UC_X86_REG_RDX, record)
                    emulator.reg_write(UC_X86_REG_RBX, fake_definition)
                    emulator.reg_write(UC_X86_REG_R15, 0)
                    emulator.emu_start(code, code + len(original), count=20)
                    result = bytes(emulator.mem_read(record, RECORD_SIZE * 2))
                    self.assertEqual(unpack_from("<Q", result, count * SLOT_SIZE)[0], fake_definition)
                    self.assertEqual(unpack_from("<I", result, count * SLOT_SIZE + 12)[0], output)
                    if count < MAX_PRODUCERS:
                        self.assertEqual(unpack_from("<I", result, COUNT_OFFSET)[0], count + 1)
                        self.assertEqual(result[RECORD_SIZE:], bytes([0xcd]) * RECORD_SIZE)
                    else:
                        # The sixth append writes its pointer into the count itself
                        # and clobbers the first slot of the following ware.
                        self.assertEqual(unpack_from("<I", result, COUNT_OFFSET)[0], fake_definition)
                        self.assertNotEqual(result[RECORD_SIZE:], bytes([0xcd]) * RECORD_SIZE)


if __name__ == "__main__":
    unittest.main()
