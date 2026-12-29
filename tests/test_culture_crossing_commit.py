"""Replay QBRG and QWAL city commands, including both clicks and payment."""

from pathlib import Path
from struct import pack, unpack
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import quay_outline
from anno1503_overhaul.culture_buildings.quay import AUTO_LOW, AUTO_RAISED, BERTH, REMOVE_BRIDGE, RESTYLE
from anno1503_overhaul.culture_buildings.live_pipe import PlacementReview
from anno1503_overhaul.culture_buildings.quay_crossing import ARCH_IDS, crossing, crossing_quote
import test_culture_live_commit as host
import test_culture_quay_outline as outline
from test_culture_live_plan import Snapshot
from test_culture_live_quay import SLOTS, WORLD
from test_culture_quay_crossing import _build, _channel, _deck, _legacy_rails, _placed, _survivors, _words
from test_culture_quay_shape import _isle
from test_culture_reclamation import OWNER
import test_culture_trim_commit as removal


class CrossingCommit(removal.TrimCommit):
    sizes = {**removal.TrimCommit.sizes,
             **dict.fromkeys((AUTO_RAISED, AUTO_LOW, REMOVE_BRIDGE, RESTYLE, BERTH, *ARCH_IDS), (1, 1))}

    def setUp(self):
        super().setUp()
        self.vm.mem_write(host.MARKER, b"QF18")

    def begin_bridge(self, tool, first, angle):
        self.respond = PlacementReview(self.sizes, self.events.append, Mock(), "en", islands=True,
                                       journal=Mock(directory=self.directory), infrastructure=True)
        self.assertTrue(self.hover(*first, tool, angle), self.events)
        self.assertEqual(self.click(*first, tool, angle=angle), b"", self.events)
        self.assert_untouched()

    def select_new_bridge(self, tool, first, last, angle=0):
        self.begin_bridge(tool, first, angle)
        self.assertTrue(self.hover(*last, tool, angle), self.events)
        end, reply = self.respond.trim.ready
        self.assertEqual(end, last)
        self.assertEqual(reply[:4], b"QBRG")
        x, y, w, h = reply[8:12]
        feedback = unpack("<8H4i", self.vm.mem_read(host.FEEDBACK, 32))
        self.assertEqual(feedback[:6], (tool, host.LEFT+last[0], host.TOP+last[1], angle, 1, w*h))
        self.assertEqual(feedback[8:], (
            host.LEFT+x, host.TOP+y, host.LEFT+x+w, host.TOP+y+h))
        self.assert_untouched()
        return reply

    def test_low_bridge_first_tile_waits_until_two_banks_define_an_axis(self):
        for axis in (0, 1):
            for angle in range(4):
                with self.subTest(axis=axis, angle=angle):
                    self.state, line = _channel(5, axis, lanes=angle+1)
                    self.begin_bridge(AUTO_LOW, line[0], angle)
                    self.assertTrue(self.hover(*line[0], AUTO_LOW, angle), self.events)
                    self.assertIsNone(self.respond.trim.ready)
                    self.assertEqual(self.respond.last[1], "crossing_next")
                    self.assertEqual(self.vm.mem_read(host.FEEDBACK+8, 2), pack("<H", 2))
                    self.assertTrue(self.hover(*line[-1], AUTO_LOW, angle), self.events)
                    self.assertEqual(self.respond.trim.ready[0], line[-1])
                    self.assert_untouched()

    def test_infrastructure_wide_and_arch_both_directions_price_and_reload_removal(self):
        for axis in (0, 1):
            for tool, length, angle in ((AUTO_LOW, 1, 1), (AUTO_LOW, 2, 2), (AUTO_LOW, 6, 3),
                                        (AUTO_LOW, 5, 1), (AUTO_LOW, 7, 2), (AUTO_LOW, 10, 3),
                                        (AUTO_RAISED, 2, 0), (AUTO_RAISED, 2, 2), (AUTO_RAISED, 2, 3),
                                        (AUTO_RAISED, 5, 1), (AUTO_RAISED, 10, 1), (AUTO_RAISED, 11, 2),
                                        (AUTO_RAISED, 11, 3)):
                lanes = (1, 2, 3, 1)[angle] if tool == AUTO_RAISED else 1+angle
                with self.subTest(tool=tool, axis=axis, length=length, angle=angle):
                    self.reset_accounts()
                    self.state, line = _channel(length, axis, lanes=lanes)
                    reply = self.select_new_bridge(tool, line[-1], line[0], angle)
                    self.assertEqual(reply[18:20], bytes((tool == AUTO_RAISED and length >= 10, lanes-1)))
                    self.assertEqual(self.click(*line[0], tool, angle=angle), bytes(4), self.events)
                    expected = _deck(reply)
                    self.assertEqual(len(expected), length*lanes)
                    self.assertFalse(self.writes or self.cleared)
                    self.assertEqual(self.placed, [(word, x, y, angle, 48, 0x04000000)
                                                   for (x, y), (word, angle) in expected.items()])
                    coins, bricks, wood, tools = crossing_quote(tool, length*lanes, short=True, lanes=lanes)
                    self.assertEqual(self.vm.mem_read(host.PLAYER+0x98, 4), pack("<I", 50000-coins))
                    for j, cost in enumerate((tools, wood, bricks)):
                        address = host.CITY+0x478+12*(41+j)
                        self.assertEqual(self.vm.mem_read(address, 4), pack("<I", 256*(600-cost)))
                        self.assertEqual(self.vm.mem_read(address+8, 2), pack("<H", 256*cost))
                        self.assertEqual(self.vm.mem_read(host.CITY+0x71C+8*j, 4), pack("<I", 256*cost))
                    self.reset_accounts()
                    self.state = Snapshot(_placed(self.state, reply))
                    tile = next((p for p, (ident, _) in expected.items() if ident in (1477, 1424, 1426)), line[-1])
                    remove = self.select_new_bridge(REMOVE_BRIDGE, tile, tile)
                    self.assertEqual(_deck(remove), expected)
                    self.assertEqual(self.click(*tile, REMOVE_BRIDGE, angle=0), bytes(4), self.events)
                    self.assertEqual(self.cleared, list(expected))
                    self.assertFalse(self.placed)
                    self.assertEqual(self.writes, [("water", *reply[8:12])])
                    self.check_payment(0)

    def test_rejected_crossing_keeps_all_lanes_and_marks_the_obstructed_tile(self):
        renderer = outline.DistrictOutline()
        renderer.setUp()
        for axis in (0, 1):
            for tool, angle, lanes, length in (
                    (AUTO_RAISED, 1, 2, 6), (AUTO_RAISED, 2, 3, 6), (AUTO_RAISED, 3, 1, 6),
                    (AUTO_LOW, 1, 2, 6), (AUTO_LOW, 2, 3, 6), (AUTO_LOW, 3, 4, 6),
                    (AUTO_LOW, 3, 4, 1)):
                for reverse in (False, True):
                    with self.subTest(axis=axis, tool=tool, angle=angle, length=length, reverse=reverse):
                        self.state, line = _channel(length, axis, lanes=lanes)
                        first, last = (line[-1], line[0]) if reverse else (line[0], line[-1])
                        self.select_new_bridge(tool, first, last, angle)
                        green = unpack("<8H4i", self.vm.mem_read(host.FEEDBACK, 32))
                        x, y = line[length//2]
                        blocker = x+axis*(lanes-1), y+(1-axis)*(lanes-1)
                        self.state.place(*blocker, 3974)
                        self.begin_bridge(tool, first, angle)
                        self.assertFalse(self.hover(*last, tool, angle), self.events)
                        raw = bytes(self.vm.mem_read(host.FEEDBACK, 48))
                        _, u, v, _, state, _, bx, by, *rect = unpack("<8H4i", raw[:32])
                        self.assertEqual(state, 0)
                        self.assertEqual(tuple(rect), green[8:])
                        self.assertEqual((bx, by), (host.LEFT+blocker[0], host.TOP+blocker[1]))
                        renderer.vm.mem_write(outline.FRAME + quay_outline.STATUS, raw)
                        renderer.draw(tool, state, (u, v, u+1, v+1), 0xD15C, state=state, obstacle=(bx, by))
                        self.assertEqual(len(renderer.strips), 2)
                        for strip, (l, t, r, b), colour in zip(
                                renderer.strips, (rect, (bx, by, bx+1, by+1)),
                                (quay_outline.REJECTED, quay_outline.BLOCKER)):
                            ring = ((l, t), (r, t), (r, b), (l, b), (l, t))
                            self.assertEqual(strip, [(i, 2.0, j, colour) for i, j in ring])
                        self.assert_untouched()

    def test_broad_arch_declines_underpayment_and_ship_encroaching_on_last_lane(self):
        self.state, line = _channel(10, lanes=3)
        first, last = line[0], line[-1]
        self.select_new_bridge(AUTO_RAISED, first, last, 2)
        self.vm.mem_write(host.PLAYER+0x98, pack("<I", 3*3700-1))
        self.assertEqual(self.click(*last, AUTO_RAISED, angle=2), pack("<I", 22), self.events)
        self.assertEqual(self.vm.mem_read(host.PLAYER+0x98, 4), pack("<I", 3*3700-1))
        self.vm.mem_write(host.PLAYER+0x98, pack("<I", 50000))
        self.assert_untouched()
        self.select_new_bridge(AUTO_RAISED, first, last, 2)
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+10.5, host.TOP+14.5))
        self.assertEqual(self.click(*last, AUTO_RAISED, angle=2), pack("<I", 21), self.events)
        self.assert_untouched()

    def test_city_refuses_substituted_arch_rotation_lane_roof_and_channel_clearance(self):
        self.state, line = _channel(10, lanes=3)
        first, last = line[0], line[-1]
        for angle, request, offset in ((1, 2, None), (3, 0, None), (0, 3, None),
                                       (2, 2, 18), (2, 2, 19), (2, 2, 21), (2, 2, 46), (3, 3, 22)):
            with self.subTest(angle=angle, request=request, offset=offset):
                self.begin_bridge(AUTO_RAISED, first, request)
                bad = bytearray(crossing(_isle(self.state), OWNER, self.sizes, first, last, AUTO_RAISED, angle))
                if offset is not None:
                    bad[offset] ^= 0x80 if offset == 21 else 1
                with patch("anno1503_overhaul.culture_buildings.quay_crossing.crossing", return_value=bytes(bad)):
                    self.assertFalse(self.hover(*last, AUTO_RAISED, request), self.events)
                self.assert_untouched()

    def test_broad_crossing_cannot_pay_for_only_one_lane_or_remove_under_a_cart(self):
        self.state, line = _channel(6, lanes=4)
        first, last = line[0], line[-1]
        reply = self.select_new_bridge(AUTO_LOW, first, last, 3)
        address = host.CITY+0x478+12*43
        self.vm.mem_write(address, pack("<I", 95*256))
        self.assertEqual(self.click(*last, AUTO_LOW, angle=3), pack("<I", 25), self.events)
        self.assertEqual(self.vm.mem_read(address, 4), pack("<I", 95*256))
        self.vm.mem_write(address, pack("<I", 600*256))
        self.assert_untouched()
        self.state = Snapshot(_placed(self.state, reply))
        self.select_new_bridge(REMOVE_BRIDGE, first, first)
        actor = host.SHIP+0x400
        self.vm.mem_write(SLOTS+24, pack("<Q", actor))
        self.vm.mem_write(actor, pack("<Q", host.WELT+0xFD470))
        self.vm.mem_write(actor+0x28, pack("<Q", WORLD))
        self.vm.mem_write(actor+0x40, pack("<f4xf", host.LEFT+8.5, host.TOP+15.5))
        self.assertEqual(self.click(*first, REMOVE_BRIDGE, angle=0), pack("<I", 26), self.events)
        self.assert_untouched()

    def test_city_rejects_malformed_width_or_substituted_interior_even_after_valid_first_click(self):
        self.state, line = _channel(6, lanes=4)
        first, last = line[0], line[-1]
        for offset in (19, 20, 32):
            with self.subTest(offset=offset):
                self.begin_bridge(AUTO_LOW, first, 3)
                bad = bytearray(crossing(_isle(self.state), OWNER, self.sizes, first, last, AUTO_LOW, 3))
                bad[offset] ^= 1
                with patch("anno1503_overhaul.culture_buildings.quay_crossing.crossing", return_value=bytes(bad)):
                    self.assertFalse(self.hover(*last, AUTO_LOW, 3), self.events)
                self.assert_untouched()

    def test_water_beside_a_high_rail_does_not_start_removal(self):
        self.state, _ = _survivors(1, (2,))
        self.respond = PlacementReview(self.sizes, self.events.append, Mock(), "en", islands=True,
                                       journal=Mock(directory=self.directory), infrastructure=True)
        self.assertFalse(self.hover(13, 8, REMOVE_BRIDGE), self.events)
        self.click(13, 8, REMOVE_BRIDGE, angle=0)
        self.assertIsNone(self.respond.trim.start)
        self.assertTrue(self.hover(14, 8, REMOVE_BRIDGE), self.events)
        self.assertEqual(self.click(14, 8, REMOVE_BRIDGE, angle=0), b"", self.events)
        self.assertTrue(self.hover(14, 8, REMOVE_BRIDGE), self.events)
        self.assertEqual(self.respond.trim.ready[0], (14, 8))
        self.assert_untouched()

    def test_remnant_replay_clears_only_contiguous_bank_to_bank_lanes(self):
        for axis in (0, 1):
            for lanes in ((0,), (1,), (2,), (0, 1), (1, 2), (0, 2)):
                with self.subTest(axis=axis, lanes=lanes):
                    self.state, deck = _survivors(axis, lanes)
                    tile = next(reversed(deck))
                    if lanes == (0, 2):
                        deck = {p: word for p, word in deck.items() if p[1-axis] == tile[1-axis]}
                    reply = self.select_new_bridge(REMOVE_BRIDGE, tile, tile)
                    self.assertEqual(_deck(reply), deck)
                    self.assertEqual(self.click(*tile, REMOVE_BRIDGE, angle=0), bytes(4), self.events)
                    self.assertEqual(self.cleared, list(deck))
                    self.assertEqual(self.writes, [("water", *reply[8:12])])
                    self.check_payment(0)

    def test_remnant_replay_blocks_traffic_and_forged_one_lane_removals(self):
        self.state, _ = _survivors(1, (2,))
        tile = (14, 8)
        reply = self.select_new_bridge(REMOVE_BRIDGE, tile, tile)
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+14.5, host.TOP+8.5))
        self.assertEqual(self.click(*tile, REMOVE_BRIDGE, angle=0), pack("<I", 21), self.events)
        self.assert_untouched()
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+2.5, host.TOP+2.5))
        self.select_new_bridge(REMOVE_BRIDGE, tile, tile)
        actor = host.SHIP+0x400
        self.vm.mem_write(SLOTS+24, pack("<Q", actor))
        self.vm.mem_write(actor, pack("<Q", host.WELT+0xFD470))
        self.vm.mem_write(actor+0x28, pack("<Q", WORLD))
        self.vm.mem_write(actor+0x40, pack("<f4xf", host.LEFT+14.5, host.TOP+9.5))
        self.assertEqual(self.click(*tile, REMOVE_BRIDGE, angle=0), pack("<I", 26), self.events)
        self.assert_untouched()
        self.vm.mem_write(SLOTS+24, bytes(8))
        # A stale or forged reply cannot take just one rail off an intact bridge.
        self.state, _ = _survivors(1, (0, 1, 2))
        self.begin_bridge(REMOVE_BRIDGE, tile, 0)
        with patch("anno1503_overhaul.culture_buildings.quay_crossing.crossing", return_value=reply):
            self.assertFalse(self.hover(*tile, REMOVE_BRIDGE), self.events)
        self.assert_untouched()
        # Even an exact match to an invalid combination of arch and roof
        # pieces must fail before any tile is taken away.
        self.state, _ = _survivors(1, (2,))
        wrong = 1426 | 1 << 14
        self.state.place(*tile, wrong)
        mixed = reply[:24]+pack("<H", wrong)+reply[26:]
        self.begin_bridge(REMOVE_BRIDGE, tile, 0)
        with patch("anno1503_overhaul.culture_buildings.quay_crossing.crossing", return_value=mixed):
            self.assertFalse(self.hover(*tile, REMOVE_BRIDGE), self.events)
        self.assert_untouched()

    def test_partial_removal_packet_cannot_detach_an_outer_rail_from_the_walkway(self):
        state, (first, last) = _channel(2, lanes=3)
        data = _isle(state)
        broad = _legacy_rails(crossing(data, OWNER, self.sizes, first, last, AUTO_LOW, 2), 0)
        narrow = crossing(data, OWNER, self.sizes, first, last, AUTO_LOW, 0)
        partial = crossing(_placed(state, narrow), OWNER, self.sizes, first, last, REMOVE_BRIDGE, 0)
        self.state = Snapshot(_placed(state, broad))
        self.begin_bridge(REMOVE_BRIDGE, first, 0)
        with patch("anno1503_overhaul.culture_buildings.quay_crossing.crossing", return_value=partial):
            self.assertFalse(self.hover(*last, REMOVE_BRIDGE), self.events)
        self.assert_untouched()

    def test_city_accepts_legacy_rail_removal_only_and_rejects_mixed_stone_and_rail_words(self):
        for axis in (0, 1):
            for length in (1, 2, 6, 10):
                with self.subTest(axis=axis, length=length):
                    state, line = _channel(length, axis, lanes=4)
                    first, last = line[0], line[-1]
                    stone = crossing(_isle(state), OWNER, self.sizes, first, last, AUTO_LOW, 3)
                    old = _legacy_rails(stone, axis)
                    self.state = state
                    self.begin_bridge(AUTO_LOW, first, 3)
                    with patch("anno1503_overhaul.culture_buildings.quay_crossing.crossing", return_value=old):
                        self.assertFalse(self.hover(*last, AUTO_LOW, 3), self.events)
                    self.assert_untouched()
                    self.state = Snapshot(_placed(state, old))
                    remove = self.select_new_bridge(REMOVE_BRIDGE, first, last)
                    self.assertEqual(_deck(remove), _deck(old))
                    self.assertEqual(self.click(*last, REMOVE_BRIDGE, angle=0), bytes(4), self.events)
                    self.assertEqual(self.cleared, list(_deck(old)))
                    # The simulation must validate a complete pattern even
                    # when the map and the proposed words agree tile by tile.
                    rail = next(i for i, (ident, _) in enumerate(_words(old)) if ident == 1485)
                    k = 20 + 2*rail
                    mixed = old[:k]+stone[k:k+2]+old[k+2:]
                    self.state = Snapshot(_placed(state, mixed))
                    self.begin_bridge(REMOVE_BRIDGE, first, 0)
                    with patch("anno1503_overhaul.culture_buildings.quay_crossing.crossing", return_value=mixed):
                        self.assertFalse(self.hover(*last, REMOVE_BRIDGE), self.events)
                    self.assert_untouched()

    def select_crossing(self, tool, line, *, middle=False):
        first, last = line[-1], line[0]
        if middle:
            first = last = line[len(line)//2]
        self.assertTrue(self.hover(*first, tool), self.events)
        self.assertEqual(self.click(*first, tool, angle=0), b"", self.events)
        self.assert_untouched()
        self.assertTrue(self.hover(*last, tool), self.events)
        end, reply = self.respond.trim.ready
        self.assertEqual(end, last)
        self.assertEqual(reply[:4], b"QBRG")
        feedback = unpack("<8H4i", self.vm.mem_read(host.FEEDBACK, 32))
        self.assertEqual(feedback[:6], (tool, host.LEFT+last[0], host.TOP+last[1], 0, 1, len(line)))
        self.assertEqual(feedback[8:], (
            host.LEFT+line[0][0], host.TOP+line[0][1], host.LEFT+line[-1][0]+1, host.TOP+line[-1][1]+1))
        self.assert_untouched()
        return reply

    def test_build_high_and_low_in_both_axes_with_exact_piece_prices(self):
        for tool, axis, length in ((AUTO_RAISED, 0, 3), (AUTO_RAISED, 1, 10),
                                   (AUTO_LOW, 0, 1), (AUTO_LOW, 1, 5)):
            with self.subTest(tool=tool, axis=axis, length=length):
                self.reset_accounts()
                self.state, line = _channel(length, axis)
                reply = self.select_crossing(tool, line)
                self.assertEqual(self.click(*line[0], tool, angle=0), bytes(4), self.events)
                self.assertFalse(self.writes or self.cleared)
                self.assertEqual(self.placed, [(word, x, y, angle, 48, 0x04000000)
                                               for (x, y), (word, angle) in zip(line, _words(reply))])
                coins, bricks, wood, tools = crossing_quote(tool, length)
                self.assertEqual(self.vm.mem_read(host.PLAYER+0x98, 4), pack("<I", 50000-coins))
                for i, cost in enumerate((tools, wood, bricks)):
                    address = host.CITY+0x478+12*(41+i)
                    self.assertEqual(self.vm.mem_read(address, 4), pack("<I", 256*(600-cost)))
                    self.assertEqual(self.vm.mem_read(address+8, 2), pack("<H", 256*cost))
                    self.assertEqual(self.vm.mem_read(host.CITY+0x71C+8*i, 4), pack("<I", 256*cost))

    def test_whole_removal_restores_water_without_rewriting_the_seabed_or_refunding(self):
        for tool, axis, middle in ((AUTO_LOW, 0, False), (AUTO_RAISED, 1, True)):
            with self.subTest(tool=tool, axis=axis):
                state, line = _channel(5, axis)
                self.state = _build(state, line, tool)
                self.select_crossing(REMOVE_BRIDGE, line, middle=middle)
                end = line[2] if middle else line[0]
                self.assertEqual(self.click(*end, REMOVE_BRIDGE, angle=0), bytes(4), self.events)
                self.assertFalse(self.placed)
                self.assertEqual(self.cleared, line)
                self.assertEqual(self.writes, [("water", *line[0], 1 if axis else 5, 5 if axis else 1)])
                self.check_payment(0)
                self.assertEqual(self.vm.mem_read(host.SOIL, len(state.soil)), state.soil)
                for x, y in line:
                    pos = host.CELLS+8*(y*state.width+x)
                    self.assertEqual(self.vm.mem_read(pos, 8), pack("<II", 0, host.SLOT << 25))

    def test_ship_or_cart_arriving_after_preview_blocks_the_command(self):
        state, line = _channel()
        self.state = state
        self.select_crossing(AUTO_RAISED, line)
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+10.5, host.TOP+12.5))
        self.assertEqual(self.click(*line[0], AUTO_RAISED, angle=0), pack("<I", 21), self.events)
        self.assert_untouched()
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", 634.5, 482.5))
        self.state = _build(state, line, AUTO_RAISED)
        self.select_crossing(REMOVE_BRIDGE, line)
        actor = host.SHIP+0x400
        self.vm.mem_write(SLOTS+24, pack("<Q", actor))
        self.vm.mem_write(actor, pack("<Q", host.WELT+0xFD470))
        self.vm.mem_write(actor+0x28, pack("<Q", WORLD))
        self.vm.mem_write(actor+0x40, pack("<f4xf", host.LEFT+11.5, host.TOP+12.5))
        self.assertEqual(self.click(*line[0], REMOVE_BRIDGE, angle=0), pack("<I", 26), self.events)
        self.assert_untouched()

    def test_cost_and_static_occupancy_rechecked_after_green_preview(self):
        self.state, line = _channel()
        self.select_crossing(AUTO_RAISED, line)
        self.state.place(*line[5], 11)
        self.assertEqual(self.click(*line[0], AUTO_RAISED, angle=0), b"", self.events)
        self.assert_untouched()
        self.reopen()  # A declined second click leaves the first corner active.
        self.state, line = _channel()
        self.select_crossing(AUTO_RAISED, line)
        address = host.CITY+0x478+12*43
        self.vm.mem_write(address, pack("<I", 55*256))
        self.assertEqual(self.click(*line[0], AUTO_RAISED, angle=0), pack("<I", 25), self.events)
        self.assertEqual(self.vm.mem_read(address, 4), pack("<I", 55*256))
        self.vm.mem_write(address, pack("<I", 600*256))
        self.assert_untouched()

    def select_wall(self, tool, first, last, mode):
        self.assertTrue(self.hover(*first, tool), self.events)
        self.assertEqual(self.click(*first, tool, angle=0), b"", self.events)
        self.assert_untouched()
        self.assertTrue(self.hover(*last, tool), self.events)
        end, reply = self.respond.trim.ready
        self.assertEqual(end, last)
        self.assertEqual(reply[:4], b"QWAL")
        self.assertEqual(reply[18], mode)
        x, y, w, h = reply[8:12]
        edits = {(x+i%w, y+i//w): (word, angle)
                 for i, (word, angle) in enumerate(_words(reply)) if word}
        panel = unpack("<8H4i", self.vm.mem_read(host.FEEDBACK, 32))
        self.assertEqual(panel[5], len(edits))
        self.assertEqual(panel[8:], (host.LEFT+x, host.TOP+y, host.LEFT+x+w, host.TOP+y+h))
        self.assert_untouched()
        return edits

    def test_wall_style_cycle_keeps_the_road_corners_and_terrain(self):
        self.commission()
        self.state.place(11, 10, 1482)
        original = _isle(self.state)
        for mode in (1, 2, 3, 0):
            with self.subTest(mode=mode):
                edits = self.select_wall(RESTYLE, (11, 11), (11, 11), mode)
                self.assertEqual(self.click(11, 11, RESTYLE, angle=0), bytes(4), self.events)
                self.assertFalse(self.writes)
                self.assertEqual(set(self.cleared), edits.keys())
                self.assertEqual({(x, y): (word, angle) for word, x, y, angle, *_ in self.placed}, edits)
                self.assertTrue({(9, 14), (14, 14), (11, 10)}.isdisjoint(edits))
                self.check_payment(0)
                for (u, v), (word, angle) in edits.items():
                    self.state.place(u, v, word | angle << 14)
                self.state = Snapshot(_isle(self.state))
        self.assertEqual(_isle(self.state), original)

    def select_section(self, start=(13, 14), end=(10, 14), mode=3):
        self.respond.infrastructure = self.respond.trim.infrastructure = True
        self.assertTrue(self.hover(*start, RESTYLE, mode), self.events)
        self.assertEqual(self.click(*start, RESTYLE, angle=mode), b"", self.events)
        self.assertTrue(self.hover(*end, RESTYLE, mode), self.events)
        target, reply = self.respond.trim.ready
        self.assertEqual(target, end)
        self.assertEqual(reply[:4], b"QWAL")
        self.assertEqual(reply[18:20], bytes((mode, 1)))
        self.assert_untouched()
        return reply

    def test_section_replaces_only_changed_faces_in_both_axes_and_a_single_tile(self):
        self.sizes = {**self.sizes, 1355: (2, 2)}
        self.commission()
        for first, last, mode, expected in (
                ((13, 14), (10, 14), 3, {(10, 14): (3977, 0), (13, 14): (3977, 0)}),
                ((14, 11), (14, 13), 2, {(14, y): (3982+(y & 1), 1) for y in range(11, 14)}),
                ((11, 14), (11, 14), 0, {(11, 14): (3975, 0)}),
                ((12, 14), (12, 14), 1, {(12, 14): (3974, 0)})):
            with self.subTest(mode=mode):
                reply = self.select_section(first, last, mode)
                self.assertEqual(reply[16:18], pack("<H", len(expected)))
                self.assertEqual(self.click(*last, RESTYLE, angle=mode), bytes(4), self.events)
                self.assertEqual(set(self.cleared), expected.keys())
                self.assertEqual({(x, y): (m, a) for m, x, y, a, *_ in self.placed}, expected)
                self.assertFalse(self.writes)
                self.check_payment(0)
                for (u, v), (model, angle) in expected.items():
                    self.state.place(u, v, model | angle << 14)
                self.state = Snapshot(_isle(self.state))
                self.reopen()

    def test_section_guard_rechecks_sparse_middle_landing_ownership_and_mode(self):
        self.sizes = {**self.sizes, 1355: (2, 2)}
        self.commission()
        original = _isle(self.state)
        for pos, word, owner, status in (
                ((11, 14), 0, host.SLOT, 13), ((11, 14), 3977, 7, 13),
                ((11, 15), 1427, host.SLOT, 13), ((11, 14), 3975, host.SLOT, 15),
                ((11, 13), 2, 7, 13)):
            with self.subTest(pos=pos, word=word):
                self.state = Snapshot(original)
                reply = self.select_section()
                self.state.place(*pos, word, owner=owner)
                with patch("anno1503_overhaul.culture_buildings.live_trim.job", return_value=reply):
                    self.assertEqual(self.click(10, 14, RESTYLE, angle=3), pack("<I", status), self.events)
                self.assert_untouched()
        self.state = Snapshot(original)
        reply = self.select_section()
        swapped = reply[:18] + bytes((2,)) + reply[19:]
        self.respond.trim.ready = ((10, 14), swapped)
        with patch("anno1503_overhaul.culture_buildings.live_trim.job", return_value=swapped):
            self.assertEqual(self.click(10, 14, RESTYLE, angle=3), pack("<I", 11), self.events)
        self.assert_untouched()

    def test_section_denies_ship_or_walker_arriving_after_preview(self):
        self.sizes = {**self.sizes, 1355: (2, 2)}
        self.commission()
        self.select_section()
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+12.5, host.TOP+16.5))
        self.assertEqual(self.click(10, 14, RESTYLE, angle=3), pack("<I", 21), self.events)
        self.assert_untouched()
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", 634.5, 482.5))
        self.select_section()
        actor = host.SHIP+0x400
        self.vm.mem_write(SLOTS+24, pack("<Q", actor))
        self.vm.mem_write(actor, pack("<Q", host.WELT+0xFD470))
        self.vm.mem_write(actor+0x28, pack("<Q", WORLD))
        self.vm.mem_write(actor+0x40, pack("<f4xf", host.LEFT+10.5, host.TOP+14.5))
        self.assertEqual(self.click(10, 14, RESTYLE, angle=3), pack("<I", 26), self.events)
        self.assert_untouched()

    def test_berth_reopens_and_closes_complete_strips_in_both_axes(self):
        self.commission()
        original = _isle(self.state)
        for start, end in (((10, 14), (13, 14)), ((14, 13), (14, 10))):
            with self.subTest(start=start):
                edits = self.select_wall(BERTH, start, end, 1)
                self.assertEqual(self.click(*end, BERTH, angle=0), bytes(4), self.events)
                self.assertEqual(set(self.cleared), edits.keys())
                self.assertEqual([method for method, *_ in self.writes], ["water"])
                self.assertFalse(self.placed)
                self.check_payment(0)
                for p in edits:
                    self.state.place(*p, 0)
                self.state = Snapshot(_isle(self.state))
                self.reopen()
                self.assertEqual(self.select_wall(BERTH, end, start, 0), edits)
                self.assertEqual(self.click(*start, BERTH, angle=0), bytes(4), self.events)
                self.assertFalse(self.cleared or self.writes)
                self.assertEqual({(x, y): (word, angle) for word, x, y, angle, *_ in self.placed}, edits)
                self.check_payment(0)
                for (u, v), (word, angle) in edits.items():
                    self.state.place(u, v, word | angle << 14)
                self.assertEqual(_isle(self.state), original)

    def test_approaching_ship_blocks_berth_opening_after_preview(self):
        self.commission()
        self.select_wall(BERTH, (10, 14), (13, 14), 1)
        self.vm.mem_write(host.SHIP+0x28, pack("<f4xf", host.LEFT+10.5, host.TOP+15.5))
        self.assertEqual(self.click(13, 14, BERTH, angle=0), pack("<I", 21), self.events)
        self.assert_untouched()

    def test_native_berth_cannot_remove_an_arch_landing_under_a_stale_plan(self):
        self.commission()
        self.select_wall(BERTH, (10, 14), (13, 14), 1)
        _, reply = self.respond.trim.ready
        self.state.place(11, 15, 1427 | 1 << 14)
        with patch("anno1503_overhaul.culture_buildings.live_trim.job", return_value=reply):
            self.assertEqual(self.click(13, 14, BERTH, angle=0), pack("<I", 13), self.events)
        self.assert_untouched()


if __name__ == "__main__":
    unittest.main()
