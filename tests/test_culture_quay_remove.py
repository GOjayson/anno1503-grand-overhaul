"""Only an empty, proven standalone quay may be undone into a new save."""

from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation, live_plan, quay_remove, quay_extension
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes
from anno1503_overhaul.world_island_catalogue import _chunks
from anno1503_overhaul.world_island_rotation import _grid
import test_culture_foundation as lab
from test_culture_mooring import SIZES
from test_culture_reclamation import N, OWNER, island, parts


def _save(isle, *, guid=bytes(16), world=bytes(32), **kwargs):
    rows = list(_chunks(data := lab.save(marker=b"", **kwargs), 16, len(data)))
    rows[2] = b"INSEL5", isle
    rows.extend(((b"GUID", guid), (b"WELT", world)))
    return _chunk(b"ANNOADDON1", b"".join(_chunk(k, v) for k, v in rows))


def _build(data, size=(4, 4), anchor=(10, 10)):
    grid = _grid(parts(data), b"HEIGHT", N, N, 1)
    return live_plan._new_block(data, grid, N, anchor, size, SIZES, OWNER, ())[0]


def _place(data, key, ident, u, v, level=48):
    result = bytearray(data[:12])
    for tag, sector in parts(data):
        if tag == key:
            x, y, w, h = unpack_from("<HHBB", sector)
            if x <= u < x+w and y <= v < y+h:
                sector += pack("<HBBbb", ident, 0, level, u-x, v-y)
        result += _chunk(tag, sector)
    return bytes(result)


class EmptyQuayRemoval(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.old = base / "Prior.sav"
        self.src = base / "Current.sav"
        self.out = base / "New.sav"
        self.archive = base / "Anlagen.addon"
        with patch.object(lab, "DIMENSIONS", SIZES):
            self.archive.write_bytes(lab.archive())
        mode = patch.dict(foundation.GOODS, {False: sha256(lab.WARES[False]).hexdigest()})
        mode.start()
        self.addCleanup(mode.stop)
        self.old.write_bytes(_save(island()))
        self.src.write_bytes(_save(_build(island())))

    def remove(self, title="Original", target=None):
        return quay_remove.remove(self.src, self.old, target or self.out,
                                  archive=self.archive, title=title)

    def test_round_trip_all_six_sizes_and_shore_directions(self):
        for side in "NESW":
            prior = island(side)
            for w, h in ((1, 2), (2, 2), (2, 4), (4, 4), (4, 8), (8, 8)):
                with self.subTest(side=side, w=w, h=h):
                    x, y = 14-w if side == "E" else 10, 14-h if side == "S" else 10
                    self.old.write_bytes(_save(prior))
                    current = _save(_build(prior, (w, h), (x, y)))
                    self.src.write_bytes(current)
                    out = self.src.with_name(f"{side}{w}{h}.sav")
                    self.assertEqual(self.remove(target=out), (x, y, w, h, side))
                    self.assertEqual(out.read_bytes(), _save(prior))
                    self.assertEqual(self.src.read_bytes(), current)
                    self.assertEqual(self.old.read_bytes(), _save(prior))

    def test_l_shaped_district_preserves_new_player_state_and_other_buildings(self):
        initial = island(placements=[(b"GELAENDE", 2, 10, 10)])
        base = _build(initial)
        extended, _ = quay_extension.extend_shape(base, (10, 15), (2, 4), SIZES, OWNER, find_shapes(base))
        self.old.write_bytes(_save(initial))
        current = _place(extended, b"PROD2", 1477, 3, 5)
        self.src.write_bytes(_save(current, boat=(137, 50)))
        self.assertEqual(self.remove("Démoli"), (10, 10, 4, 8, "N"))
        expected = _save(_place(initial, b"PROD2", 1477, 3, 5), boat=(137, 50))
        self.assertEqual(self.out.read_bytes(),
                         expected.replace(b"Original".ljust(128, b"\0"), b"D\xe9moli".ljust(128, b"\0")))

    def test_rejects_modified_terrain_other_games_and_preexisting_quays(self):
        after = self.src.read_bytes()
        previous = [
            after, _save(island(), guid=b"X"*16), _save(island(), world=b"x"*32),
            _save(island(), food=True), _save(island(edits={(6, 6): 32})),
            _save(island("E")), _save(island(), ownership=b""), _save(island(), research=()),
            self.old.read_bytes()[:-1],
        ]
        for data in previous:
            self.old.write_bytes(data)
            with self.assertRaises(ValueError):
                self.remove()
            self.assertFalse(self.out.exists())
            self.assertEqual(self.old.read_bytes(), data)
            self.assertEqual(self.src.read_bytes(), after)

    def test_only_the_current_ship_position_blocks_removal(self):
        self.old.write_bytes(_save(island(), boat=(210.5, 90.5)))
        self.src.write_bytes(_save(_build(island()), boat=(137, 50)))
        self.remove()
        self.assertEqual(self.out.read_bytes(), _save(island(), boat=(137, 50)))

    def test_no_clearing_occupied_sites_multitile_overlaps_or_nearby_units(self):
        base = _build(island())
        for data in (
            _save(_place(base, b"PROD2", 1477, 12, 12)),
            _save(_place(base, b"PROD2", 500, 10, 8)),
            _save(_place(base, b"PROD2", 1477, 10, 15)),
            _save(_place(base, b"GELAENDE", 11, 12, 12)),
            _save(base + _chunk(b"HIRSCH", pack("<4H", 12, 12, 0, 0))),
            _save(base, orders=lab.field(b"ENTRY", pack("<HH", 12, 13))),
            _save(base, boat=(210.5, 90.5)),
            _save(base, extra=lab.player(2, lab.field(b"SOLDAT", pack("<8xff", 211.5, 93.5)))),
            _save(base, extra=lab.player(1, lab.city())),
        ):
            self.src.write_bytes(data)
            with self.assertRaises(ValueError):
                self.remove()
            self.assertFalse(self.out.exists())

    def test_refuses_overwrites_bad_names_and_concurrent_save_changes(self):
        self.out.write_bytes(b"existing")
        for path in (self.old, self.src, self.out, self.out.with_suffix(".dat")):
            with self.assertRaises(ValueError):
                self.remove(target=path)
        self.assertEqual(self.out.read_bytes(), b"existing")
        fresh = self.out.with_name("fresh.sav")
        for name in ("", "x"*32, "bad\nname"):
            with self.assertRaises(ValueError):
                self.remove(name, fresh)
        remove = quay_remove._remove

        def concurrent(*args):
            result = remove(*args)
            self.old.write_bytes(b"changing")
            return result

        with patch.object(quay_remove, "_remove", concurrent), self.assertRaises(ValueError):
            self.remove(target=fresh)
        self.assertFalse(fresh.exists())
        self.assertEqual(self.old.read_bytes(), b"changing")
