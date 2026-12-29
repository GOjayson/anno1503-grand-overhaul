"""Adapt synthetic islands to the live construction protocol, without a game."""

from itertools import product
from pathlib import Path
from struct import iter_unpack, pack, pack_into, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan
from anno1503_overhaul.culture_buildings.quay_edges import find_decks
from anno1503_overhaul.world_island_rotation import _grid
import test_culture_district as district
from test_culture_mooring import PIERS, north_rim
from test_culture_quay_edges import _island
from test_culture_quay_extension import DIMENSIONS
from test_culture_reclamation import SITE, island, parts


CITY = 6
SIZES = {**DIMENSIONS, 1479: (4, 4), 1480: (2, 2), 1481: (4, 8),
         **dict.fromkeys(range(1482, 1487), (1, 1))}
SHAPES = {**SIZES, 1487: (1, 2), 1488: (2, 4), 1489: (8, 8), 1490: (1, 1)}


class Snapshot:
    """The live height rows have one extra vertex. Other planes have tile stride."""

    def __init__(self, data):
        self.width, self.height = unpack_from("<HH", data, 4)
        grid = parts(data)
        w, h = self.width, self.height
        z = _grid(grid, b"HEIGHT", w, h, 1)
        self.terrain = bytearray(b"".join(z[i:i+w] + b"\xff" for i in range(0, w*h, w)))
        self.textures = bytearray(_grid(grid, b"GFXID", w, h, 2))
        self.soil = bytearray(0xf0 | n for n in dict(grid)[b"FRUCHTBAR"])
        self.cells = bytearray(pack("<HBBI", 0, 0, 0, CITY << 25) * (w*h))
        for tag, sector in grid:
            if tag in (b"GELAENDE", b"PROD2"):
                left, top = unpack_from("<HH", sector)
                for word, _, level, dx, dy in iter_unpack("<HBBbb", sector[6:]):
                    self.place(left+dx, top+dy, word, level)

    def place(self, x, y, word, level=48, owner=CITY):
        ident, angle = word & 0x3fff, word >> 14
        w, h = SIZES.get(ident, SHAPES.get(ident, (1, 1)))
        if angle & 1:
            w, h = h, w
        for dx, dy in product(range(w), range(h)):
            p = (y+dy)*self.width + x+dx
            pack_into("<HBBI", self.cells, p*8, ident, angle*64 + dy*8 + dx,
                      0x80 if not dx and not dy else 0, (owner << 25) | level)

    def request(self, x=10, y=10, angle=0, ident=1479, *, islands=False):
        body = bytes(self.terrain + self.textures + self.soil + self.cells)
        head = pack("<4sI8HII", b"QPL2", len(body), self.width, self.height, x, y,
                    CITY, angle, 0, int(islands), 0 if ident == 1479 else ident, 0)
        return head, body

    def apply(self, case, x, y, *, count=1, angle=0, ident=1479, sizes=SIZES,
              islands=False, offshore=False, dry=0):
        reply = live_plan.plan(*self.request(x, y, angle, ident, islands=islands), sizes)
        magic, size, a, b, w, h, plans, padding = unpack_from("<4sI5B3s", reply)
        case.assertEqual((magic, size, plans, padding), (b"QOK2", 8+5*w*h, count, bytes((offshore, dry, 0))))
        case.assertEqual(len(reply), size+8)
        case.assertTrue(0 < w <= 64 and 0 < h <= 64)
        case.assertTrue(a+w <= self.width and b+h <= self.height)
        changed = {}
        n = w*h
        for i in range(n):
            u, v = a+i%w, b+i//w
            pos = v*self.width+u
            action = unpack_from("<H", reply, 16+2*i)[0]
            self.textures[2*pos:2*pos+2] = reply[16+2*(n+i):18+2*(n+i)]
            self.terrain[pos+v] = reply[16+4*n+i]
            if action:
                changed[u, v] = action
                self.soil[pos] &= 0xf0
                if action != 1:
                    case.assertIn(action & 0x3fff, (2, *PIERS))
                    self.place(u, v, action)
        pw, ph = sizes[ident]
        case.assertEqual(list(changed.values()).count(2), pw*ph*count-dry)
        return changed

    def deck(self):
        # A further free site lets the reader reconstruct the completed island.
        data, _, pending, *_ = live_plan._snapshot(*self.request(4, 4))
        if pending != [(4, 4)]:
            raise AssertionError("A prior plan still occupies the deck.")
        deck, = find_decks(data)
        return deck


