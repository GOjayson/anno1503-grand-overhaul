"""Replay HE's ship avoidance scan against a fleet chasing one merchant."""
import unittest

if __package__:
    from . import test_navy_combat as he
else:
    import test_navy_combat as he


PEER, WING, TABLE, NEARBY, RESULT, ALLY = [he.STOP + i * 0x1000 for i in range(15, 21)]


class TrafficTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        he.NativeTests.setUpClass()

    def fleet(self, *, stock=False):
        game = he.NativeTests()
        game.prepare_engagement(stock=stock, distance=9, speed=.036)
        # 1501 LOGIC[40] = 40 eighths of a tile. HE compares the projected
        # centre distance to this five-tile threshold (figure method +d8).
        game.put(he.FIG + 0x2c, "f", 5)
        game.put(he.MAP + 0x210, "Q", TABLE)
        game.put(TABLE, "5Q", he.WORLD + 0xfdbc0, he.OWNER, 0, ALLY, he.ENEMY)
        game.vm.mem_write(ALLY, bytes(game.vm.mem_read(he.OWNER, 0x300)))
        game.put(ALLY + 8, "I", 2)
        for ship, index, z in ((PEER, 3, 103), (WING, 4, 97)):
            game.vm.mem_write(ship, bytes(game.vm.mem_read(he.SHIP, 0x300)))
            game.put(ship + 8, "I", index)
            game.put(ship + 0x28, "fff", 103, 1, z)
            # The two forward ships have stopped to reload (13c7f).
            game.put(ship + 0x40, "ffI", .2, .01, 4)
            game.put(ship + 0xc6, "H", 2400)
        game.put(he.SHIP + 0x34, "f", .04)
        game.put(he.SHIP + 0x54, "H", 1)
        return game

    def conflicts(self, game, *peers):
        # The scheduler supplies pairs of resident pointer and squared
        # distance. Run the entire native loop, including its projection,
        # velocity test, conflict count and obstacle records for routing.
        game.put(RESULT, "I", 0)
        game.put(RESULT + 0xc08, "I", 0)
        for i, ship in enumerate(peers):
            dx = game.get(ship + 0x28, "f") - 100
            dz = game.get(ship + 0x30, "f") - 100
            game.put(NEARBY + i * 16, "Qf", ship, dx * dx + dz * dz)
        game.run_code(0x16b90, args=(he.SHIP, NEARBY, len(peers), RESULT))
        # A safe pass must still leave the obstacle in the native route
        # planner's list in case another ship forces an actual detour.
        self.assertEqual(game.get(RESULT, "I"), len(peers))
        for i, ship in enumerate(peers):
            row = RESULT + 8 + i * 24
            for axis, offset in ((0, 0), (8, 4)):
                position = game.get(ship + 0x28 + axis, "f")
                velocity = game.get(ship + 0x34 + axis, "f")
                self.assertAlmostEqual(game.get(row + offset, "f"), position + 25 * velocity, places=4)
            self.assertEqual(game.get(row + 16, "B"), 2)
        return game.get(RESULT + 0xc08, "I")

    def test_parallel_pass_by_a_reloading_ship(self):
        for stock in (True, False):
            game = self.fleet(stock=stock)
            for offset in (2.75, 3, 4, -3, -4):
                with self.subTest(stock=stock, offset=offset):
                    game.put(PEER + 0x30, "f", 100 + offset)
                    self.assertEqual(self.conflicts(game, PEER), int(stock))
                    self.assertEqual(game.get(PEER + 0xc6, "H"), 2400)
                    self.assertEqual(game.get(PEER + 0x48, "I"), 4)
                    self.assertAlmostEqual(game.get(he.SHIP + 0x34, "f"), .04)

    def test_diagonal_pass_measures_clearance_normal_to_the_course(self):
        for stock in (True, False):
            game = self.fleet(stock=stock)
            game.put(he.SHIP + 0x34, "fff", .028, 0, -.028)
            game.put(he.TARGET + 0x28, "6f", 107, 1, 93, .025, 0, -.025)
            # The perpendicular gap is 4/sqrt(2) or 3/sqrt(2) tiles.
            game.put(PEER + 0x28, "fff", 100, 1, 96)
            self.assertEqual(self.conflicts(game, PEER), int(stock))
            game.put(PEER + 0x30, "f", 97)
            self.assertEqual(self.conflicts(game, PEER), 1)

    def test_each_obstacle_is_evaluated_independently(self):
        game = self.fleet()
        self.assertEqual(self.conflicts(game, PEER, WING), 0)
        game.put(WING + 0x30, "f", 100)
        self.assertEqual(self.conflicts(game, PEER, WING), 1)
        self.assertEqual(self.conflicts(game, WING, PEER), 1)
        game.put(PEER + 0x30, "f", 102)
        self.assertEqual(self.conflicts(game, WING, PEER), 2)

    def test_close_or_crossing_tracks_still_require_avoidance(self):
        game = self.fleet()
        for offset in (0, 2, 2.74, -2.74):
            with self.subTest(offset=offset):
                game.put(PEER + 0x30, "f", 100 + offset)
                self.assertEqual(self.conflicts(game, PEER), 1)
        # The current gap is ample, but this course runs directly at PEER.
        game.put(PEER + 0x30, "f", 103)
        game.put(he.SHIP + 0x34, "fff", .028, 0, .028)
        self.assertEqual(self.conflicts(game, PEER), 1)
        game.put(he.SHIP + 0x34, "fff", .04, 0, 0)
        game.put(PEER + 0x54, "H", 1)
        game.put(PEER + 0x3c, "f", -.02)
        self.assertEqual(self.conflicts(game, PEER), 1)

    def test_only_live_armed_fleetmates_pursuing_the_same_hostile(self):
        game = self.fleet()
        for label, field, fmt, changed in (
                ("move order", he.SHIP + 0x279, "B", 1),
                ("other order", PEER + 0x279, "B", 11),
                ("other target", PEER + 0x280, "I", 4),
                ("unarmed", PEER + 0xce, "B", 0),
                ("unarmed pursuer", he.SHIP + 0xce, "B", 0),
                ("pursuer turning", he.SHIP + 0x54, "H", 0x201),
                ("turn instead of wait", PEER + 0x48, "I", 3),
                ("sinking", PEER + 0x54, "H", 2),
                ("dead", PEER + 0xc0, "H", 0),
                ("other friendly player", PEER + 0x270, "Q", ALLY),
                ("enemy ship", PEER + 0x270, "Q", he.ENEMY),
                ("other world", PEER + 0x20, "Q", 0),
                ("unregistered owner", TABLE + 8, "Q", 0),
                ("neutral target", he.RELATION, "B", 0),
                ("missing resident", he.LIST + 0x238, "Q", 0),
                ("stale target", he.TARGET + 8, "I", 7),
                ("sunk target", he.TARGET + 0xc0, "H", 0),
                ("stopped target", he.TARGET + 0x34, "f", 0),
                ("approaching target", he.TARGET + 0x34, "f", -.036),
                ("diverging course", he.TARGET + 0x3c, "f", .036),
                ("target behind gunner", he.TARGET + 0x28, "f", 102),
                ("turning target", he.TARGET + 0x54, "H", 0x201),
        ):
            with self.subTest(case=label):
                old = game.get(field, fmt)
                game.put(field, fmt, changed)
                try:
                    self.assertEqual(self.conflicts(game, PEER), 1)
                finally:
                    game.put(field, fmt, old)
        game.single = False
        self.assertEqual(self.conflicts(game, PEER), 1)
        game.single = True
        self.assertEqual(self.conflicts(game, PEER), 0)
