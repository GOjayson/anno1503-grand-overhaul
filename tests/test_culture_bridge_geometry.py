"""Exercise the Venetian bridge renderer without a licensed archive."""

from math import floor
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anno1503_overhaul.culture_buildings import bridge_models as art
from anno1503_overhaul.culture_buildings.quay_crossing import BRIDGE_BASE, _piece
from anno1503_overhaul.culture_buildings.survey_model import _pixels


def project(u, v, height, turn):
    for _ in range(turn):
        u, v = v, -u
    return 42*(v-u), 21*(u+v)-height


class BridgeGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The signed depth and opacity planes are independent of palette.
        frames = art._frames(tuple(bytes([i])*3 for i in range(256)))
        cls.tiles = {}
        for key, (cx, cy, height, data) in frames.items():
            cls.tiles[key] = {(x-cx, y-cy): (depth, opacity)
                              for x, y, depth, _, opacity in _pixels(data, cx*2, height)}

    def test_paving_shadow_tracks_the_same_band_after_rotation(self):
        for turn in range(4):
            for ramp, u in ((False, -.1), (True, -.3125), (True, .3125)):
                height = 17*(.5-u) if ramp else 17
                for sign in (-1, 1):
                    for v, inside in ((.19, False), (.31, True), (.41, False)):
                        x, y = project(u, v*sign, height, turn)
                        col, row = floor(2*x), floor(2*y)
                        depth = -(row+.5+height*2)*16/42 - .30*height
                        args = art._TREAD, col, row, depth, turn, ramp
                        unshaded = art._surface(*args, ())
                        shaded = art._surface(*args, (sign,))
                        self.assertEqual(shaded[0], depth)
                        self.assertEqual(shaded[1] < unshaded[1], inside)
                        self.assertEqual(art._surface(*args, (-sign,)), unshaded)

    def test_only_the_near_newel_occludes_the_walking_surface(self):
        for turn in range(4):
            sign = 1 if turn < 2 else -1
            for base, height, covered in ((0, 8.5, 7), (3, 17, 6)):
                x, y = project(0, sign*.449, height+7, turn)
                for zoom in range(3):
                    point = floor(x) >> zoom, floor(y) >> zoom
                    near = self.tiles[base+1+sign, turn, zoom][point]
                    far = self.tiles[base+1-sign, turn, zoom][point]
                    centre = self.tiles[base+1, turn, zoom][point]
                    self.assertEqual(near[1], 3)
                    self.assertLess(near[0], centre[0])
                    self.assertEqual(far, centre)
                    self.assertEqual(self.tiles[covered, turn, zoom][point], near)

    def test_foreground_rail_and_raised_paving_depth(self):
        for turn in range(4):
            for zoom in range(3):
                with self.subTest(turn=turn, zoom=zoom):
                    # The stock stone bridge has signed depth -22 at this
                    # point. Smaller frames average neighbouring samples.
                    for piece in (5 if turn < 2 else 3, 6):
                        depth, alpha = self.tiles[piece, turn, zoom][0, 0]
                        self.assertEqual(alpha, 3)
                        self.assertIn(depth, range(-22, -19) if zoom else (-22,))
                    depth, _ = self.tiles[4, turn, zoom][0, -17 >> zoom]
                    self.assertIn(depth, range(-7, -3))

    def test_continuous_roof_and_stair_crests(self):
        # Check assembled sprites, including high steps against another
        # ramp and against a straight span. Only internal joins are solid.
        for length in (2, 6):
            for lanes in (1, 2, 3):
                for turn in range(4):
                    interior = set()
                    for i in range(-21, (length-1)*64+22):
                        u = i/64
                        deck = 17*min(u+.5, 1, length-.5-u)
                        for j in range(-21, (lanes-1)*64+22):
                            v = j/64
                            h = deck + (46-21*abs(v) if lanes == 1 else 0)
                            x, y = project(u, v, h, turn)
                            interior.add((floor(x), floor(y)))
                    for zoom in range(3):
                        with self.subTest(length=length, lanes=lanes, turn=turn, zoom=zoom):
                            opaque = set()
                            for pos in range(length):
                                for lane in range(lanes):
                                    w = _piece(True, 0, length, lanes, pos, lane, False, lanes == 1)
                                    tile = self.tiles[(w & 0x3fff)-BRIDGE_BASE, ((w >> 14)+turn) % 4, zoom]
                                    dx, dy = project(pos, lane, 0, turn)
                                    opaque.update((x+(dx >> zoom), y+(dy >> zoom))
                                                  for (x, y), (_, a) in tile.items() if a == 3)
                            holes = {(x >> zoom, y >> zoom) for x, y in interior} - opaque
                            self.assertEqual(len(holes), 0, sorted(holes)[:5])