class LivePlans(unittest.TestCase):
    def test_compact_and_long_quays_on_every_shore_and_rotation(self):
        for side, ident, angle in product("NESW", (1480, 1481), range(4)):
            with self.subTest(side=side, ident=ident, angle=angle):
                state = Snapshot(island(side))
                w, h = SIZES[ident]
                if angle % 2:
                    w, h = h, w
                x, y = 14-w if side == "E" else 10, 14-h if side == "S" else 10
                edits = state.apply(self, x, y, ident=ident, angle=angle)
                self.assertEqual({p for p, action in edits.items() if action == 2},
                                 set(product(range(x, x+w), range(y, y+h))))
                deck = state.deck()
                self.assertEqual(deck[:5], (x, y, w, h, side))
                span, depth = (w, h) if side in "NS" else (h, w)
                self.assertEqual(len(deck[5]), span+2*depth+2)
                self.assertEqual({p: a for p, a in edits.items() if a > 2}, deck[5])
                self.assertEqual(state.terrain[24::25], b"\xff"*24)

    def test_compact_widening_then_standard_extension(self):
        state = Snapshot(island())
        state.apply(self, 10, 10, ident=1480)
        state.place(11, 10, 1482)
        added = state.apply(self, 13, 10, ident=1480)
        self.assertEqual(state.deck()[:5], (10, 10, 4, 2, "N"))
        self.assertEqual({p for p, a in added.items() if a == 2},
                         set(product(range(12, 14), range(10, 12))))
        self.assertNotIn((11, 10), added)
        added = state.apply(self, 10, 13)
        self.assertEqual(state.deck()[:5], (10, 10, 4, 6, "N"))
        self.assertEqual({p for p, a in added.items() if a == 2},
                         set(product(range(10, 14), range(12, 16))))
        self.assertNotIn((11, 10), added)

    def test_long_blocks_can_join_standard_decks_but_never_fill_shipping_lanes(self):
        state = Snapshot(_island(district.save(sites=())))
        state.apply(self, 10, 10)
        state.apply(self, 15, 10)
        state.apply(self, 10, 15, ident=1481, angle=1)
        self.assertEqual(state.deck()[:5], (10, 10, 8, 8, "N"))
        with self.assertRaisesRegex(ValueError, "eight open water tiles"):
            live_plan.plan(*state.request(10, 24, 1, 1481), SIZES)

    def test_compact_plans_need_a_drop_and_a_clear_wall(self):
        shallow = island(edits={(x, 12): 40 for x in range(10, 13)})
        with self.assertRaisesRegex(ValueError, "deeper water"):
            live_plan.plan(*Snapshot(shallow).request(ident=1480), SIZES)
        for obstruction in (11, 1483, 1484, 1485, 1486):
            state = Snapshot(island())
            state.place(10, 12, obstruction)
            with self.subTest(obstruction=obstruction), self.assertRaises(ValueError):
                live_plan.plan(*state.request(ident=1480), SIZES)

    def test_long_extension_moving_each_existing_wall_in_both_orientations(self):
        for angle, vertical, edge in product((0, 1), (False, True), ("N", "E", "S", "W")):
            shore = "W" if vertical else "N"
            if edge == shore:
                continue
            with self.subTest(angle=angle, shore=shore, edge=edge):
                state = Snapshot(_island(district.save(sites=(), vertical=vertical, south=30)))
                w, h = (4, 8) if not angle else (8, 4)
                x, y = (10, 16) if vertical else (16, 10)
                state.apply(self, x, y, angle=angle, ident=1481)
                old = set(product(range(x, x+w), range(y, y+h)))
                dx, dy = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}[edge]
                added = state.apply(self, x+dx*(w+1), y+dy*(h+1), angle=angle, ident=1481)
                self.assertTrue(old.isdisjoint(added))
                self.assertEqual({p for p, a in added.items() if a == 2},
                                 {(u+dx*w, v+dy*h) for u, v in old})
                self.assertEqual(state.deck()[:5], (min(x, x+dx*w), min(y, y+dy*h),
                                                    w+w*abs(dx), h+h*abs(dy), shore))

    def test_live_only_shapes_do_not_mix_with_pending_or_claim_a_partial_wall(self):
        for ident in (1480, 1481):
            state = Snapshot(_island(district.save(sites=())))
            state.place(25, 10, 1479)
            messages = []
            reply = live_plan.responder(SIZES, messages.append)(*state.request(ident=ident))
            self.assertEqual(reply, live_plan.DECLINE)
            self.assertIn("pending 4×4", messages[-1])
            self.assertNotIn("free plan", messages[-1])
            state = Snapshot(_island(district.save(sites=())))
            state.apply(self, 10, 10)
            with self.assertRaisesRegex(ValueError, "entire 4-tile wall"):
                live_plan.plan(*state.request(15, 10, 0, ident), SIZES)

    def test_long_block_checks_outer_tiles_ownership_edge_margin_and_rotated_width(self):
        for angle in range(4):
            state = Snapshot(_island(district.save(sites=())))
            w, h = (8, 4) if angle & 1 else (4, 8)
            state.place(9+w, 9+h, 11)
            with self.assertRaisesRegex(ValueError, "contains an object"):
                live_plan.plan(*state.request(10, 10, angle, 1481), SIZES)
            state.place(9+w, 9+h, 0, owner=15)
            with self.assertRaisesRegex(ValueError, "own"):
                live_plan.plan(*state.request(10, 10, angle, 1481), SIZES)
            state = Snapshot(_island(district.save(sites=())))
            with self.assertRaisesRegex(ValueError, "Invalid live"):
                live_plan.plan(*state.request(40-w-4, 10, angle, 1481), SIZES)
            state.apply(self, 40-w-5, 10, angle=angle, ident=1481)

    def test_new_platform_all_shores_and_rotations(self):
        for side, angle in product("NESW", range(4)):
            with self.subTest(side=side, angle=angle):
                state = Snapshot(island(side))
                edits = state.apply(self, 10, 10, angle=angle)
                self.assertEqual({p for p, action in edits.items() if action == 2}, SITE)
                self.assertEqual(state.terrain[24::25], b"\xff"*24)
                if side == "N":
                    self.assertEqual({p: a for p, a in edits.items() if a > 2},
                                     {(u, v): ident | rot << 14
                                      for u, v, ident, rot, *_ in north_rim()})

    def test_live_jobs_chain_and_keep_roads_and_housing(self):
        state = Snapshot(_island(district.save(sites=())))
        state.apply(self, 10, 10)
        self.assertEqual(state.deck()[:5], (10, 10, 4, 4, "N"))
        for x in range(10, 14):
            state.place(x, 10, 2500)
        state.place(10, 11, 1620 | 0x4000)
        side = state.apply(self, 15, 10)
        self.assertTrue(SITE.isdisjoint(side))
        self.assertEqual({p for p, act in side.items() if act == 2},
                         set(product(range(14, 18), range(10, 14))))
        self.assertEqual(state.deck()[:5], (10, 10, 8, 4, "N"))
        messages = []
        reply = live_plan.responder(SIZES, messages.append)(*state.request(10, 15))
        self.assertEqual(reply, live_plan.DECLINE)
        self.assertIn("8-tile wall", messages[-1])
        state.place(10, 15, 1479 | 0xc000)
        seaward = state.apply(self, 14, 15, count=2)
        self.assertTrue(set(product(range(10, 18), range(10, 14))).isdisjoint(seaward))
        deck = state.deck()
        self.assertEqual(deck[:5], (10, 10, 8, 8, "N"))
        self.assertEqual(len(deck[5]), 26)

    def test_shallow_water_is_implicit_only_without_attributes_or_offset(self):
        state = Snapshot(island())
        index = 8 * (13 * state.width + 10)
        for offset, attrs in ((0, 128), (1, 0), (0, 1)):
            pack_into("<HBBI", state.cells, index, 11, offset, attrs, CITY << 25 | 12)
            with self.assertRaisesRegex(ValueError, "contains an object"):
                live_plan.plan(*state.request(), SIZES)
        pack_into("<HBBI", state.cells, index, 11, 0, 0, CITY << 25 | 12)
        self.assertEqual(state.apply(self, 10, 10)[10, 13], 2)

    def test_plans_cross_live_sector_boundaries(self):
        from unittest.mock import patch
        with patch.object(district, "N", 256):
            state = Snapshot(_island(district.save(sites=())))
        state.place(122, 10, 1479 | 0x4000)
        # A second anchor at 126 spans both the original and larger sectors.
        request = state.request(126, 10)
        with patch.object(live_plan, "SECTOR", 32):
            reference = live_plan.plan(*request, SIZES)
        self.assertEqual(live_plan.plan(*request, SIZES), reference)
        edits = state.apply(self, 126, 10, count=2)
        self.assertEqual({p for p, a in edits.items() if a == 2},
                         set(product(range(122, 130), range(10, 14))))
        self.assertEqual(state.deck()[:5], (122, 10, 8, 4, "N"))

    def test_owner_plane_matches_point_set_and_never_wraps_at_edges(self):
        state = Snapshot(island())
        state.place(5, 8, 0, owner=15)
        _, owned, *_ = live_plan._snapshot(*state.request())
        expected = set(product(range(state.width), range(state.height))) - {(5, 8)}
        self.assertEqual(set(owned), expected)
        self.assertEqual(len(owned), len(expected))
        self.assertTrue(expected <= owned)
        for invalid in ((5, 8), (state.width, 0), (-1, 1), (0, -1), (0, state.height)):
            self.assertFalse({invalid} <= owned)
            self.assertFalse({invalid: 1}.keys() <= owned)

    def test_sparse_grid_diffs_include_both_bytes_and_outer_rows(self):
        for stride in (1, 2):
            before = bytes(15*stride)
            after = bytearray(before)
            after[0] = after[4*stride] = after[-1] = 1
            self.assertEqual(list(live_plan._changes(before, after, 5, stride)), [0, 4, 14])

    def test_safety_gates_decline_invalid_header_or_payload(self):
        head, body = Snapshot(island()).request()
        messages = []
        respond = live_plan.responder(SIZES, messages.append)
        for offset, value in ((8, 12), (10, 257), (12, 3), (14, 16), (16, 15),
                              (18, 4), (20, 1), (22, 1), (24, 1478), (24, 1479), (24, 1482),
                              (26, 1), (28, 1)):
            bad = bytearray(head)
            pack_into("<H", bad, offset, value)
            with self.subTest(offset=offset):
                self.assertEqual(respond(bytes(bad), body), live_plan.DECLINE)
        for bad, payload in ((b"NOPE"+head[4:], body), (head, body[:-1]),
                             (head[:4]+pack("<I", len(body)-1)+head[8:], body[:-1])):
            self.assertEqual(respond(bad, payload), live_plan.DECLINE)

    def test_incomplete_occupied_unowned_or_prepaid_layouts_refused(self):
        for issue in ("gap", "duplicate", "incomplete", "occupied", "unowned", "paid"):
            state = Snapshot(_island(district.save(sites=())))
            if issue == "gap":
                state.place(14, 10, 1479)
                state.place(10, 14, 1479)
            elif issue == "duplicate":
                state.place(10, 10, 1479)
            elif issue == "incomplete":
                state.place(14, 10, 1479)
                state.place(16, 12, 0)
            elif issue == "occupied":
                state.place(11, 11, 11)
            elif issue == "unowned":
                state.place(13, 16, 0, owner=15)
            else:
                state.place(14, 10, 1478)
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                live_plan.plan(*state.request(), SIZES)


if __name__ == "__main__":
    unittest.main()
