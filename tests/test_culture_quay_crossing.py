"""Reproduce the two recorded ramp orientations and whole-bridge checks."""

from itertools import product
import os
from pathlib import Path
from struct import iter_unpack, pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings.quay import AUTO_LOW, AUTO_RAISED, REMOVE_BRIDGE
from anno1503_overhaul.culture_buildings.live_trim import MARK, TrimSelection
from anno1503_overhaul.culture_buildings.quay_crossing import ARCH_IDS, AmbiguousBridgeAxis, crossing, crossing_quote
from anno1503_overhaul.culture_buildings.reclamation import TileError
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_shape import _isle
from test_culture_reclamation import island, N, OWNER


ARCHES = {**SHAPES, **dict.fromkeys(ARCH_IDS, (1, 1))}


def _channel(count=10, axis=0, *, shoal=0, lanes=1):
    """Two owned roads just behind tapered straight walls."""
    heights = {}
    for x, y in OWNER:
        u = y if axis else x
        distance = min(u-6, 6+count-u)
        heights[x, y] = 48 if distance < 0 else max(shoal, (32, 16, 8, 0)[min(distance, 3)])
    state = Snapshot(island(edits=heights))
    line = [(12, i) if axis else (i, 12) for i in range(6, 6+count)]
    for j in range(12, 12+lanes):
        for i, angle in ((5, 1-axis), (6+count, 3-axis)):
            state.place(*((j, i) if axis else (i, j)), 3974 | angle << 14)
        for i in (4, 7+count):
            state.place(*((j, i) if axis else (i, j)), 1482 | axis << 14)
    return state, line


def _words(job):
    return [(word & 0x3fff, word >> 14) for word, in iter_unpack("<H", job[20:])]


