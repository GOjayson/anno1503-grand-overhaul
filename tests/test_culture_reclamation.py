"""Portable shore conversion checks with synthetic save sectors."""

from itertools import product
import os
from pathlib import Path
from struct import iter_unpack, pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.culture_buildings.reclamation import reclaim
from anno1503_overhaul.world_island_catalogue import _chunks
from anno1503_overhaul.world_island_rotation import _grid


N = 24
SITE = set(product(range(10, 14), repeat=2))
OWNER = set(product(range(N), repeat=2))
DIMENSIONS = {2: (1, 1), 11: (1, 1), 1477: (1, 1), 1478: (4, 4), 500: (1, 3)}


def parts(raw):
    return list(_chunks(raw, 12, len(raw)))


def island(side="N", *, placements=(), extra=b"", edits=None):
    """Split all grids in four. The proposed plot crosses both sector edges."""
    result = pack("<4HI", 200, 80, N, N, 21)
    for x, y in product((0, 12), repeat=2):
        extent = pack("<HHBB", x, y, 12, 12)
        z = bytearray()
        for v in range(y, y+12):
            for u in range(x, x+12):
                distance = dict(N=v-10, E=14-u, S=14-v, W=u-10)[side]
                level = (48, 40, 32, 16, 8, 0)[min(5, max(0, distance))]
                z.append((edits or {}).get((u, v), level))
        result += _chunk(b"HEIGHT", extent + z)
        result += _chunk(b"GFXID", extent + bytes(12*12*2))
        for key in (b"GELAENDE", b"PROD2"):
            result += _chunk(key, extent + b"".join(
                pack("<HBBbb", ident, 0, 40, u-x, v-y)
                for tag, ident, u, v in placements
                if tag == key and x <= u < x+12 and y <= v < y+12
            ))
    return result + _chunk(b"FRUCHTBAR", bytes([9]) * N*N) + extra


def convert(data, side="N", *, owner=OWNER):
    return reclaim(data, 10, 10, side, dimensions=DIMENSIONS, owned=owner)


def level_cells(grid):
    return {(x, y) for x, y in product(range(N-1), repeat=2)
            if all(grid[y*N+x+i] == 48 for i in (0, 1, N, N+1))}


def ground(rows):
    for tag, body in rows:
        if tag == b"GELAENDE":
            x, y = unpack_from("<HH", body)
            for raw, flags, level, dx, dy in iter_unpack("<HBBbb", body[6:]):
                yield (x+dx, y+dy), (raw, flags, level)


class ReclamationTests(unittest.TestCase):
    def test_fill_uses_the_central_mercoli_ground_pattern(self):
        source = os.environ.get("ANNO_CULTURE_STOCK")
        path = Path(source or ".") / "WorldSettingsIslands/Nord/V_080x080_Easy_Mercoli.scp"
        if not source or not path.is_file():
            self.skipTest("Requires ANNO_CULTURE_STOCK with the Mercoli template")
        raw = path.read_bytes()
        end = 16 + unpack_from("<I", raw, 12)[0]
        native, = (body for tag, body in _chunks(raw, 16, end) if tag == b"INSEL5")
        reference = _grid(parts(native), b"GFXID", 80, 80, 2)
        grid = _grid(parts(convert(island())), b"GFXID", N, N, 2)
        for u, v in SITE:
            i = 2 * (v*N + u)
            j = 2 * ((32 + (v-10) % 3)*80 + 32 + (u-10) % 3)
            self.assertEqual(grid[i:i+2], reference[j:j+2])

    def test_exactly_sixteen_new_level_cells_at_every_orientation(self):
        for side in "NESW":
            with self.subTest(side=side):
                src = island(side, extra=_chunk(b"NAME", b"Keep me"))
                out = convert(src, side)
                self.assertEqual(out, convert(src, side))
                self.assertEqual(src[:12], out[:12])
                self.assertEqual(dict(parts(out))[b"NAME"], b"Keep me")
                rows = parts(out)
                before = _grid(parts(src), b"HEIGHT", N, N, 1)
                after = _grid(rows, b"HEIGHT", N, N, 1)
                self.assertEqual(level_cells(after) - level_cells(before), SITE)
                self.assertTrue(all(b >= a for a, b in zip(before, after)))
                for x, y in product(range(N-1), repeat=2):
                    corners = [after[y*N+x+i] for i in (0, 1, N, N+1)]
                    self.assertLessEqual(max(corners)-min(corners), 16)
                self.assertEqual(len(list(ground(rows))), 16)
                self.assertEqual(dict(ground(rows)), {p: (2, 0, 48) for p in SITE})
                gfx = _grid(rows, b"GFXID", N, N, 2)
                fertility = dict(rows)[b"FRUCHTBAR"]
                self.assertEqual(fertility[0], 9)
                self.assertEqual(gfx[:2], bytes(2))
                for u, v in SITE:
                    self.assertEqual(fertility[v*N+u], 0)
                    self.assertEqual(gfx[2*(v*N+u)+1], 120)
                with self.assertRaises(ValueError):
                    convert(out, side)

    def test_adjacent_fish_and_existing_grass(self):
        src = island(placements=((b"GELAENDE", 2, 10, 10), (b"GELAENDE", 11, 9, 10),
                                 (b"PROD2", 1477, 3, 10)))
        rows = parts(convert(src))
        self.assertEqual([v for t, v in rows if t == b"PROD2"], [v for t, v in parts(src) if t == b"PROD2"])
        self.assertEqual(len(list(ground(rows))), 17)
        self.assertEqual(dict(ground(rows))[9, 10], (11, 0, 46))

    def test_reject_occupied_tile_apron_and_rotated_neighbour(self):
        for obj in ((b"GELAENDE", 11, 10, 10), (b"PROD2", 1478, 10, 10),
                    (b"PROD2", 1477, 10, 14), (b"PROD2", 500 | 0x4000, 4, 15),
                    (b"PROD2", 9999, 10, 10)):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                convert(island(placements=[obj]))
        convert(island(placements=[(b"PROD2", 500, 4, 15)]))  # The unrotated plot is clear.

    def test_require_coastal_contact_and_owned_taper(self):
        for missing in ((10, 9), (11, 12), (13, 16)):
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                convert(island(), owner=OWNER-{missing})
        for side in ("S", "E", "W", "", "North"):
            with self.subTest(side=side), self.assertRaises(ValueError):
                convert(island(), side)
        for edit in ({(13, 14): 0}, {(11, 11): 60}, {(13, 9): 32}, {(9, 11): 48, (9, 12): 48}):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                convert(island(edits=edit))

    def test_reject_partial_or_conflicting_records(self):
        extent = pack("<HHBB", 0, 0, 12, 12)
        for tag, payload in (
            (b"HEIGHT", extent+bytes(144)),
            (b"PROD2", extent),
            (b"FLUESSE", extent+b"x"),
            (b"FLUESSE", extent+pack("<HBBbb", 1477, 0, 32, 11, 11)),
            (b"OCCUR", pack("<6sHI3f", b"ENTRY2", 16, 0, 11.5, 11, 48)),
            (b"BERGWERK2", pack("<6sHI", b"ENTRY", 4, (10 << 12) | 9)),
            (b"HIRSCH", pack("<4H", 12, 12, 1, 0)),
        ):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                convert(island(extra=_chunk(tag, payload)))
        with self.assertRaises(ValueError):
            convert(island()[:-1])
