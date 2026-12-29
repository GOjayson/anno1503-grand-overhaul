"""Reconstruct vacant berths from a live wall, including after a fresh snapshot."""

from itertools import product
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings.quay_berth import berth
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes
from anno1503_overhaul.culture_buildings.quay_join import elbow, join, restyle
from anno1503_overhaul.culture_buildings.quay_trim import trim
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_elbow import _apply
from test_culture_quay_join import _ocean, _read
from test_culture_quay_shape import _block
from test_culture_reclamation import N, island


def _toggle(case, state, first, last, opening, dimensions=SHAPES):
    data, owned, *_ = _read(state)
    edits, remove = berth(data, owned, dimensions, first, last)
    case.assertIs(remove, opening)
    case.assertEqual((edits, remove), berth(data, owned, dimensions, last, first))
    changed = Snapshot(data)
    for (x, y), word in edits.items():
        case.assertNotEqual(word & 0x3fff, 3981)
        changed.place(x, y, 0 if remove else word)
    return Snapshot(_read(changed)[0]), edits


class Berths(unittest.TestCase):
    def test_exact_oriented_four_and_five_tile_runs_after_reload_all_presets(self):
        state = _ocean()
        original = _read(state)[0]
        state, _, _ = _apply(state, original, join, _block(7, 7, 4, 8))
        state.place(8, 8, 2500)
        state.place(7, 11, 1620)
        point = (7, 7)
        for style in range(4):
            if style:
                state, _, _ = _apply(state, original, restyle, point, point, style)
            before = _read(state)[0]
            for first, last, angle in (((6, 7), (6, 11), 3), ((7, 6), (10, 6), 2),
                                       ((7, 15), (10, 15), 0), ((11, 14), (11, 10), 1)):
                with self.subTest(style=style, first=first, last=last):
                    opened, removed = _toggle(self, state, first, last, True)
                    self.assertEqual(len(removed), 4 if not angle % 2 else 5)
                    self.assertEqual({word >> 14 for word in removed.values()}, {angle})
                    self.assertFalse(find_shapes(_read(opened)[0]))
                    closed, restored = _toggle(self, opened, last, first, False)
                    self.assertEqual(restored, removed)
                    self.assertEqual(_read(closed)[0], before)

    def test_four_wide_on_all_coasts_and_one_tile_on_angular_deck(self):
        first, last = (10, 14), (13, 14)
        for side in "NESW":
            state = Snapshot(island(side))
            state.apply(self, 10, 10, sizes=SHAPES, islands=True)
            before = _read(state)[0]
            opened, _ = _toggle(self, state, first, last, True)
            closed, _ = _toggle(self, opened, last, first, False)
            self.assertEqual(_read(closed)[0], before)
            first, last = (N-1-first[1], first[0]), (N-1-last[1], last[0])
        state = _ocean()
        state, _, _ = _apply(state, _read(state)[0], elbow, (7, 7), (14, 14), False, 1)
        opened, _ = _toggle(self, state, (14, 15), (14, 15), True)
        closed, _ = _toggle(self, opened, (14, 15), (14, 15), False)
        self.assertEqual(_read(closed)[0], _read(state)[0])

    def test_tiny_deck_with_no_distinguishing_pier_left_uses_stock_when_closed(self):
        state = _ocean()
        original = _read(state)[0]
        point = (10, 10)
        stock, _, _ = _apply(state, original, join, {point})
        plain, _, _ = _apply(stock, original, restyle, point, point, 1)
        self.assertNotEqual(_read(plain)[0], _read(stock)[0])
        opened, _ = _toggle(self, plain, (10, 11), (10, 11), True)
        repaired, _ = _toggle(self, opened, (10, 11), (10, 11), False)
        self.assertEqual(_read(repaired)[0], _read(stock)[0])

    def test_one_gap_prevents_partial_restore_second_opening_and_deck_edits(self):
        state = Snapshot(island())
        original = _read(state)[0]
        state.apply(self, 10, 10, sizes=SHAPES, islands=True)
        first, last = (10, 14), (13, 14)
        opened, _ = _toggle(self, state, first, last, True)
        data, owned, *_ = _read(opened)
        for a, b in ((first, (12, 14)), ((9, 10), (9, 13)), ((9, 14), last), ((10, 16), (13, 16))):
            with self.assertRaises(ValueError):
                berth(data, owned, SHAPES, a, b)
        with self.assertRaises(ValueError):
            trim(data, original, owned, SHAPES, {(10, 10)})
        with self.assertRaises(ValueError):
            restyle(data, original, owned, SHAPES, (10, 10), (10, 10), 1)
        with self.assertRaises(ValueError):
            join(data, original, owned, SHAPES, _block(10, 14, 4, 2), snap=True)
        for x, y, ident in ((10, 14, 1477), (10, 13, 1620), (12, 14, 11), (11, 15, 1490)):
            blocked = Snapshot(data)
            blocked.place(x, y, ident)
            current = _read(blocked)[0]
            with self.subTest(x=x, y=y, ident=ident), self.assertRaises(ValueError):
                berth(current, owned, SHAPES, first, last)
            self.assertEqual(_read(blocked)[0], current)
        closed, _ = _toggle(self, opened, first, last, False)
        self.assertEqual(_read(closed)[0], _read(state)[0])

    def test_reject_corners_diagonal_foreign_tiles_bridge_and_damaged_planes(self):
        state = _ocean()
        state, _, _ = _apply(state, _read(state)[0], join, _block(7, 7, 4, 4))
        data, owned, *_ = _read(state)
        first, last = (7, 6), (10, 6)
        for a, b in (((6, 6), (6, 6)), ((6, 6), (7, 7)), ((6, 6), last), ((7, 7), (7, 8))):
            with self.assertRaises(ValueError):
                berth(data, owned, SHAPES, a, b)
        opened, _ = _toggle(self, state, first, last, True)
        for sample, foreign in product((state, opened), ((10, 6), (8, 8), (9, 11))):
            sample_data = _read(sample)[0]
            with self.assertRaisesRegex(ValueError, "own"):
                berth(sample_data, set(owned)-{foreign}, SHAPES, first, last)
            for ident in (1490, *range(1420, 1428)):
                blocked = Snapshot(sample_data)
                blocked.place(8, 5, ident)
                with self.assertRaisesRegex(ValueError, "landing"):
                    berth(_read(blocked)[0], owned, {**SHAPES, ident: (1, 1)}, first, last)
            broken = Snapshot(sample_data)
            broken.textures[2*(6*broken.width+8)] ^= 7
            with self.assertRaises(ValueError):
                berth(_read(broken)[0], owned, SHAPES, first, last)


if __name__ == "__main__":
    unittest.main()
