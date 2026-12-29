"""Verify bounded live construction messages without using the game."""

from io import BytesIO
from pathlib import Path
from struct import pack
import subprocess
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings.live_pipe import _exchange, serve


DECLINE = b"QNO2" + bytes(4)
ACCEPT = b"QOK2" + bytes(4)


def header(size, magic=b"QPL2"):
    return pack("<4sI24s", magic, size, b"layout")


class LiveProtocol(unittest.TestCase):
    def test_partial_reads_and_status(self):
        requests, replies, messages = [], [], []
        packet = header(7)
        incoming = BytesIO(packet + b"example" + pack("<I", 4294967295))

        def respond(head, body):
            requests.append((head, body))
            return ACCEPT

        _exchange(lambda n: incoming.read(min(n, 2)), replies.append, respond, messages.append)
        self.assertEqual(requests, [(packet, b"example")])
        self.assertEqual(replies, [ACCEPT])
        self.assertIn("4294967295", messages[0])

    def test_only_completed_command_reports_payment(self):
        for status, message in ((0, "paid for"), (21, "ships"), (22, "coins"), (23, "tools"),
                                (24, "wood"), (25, "bricks")):
            data = BytesIO(header(1) + b"x" + pack("<I", status))
            log = []
            _exchange(data.read, lambda b: None, lambda h, p: ACCEPT, log.append)
            self.assertIn(message, log[-1])
            self.assertEqual("free plan" in log[-1], status != 0)

    def test_live_only_cost_and_refusal_distinguish_footprints(self):
        for ident, expected in ((1480, (800, 4, 8, 12)), (1481, (6400, 32, 64, 96))):
            packet = header(1)[:24] + pack("<II", ident, 0)
            for status, quantity in enumerate(expected, 22):
                data = BytesIO(packet + b"x" + pack("<I", status))
                log = []
                _exchange(data.read, lambda b: None, lambda h, p: ACCEPT, log.append)
                self.assertIn(f"{quantity:,} ", log[-1])
                self.assertIn("No foundation built or charged.", log[-1])

    def test_bounds_and_early_eof(self):
        requests = []
        for invalid in [header(0), header(1, b"NOPE"), header(1048577)]:
            data, replies = BytesIO(invalid + b"unused"), []
            _exchange(data.read, replies.append, lambda *args: requests.append(args), print)
            self.assertEqual(data.tell(), 32)
            self.assertEqual(replies, [DECLINE])
        for invalid in [header(1)[:-1], header(2) + b"x"]:
            with self.assertRaises(EOFError):
                _exchange(BytesIO(invalid).read, self.fail, lambda *args: requests.append(args), print)
        self.assertFalse(requests)

    def test_invalid_reply_or_failed_validation_delivers_refusal(self):
        def refused(h, b):
            raise ValueError("unavailable")

        for respond in [refused, lambda *_: b"x", lambda *_: bytes(65537), lambda *_: None]:
            replies = []
            _exchange(BytesIO(header(1) + b"x").read, replies.append, respond, lambda m: None)
            self.assertEqual(replies, [DECLINE])


