"""Verify the player ice fishing ground and consumers in both economies."""

from mmap import ACCESS_READ, mmap
import os
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.fountain import _chunks, _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.full_cultures import WORK_IDS, archive_entries
from anno1503_overhaul.culture_buildings.ice_fishing import ice_entry


class IceFishingTests(unittest.TestCase):
    def test_refuse_arbitrary_sources_and_definition_collisions(self):
        with self.assertRaises(ValueError):
            ice_entry({}, 3501, 2000)
        with self.assertRaises(ValueError):
            ice_entry({2000: b""}, 3505, 2000)

    def test_licensed_ice_resource_and_on_foot_harvesters(self):
        roots = [(food, Path(os.environ[var])) for food, var in (
            (False, "ANNO_CULTURE_STOCK"), (True, "ANNO_CULTURE_FOOD")) if os.environ.get(var)]
        if not roots:
            self.skipTest("Provide a licensed Culture Buildings source root.")
        for food, root in roots:
            for variant in ("dat", "classic", "addon"):
                with self.subTest(food=food, variant=variant):
                    path = root / ("Anlagen." + variant)
                    base = read_entries(path)
                    built = {_entry_id(e): entry_fields(e) for e in archive_entries(path)}
                    hole = built[WORK_IDS[3506]]
                    self.assertEqual(hole[b"PRODTYPE"], b"EISLOCH\0")
                    self.assertEqual(hole[b"WARE"], b"EISFISCH\0UNUSED\0")
                    self.assertEqual(hole[b"INFRAMIN"], b"INFRA_EVER\0")
                    self.assertEqual(hole[b"PROD3"][40], 0)
                    self.assertEqual(unpack_from("<H", hole[b"HEAD"], 8)[0], 40)
                    for source in (3505, 3506, 3515):
                        native = entry_fields(base[source])
                        work = built[WORK_IDS[source]]
                        self.assertEqual(work[b"HEAD"][:2], native[b"HEAD"][:2])
                        self.assertEqual(work[b"HEAD"][11], 0)
                        self.assertEqual(work[b"HEAD"][19], 0xff)
                        self.assertEqual(unpack_from("<H", work[b"HEAD"], 28)[0], 0x84)
                        self.assertEqual(unpack_from("<I", work[b"HEAD"], 12)[0],
                                         0 if source == 3505 and not food else 2)
                        for tag in (b"PRODTYPE", b"HAEUSER", b"COLORS", b"ENTRANCE", b"WALKMASK", b"OWNMASK"):
                            self.assertEqual(work[tag], native[tag])
                    for source, template in ((3505, 810), (3515, 821)):
                        work = built[WORK_IDS[source]]
                        player = entry_fields(base[template])
                        self.assertEqual(work[b"ROHSTOFF"], hole[b"WARE"])
                        self.assertEqual(work[b"WARE"], player[b"WARE"])
                        self.assertEqual(work[b"HEAD"][2:11], player[b"HEAD"][2:11])
                        self.assertEqual(work[b"INFRAMIN"], player[b"INFRAMIN"])
                        self.assertEqual(work[b"PROD3"][:8], player[b"PROD3"][:8])
                        self.assertEqual(work[b"PROD3"][40], 1)
                        self.assertEqual(unpack_from("<H", work[b"PROD3"], 50)[0], 393)

    def test_native_ice_worker_has_a_ground_route(self):
        root = os.environ.get("ANNO_CULTURE_STOCK")
        if not root or not all((Path(root) / ("Figuren." + suffix)).is_file()
                               for suffix in ("dat", "classic", "addon")):
            self.skipTest("Provide the three licensed figure archives.")
        for suffix in ("dat", "classic", "addon"):
            with self.subTest(suffix=suffix), (Path(root) / ("Figuren." + suffix)).open("rb") as stream:
                with mmap(stream.fileno(), 0, access=ACCESS_READ) as data:
                    end = 32 + unpack_from("<I", data, 28)[0]
                    actors = [data[lo:hi] for tag, lo, hi in _chunks(data, 32, end)
                              if tag == b"ENTRY" and unpack_from("<I", data, lo + 20)[0] == 393]
                self.assertEqual(len(actors), 1)
                fields = {tag: actors[0][lo + 16:hi] for tag, lo, hi in _chunks(actors[0], 24, len(actors[0]))}
                self.assertEqual(fields[b"BEWOHNTYPE"], b"MAEHER\0")
                self.assertEqual(fields[b"ROUTETYPE"], b"STEINMETZ\0")


if __name__ == "__main__":
    unittest.main()
