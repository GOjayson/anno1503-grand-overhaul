"""Replay sparse demolition actions on a synthetic live map and reload it."""

from itertools import product
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan
from anno1503_overhaul.culture_buildings.quay import PLAN_SIZES
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes
from anno1503_overhaul.culture_buildings.quay_trim import trim
from anno1503_overhaul.culture_buildings.reclamation import _corners
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_edges import _edit
from test_culture_quay_shape import _block, _isle, _water
from test_culture_reclamation import island


def _cut(case, state, original, selected):
    data, owned, _, z, gfx, *_ = live_plan._snapshot(*state.request(4, 4))
    decks = find_shapes(data)
    target, = (deck for deck in decks if selected <= deck[0])
    kept = target[0] - selected
    heights, paint, edits, soil = trim(data, original, owned, SHAPES, selected)
    case.assertTrue(selected <= edits.keys())
    case.assertTrue(kept.isdisjoint(edits))
    for y in range(state.height):
        i = y * state.width
        state.terrain[i+y:i+y+state.width] = heights[i:i+state.width]
    for pos in range(state.width * state.height):
        point = pos % state.width, pos // state.width
        if point not in edits:
            case.assertEqual(paint[2*pos:2*pos+2], gfx[2*pos:2*pos+2])
            case.assertEqual(soil[pos], state.soil[pos] & 15)
            if point[0] < state.width-1 and point[1] < state.height-1:
                case.assertEqual(_corners(z, state.width, *point), _corners(heights, state.width, *point))
        else:
            action = edits[point]
            state.place(*point, 0 if action == 1 else action)
    state.soil[:] = soil
    state.textures[:] = paint
    restored = Snapshot(_isle(state))
    shapes = find_shapes(_isle(restored))
    for deck in decks:
        if deck != target:
            case.assertIn(deck, shapes)
    case.assertEqual(len(shapes), len(decks) - int(not kept))
    if kept:
        (_, _, wall), = (deck for deck in shapes if deck[0] == kept)
        case.assertEqual({p: w for p, w in edits.items() if w > 1},
                         {p: w for p, w in wall.items() if p in edits})
    return restored


