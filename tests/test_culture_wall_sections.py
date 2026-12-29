"""Sectional wall finishes recovered exclusively from the live island planes."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_trim
from anno1503_overhaul.culture_buildings.quay import RESTYLE
from anno1503_overhaul.culture_buildings.quay_canal import canal
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes, openings
from anno1503_overhaul.culture_buildings.quay_extension import extend_shape
from anno1503_overhaul.culture_buildings.quay_join import join, next_style, restyle
from anno1503_overhaul.culture_buildings.quay_trim import trim
from test_culture_live_plan import Snapshot
from test_culture_quay_berth import _toggle
from test_culture_quay_canal import _water
from test_culture_quay_elbow import _apply
from test_culture_quay_join import _ocean, _read
from test_culture_quay_marina import PORT
from test_culture_quay_shape import _block


SIZES = {**PORT, RESTYLE: (1, 1), 1355: (2, 2)}


def wall(state):
    (_, _, rim), = find_shapes(_read(state)[0], SIZES)
    return rim


class WallSections(unittest.TestCase):
    def setUp(self):
        state = _ocean()
        self.base = _read(state)[0]
        self.state, _, _ = _apply(state, self.base, join, _block(6, 8, 11, 6), dimensions=SIZES, style=1)

    def test_all_finishes_and_orientations_with_reversed_endpoints_and_reload(self):
        for first, last, facing in (((7, 14), (12, 14), 0), ((17, 12), (17, 9), 1),
                                    ((12, 7), (7, 7), 2), ((5, 9), (5, 12), 3)):
            state = self.state
            area = live_trim.selection(first, last)
            for mode in (3, 0, 2, 1):
                with self.subTest(facing=facing, mode=mode):
                    prior = wall(state)
                    before = _read(state)
                    state, edits, _ = _apply(state, self.base, restyle, first, last, mode, dimensions=SIZES)
                    expected = {(u, v): (3975, 3974, 3982+((u+v) & 1), 3977)[mode] | facing << 14
                                for u, v in area}
                    self.assertEqual(edits, expected)
                    self.assertEqual(wall(state), prior | expected)
                    self.assertEqual(_read(state)[3:5], before[3:5])
                    self.assertEqual(self.state.soil, state.soil)
                    first, last = last, first
            self.assertEqual(_read(state)[0], _read(self.state)[0])

    def test_single_stair_survives_other_edits_and_both_extensions_until_paving_cycle(self):
        point = (10, 14)
        state, edits, _ = _apply(self.state, self.base, restyle, point, point, 3, dimensions=SIZES)
        self.assertEqual(edits, {point: 3977})
        state, _, _ = _apply(state, self.base, restyle, (5, 9), (5, 12), 2, dimensions=SIZES)
        state, _ = _toggle(self, state, (8, 7), (10, 7), True, SIZES)
        face = wall(state)
        preserved = {p: face[p] for p in {point} | _block(5, 9, 1, 4)}
        data, owned, *_ = _read(state)
        extension = _block(17, 9, 2, 2)
        fixed, _ = extend_shape(data, (18, 9), (2, 2), SIZES, owned, find_shapes(data, SIZES),
                                islands=True, style=0)
        drawn, _, _ = _apply(state, self.base, join, extension, dimensions=SIZES, style=0)
        self.assertEqual(wall(Snapshot(fixed)), wall(drawn))
        shortened, _, _ = _apply(drawn, self.base, trim, extension, dimensions=SIZES)
        for saved in (drawn, shortened):
            self.assertEqual({p: wall(saved)[p] for p in preserved}, preserved)
            self.assertEqual(openings(wall(saved)).keys(), _block(8, 7, 3, 1))
        style = next_style(_read(state)[0], (8, 8), SIZES)
        self.assertEqual(style, 2)
        reset, _, _ = _apply(state, self.base, restyle, (8, 8), (8, 8), style, dimensions=SIZES)
        self.assertEqual(wall(reset)[point], 3982)
        self.assertEqual(openings(wall(reset)).keys(), _block(8, 7, 3, 1))

    def test_canal_split_and_rejoin_preserve_the_same_stairs_on_opposite_banks(self):
        state = _water(24)
        base = _read(state)[0]
        state, _, _ = _apply(state, base, join, _block(10, 16, 16, 8), dimensions=SIZES, style=1)
        stairs = {(11, 24): 3977, (24, 15): 3977 | 2 << 14}
        for point in stairs:
            state, _, _ = _apply(state, base, restyle, point, point, 3, dimensions=SIZES)
        channel = _block(13, 16, 10, 8)
        cut, edits, (_, shipping) = _apply(state, base, canal, channel, dimensions=SIZES)
        self.assertTrue(shipping)
        self.assertTrue(edits.keys().isdisjoint(stairs))
        self.assertEqual(len(find_shapes(_read(cut)[0], SIZES)), 2)
        rebuilt, _, _ = _apply(cut, base, join, channel, dimensions=SIZES)
        self.assertEqual({p: wall(rebuilt)[p] for p in stairs}, stairs)

    def test_blind_landing_stays_intact_when_an_extension_moves_the_wall_pattern(self):
        state = _water(24)
        base = _read(state)[0]
        extension = _block(8, 16, 2, 2)
        for width, style, finish in ((5, 0, None), (6, 0, None), (5, 2, 1), (6, 3, 2)):
            with self.subTest(width=width, style=style):
                deck, _, _ = _apply(state, base, join, _block(10, 16, 12, 12), dimensions=SIZES, style=style)
                area = _block(18-width, 24, width+2, 4)
                cut, _, (_, shipping) = _apply(deck, base, canal, area, dimensions=SIZES)
                self.assertFalse(shipping)
                # The centre stair at (16,24) already matches the original
                # pattern, and both posts match the all-post preset.
                faces = _block(19-width, 24, width, 1) | {(18-width, 27), (19, 27)}
                expected = {p: word for p, word in wall(cut).items() if p in faces}
                self.assertEqual(expected[16, 24], 3977)
                data, owned, *_ = _read(cut)
                fixed, _ = extend_shape(data, (7, 16), (2, 2), SIZES, owned, find_shapes(data, SIZES),
                                        islands=True, style=finish)
                drawn, edits, _ = _apply(cut, base, join, extension, dimensions=SIZES, style=finish)
                self.assertTrue(edits.keys().isdisjoint(faces))
                trimmed, _, _ = _apply(drawn, base, trim, extension, dimensions=SIZES)
                for saved in (Snapshot(fixed), drawn, trimmed):
                    restored = wall(saved)
                    self.assertEqual({p: restored[p] for p in faces}, expected)

    def test_open_landing_flank_remains_open_and_explicit_restyle_still_wins(self):
        state = _water()
        base = _read(state)[0]
        deck, _, _ = _apply(state, base, join, _block(10, 16, 12, 12), dimensions=SIZES)
        cut, _, _ = _apply(deck, base, canal, _block(13, 24, 7, 4), dimensions=SIZES)
        cut, _ = _toggle(self, cut, (13, 27), (13, 27), True, SIZES)
        extended, _, _ = _apply(cut, base, join, _block(8, 16, 2, 2), dimensions=SIZES)
        self.assertEqual(openings(wall(extended)).keys(), {(13, 27)})
        self.assertEqual(wall(extended)[16, 24], 3977)
        reset, _, _ = _apply(extended, base, restyle, (10, 16), (10, 16), 1, dimensions=SIZES)
        self.assertEqual(openings(wall(reset)).keys(), {(13, 27)})
        self.assertEqual(wall(reset)[16, 24], 3974)
        self.assertEqual(wall(reset)[19, 27] & 0x3fff, 3974)

    def test_blind_cut_needs_an_open_water_mouth_to_receive_landing_details(self):
        for vertical in (False, True):
            state = _water(24, vertical)
            base = _read(state)[0]
            deck, _, _ = _apply(state, base, join, _block(10, 10, 12, 12), dimensions=SIZES, style=1)
            for seaward in (False, True):
                with self.subTest(vertical=vertical, seaward=seaward):
                    area = _block(12, 18 if seaward else 10, 5, 4)
                    if vertical:
                        area = {(y, x) for x, y in area}
                    survey = live_trim.TrimSelection(infrastructure=True)
                    cut, edits, (_, shipping) = _apply(deck, base, canal, area, dimensions=SIZES,
                                                       survey=survey.measure)
                    self.assertFalse(shipping or survey.channel.navigable)
                    self.assertEqual(survey.channel.landing, seaward)
                    details = [word & 0x3fff for p, word in edits.items() if p in area]
                    self.assertEqual(details.count(3977), int(seaward))
                    self.assertEqual(details.count(3982)+details.count(3983), 2*seaward)
                    self.assertTrue(wall(cut))

    def test_existing_dock_and_open_flanks_remain_intact_during_both_style_actions(self):
        state, _ = _toggle(self, self.state, (7, 14), (11, 14), True, SIZES)
        state.place(8, 13, 2769)
        for start, end, mode in (((12, 14), (14, 14), 3), ((8, 8), (8, 8), 2)):
            state, edits, _ = _apply(state, self.base, restyle, start, end, mode, dimensions=SIZES)
            self.assertEqual(openings(wall(state)).keys(), _block(7, 14, 5, 1))
            self.assertEqual(wall(state).occupied, _block(8, 14, 3, 1))
            self.assertTrue(edits.keys().isdisjoint(_block(7, 14, 5, 1)))
            self.assertEqual(_read(state)[5][8, 13], 2769)
        with self.assertRaisesRegex(ValueError, "straight strip"):
            _apply(state, self.base, restyle, (6, 14), (12, 14), 0, dimensions=SIZES)

    def test_post_parity_and_geometry_are_rechecked_even_after_a_mixed_finish(self):
        state, _, _ = _apply(self.state, self.base, restyle, (10, 7), (12, 7), 2, dimensions=SIZES)
        data = _read(state)[0]
        self.assertFalse(find_shapes(data, {**SIZES, 3983: (1, 2)}))
        for word in (3982 | 2 << 14, 3983 | 1 << 14, 3981 | 2 << 14):
            changed = Snapshot(data)
            changed.place(10, 7, word)
            self.assertFalse(find_shapes(_read(changed)[0], SIZES))

    def test_gaps_corners_foreign_tiles_bridge_guards_and_old_catalogues(self):
        start, end = (7, 14), (13, 14)
        altered, _ = _toggle(self, self.state, (9, 14), (10, 14), True, SIZES)
        for state, first, last in ((altered, start, end), (altered, (9, 14), (9, 14)),
                                   (self.state, (5, 14), start), (self.state, start, (17, 10)),
                                   (self.state, start, (7, 7)), (self.state, start, (7, 13))):
            with self.subTest(first=first, last=last), self.assertRaises(ValueError):
                _apply(state, self.base, restyle, first, last, 3, dimensions=SIZES)
        data, owned, *_ = _read(self.state)
        with self.assertRaisesRegex(ValueError, "own"):
            restyle(data, self.base, set(owned)-{(9, 14)}, SIZES, start, end, 3)
        with self.assertRaisesRegex(ValueError, "already"):
            restyle(data, self.base, owned, SIZES, start, end, 1)
        with self.assertRaises(ValueError):
            live_trim._check_start(*self.state.request(*start, 3, RESTYLE, islands=True), PORT)
        for model in (3981, 3988, 3982, 3977 | 1 << 14):
            changed = Snapshot(data)
            changed.place(9, 14, model)
            self.assertFalse(find_shapes(_read(changed)[0], SIZES))
        self.state.place(9, 15, 1490)
        with self.assertRaisesRegex(ValueError, "landing"):
            _apply(self.state, self.base, restyle, start, end, 3, dimensions=SIZES)


if __name__ == "__main__":
    unittest.main()
