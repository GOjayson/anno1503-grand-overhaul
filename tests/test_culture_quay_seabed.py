"""Persistence of the original coast without creating or changing a game save."""

from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation, live_trim, quay_seabed
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.culture_buildings.quay import TRIM
from anno1503_overhaul.world_island_rotation import _grid
import test_culture_foundation as lab
from test_culture_live_plan import SHAPES, Snapshot
from test_culture_quay_remove import _save
from test_culture_quay_session import quicksave
from test_culture_reclamation import N, island, parts


GUID = bytes(range(16))


class SeabedTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name) / "Harbour"
        self.directory.mkdir()
        self.log = []
        self.original = island(placements=((b"GELAENDE", 2, 10, 10),
                                           (b"GELAENDE", 11 | 0x8000, 16, 16),
                                           (b"PROD2", 500, 2, 2)))
        self.key = GUID + self.original[:8]
        self.path = self.directory / f"Venice-{self.key.hex()}.qshore"
        self.legacy = self.directory / f"Venice-{GUID.hex()}.qbase"
        self.payload = Snapshot(self.original).request()[1]
        goods = patch.dict(foundation.GOODS, {False: sha256(lab.WARES[False]).hexdigest()})
        goods.start()
        self.addCleanup(goods.stop)

    def history(self):
        return quay_seabed.Seabed(self.directory, self.log.append)

    def test_first_click_records_once_and_restart_can_plan_without_a_save(self):
        history = self.history()
        with self.assertRaises(ValueError):
            history.get(self.key)
        reference = history.get(self.key, capture=self.payload)
        self.assertEqual(list(self.directory.iterdir()), [self.path])
        first = self.path.read_bytes()
        self.assertEqual(len(first), 64 + 5*N*N)
        self.assertEqual(first[:32], b"QSEA0001" + self.key)
        self.assertEqual(sha256(first[:-32]).digest(), first[-32:])
        original, ground = reference
        self.assertEqual(original[:8], self.original[:8])
        self.assertEqual({tag for tag, _ in parts(original)}, {b"HEIGHT", b"GFXID", b"FRUCHTBAR"})
        self.assertEqual({i: g for i, g in enumerate(ground) if g}, {10*N+10: 2, 16*N+16: 11})
        state = Snapshot(self.original)
        state.apply(self, 10, 10, sizes=SHAPES, islands=True)
        header, built = state.request(13, 13, ident=TRIM, islands=True)
        self.assertEqual(history.get(self.key, capture=built), reference)
        reopened = self.history().get(self.key, capture=built)
        self.assertEqual(reopened, reference)
        self.assertEqual(self.path.read_bytes(), first)
        self.assertEqual(len(self.log), 1)
        job = live_trim.job(header, built, SHAPES, reopened, (12, 12))
        self.assertEqual(job[:4], b"QTRM")
        self.assertEqual(job[12:16], bytes((12, 12, 13, 13)))
        self.assertEqual(list(self.directory.iterdir()), [self.path])

    def test_padded_rows_sectors_and_only_explicit_ground_are_preserved(self):
        w, h = 136, 144
        n = w*h
        key = GUID + pack("<4H", 48, 96, w, h)
        heights = bytes(i % 49 for i in range(n))
        padded = b"".join(heights[i:i+w] + b"\xff" for i in range(0, n, w))
        gfx = bytes(i % 251 for i in range(2*n))
        fertility = bytes(0xf0 | i % 16 for i in range(n))
        cells = bytearray(8*n)
        # Across both live sector seams. Omit implicit grass, water, object
        # subtiles and buildings, but retain the rotated fishing ground.
        for i, (ident, offset, attrs) in enumerate(((2, 0, 128), (11, 64, 128),
                                                  (2, 0, 0), (11, 0, 0),
                                                  (2, 1, 128), (1620, 0, 128))):
            pack_into("<HBBI", cells, 8*(128*w+127+i), ident, offset, attrs, 0x12345678)
        self.history().get(key, capture=padded + gfx + fertility + cells)
        raw, ground = self.history().get(key)
        rows = parts(raw)
        self.assertEqual(_grid(rows, b"HEIGHT", w, h, 1), heights)
        self.assertEqual(_grid(rows, b"GFXID", w, h, 2), gfx)
        self.assertEqual(dict(rows)[b"FRUCHTBAR"], bytes(i % 16 for i in range(n)))
        self.assertEqual({i: g for i, g in enumerate(ground) if g}, {128*w+127: 2, 128*w+128: 11})

    def test_switch_world_or_island_never_reuses_previous_reference(self):
        history = self.history()
        keys = (self.key, b"W"*16 + self.original[:8],
                GUID + pack("<4H", 480, 90, N, N))
        refs = []
        for key, side in zip(keys, "NES"):
            with self.assertRaises(ValueError):
                history.get(key)
            payload = Snapshot(island(side)).request()[1]
            refs.append(history.get(key, capture=payload))
        self.assertEqual(len(set(refs)), 3)
        self.assertEqual(len(list(self.directory.glob("*.qshore"))), 3)
        for key, reference in zip(keys, refs):
            self.assertEqual(history.get(key), reference)
            self.assertEqual(self.history().get(key), reference)
        # A file copied to another world's name still carries its own ID.
        foreign = self.directory / f"Venice-{keys[1].hex()}.qshore"
        foreign.write_bytes(self.path.read_bytes())
        with self.assertRaises(ValueError):
            self.history().get(keys[1], capture=self.payload)
        self.assertEqual(foreign.read_bytes(), self.path.read_bytes())

    def test_corrupt_primary_never_falls_back_to_legacy_or_current_terrain(self):
        self.history().get(self.key, capture=self.payload)
        good = self.path.read_bytes()
        legacy = quicksave(_save(self.original, guid=GUID))
        self.legacy.write_bytes(legacy)
        altered = bytearray(good)
        altered[37] ^= 1
        for bad in (b"", good[:-1], good+b"x", good[:-32]+bytes(32), altered):
            self.path.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.history().get(self.key, capture=self.payload)
            self.assertEqual(self.path.read_bytes(), bad)
            self.assertEqual(self.legacy.read_bytes(), legacy)

    def test_malformed_capture_and_failed_publish_never_enter_cache(self):
        history = self.history()
        for key in (self.key[:-1], self.key+b"x", bytes(16)+self.original[:8]):
            with self.assertRaises(ValueError):
                history.get(key, capture=self.payload)
        for bad in (b"", self.payload[:-1], self.payload+b"x"):
            with self.assertRaises(ValueError):
                history.get(self.key, capture=bad)
        with patch.object(quay_seabed, "_publish", side_effect=OSError("read-only")):
            with self.assertRaises(OSError):
                history.get(self.key, capture=self.payload)
        with self.assertRaises(ValueError):
            history.get(self.key)
        self.assertFalse(list(self.directory.iterdir()))
        self.assertFalse(self.log)
        history.get(self.key, capture=self.payload)
        self.assertTrue(self.path.is_file())

    def test_legacy_and_compact_references_produce_the_same_demolition(self):
        legacy = quicksave(_save(self.original, guid=GUID))
        self.legacy.write_bytes(legacy)
        current = self.directory / "Lastgame.sav"
        current.write_bytes(b"unrelated quicksave")
        reference = self.history().get(self.key, capture=Snapshot(island("E")).request()[1])
        self.assertEqual(reference[0], self.original)
        self.assertEqual({i: g for i, g in enumerate(reference[1]) if g}, {10*N+10: 2, 16*N+16: 11})
        self.assertEqual(self.legacy.read_bytes(), legacy)
        self.assertEqual(current.read_bytes(), b"unrelated quicksave")
        self.assertEqual(set(self.directory.iterdir()), {current, self.legacy})
        compact = quay_seabed._decode(self.key, quay_seabed._capture(self.key, self.payload))
        state = Snapshot(self.original)
        state.apply(self, 10, 10, sizes=SHAPES, islands=True)
        request = state.request(13, 13, ident=TRIM, islands=True)
        self.assertEqual(live_trim.job(*request, SHAPES, reference, (10, 10)),
                         live_trim.job(*request, SHAPES, compact, (10, 10)))

    def test_legacy_rejects_foreign_player_world_and_missing_or_ambiguous_island(self):
        valid = quicksave(_save(self.original, guid=GUID))
        duplicate = _chunk(b"ANNOADDON1", valid[16:]+_chunk(b"INSEL5", self.original))
        other = pack("<HH", 100, 40) + self.original[4:]
        for data in (valid[:-1], duplicate, quicksave(_save(other, guid=GUID)),
                     quicksave(_save(self.original, guid=b"X"*16)),
                     quicksave(_save(self.original, guid=GUID), profile=b"other"),
                     quicksave(_save(self.original, guid=GUID, food=True))):
            self.legacy.write_bytes(data)
            with self.assertRaises(ValueError):
                self.history().get(self.key, capture=self.payload)
            self.assertEqual(self.legacy.read_bytes(), data)
            self.assertEqual(list(self.directory.iterdir()), [self.legacy])


if __name__ == "__main__":
    unittest.main()