class TrimTests(unittest.TestCase):
    def test_corner_then_whole_quay_every_size_coast_and_rotation(self):
        for side, ident, angle in product("NESW", PLAN_SIZES, range(2)):
            with self.subTest(side=side, ident=ident, angle=angle):
                state = Snapshot(island(side))
                original = _isle(state)
                w, h = PLAN_SIZES[ident]
                if angle:
                    w, h = h, w
                x, y = 14-w if side == "E" else 10, 14-h if side == "S" else 10
                state.apply(self, x, y, ident=ident, angle=angle, sizes=SHAPES, islands=True)
                corner = {(x if side == "E" else x+w-1, y if side == "S" else y+h-1)}
                state = _cut(self, state, original, corner)
                state = _cut(self, state, original, _block(x, y, w, h) - corner)
                self.assertEqual(_isle(state), original)

    def test_offshore_single_corner_reloads_then_extends_and_shrinks(self):
        state = _water(south=31)
        original = _isle(state)
        state.apply(self, 15, 17, islands=True, offshore=True, sizes=SHAPES)
        state = _cut(self, state, original, {(15, 17)})
        state.apply(self, 15, 22, islands=True, offshore=True, sizes=SHAPES)
        state = _cut(self, state, original, _block(15, 23, 4, 2))
        (block, side, _), = find_shapes(_isle(state))
        self.assertEqual((len(block), side), (23, "O"))
        self.assertEqual(_isle(_cut(self, state, original, block)), original)

    def test_mixed_shore_preserves_original_dry_path_and_preexisting_soil(self):
        state = Snapshot(island(edits={(12, 11): 48, (13, 11): 48}))
        state.place(12, 10, 1482)
        original = _isle(state)
        state.apply(self, 10, 10, sizes=SHAPES, islands=True, dry=1)
        state = _cut(self, state, original, _block(10, 12, 4, 2))
        (remaining, _, _), = find_shapes(_isle(state))
        self.assertEqual(_isle(_cut(self, state, original, remaining)), original)

    def test_occupied_wing_and_bridge_survive_sibling_trim(self):
        state = _water(south=31)
        original = _isle(state)
        for x, y, ident in ((10, 10, 1489), (10, 19, 1488), (17, 19, 1488)):
            state.apply(self, x, y, ident=ident, sizes=SHAPES, islands=True)
        # A two-cell bridge anchored one row away still uses the landing.
        rotated = Snapshot(_isle(state))
        rotated.place(13, 19, 3993 | 0x4000)
        data, owned, *_ = live_plan._snapshot(*rotated.request(4, 4))
        with self.assertRaisesRegex(ValueError, "landing"):
            trim(data, original, owned, {**SHAPES, 3993: (2, 1)}, _block(10, 20, 2, 2))
        for ramp in (1420, 1421, 1422, 1427):
            attached = Snapshot(_isle(state))
            attached.place(13, 20, ramp)
            data, owned, *_ = live_plan._snapshot(*attached.request(4, 4))
            with self.subTest(ramp=ramp), self.assertRaisesRegex(ValueError, "landing"):
                trim(data, original, owned, {**SHAPES, ramp: (1, 1)}, _block(10, 20, 2, 2))
        objects = {(13, 10): 2500, (14, 12): 1620, (13, 20): 1490, (14, 20): 1486,
                   (15, 20): 1490 | 0x8000, (18, 21): 1482}
        for point, word in objects.items():
            state.place(*point, word)
        data, owned, *_ = live_plan._snapshot(*state.request(4, 4))
        with self.assertRaisesRegex(ValueError, "landing"):
            trim(data, original, owned, SHAPES, _block(10, 20, 2, 2))
        with self.assertRaisesRegex(ValueError, "occupied"):
            trim(data, original, owned, SHAPES, _block(10, 18, 2, 4))
        restored = _cut(self, state, original, _block(10, 18, 1, 4))
        actual = live_plan._snapshot(*restored.request(4, 4))[5]
        self.assertEqual({p: actual[p] for p in objects}, objects)

    def test_cut_one_bank_only_and_reject_narrow_notch_or_split(self):
        state = _water(south=31)
        original = _isle(state)
        state.apply(self, 10, 16, ident=1489, sizes=SHAPES, islands=True, offshore=True)
        state.apply(self, 28, 16, sizes=SHAPES, islands=True, offshore=True)
        data, owned, *_ = live_plan._snapshot(*state.request(4, 4))
        for cut in (set(), {(10, 16), (28, 16)}, {(15, 23)}, _block(12, 17, 4, 4),
                    _block(12, 16, 2, 8), _block(9, 15, 2, 2)):
            with self.subTest(cut=cut), self.assertRaises(ValueError):
                trim(data, original, owned, SHAPES, cut)
        cut = _block(12, 21, 4, 3)
        self.assertEqual(trim(data, original, owned, SHAPES, cut),
                         trim(data, original, owned, SHAPES, reversed(sorted(cut))))
        state = _cut(self, state, original, cut)
        state = _cut(self, state, original, _block(10, 16, 8, 8) - cut)
        state = _cut(self, state, original, _block(28, 16, 4, 4))
        self.assertEqual(_isle(state), original)

    def test_ownership_footprint_and_terrain_proofs_before_any_change(self):
        state = Snapshot(island())
        original = _isle(state)
        state.apply(self, 10, 10, sizes=SHAPES, islands=True)
        data, owned, *_ = live_plan._snapshot(*state.request(4, 4))
        cut = {(13, 13)}
        for bad in (set(owned) - {(13, 13)}, set(owned) - {(14, 14)}, set(owned) - {(15, 15)}):
            with self.assertRaisesRegex(ValueError, "own"):
                trim(data, original, bad, SHAPES, cut)
        for tag, raw in ((b"HEIGHT", bytes([11])), (b"GFXID", bytes([0, 0])),
                         (b"FRUCHTBAR", bytes([7]))):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                trim(_edit(data, tag, (15, 15), raw), original, owned, SHAPES, cut)
        for invalid in (b"", data, _isle(Snapshot(island("E")))):
            with self.assertRaises(ValueError):
                trim(data, invalid, owned, SHAPES, cut)
        with self.assertRaisesRegex(ValueError, "connected"):
            trim(data, original, owned, SHAPES, _block(10, 10, 4, 1))
        for x, y, ident in ((13, 13, 2500), (11, 11, 1620), (11, 13, 500 | 0x4000),
                            (13, 13, 11), (15, 15, 1477), (15, 15, 1490)):
            changed = Snapshot(data)
            changed.place(x, y, ident)
            with self.subTest(ident=ident), self.assertRaises(ValueError):
                trim(_isle(changed), original, owned, SHAPES, cut)


if __name__ == "__main__":
    unittest.main()