def _deck(job):
    x, y, w, h = job[8:12]
    return {(x+i%w, y+i//w): word for i, word in enumerate(_words(job))}


def _placed(state, job):
    result = Snapshot(_isle(state))
    for point, (ident, angle) in _deck(job).items():
        result.place(*point, ident | angle << 14)
    return _isle(result)


def _survivors(axis, lanes, length=5):
    """Recreate native demolition of entire lanes of a grand bridge."""
    state, line = _channel(length, axis, lanes=3)
    wide = crossing(_isle(state), OWNER, ARCHES, line[0], line[-1], AUTO_RAISED, 2)
    deck = {p: word for p, word in _deck(wide).items() if p[1-axis]-12 in lanes}
    for point, (ident, angle) in deck.items():
        state.place(*point, ident | angle << 14)
    return state, deck


def _legacy_rails(job, axis):
    """Recreate the exact original P2123 layout without invoking the planner."""
    w, h = job[10:12]
    lanes, length = (w, h) if axis else (h, w)
    result = bytearray(job[:20])
    for row in range(w*h):
        i, lane = (row//w, row%w) if axis else (row%w, row//w)
        if 0 < lane < lanes-1:
            piece, angle = 1477, axis+2
        elif length >= 3 and i in (0, length-1):
            piece, angle = 1484, axis if lane else axis+2
        else:
            piece, angle = 1485, axis+2 if lane else axis
        result.extend(pack("<H", piece | angle << 14))
    return bytes(result)


def _build(state, line, tool):
    job = crossing(_isle(state), OWNER, SHAPES, line[0], line[-1], tool)
    for point, (ident, angle) in zip(line, _words(job)):
        state.place(*point, ident | angle << 14)
    return Snapshot(_isle(state))


class CrossingTests(unittest.TestCase):
    def test_only_hover_waits_for_a_low_bridge_direction(self):
        for axis, lanes, length in product((0, 1), range(1, 5), (1, 5)):
            with self.subTest(axis=axis, lanes=lanes, length=length):
                state, line = _channel(length, axis, lanes=lanes)
                trim = TrimSelection(infrastructure=True)
                header, payload = state.request(*line[0], lanes-1, AUTO_LOW, islands=True)
                hover = b"QPV2"+header[4:]
                self.assertEqual(trim.propose(header, payload, ARCHES, None), MARK)
                result = trim.propose(hover, payload, ARCHES, None)
                self.assertEqual(trim.propose(hover, payload, ARCHES, None), result)
                if length > 1:
                    self.assertEqual(result, MARK)
                    with self.assertRaises(AmbiguousBridgeAxis):
                        trim.propose(header, payload, ARCHES, None)
                else:
                    self.assertEqual(result[:4], b"QBRG")
                    x, y = line[0]
                    blocker = x+axis*(lanes-1), y+(1-axis)*(lanes-1)
                    state.place(*blocker, 3974)
                    changed = state.request(*line[0], lanes-1, AUTO_LOW, islands=True)[1]
                    with self.assertRaises(TileError) as error:
                        trim.propose(hover, changed, ARCHES, None)
                    self.assertEqual(error.exception.tile, blocker)

    def test_isolated_whole_arch_lanes_can_be_removed_from_either_bank_or_the_middle(self):
        for axis, lanes, length in product((0, 1), ((0,), (1,), (2,), (0, 1), (1, 2)), (2, 5, 10)):
            with self.subTest(axis=axis, lanes=lanes, length=length):
                state, deck = _survivors(axis, lanes, length)
                data = _isle(state)
                first, last = next(iter(deck)), next(reversed(deck))
                if axis == 1 and length == 5 and lanes == (2,):
                    # Original report: a single right rail of a vertical bridge.
                    self.assertEqual(list(deck.values()), [(1422, 1)] + [(1425, 1)]*3 + [(1420, 3)])
                for p in (first, list(deck)[len(deck)//2], last):
                    job = crossing(data, OWNER, ARCHES, p, p, REMOVE_BRIDGE, 0)
                    self.assertEqual(_deck(job), deck)
                    self.assertEqual(unpack_from("<HBB", job, 16), (len(deck), 0, len(lanes)-1))
                end = (first[0], last[1]) if axis else (last[0], first[1])
                self.assertEqual(_deck(crossing(data, OWNER, ARCHES, end, first, REMOVE_BRIDGE, 3)), deck)
                with self.assertRaises(ValueError):
                    crossing(data, OWNER-{last}, ARCHES, first, first, REMOVE_BRIDGE, 0)

    def test_remnant_rejects_missing_span_bad_ramp_unrelated_lane_and_blocked_landing(self):
        for point, word in (((14, 8), 0), ((14, 10), 1422 | 3 << 14), ((14, 7), 1425),
                            ((14, 9), 1426 | 1 << 14), ((15, 7), 1485), ((14, 11), 0)):
            state, _ = _survivors(1, (2,))
            state.place(*point, word)
            with self.subTest(point=point, word=word), self.assertRaises(ValueError):
                crossing(_isle(state), OWNER, ARCHES, (14, 6), (14, 6), REMOVE_BRIDGE, 0)
        # A completely missing centre leaves two separate runs, never one
        # selection that silently expands through the intervening water.
        state, deck = _survivors(1, (0, 2))
        for x in (12, 14):
            job = crossing(_isle(state), OWNER, ARCHES, (x, 7), (x, 7), REMOVE_BRIDGE, 0)
            self.assertEqual(_deck(job), {p: word for p, word in deck.items() if p[0] == x})
        # A pair of adjacent identical outer rails cannot form one design.
        state, deck = _survivors(1, (2,))
        for (x, y), (ident, angle) in deck.items():
            state.place(x-1, y, ident | angle << 14)
        with self.assertRaises(ValueError):
            crossing(_isle(state), OWNER, ARCHES, (14, 7), (14, 7), REMOVE_BRIDGE, 0)

    def test_wide_rails_stay_outside_and_covered_roof_reaches_both_banks(self):
        for axis, angle, length in product((0, 1), range(4), (2, 3, 5, 9, 10, 11)):
            with self.subTest(axis=axis, angle=angle, length=length):
                lanes = (1, 2, 3, 1)[angle]
                state, line = _channel(length, axis, lanes=lanes)
                data = _isle(state)
                start, end = line[0], line[-1]
                job = crossing(data, OWNER, ARCHES, start, end, AUTO_RAISED, angle)
                back = crossing(data, OWNER, ARCHES, end, start, AUTO_RAISED, angle)
                self.assertEqual(job[:12]+job[16:], back[:12]+back[16:])
                self.assertEqual(unpack_from("<HBB", job, 16), (lanes*length, length >= 10, lanes-1))
                price = crossing_quote(AUTO_RAISED, length*lanes, short=True, lanes=lanes)
                self.assertEqual(price, tuple(n*lanes for n in crossing_quote(AUTO_RAISED, length, short=True)))
                deck = _deck(job)
                self.assertEqual(len(deck), length*lanes)
                for pos, (x, y) in enumerate(line):
                    row = [deck[x+j*axis, y+j*(1-axis)] for j in range(lanes)]
                    if pos in (0, length-1):
                        rotation = (1 if axis else 2) if pos == 0 else (3 if axis else 0)
                        models = ([1490], [1420, 1422], [1420, 1421, 1422], [1427])[angle]
                        if rotation in (2, 3):
                            models = models[::-1]
                    else:
                        rotation = axis
                        models = ([1486], [1423, 1425], [1423, 1424, 1425], [1426])[angle]
                    self.assertEqual(row, [(piece, rotation) for piece in models])
                placed = _placed(state, job)
                for p in deck:
                    remove = crossing(placed, OWNER, ARCHES, p, p, REMOVE_BRIDGE, 0)
                    self.assertEqual(_deck(remove), deck)
                    self.assertEqual(remove[18], 0)
                for j in range(lanes):
                    a, b = [(x+axis*j, y+(1-axis)*j) for x, y in (start, end)]
                    self.assertEqual(_deck(crossing(placed, OWNER, ARCHES, b, a, REMOVE_BRIDGE, 2)), deck)

    def test_arch_discovery_prices_and_preexisting_single_lane_archives(self):
        state, line = _channel(5, lanes=3)
        a, b = line[0], line[-1]
        data = _isle(state)
        for angle in range(4):
            old = crossing(data, OWNER, SHAPES, a, b, AUTO_RAISED, angle)
            self.assertEqual(_words(old), [(1490, 2)] + [(1486, 0)]*3 + [(1490, 0)])
            self.assertEqual(old, crossing(data, OWNER, ARCHES, a, b, AUTO_RAISED, 0))
        for dimensions in ({**SHAPES, 1420: (1, 1)}, {**ARCHES, 1424: (1, 2)}):
            with self.assertRaisesRegex(ValueError, "dimensions"):
                crossing(data, OWNER, dimensions, a, b, AUTO_RAISED, 1)
        for count, lanes in ((3, 3), (6, 4), (7, 3), (12, 0), (12, 1.5), (64, 2)):
            with self.assertRaises(ValueError):
                crossing_quote(AUTO_RAISED, count, lanes=lanes, short=True)
        self.assertEqual(crossing_quote(AUTO_RAISED, 6, lanes=3, short=True), (1500, 24, 12, 6))

    def test_an_outer_lane_shoal_blocks_ship_clearance_and_incomplete_arch_is_never_removed(self):
        for axis in (0, 1):
            state, line = _channel(10, axis, lanes=3)
            a, b = line[0], line[-1]
            def at(x, y):
                return (y, x) if axis else (x, y)
            x, y = at(11, 15)
            state.terrain[y*(N+1)+x] = 16
            data = _isle(state)
            self.assertEqual(crossing(data, OWNER, ARCHES, a, b, AUTO_RAISED, 1)[18], 1)
            wide = crossing(data, OWNER, ARCHES, a, b, AUTO_RAISED, 2)
            self.assertEqual(wide[18], 0)
            built = _placed(state, wide)
            for point, word in ((at(6, 14), 0), (at(9, 13), 1426), (at(8, 12), 1425),
                                (at(11, 15), 1423), (at(15, 13), 1490)):
                changed = Snapshot(built)
                changed.place(*point, word)
                with self.subTest(axis=axis, point=point, word=word), self.assertRaises(ValueError):
                    crossing(_isle(changed), OWNER, ARCHES, a, a, REMOVE_BRIDGE, 0)
            for point in (at(11, 14), at(4, 14), at(16, 13)):
                with self.assertRaises(ValueError):
                    crossing(data, OWNER-{point}, ARCHES, a, b, AUTO_RAISED, 2)
            state.place(*at(10, 15), 1426)
            with self.assertRaisesRegex(ValueError, "adjacent"):
                crossing(_isle(state), OWNER, ARCHES, a, b, AUTO_RAISED, 2)

    @unittest.skipUnless(os.environ.get("ANNO_CULTURE_STOCK"), "Needs licensed stock files.")
    def test_promenade_to_pier_path_and_bollard_exception_in_every_archive(self):
        from anno1503_overhaul.culture_buildings.compose import ARCHIVES
        from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields, read_entries
        from anno1503_overhaul.culture_buildings.quay import water_entries
        from anno1503_overhaul.culture_buildings.waterfront_set import waterfront_entries

        for name in ARCHIVES:
            path = Path(os.environ["ANNO_CULTURE_STOCK"]) / name
            archive = read_entries(path)
            archive.update({_entry_id(data): data for data in (*water_entries(path), *waterfront_entries(path))})
            for ident in (1477, 1482, 1484, 1485, 1486, 1490, 3974, 3975, 3977, 3982, 3983, 3988):
                with self.subTest(archive=name, ident=ident):
                    fields = entry_fields(archive[ident])
                    self.assertEqual(fields[b"HEAD"][:2], bytes((1, 1)))
                    self.assertEqual(fields[b"PRODTYPE"], b"STRASSE\0" if ident == 1482 else b"PIER\0")
                    mask = tuple(row for row, in iter_unpack("<I", fields[b"WALKMASK"]))
                    self.assertEqual(mask, (0, 7, 7) if ident == 3988 else (0, 0, 0))

    def test_wide_footbridges_reload_and_remove_by_any_decorated_tile(self):
        for axis, lanes, length in product((0, 1), range(1, 5), (1, 2, 3, 5, 6, 7, 8, 9, 10, 11)):
            with self.subTest(axis=axis, width=lanes, length=length):
                state, line = _channel(length, axis, lanes=lanes)
                data = _isle(state)
                a, b = line[0], line[-1]
                job = crossing(data, OWNER, SHAPES, a, b, AUTO_LOW, lanes-1)
                back = crossing(data, OWNER, SHAPES, b, a, AUTO_LOW, lanes-1)
                self.assertEqual(job[:12]+job[16:], back[:12]+back[16:])
                self.assertEqual(unpack_from("<HBB", job, 16), (length*lanes, 0, lanes-1))
                self.assertEqual(tuple(job[10:12]), (lanes, length) if axis else (length, lanes))
                self.assertEqual(crossing_quote(AUTO_LOW, length*lanes),
                                 tuple(length*lanes*v for v in (250, 4, 2, 1)))
                words = _words(job)
                self.assertEqual(len(words), length*lanes)
                # Both edges are part of the continuous stone walkway.
                # Only opposing entrance pairs and sparse accents may interrupt it.
                accents = {7: {3}, 9: {4}, 10: {3, 6}, 11: {3, 7}}
                pairs = {0, length-1} | accents.get(length, set())
                for (u, v), model in _deck(job).items():
                    pos, lane = (v-6, u-12) if axis else (u-6, v-12)
                    if lanes == 1:
                        self.assertEqual(model, (1485, axis))
                    elif pos in pairs and lane in (0, lanes-1):
                        self.assertEqual(model, (1484, axis if lane else axis+2))
                    else:
                        self.assertEqual(model, (1477, axis+2))
                self.assertTrue(all(angle % 2 == axis for _, angle in words))
                placed = _placed(state, job)
                for p in _deck(job):
                    restored = crossing(placed, OWNER, SHAPES, p, p, REMOVE_BRIDGE, 0)
                    self.assertEqual(restored[:12]+restored[16:], job[:12]+job[16:])
                for j in range(lanes):
                    left, right = [(x+axis*j, y+(1-axis)*j) for x, y in (a, b)]
                    restored = crossing(placed, OWNER, SHAPES, right, left, REMOVE_BRIDGE, 3)
                    self.assertEqual(restored[:12]+restored[16:], job[:12]+job[16:])

    def test_exact_legacy_rails_remain_removable_but_mixed_patterns_are_refused(self):
        for axis, lanes, length in product((0, 1), (2, 3, 4), (1, 2, 3, 6, 7, 10)):
            with self.subTest(axis=axis, width=lanes, length=length):
                state, line = _channel(length, axis, lanes=lanes)
                job = crossing(_isle(state), OWNER, SHAPES, line[0], line[-1], AUTO_LOW, lanes-1)
                old = _legacy_rails(job, axis)
                data = _placed(state, old)
                for p in (line[0], line[length//2], max(_deck(old))):
                    restored = crossing(data, OWNER, SHAPES, p, p, REMOVE_BRIDGE, 0)
                    self.assertEqual(_deck(restored), _deck(old))
                # Swap exactly one old rail for a new stone, or vice versa.
                rail = next(p for p, (ident, _) in _deck(old).items() if ident == 1485)
                for source, replacement in ((job, old), (old, job)):
                    mixed = Snapshot(_placed(state, source))
                    ident, angle = _deck(replacement)[rail]
                    mixed.place(*rail, ident | angle << 14)
                    with self.assertRaises(ValueError):
                        crossing(_isle(mixed), OWNER, SHAPES, rail, rail, REMOVE_BRIDGE, 0)

    def test_unmarked_stone_strips_and_parallel_manual_posts_are_not_bridges(self):
        for length, lanes, ident in product((1, 2, 5), (2, 3, 4), (1477, 1484)):
            state, line = _channel(length, lanes=lanes)
            for x, y in line:
                for j in range(lanes):
                    state.place(x, y+j, ident | 2 << 14)
            with self.assertRaises(ValueError):
                crossing(_isle(state), OWNER, SHAPES, line[0], line[0], REMOVE_BRIDGE, 0)

    def test_short_arch_has_two_matching_ramps_and_no_shipping_claim(self):
        self.assertEqual(crossing_quote(AUTO_RAISED, 2, short=True), (500, 8, 4, 2))
        for axis in (0, 1):
            state, line = _channel(2, axis)
            data = _isle(state)
            with self.assertRaisesRegex(ValueError, "bridge span"):
                crossing(data, OWNER, SHAPES, *line, AUTO_RAISED)
            job = crossing(data, OWNER, SHAPES, *line, AUTO_RAISED, 3)
            self.assertEqual(job[18:20], bytes(2))
            self.assertEqual(_words(job), [(1490, 2-axis), (1490, 3*axis)])
            for p in line:
                restored = crossing(_placed(state, job), OWNER, SHAPES, p, p, REMOVE_BRIDGE, 0)
                self.assertEqual(restored[:12]+restored[16:], job[:12]+job[16:])
        with self.assertRaisesRegex(ValueError, "bridge span"):
            crossing(data, OWNER, SHAPES, line[0], line[0], AUTO_RAISED, 0)

    def test_all_lanes_require_valid_banks_and_one_has_to_be_walkable_end_to_end(self):
        state, line = _channel(5, lanes=3)
        a, b = line[0], line[-1]
        state.place(5, 12, 3988 | 1 << 14)
        with self.assertRaisesRegex(ValueError, "bollard"):
            crossing(_isle(state), OWNER, SHAPES, a, b, AUTO_LOW, 0)
        # A previously constructed single lane can still be demolished.
        original = _build(Snapshot(_isle(state)), line, AUTO_LOW)
        crossing(_isle(original), OWNER, SHAPES, a, b, REMOVE_BRIDGE, 0)
        crossing(_isle(state), OWNER, SHAPES, a, b, AUTO_LOW, 2)
        state.place(11, 13, 3988 | 3 << 14)
        state.place(11, 14, 3988 | 3 << 14)
        with self.assertRaisesRegex(ValueError, "bollard"):
            crossing(_isle(state), OWNER, SHAPES, a, b, AUTO_LOW, 2)
        for point, word in (((11, 14), 3981), ((12, 14), 1620), ((9, 14), 11),
                            ((8, 15), 1485), ((9, 11), 1477), ((9, 14), 1484)):
            state, _ = _channel(5, lanes=3)
            state.place(*point, word)
            with self.subTest(point=point, word=word), self.assertRaises(ValueError):
                crossing(_isle(state), OWNER, SHAPES, a, b, AUTO_LOW, 2)
        state, _ = _channel(5, lanes=3)
        for point in ((10, 14), (4, 14), (11, 14)):
            with self.assertRaises(ValueError):
                crossing(_isle(state), OWNER-{point}, SHAPES, a, b, AUTO_LOW, 2)

    def test_refuse_detached_piers_incomplete_pattern_and_overlong_crossings(self):
        state, line = _channel(5, lanes=4)
        a, b = line[0], line[-1]
        job = crossing(_isle(state), OWNER, SHAPES, a, b, AUTO_LOW, 3)
        built = _placed(state, job)
        for point, word in (((10, 12), 0), ((6, 14), 1485), ((6, 15), 1477),
                            ((8, 14), 1477), ((8, 15), 1485), ((9, 11), 1485)):
            changed = Snapshot(built)
            changed.place(*point, word)
            with self.subTest(point=point), self.assertRaises(ValueError):
                crossing(_isle(changed), OWNER, SHAPES, a, a, REMOVE_BRIDGE, 0)
        for piece in (1477, 1484):
            loose = Snapshot(_isle(state))
            for p in line:
                loose.place(*p, piece)
            with self.assertRaises(ValueError):
                crossing(_isle(loose), OWNER, SHAPES, a, a, REMOVE_BRIDGE, 0)
        for angle in (-1, 4, 1.5, True):
            with self.assertRaises(ValueError):
                crossing(_isle(state), OWNER, SHAPES, a, b, AUTO_LOW, angle)
        with self.assertRaisesRegex(ValueError, "length"):
            crossing(_isle(state), OWNER, SHAPES, (3, 12), (18, 12), AUTO_LOW, 3)

    def test_build_either_direction_reload_select_by_any_piece_or_both_ends(self):
        for axis, tool, length in product((0, 1), (AUTO_RAISED, AUTO_LOW), (3, 5, 9, 10, 11)):
            with self.subTest(axis=axis, tool=tool, length=length):
                state, line = _channel(length, axis)
                data = _isle(state)
                src = crossing(data, OWNER, SHAPES, line[0], line[-1], tool)
                reverse = crossing(data, OWNER, SHAPES, line[-1], line[0], tool)
                self.assertEqual(src[:12]+src[16:], reverse[:12]+reverse[16:])
                self.assertEqual(src[:4], b"QBRG")
                self.assertEqual(unpack_from("<I", src, 4)[0], len(src)-8)
                self.assertEqual(unpack_from("<HBB", src, 16), (length, tool == AUTO_RAISED and length >= 10, 0))
                if tool == AUTO_RAISED:
                    self.assertEqual(_words(src), [(1490, 1 if axis else 2)] + [(1486, axis)]*(length-2)
                                     + [(1490, 3 if axis else 0)])
                else:
                    self.assertEqual(_words(src), [(1485, axis)]*length)
                built = _isle(_build(state, line, tool))
                with self.assertRaises(ValueError):
                    crossing(built, OWNER, SHAPES, line[0], line[-1], tool)
                for a, b in [(line[0], line[-1]), (line[-1], line[0]), *((p, p) for p in line)]:
                    job = crossing(built, OWNER, SHAPES, a, b, REMOVE_BRIDGE)
                    self.assertEqual(job[8:12], src[8:12])
                    self.assertEqual(job[12:16], bytes((*a, *b)))
                    self.assertEqual(job[18], 0)
                    self.assertEqual(_words(job), _words(src))

    def test_prices_match_manual_pieces_and_only_high_deep_lanes_report_clearance(self):
        self.assertEqual(crossing_quote(AUTO_RAISED, 10), (3700, 56, 36, 18))
        self.assertEqual(crossing_quote(AUTO_LOW, 10), (2500, 40, 20, 10))
        self.assertEqual(crossing_quote(REMOVE_BRIDGE, 10), (0, 0, 0, 0))
        state, line = _channel(shoal=16)
        self.assertEqual(crossing(_isle(state), OWNER, SHAPES, line[0], line[-1], AUTO_RAISED)[18], 0)
        for n in (0, 1, 2, 64):
            with self.assertRaises(ValueError):
                crossing_quote(AUTO_RAISED, n)
        for axis in (0, 1):
            state, line = _channel(1, axis)
            job = crossing(_isle(state), OWNER, SHAPES, line[0], line[0], AUTO_LOW)
            self.assertEqual(_words(job), [(1485, axis)])

    def test_natural_shore_to_wall_keeps_the_road_and_requires_a_landing(self):
        state, line = _channel(5, 1)
        state.place(12, 5, 2527)
        for y, z in enumerate((48, 40, 32, 16, 16, 32), 6):
            for x in (12, 13):
                state.terrain[y*(N+1)+x] = z
        sizes = {**SHAPES, 2527: (1, 1)}
        job = crossing(_isle(state), OWNER, sizes, line[0], line[-1], AUTO_RAISED)
        self.assertEqual(_words(job), [(1490, 1)] + [(1486, 1)]*3 + [(1490, 3)])
        state.place(12, 5, 1620)
        with self.assertRaisesRegex(ValueError, "landing"):
            crossing(_isle(state), OWNER, sizes, line[0], line[-1], AUTO_RAISED)

    def test_ownership_dry_approaches_resources_and_footprints(self):
        state, line = _channel()
        data = _isle(state)
        for p in (line[1], (4, 12), (16, 12)):
            with self.assertRaises(ValueError):
                crossing(data, OWNER-{p}, SHAPES, line[0], line[-1], AUTO_RAISED)
        for point, word in (((8, 12), 11), ((8, 12), 2), ((8, 12), 1485), ((8, 10), 500),
                            ((8, 11), 1490), ((5, 12), 3981), ((4, 12), 1620)):
            changed = Snapshot(data)
            changed.place(*point, word)
            with self.subTest(point=point, word=word), self.assertRaises(ValueError):
                crossing(_isle(changed), OWNER, SHAPES, line[0], line[-1], AUTO_RAISED)
        for end in ((15, 13), line[5], line[0]):
            with self.assertRaises(ValueError):
                crossing(data, OWNER, SHAPES, line[0], end, AUTO_RAISED)

    def test_branch_missing_piece_wrong_rotation_and_partial_removal_refused(self):
        state, line = _channel()
        built = _isle(_build(state, line, AUTO_RAISED))
        with self.assertRaises(ValueError):
            crossing(built, OWNER, SHAPES, line[0], line[5], REMOVE_BRIDGE)
        for point, word in ((line[0], 1490), (line[4], 0), (line[4], 1485),
                            (line[5], 1486 | 0x4000), ((9, 11), 1486)):
            changed = Snapshot(built)
            changed.place(*point, word)
            with self.subTest(point=point, word=word), self.assertRaises(ValueError):
                crossing(_isle(changed), OWNER, SHAPES, line[2], line[2], REMOVE_BRIDGE)


if __name__ == "__main__":
    unittest.main()
