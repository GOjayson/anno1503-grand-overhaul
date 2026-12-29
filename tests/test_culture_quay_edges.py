"""An existing quay can be extended only when its commissioned footprint is intact."""

from itertools import product
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings.district import build_district
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.culture_buildings.quay_edges import find_decks
from anno1503_overhaul.culture_buildings.reclamation import reclaim
from anno1503_overhaul.world_island_catalogue import _chunks
import test_culture_district as district
from test_culture_mooring import SIZES, north_rim
from test_culture_reclamation import N, OWNER, island, parts


def _island(save):
    return dict(_chunks(save, 16, len(save)))[b"INSEL5"]


def _deck(side="N", **options):
    return reclaim(island(side, **options), 10, 10, side, dimensions=SIZES, owned=OWNER, mooring=True)


def _edit(data, tag, point, change):
    """Edit a specific local sector with no I/O."""
    out = bytearray(data[:12])
    x, y = point
    for key, body in parts(data):
        if key == tag:
            if key == b"FRUCHTBAR":
                origin, width = 0, N
                u, v = x, y
            else:
                left, top, width, height = unpack_from("<HHBB", body)
                origin = 6
                u, v = x-left, y-top
                if not (0 <= u < width and 0 <= v < height):
                    out.extend(_chunk(key, body))
                    continue
            if key in (b"PROD2", b"GELAENDE"):
                local = pack("<bb", u, v)
                pos = next((p for p in range(6, len(body), 6) if body[p+4:p+6] == local), len(body))
                body = body[:pos] + change(body[pos:pos+6], local) + body[pos+6:]
            else:
                size = 2 if key == b"GFXID" else 1
                pos = origin + (v*width+u)*size
                body = body[:pos] + change + body[pos+size:]
        out.extend(_chunk(key, body))
    return bytes(out)


class QuayRecognitionTests(unittest.TestCase):
    def test_exact_oriented_rim_on_all_sides_with_split_sectors(self):
        expected = {(x, y): ident | rot << 14 for x, y, ident, rot, *_ in north_rim()}
        for side in "NESW":
            with self.subTest(side=side):
                self.assertEqual(find_decks(_deck(side)), ((10, 10, 4, 4, side, expected),))
            expected = {(N-1-y, x): (word - 0x4000) & 0xffff for (x, y), word in expected.items()}

    def test_save_with_two_banks_shares_one_texture_origin(self):
        owned = set(product(range(district.N), repeat=2))
        for vertical in (False, True):
            source = _island(district.save(sites=(), vertical=vertical))
            self.assertEqual(find_decks(source), ())
            anchors = [(y, x) if vertical else (x, y) for x, y in district.BOTH]
            converted, _ = build_district(source, anchors, SIZES, owned, set())
            result = find_decks(converted)
            expected = ([(10, 10, 4, 8, "W"), (24, 10, 4, 8, "E")] if vertical else
                        [(10, 10, 8, 4, "N"), (10, 24, 8, 4, "S")])
            self.assertEqual([r[:5] for r in result], expected)
            self.assertEqual([len(r[5]) for r in result], [18, 18])

    def test_occupied_and_paved_stone_does_not_require_a_grass_record(self):
        data = _deck()
        expected = find_decks(data)
        for anchor, ident in (((10, 10), 2508), ((11, 10), 2500), ((10, 11), 1620)):
            data = _edit(data, b"GELAENDE", anchor, lambda *_: b"")
            data = _edit(data, b"PROD2", anchor, lambda _, pos: pack("<HBB", ident, 0, 48) + pos)
        self.assertEqual(find_decks(data), expected)

    def test_legitimate_short_tips_and_unrelated_foot_quay(self):
        for options in (dict(placements=[(b"GELAENDE", 11, 9, 10), (b"PROD2", 1477, 2, 2)]),
                        dict(edits={(9, 11): 48, (10, 11): 48})):
            result, = find_decks(_deck(**options))
            self.assertEqual(len(result[5]), 13)
            self.assertNotIn((9, 10), result[5])

    def test_partial_overlapping_substituted_and_misrotated_piers_are_never_claimed(self):
        data = _deck()
        for x, y, ident, rot, *_ in north_rim():
            with self.subTest(x=x, y=y):
                for replacement in (lambda *_: b"", lambda old, _: old*2,
                                    lambda _, pos: pack("<HBB", ident | ((rot+1) % 4) << 14, 0, 48) + pos,
                                    lambda _, pos: pack("<HBB", 1477, 0, 48) + pos,
                                    lambda old, pos: old[:2] + bytes((1, 48)) + pos,
                                    lambda old, pos: old[:2] + bytes((0, 40)) + pos):
                    self.assertEqual(find_decks(_edit(data, b"PROD2", (x, y), replacement)), ())
        for ident in (1477, 1478, 1479, 3974):
            altered = _edit(data, b"PROD2", (11, 11), lambda _, pos: pack("<HBB", ident, 0, 48) + pos)
            self.assertEqual(find_decks(altered), ())
        blocked = _edit(data, b"GELAENDE", (11, 14), lambda _, pos: pack("<HBB", 11, 0, 32) + pos)
        self.assertEqual(find_decks(blocked), ())

    def test_rejects_altered_geometry_and_patterns_even_with_a_perfect_rim(self):
        data = _deck()
        for tag, point, value in ((b"GFXID", (11, 11), pack("<H", 0x1441)),
                                  (b"GFXID", (9, 11), pack("<H", 0x1774)),
                                  (b"HEIGHT", (11, 11), bytes((47,))),
                                  (b"HEIGHT", (11, 9), bytes((40,))),
                                  (b"FRUCHTBAR", (11, 11), bytes((9,)))):
            with self.subTest(tag=tag, point=point):
                self.assertEqual(find_decks(_edit(data, tag, point, value)), ())
        self.assertEqual(find_decks(island()), ())
        with self.assertRaises(ValueError):
            find_decks(data + _chunk(b"PROD2", b"bad"))


if __name__ == "__main__":
    unittest.main()