class PreviewProtocol(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock
        from anno1503_overhaul.culture_buildings.live_pipe import PlacementReview
        from test_culture_live_plan import Snapshot, SIZES
        from test_culture_reclamation import island
        self.state = Snapshot(island())
        self.panel = Mock()
        self.events = []
        self.review = PlacementReview(SIZES, self.events.append, self.panel, "nl")

    def exchange(self, *, status=0, click=False, **kwargs):
        head, body = self.state.request(**kwargs)
        if not click:
            head = b"QPV2" + head[4:]
        data = BytesIO(head + body + pack("<I", status))
        replies = []
        _exchange(data.read, replies.append, self.review, self.events.append, feedback=self.review)
        return replies[0][:4], self.panel.show.call_args.args

    def poll(self, *, fresh=True, origin=(536, 240), status=0, **kwargs):
        head, body = self.state.request(**kwargs)
        identity = b"QPH2" + head[4:28] + pack("<HH", *origin)
        incoming = BytesIO(identity + (body if fresh else b"") + pack("<I", status))
        replies = []
        _exchange(lambda n: incoming.read(min(n, 91)), replies.append, self.review,
                  self.events.append, feedback=self.review)
        if fresh:
            self.assertEqual(replies.pop(0), b"QMAP" + bytes(4))
        self.assertEqual(len(replies), 1)
        if replies[0].startswith(b"QOK2"):
            self.assertEqual(incoming.read(), b"")
        self.reply = replies[0]
        return replies[0][:4], self.panel.show.call_args.args

    def test_obstruction_coordinates_follow_island_even_on_identical_terrain(self):
        self.state.place(10, 18, 11)
        for fresh, origin in [(True, (30, 70)), (False, (30, 70)), (True, (150, 210))]:
            self.assertEqual(self.poll(ident=1481, fresh=fresh, origin=origin)[0], b"QNO2")
            self.assertEqual(self.reply, b"QNO2" + pack("<HH", origin[0]+10, origin[1]+18))
        # A refused click never carries a drawing instruction.
        head, body = self.state.request(ident=1481)
        self.assertEqual(self.review(head, body), DECLINE)
        self.assertIsNone(self.review.obstruction)

    def test_offshore_guard_has_actionable_dutch_hint_and_no_geometry(self):
        head, _ = self.state.request(ident=1489)
        data = BytesIO(b"QPV2" + pack("<I", 1) + head[8:20] + pack("<H", 4) + head[22:] + b"x")
        replies = []
        _exchange(data.read, replies.append, self.review, self.events.append, feedback=self.review)
        self.assertEqual(replies, [DECLINE])
        self.assertIn("Te ver op zee", self.panel.show.call_args.args[1])
        self.assertIsNone(self.review.cached)

    def test_poll_refresh_is_bounded_and_does_not_cache_stock(self):
        from unittest.mock import patch
        with patch("anno1503_overhaul.culture_buildings.live_pipe.monotonic") as clock:
            clock.return_value = 10
            reply, (ok, text) = self.poll(ident=1481)
            self.assertEqual(reply, b"QOK2")
            self.assertTrue(ok)
            self.assertIn("6400 munten", text)
            for i in range(1, 20):
                clock.return_value = 10 + i/100
                status = 25 if i % 2 else 0
                reply, (ok, _) = self.poll(ident=1481, fresh=False, status=status)
                self.assertEqual((reply, ok), (b"QOK2", not status))
            clock.return_value = 10.201
            self.state.place(10, 18, 11)
            self.assertEqual(self.poll(ident=1481)[0], b"QNO2")
            self.assertIn("Visgrond", self.poll(ident=1481, fresh=False)[1][1])
            self.assertFalse(any("paid for" in event for event in self.events))

    def test_only_matching_jobs_back_off_and_click_resets_interval(self):
        from unittest.mock import patch
        with patch("anno1503_overhaul.culture_buildings.live_pipe.monotonic") as clock:
            clock.return_value = 10
            self.poll(ident=1481)
            clock.return_value = 10.21
            self.poll(ident=1481)
            clock.return_value = 11
            self.assertFalse(self.poll(ident=1481, fresh=False, status=21)[1][0])
            clock.return_value = 11.02
            self.poll(ident=1481)
            self.assertEqual(self.exchange(click=True)[0], b"QOK2")
            self.poll(ident=1481)
            clock.return_value = 11.23
            self.state.place(10, 18, 11)
            self.assertEqual(self.poll(ident=1481)[0], b"QNO2")
            for now in (11.44, 11.65):
                clock.return_value = now
                self.assertEqual(self.poll(ident=1481)[0], b"QNO2")

    def test_changed_job_or_island_needs_two_matching_snapshots_again(self):
        from unittest.mock import patch
        with patch("anno1503_overhaul.culture_buildings.live_pipe.monotonic") as clock:
            clock.return_value = 10
            self.assertTrue(self.poll(ident=1481)[1][0])
            # Change a border texture carried through the job. The same
            # 4×8 site is still buildable, but its output bytes differ.
            self.state.textures[2 * (10 * self.state.width + 6)] ^= 1
            clock.return_value = 10.21
            self.assertTrue(self.poll(ident=1481)[1][0])
            clock.return_value = 10.42
            self.assertTrue(self.poll(ident=1481)[1][0])
            self.poll(ident=1481, origin=(3, 5))
            clock.return_value = 10.63
            self.poll(ident=1481, origin=(3, 5))

    def test_poll_identity_changes_and_click_force_new_snapshot(self):
        from unittest.mock import patch
        with patch("anno1503_overhaul.culture_buildings.live_pipe.monotonic", return_value=10):
            for change in ({}, dict(x=11), dict(angle=1), dict(ident=1480), {}, dict(origin=(1, 1)), {}):
                self.poll(**change)
            self.assertTrue(self.poll(fresh=False)[1][0])
            self.state.place(10, 10, 11)
            self.assertEqual(self.exchange(click=True)[0], b"QNO2")
            self.assertEqual(self.poll()[0], b"QNO2")
            self.assertIn("Visgrond", self.poll(fresh=False)[1][1])

    def test_hover_rechecks_status_and_never_promises_payment(self):
        from anno1503_overhaul.culture_buildings.quay_messages import message
        for code, key in ((0, "ready"), (21, "ships"), (22, "coins"), (23, "tools"),
                          (24, "wood"), (25, "bricks"), (0, "ready")):
            reply, result = self.exchange(status=code)
            self.assertEqual((reply, result), (b"QOK2", (not code, message("nl", key, tiles=16))))
        self.assertFalse(any("paid for" in event for event in self.events))
        self.assertEqual(self.exchange(click=True)[1], (True, message("nl", "built")))
        self.assertEqual(sum("paid for" in event for event in self.events), 1)

    def test_hover_cache_invalidates_for_new_occupancy_and_click(self):
        from unittest.mock import patch
        from anno1503_overhaul.culture_buildings import live_plan
        with patch.object(live_plan, "plan", wraps=live_plan.plan) as planner:
            self.assertEqual(self.exchange()[0], b"QOK2")
            self.assertEqual(self.exchange()[0], b"QOK2")
            self.assertEqual(planner.call_count, 1)
            self.state.place(10, 14, 11)
            self.assertEqual(self.exchange()[0], b"QNO2")
            self.assertIn("Visgrond", self.exchange()[1][1])
            self.assertEqual(planner.call_count, 2)
            self.assertEqual(self.exchange(click=True)[0], b"QNO2")
            self.assertEqual(planner.call_count, 3)

    def test_hover_reuses_geometry_across_simulation_flags_only(self):
        from unittest.mock import patch
        from anno1503_overhaul.culture_buildings import live_plan
        from test_culture_live_plan import SIZES
        before = live_plan.plan(*self.state.request(), SIZES)
        with patch.object(live_plan, "plan", wraps=live_plan.plan) as planner:
            self.assertEqual(self.exchange()[0], b"QOK2")
            for byte, mask in ((5, 255), (6, 255), (7, 0xe1)):
                self.state.cells[byte::8] = bytes(v ^ mask for v in self.state.cells[byte::8])
            self.state.soil[:] = bytes(v ^ 0xf0 for v in self.state.soil)
            for status in (21, 23, 0):
                reply, (ok, _) = self.exchange(status=status)
                self.assertEqual((reply, ok), (b"QOK2", status == 0))
            self.assertEqual(planner.call_count, 1)
            self.assertEqual(self.exchange(click=True)[0], b"QOK2")
            self.assertEqual(planner.call_count, 2)
        self.assertEqual(live_plan.plan(*self.state.request(), SIZES), before)

    def test_hover_tracks_every_used_plane_and_remote_plans(self):
        from anno1503_overhaul.culture_buildings.live_plan import preview_key
        head, body = self.state.request()
        key = preview_key(head, body)
        n = self.state.width * self.state.height
        for offset, bits in ((0, 1), (n+self.state.height, 1), (3*n+self.state.height, 1),
                             (-8, 1), (-7, 1), (-6, 64), (-5, 128), (-4, 1),
                             (-1, 2), (-1, 4), (-1, 8), (-1, 16)):
            changed = bytearray(body)
            changed[offset] ^= bits
            with self.subTest(offset=offset, bits=bits):
                self.assertNotEqual(preview_key(head, bytes(changed)), key)
        for option in (dict(x=11), dict(angle=1), dict(ident=1480)):
            self.assertNotEqual(preview_key(*self.state.request(**option)), key)
        self.assertEqual(self.exchange(ident=1480)[0], b"QOK2")
        self.state.place(16, 16, 1479)
        self.assertEqual(self.exchange(ident=1480)[0], b"QNO2")

    def test_only_aligned_partial_wall_can_leave_a_marker(self):
        from test_culture_live_plan import Snapshot
        from test_culture_district import save
        from test_culture_quay_edges import _island
        self.state = Snapshot(_island(save(sites=())))
        self.state.apply(self, 10, 10)
        self.state.apply(self, 15, 10)
        self.assertEqual(self.exchange(x=11, y=15)[0], b"QNO2")
        wait, (signal, _) = self.exchange(x=10, y=15)
        self.assertEqual(wait, b"QWT2")
        self.assertIsNone(signal)
        self.state.place(10, 15, 1479)
        ready, (signal, text) = self.exchange(x=14, y=15)
        self.assertEqual(ready, b"QOK2")
        self.assertTrue(signal)
        self.assertIn("6400 munten", text)
        self.assertIn("96 steen", text)


class TwoCornerPreview(unittest.TestCase):
    """Replay the modern map negotiation and native acknowledgements."""

    def setUp(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        from anno1503_overhaul.culture_buildings import live_pipe, live_trim
        from test_culture_live_plan import Snapshot, SHAPES
        from test_culture_reclamation import island
        self.state = Snapshot(island())
        self.world = bytes(range(16))
        self.log = []
        self.draw, self.trim = live_trim.DRAW, live_trim.TRIM
        self.sizes = {**SHAPES, self.draw: (1, 1), self.trim: (1, 1)}
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        journal = Mock(directory=Path(folder.name))
        self.review = live_pipe.PlacementReview(
            self.sizes, self.log.append, Mock(), "en", islands=True, journal=journal)
        self.now = 10
        for module in (live_pipe, live_trim):
            clock = patch.object(module, "monotonic", lambda: self.now)
            clock.start()
            self.addCleanup(clock.stop)

    def request(self, tool, end=(13, 13), *, click=False, fresh=True, status=0, angle=0):
        head, body = self.state.request(*end, angle, tool, islands=True)
        packet = (b"QPL3" if click else b"QPH3") + head[4:28] + pack("<HH", 536, 240)
        ack = b"" if status is None else pack("<I", status)
        stream = BytesIO(packet + self.world + (body if fresh else b"") + ack)
        replies = []
        _exchange(stream.read, replies.append, self.review, self.log.append, feedback=self.review)
        if fresh and not click:
            self.assertEqual(replies.pop(0), b"QMAP"+bytes(4))
        reply, = replies
        if reply[:4] in (b"QDRW", b"QTRM"):
            self.assertEqual(stream.read(), b"")
        return reply

    def test_stable_draw_rechecks_status_and_never_extends_deadline_on_a_hit(self):
        from unittest.mock import patch
        from anno1503_overhaul.culture_buildings import live_trim
        self.assertEqual(self.request(self.draw, (10, 10), click=True), live_trim.MARK)
        with patch.object(live_trim, "job", wraps=live_trim.job) as planner:
            job = self.request(self.draw)
            self.assertEqual(job[:4], b"QDRW")
            # A change elsewhere forces another calculation with the same result.
            self.state.place(2, 2, 2)
            self.now = 10.21
            self.assertEqual(self.request(self.draw), job)
            self.assertEqual(planner.call_count, 2)
            for step, status in enumerate((21, 22, 23, 24, 25, 26, 13, 0)):
                self.now = 10.85 + step/50
                self.assertEqual(self.request(self.draw, fresh=False, status=status), job)
                self.assertEqual(self.review.trim.ready is None, bool(status))
            self.now = 11.02
            self.assertEqual(self.request(self.draw), job)
            self.assertEqual(planner.call_count, 2)
            # A full, fresh click sees a new obstruction during the long interval.
            self.state.place(12, 12, 1482)
            self.assertEqual(self.request(self.draw, click=True)[:4], b"QBLK")
            self.assertEqual(planner.call_count, 3)
            self.assertIsNone(self.review.trim.ready)

    def test_stable_removal_cannot_commit_after_a_rejected_or_interrupted_poll(self):
        identity = self.world + pack("<4H", 536, 240, self.state.width, self.state.height)
        self.review.seabed.get(identity, capture=self.state.request()[1])
        self.state.apply(self, 10, 10, sizes=self.sizes, islands=True)
        self.assertEqual(self.request(self.trim, (10, 12), click=True)[:4], b"QSEL")
        job = self.request(self.trim)
        self.assertEqual(job[:4], b"QTRM")
        self.now = 10.21
        self.assertEqual(self.request(self.trim), job)
        self.now = 10.65
        self.assertEqual(self.request(self.trim, fresh=False, status=26), job)
        self.assertIsNone(self.review.trim.ready)
        self.assertEqual(self.request(self.trim, click=True)[:4], b"QBLK")
        self.assertEqual(self.request(self.trim), job)
        self.now = 10.86
        self.assertEqual(self.request(self.trim), job)
        self.assertIsNotNone(self.review.trim.ready)
        self.now = 11.68
        with self.assertRaises(EOFError):
            self.request(self.trim, fresh=False)
        self.assertIsNone(self.review.trim.ready)
        self.assertEqual(self.request(self.trim, click=True)[:4], b"QBLK")

    def test_pointer_rotation_world_and_expired_selection_invalidate_the_offer(self):
        self.request(self.draw, (10, 10), click=True)
        self.assertEqual(self.request(self.draw)[:4], b"QDRW")
        self.now = 10.21
        self.assertEqual(self.request(self.draw)[:4], b"QDRW")
        self.assertEqual(self.request(self.draw, (12, 13))[:4], b"QDRW")
        self.assertEqual(self.request(self.draw, angle=1)[:4], b"QSEL")
        self.assertIsNone(self.review.trim.start)
        self.request(self.draw, (10, 10), click=True)
        self.assertEqual(self.request(self.draw)[:4], b"QDRW")
        self.world = self.world[::-1]
        self.assertEqual(self.request(self.draw)[:4], b"QSEL")
        self.request(self.draw, (10, 10), click=True)
        self.assertEqual(self.request(self.draw)[:4], b"QDRW")
        self.now += 1.51
        self.assertEqual(self.request(self.draw)[:4], b"QSEL")
        self.assertIsNone(self.review.trim.ready)

    def test_refused_site_keeps_obstruction_and_refreshes_without_backoff(self):
        from unittest.mock import patch
        from anno1503_overhaul.culture_buildings import live_trim
        self.request(self.draw, (10, 10), click=True)
        self.state.place(12, 12, 1482)
        with patch.object(live_trim, "job", wraps=live_trim.job) as planner:
            for now in (10, 10.21, 10.42):
                self.now = now
                self.assertEqual(self.request(self.draw), b"QBLK"+bytes((10, 10, 12, 12)))
                self.assertIsNone(self.review.trim.ready)
            self.assertEqual(planner.call_count, 1)
            self.state.place(12, 12, 0)
            self.now = 10.63
            self.assertEqual(self.request(self.draw)[:4], b"QDRW")
            self.assertEqual(planner.call_count, 2)

    def test_lost_completion_cannot_replay_a_confirmed_click(self):
        self.request(self.draw, (10, 10), click=True)
        self.assertEqual(self.request(self.draw)[:4], b"QDRW")
        with self.assertRaises(EOFError):
            self.request(self.draw, click=True, status=None)
        self.assertIsNone(self.review.trim.ready)
        self.assertEqual(self.request(self.draw, click=True)[:4], b"QBLK")


class IslandProtocol(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock
        from anno1503_overhaul.culture_buildings.live_pipe import PlacementReview
        from test_culture_live_plan import SHAPES
        self.journal, self.panel = Mock(), Mock()
        self.journal.status.return_value = ("remove", 0)
        self.log = []
        self.review = PlacementReview(SHAPES, self.log.append, self.panel, "nl",
                                      islands=True, journal=self.journal)

    def exchange(self, magic, job=None, status=0, *, ident=1489, guard=0, flags=1, cached=False):
        from unittest.mock import patch
        origin = pack("<HH", 536, 240) if magic == b"QPH2" or guard == 5 else bytes(4)
        head = pack("<4sI8HI", magic, 1, 24, 24, 10, 10, 1, 0, guard, flags, ident) + origin
        stream = BytesIO(head + (b"" if cached else b"x") + pack("<I", status))
        replies = []
        with patch("anno1503_overhaul.culture_buildings.live_plan.plan",
                   return_value=job, side_effect=job if isinstance(job, Exception) else None):
            _exchange(stream.read, replies.append, self.review, self.log.append, feedback=self.review)
        if magic != b"QPL2":
            self.journal.hover.assert_called_with(head)
        return head, replies, self.panel.show.call_args.args[1]

    def test_hover_reuse_and_payment_follow_same_offshore_quote(self):
        from unittest.mock import patch
        job = pack("<4sI8B", b"QOK2", 8, 8, 8, 10, 10, 1, 1, 0, 0)
        with patch("anno1503_overhaul.culture_buildings.live_pipe.monotonic", return_value=100):
            _, replies, text = self.exchange(b"QPH2", job)
            self.assertEqual(replies, [b"QMAP"+bytes(4), job])
            self.assertIn("19200 munten", text)
            self.assertIn("Op zee ×1,5", text)
            _, replies, text = self.exchange(b"QPH2", status=25, cached=True)
            self.assertEqual(replies, [job])
            self.assertIn("288 steen", text)
            self.assertEqual(self.journal.hover.call_count, 2)
        self.journal.record.assert_not_called()
        for status, value in enumerate(("19,200", "96", "192", "288"), 22):
            self.exchange(b"QPL2", job, status)
            self.assertIn(f"{value} ", self.log[-1])
        self.journal.record.assert_not_called()
        head, _, _ = self.exchange(b"QPL2", job)
        self.journal.record.assert_called_once_with(head, b"x", job)
        self.assertIn("64 new tiles", self.log[-1])

    def test_dry_tiles_change_completion_count_but_not_charge(self):
        job = pack("<4sI8B", b"QOK2", 8, 8, 8, 10, 10, 1, 0, 12, 0)
        _, _, text = self.exchange(b"QPV2", job)
        self.assertIn("Land blijft intact", text)
        self.assertIn("12800 munten", text)
        self.exchange(b"QPL2", job)
        self.assertIn("52 new tiles", self.log[-1])

    def test_planner_quotes_the_same_4x4_at_a_mixed_shore_then_in_open_water(self):
        from test_culture_live_plan import Snapshot
        from test_culture_reclamation import island
        state = Snapshot(island())
        for y, totals, metadata in (
                (8, ("3200 munten", "48 steen", "32 hout", "16 gereedschap"), (1, 0, 8, 0)),
                (14, ("4800 munten", "72 steen", "48 hout", "24 gereedschap"), (1, 1, 0, 0))):
            head, body = state.request(y=y)
            head = b"QPV2" + head[4:22] + pack("<H", 1) + head[24:]
            stream = BytesIO(head + body + pack("<I", 0))
            replies = []
            _exchange(stream.read, replies.append, self.review, self.log.append, feedback=self.review)
            self.assertEqual(replies[0][:4], b"QOK2")
            self.assertEqual(replies[0][12:16], bytes(metadata))
            for value in totals:
                self.assertIn(value, self.panel.show.call_args.args[1])
        self.journal.record.assert_not_called()

    def test_only_confirmed_wait_conditions_can_queue_a_survey(self):
        for magic in (b"QPV2", b"QPL2"):
            error = ValueError("Incomplete row. Cover the entire quay.")
            _, replies, _ = self.exchange(magic, error, ident=0)
            self.assertEqual(replies, [b"QWT2"+bytes(4)])
            for kwargs in (dict(ident=1487), dict(ident=0, flags=0), dict(ident=0, guard=3)):
                self.assertEqual(self.exchange(magic, error, **kwargs)[1], [DECLINE])
        self.journal.record.assert_not_called()

    def test_only_the_narrow_land_hover_offers_removal_and_preserves_origin(self):
        for ident in (1487, 1488):
            head, replies, text = self.exchange(b"QPV2", ident=ident, guard=5)
            self.assertEqual(head[-4:], pack("<HH", 536, 240))
            self.assertEqual(replies, [DECLINE])
            self.assertEqual("F10" in text and "1×2" in text and "F9" in text, ident == 1487)
        self.journal.record.assert_not_called()

    def test_malformed_price_flags_are_not_sent_or_recorded(self):
        for flags in ((1, 2, 0, 0), (1, 1, 5, 0), (1, 0, 64, 0), (1, 0, 0, 8),
                      (0, 0, 0, 0), (2, 1, 0, 0), (2, 0, 1, 0)):
            job = pack("<4sI8B", b"QOK2", 8, 8, 8, 10, 10, *flags)
            self.assertEqual(self.exchange(b"QPL2", job)[1], [DECLINE])
        self.journal.record.assert_not_called()


CLIENT = r"""
import _winapi as win
from struct import pack
import sys

name = sys.stdin.buffer.read().decode("ascii")
for size in ([1] if sys.argv[1] == "other" else [1, 1048576, 9]):
    win.WaitNamedPipe(name, 3000)
    pipe = win.CreateFile(name, win.GENERIC_READ | win.GENERIC_WRITE, 0, win.NULL,
                          win.OPEN_EXISTING, 0x100000, win.NULL)
    try:
        head = b"QPL2" + pack("<I", size) + bytes(24)
        win.WriteFile(pipe, head[:3])
        win.WriteFile(pipe, head[3:])
        if size == 9:
            # Closing halfway through a request must also release the server.
            win.WriteFile(pipe, b"x")
            break
        win.WriteFile(pipe, b"x" * size)
        data, _ = win.ReadFile(pipe, 65536)
        if data.startswith(b"QOK2"):
            win.WriteFile(pipe, pack("<I", 513))
        sys.stdout.buffer.write(data)
    except OSError as exc:
        if exc.winerror not in (109, 232, 233) or sys.argv[1] != "other":
            raise
    finally:
        win.CloseHandle(pipe)
"""


@unittest.skipUnless(sys.platform == "win32", "Requires Windows named pipes.")
class LivePipe(unittest.TestCase):
    def test_duplex_client_identity_reconnect_and_exit(self):
        ready = threading.Event()
        errors, requests, messages = [], [], []
        success = ACCEPT + bytes(65528)
        profile = "Test Player-1_2"

        def respond(head, data):
            requests.append(len(data))
            return DECLINE if len(data) == 1 else success

        def progress(message):
            messages.append(message)
            ready.set()

        def server():
            try:
                serve(child, profile, respond, progress)
            except Exception as exc:
                errors.append(exc)

        client = [sys.executable, "-I", "-c", CLIENT]
        flags = subprocess.CREATE_NO_WINDOW
        with subprocess.Popen([*client, "game"], creationflags=flags, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            name = rf"\\.\pipe\GO_QuayNow_{child.pid:08X}_{profile}".encode("ascii")
            thread = threading.Thread(target=server, daemon=True)
            thread.start()
            try:
                self.assertTrue(ready.wait(5), errors)
                foreign = subprocess.run([*client, "other"], input=name, capture_output=True,
                                         timeout=5, creationflags=flags)
                self.assertEqual(foreign.returncode, 0, foreign.stderr)
                self.assertEqual(foreign.stdout, b"")
                self.assertFalse(requests)
                replies, stderr = child.communicate(name, timeout=7)
                self.assertEqual(child.returncode, 0, (stderr, errors))
                self.assertEqual(replies, DECLINE + success)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(5)
                thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertFalse(errors)
            self.assertEqual(requests, [1, 1048576])
            self.assertIn("513", messages[-1])


if __name__ == "__main__":
    unittest.main()
