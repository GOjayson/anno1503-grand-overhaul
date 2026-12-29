"""Quickload only removes a selected, empty quay in a new save."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import os
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation, live_plan, quay_history, quay_session
from anno1503_overhaul.culture_buildings.quay_edges import find_shapes
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.culture_buildings.quay_remove import _parse
from anno1503_overhaul.world_island_rotation import _grid
import test_culture_foundation as lab
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_quay_remove import _place, _save
from test_culture_quay_session import quicksave
from test_culture_reclamation import island, N, OWNER, parts


def _build(raw, x, y=15, dry=frozenset()):
    grid = _grid(parts(raw), b"HEIGHT", N, N, 1)
    return live_plan._island_block(raw, grid, N, (x, y), (2, 2), SHAPES,
                                   OWNER, find_shapes(raw), dry)[0]


def _hover(x=5, y=15, *, plan=1487, guard=5):
    return pack("<4sI8HII", b"QPV2", 1, N, N, x, y, 0, 0, guard, 1, plan, 200+(80<<16))


class QuayHistoryTest(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name) / "Harbour"
        self.directory.mkdir()
        self.slot = self.directory / "Lastgame.sav"
        self.log = []
        self.dimensions = {**SHAPES, 2520: (1, 1)}
        self.history = quay_history.ShoreHistory(self.directory, self.log.append, self.dimensions)
        clock = patch.object(quay_history, "monotonic", return_value=100.)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.session = quay_session.QuaySession(self.directory, self.dimensions, False, self.history)
        goods = patch.dict(foundation.GOODS, {False: sha256(lab.WARES[False]).hexdigest()})
        goods.start()
        self.addCleanup(goods.stop)
        self.original = island()
        self.slot.write_bytes(quicksave(_save(self.original)))
        self.history.record(*Snapshot(self.original).request(5, 15, ident=1480, islands=True), b"")
        self.base, = self.directory.glob("*.qbase")

    def arm(self, history, data, header=None):
        header = header or _hover()
        history.hover(header)
        stamp = self.slot.stat().st_mtime_ns + 1_000_000_000
        self.slot.write_bytes(data)
        os.utime(self.slot, ns=(stamp, stamp))
        self.clock.return_value += .3
        history.hover(header)
        self.clock.return_value += .6
        history.hover(header)
        return history.status()

    def test_select_one_after_restart_preserving_other_island_and_quicksave(self):
        first = _build(self.original, 5)
        both = _build(first, 17)
        now = quicksave(_save(both))
        self.slot.write_bytes(now)
        history = quay_history.ShoreHistory(self.directory, self.log.append, SHAPES)
        history.record(*Snapshot(both).request(), b"")
        self.assertEqual(self.base.read_bytes(), quicksave(_save(self.original)))
        session = quay_session.QuaySession(self.directory, SHAPES, False, history)
        self.assertEqual(self.arm(history, now), ("remove_confirm", 4))
        stem = session.finish().decode()
        self.assertRegex(stem, r"^Q[0-9]{7}$")
        data = (self.directory / (stem + ".sav")).read_bytes()
        self.assertEqual(dict(_parse(data)[1])[b"INSEL5"], _build(self.original, 17))
        self.assertEqual(self.slot.read_bytes(), now)
        self.assertEqual(session.finish(), quay_session.ORIGINAL)

    def test_growth_and_old_ship_positions_do_not_block_a_cleared_deck(self):
        # Original snapshot pre-dates claiming the water. A ship has
        # since left the site and a building has used one paving tile.
        old = quicksave(_save(self.original, ownership=lab.ALL[:4], boat=(205, 95)))
        self.base.write_bytes(old)
        deck = _build(self.original, 5)
        ground = pack("<HBBbb", 2, 0, 48, 5, 3)
        vacant = deck[:12] + b"".join(
            _chunk(k, v[:6] + v[6:].replace(ground, b"") if k == b"GELAENDE" else v)
            for k, v in parts(deck))
        self.assertEqual(len(vacant), len(deck)-6)
        for data in (_save(vacant, ownership=lab.ALL[:4]), _save(vacant, boat=(205, 95)),
                     _save(_place(vacant, b"PROD2", 2520, 5, 15)),
                     _save(_place(vacant, b"GELAENDE", 11, 5, 15))):
            self.assertEqual(self.arm(self.history, quicksave(data)), ("remove_blocked", 0))
            self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
        self.assertEqual(self.arm(self.history, quicksave(_save(vacant))), ("remove_confirm", 4))
        stem = self.session.finish().decode()
        data = (self.directory / (stem + ".sav")).read_bytes()
        self.assertEqual(dict(_parse(data)[1])[b"INSEL5"], self.original)
        self.assertEqual(self.base.read_bytes(), old)

    def test_mixed_shore_leaves_existing_road(self):
        now = quicksave(_save(_place(
            _build(self.original, 5, 9, {(5, 9), (6, 9)}), b"PROD2", 2520, 5, 9)))
        # Select the new paving with the second cell of the preview.
        self.assertEqual(self.arm(self.history, now, _hover(5, 9)), ("remove_confirm", 2))
        result = self.session.finish().decode()
        data = (self.directory / (result + ".sav")).read_bytes()
        self.assertEqual(dict(_parse(data)[1])[b"INSEL5"], _place(self.original, b"PROD2", 2520, 5, 9))

    def test_cancel_on_move_expiry_wrong_button_wrong_guard_or_bare_land(self):
        data = quicksave(_save(_build(self.original, 5)))
        self.slot.write_bytes(data)
        self.history.hover(_hover())
        self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
        for raw in (_hover(plan=1480), _hover(guard=4), _hover(5, 7)):
            self.assertEqual(self.arm(self.history, data), ("remove_confirm", 4))
            self.history.hover(raw)
            self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
            self.assertEqual(self.arm(self.history, data, raw), ("remove", 0))
            self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
        self.arm(self.history, data)
        self.clock.return_value += 1
        self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
        self.arm(self.history, data)
        self.slot.write_bytes(quicksave(_save(self.original)))
        self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
        self.assertEqual(set(self.directory.iterdir()), {self.base, self.slot})

    def test_occupied_bridge_and_foreign_history_never_write_a_save(self):
        deck = _build(self.original, 5)
        for u, v, obj in ((6, 15, 1482), (6, 13, 1490), (6, 18, 1486)):
            data = quicksave(_save(_place(deck, b"PROD2", obj, u, v)))
            self.assertEqual(self.arm(self.history, data), ("remove_blocked", 0))
            self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
        self.base.write_bytes(quicksave(_save(self.original, guid=b"x"*16)))
        self.assertEqual(self.arm(self.history, quicksave(_save(deck))), ("remove_blocked", 0))
        self.assertEqual(self.session.finish(), quay_session.ORIGINAL)
        self.assertEqual(set(self.directory.iterdir()), {self.base, self.slot})
