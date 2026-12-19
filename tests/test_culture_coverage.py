"""Construction economics and coverage of the original cultural art sets."""

import os
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul.culture_buildings import compose, full_cultures as catalogue
from anno1503_overhaul.culture_buildings.fountain import _chunk, _chunks, _entry_id, entry_fields, read_entries


def record(ident, **fields):
    return _chunk(b"ENTRY", pack("<II", 0, ident) +
                  b"".join(_chunk(name.encode("ascii"), value) for name, value in fields.items()))


def ornament_fields():
    return dict(HEAD=bytes((2, 2)) + bytes(54), PRODTYPE=b"ZIERDE\0", PROD3=bytes(60),
                INFRAMIN=b"INFRA_STUFE_4E\0", WARE=b"UNUSED\0UNUSED\0", ROHSTOFF=b"UNUSED\0UNUSED\0",
                WALKMASK=bytes(24), SHOTMASK=bytes(24), OWNMASK=bytes(24),
                COLORS=b"palette", HAEUSER=b"flowers", VERSION2=b"ornament")


class DecorativeRecipeTests(unittest.TestCase):
    def test_only_waterfront_ornaments_change_surface_rules(self):
        coast = {3018, 3314, 3510, 3513, 3712, 3855, 3978, 3989}
        piers = {3974, 3975, 3976, 3977, 3981, 3982, 3983, 3988, 3994, 3995, 3996}
        bridges = {3955, 3956, 3961, 3990, 3991, 3992, 3993, 3997, 3998}
        extras = {3701, 3706, 3959, 3984}
        waterfront = coast | piers | bridges | extras
        self.assertEqual(len(waterfront), 32)
        self.assertLessEqual(waterfront, catalogue.ASSETS.keys())
        fields = ornament_fields()
        fields["HEAD"] = fields["HEAD"][:28] + pack("<H", 0x84) + fields["HEAD"][30:]
        original = record(2564, **fields)
        for source in catalogue.ASSETS:
            with self.subTest(source=source):
                result = catalogue._ornament(original, record(source, **fields), catalogue.OBJECT_IDS[source])
                head = entry_fields(result)[b"HEAD"]
                word = 0x2087 if source in coast else 0x4087 if source in waterfront else 0x84
                self.assertEqual(head[24:], bytes(4) + pack("<H", word) + bytes(26))

    def test_strip_work_cost_workers_goods_and_requirements_from_fishery(self):
        template = ornament_fields()
        template["HEAD"] = bytes((2, 2)) + bytes([1]) * 54
        original = record(2564, **template)
        donor = dict(ornament_fields(), PRODTYPE=b"FISCHER\0", PROD3=b"worker",
                     WARE=b"NAHRUNG\0UNUSED\0", ROHSTOFF=b"FISCH\0UNUSED\0",
                     ENTRANCE=b"dock", OBJECTPOS=b"worker position", HAEUSER=b"fishery",
                     HEAD=bytes((3, 4)) + bytes(18) + pack("<f", 3.0) + bytes(32),
                     WALKMASK=bytes(48), SHOTMASK=bytes(48), OWNMASK=bytes(48))
        art = record(3978, **donor)
        fields = entry_fields(catalogue._ornament(original, art, 2314))
        self.assertEqual(set(fields), {key.encode() for key in template})
        self.assertEqual(fields[b"HEAD"][:12], bytes((3, 4)) + bytes(6) + pack("<H", 5) + bytes(2))
        self.assertEqual(fields[b"INFRAMIN"], b"INFRA_EVER\0")
        for key in ("PRODTYPE", "PROD3", "WARE", "ROHSTOFF"):
            self.assertEqual(fields[key.encode()], template[key])
        self.assertEqual(fields[b"HAEUSER"], b"fishery")
        with self.assertRaisesRegex(ValueError, "footprint"):
            catalogue._ornament(original, record(3978, **dict(donor, OWNMASK=bytes(36))), 2314)

    def test_actual_stock_and_food_archives_cover_all_models_with_separate_economies(self):
        from anno1503_overhaul.culture_buildings.functional import FUNCTIONAL

        hosts = [Path(os.environ[name]) for name in ("ANNO_CULTURE_STOCK", "ANNO_CULTURE_FOOD")
                 if os.environ.get(name)]
        if not hosts:
            self.skipTest("Set ANNO_CULTURE_STOCK or ANNO_CULTURE_FOOD for licensed game data.")
        for root in hosts:
            for name in compose.ARCHIVES:
                with self.subTest(root=root.name, archive=name):
                    entries = read_entries(root / name)
                    additions = {_entry_id(entry): entry_fields(entry)
                                 for entry in catalogue.archive_entries(root / name)}
                    self.assertSetEqual(set(additions), set(catalogue.save_targets()))
                    self.assertFalse(additions.keys() & entries.keys())
                    # 3800–3805 belong to a separate cave-dweller set. Classic
                    # has placeholder records where Add-On stores rocks.
                    # 3215 reuses the 3202 monastery as a scenario resource.
                    arts = {i for i in entries if i >= 3000 and i != 3215 and i not in range(3800, 3806)}
                    self.assertSetEqual(arts, set(catalogue.ASSETS))
                    for ident, building in additions.items():
                        # AnnoDisplay resolves each angle's palette while
                        # loading the archive, even for an unbuilt design.
                        count = len(building[b"COLORS"]) // 4
                        self.assertIn(count, (1, 2, 3), ident)
                        graphics = building[b"HAEUSER"]
                        for tag, start, end in _chunks(graphics, 0, len(graphics)):
                            self.assertEqual(tag, b"ENTRY")
                            for kind, begin, stop in _chunks(graphics, start + 32, end):
                                if kind != b"TEXTURES":
                                    continue
                                _, frames = unpack_from("<II", graphics, begin + 16)
                                self.assertEqual(stop - begin, 24 + 36 * frames)
                                for pos in range(begin + 24, stop, 36):
                                    slot, = unpack_from("<H", graphics, pos + 4)
                                    self.assertLess(slot, count, (ident, slot, count))
                    for source in arts:
                        dec = additions[catalogue.OBJECT_IDS[source]]
                        art = entry_fields(entries[source])
                        native_surface = unpack_from("<H", art[b"HEAD"], 28)[0]
                        self.assertEqual(source in catalogue.COASTAL, native_surface == 0x2087)
                        self.assertEqual(source in catalogue.VENETIAN_BRIDGES, native_surface == 0x4386)
                        self.assertEqual(dec[b"HEAD"][:2], art[b"HEAD"][:2])
                        for tag in (b"WALKMASK", b"SHOTMASK", b"OWNMASK"):
                            self.assertEqual(dec[tag], art[tag])
                        self.assertEqual(dec[b"PRODTYPE"], b"ZIERDE\0")
                        self.assertEqual(dec[b"INFRAMIN"], b"INFRA_EVER\0")
                        self.assertEqual(dec[b"HAEUSER"], entry_fields(entries[source])[b"HAEUSER"])
                        self.assertEqual(dec[b"HEAD"][2:12], bytes(6) + pack("<H", 5) + bytes(2))
                        for tag in (b"WARE", b"ROHSTOFF"):
                            self.assertEqual(dec[tag], b"UNUSED\0UNUSED\0")
                        self.assertFalse({b"OBJECTPOS", b"ENTRANCE"} & dec.keys())
                    for source, stock in FUNCTIONAL.items():
                        work = additions[catalogue.WORK_IDS[source]]
                        player = entry_fields(entries[stock])
                        for tag in (b"PRODTYPE", b"INFRAMIN", b"PROD3", b"WARE", b"ROHSTOFF"):
                            self.assertEqual(work.get(tag), player.get(tag))
                        self.assertEqual(work[b"HEAD"][2:11], player[b"HEAD"][2:11])
                        self.assertGreater(unpack_from("<H", work[b"HEAD"], 8)[0], 5)
                    for style in catalogue.STYLES:
                        for ident, (_, stock, _), gold in zip(style.houses, catalogue.TIER_SOURCES,
                                                               (25, 0, 0, 0, 250), strict=True):
                            house = additions[ident]
                            player = entry_fields(entries[stock])
                            self.assertEqual(house[b"HEAD"][2:8], player[b"HEAD"][2:8])
                            self.assertEqual(unpack_from("<H", house[b"HEAD"], 8)[0], gold)
                            self.assertEqual(house[b"INFRAMIN"], player[b"INFRAMIN"])
