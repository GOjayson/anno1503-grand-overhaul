"""Verify the assembled crossing models and the actual cost reported by the HUD."""

from pathlib import Path
from statistics import median
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from anno1503_overhaul.culture_buildings import bridge_elevation as elevation, bridge_models as art, quay_messages as msg
from anno1503_overhaul.culture_buildings.fountain import _chunks
from anno1503_overhaul.culture_buildings.quay import AUTO_RAISED, AUTO_LOW
from anno1503_overhaul.culture_buildings.survey_model import _pixels
from anno1503_overhaul.culture_buildings.waterfront_set import foot_model
from test_culture_housing_native import hosts


class StoneArches(unittest.TestCase):
    def test_level_footbridge_keeps_deck_piles_and_repeats_newels_in_all_twelve_frames(self):
        for food, root in hosts():
            if food:
                continue
            path = root / "Anlagen.addon"
            # A sentinel length before the new frames exercises archive-relative offsets.
            previous = {1: (None, None, (bytes(7), bytes(11), bytes(13)))}
            model, palette, tails = foot_model(path, previous)
            with art.StructureArt(path) as archive:
                source = art.entry_fields(archive._entries[3998])
                self.assertEqual(palette, source[b"COLORS"])
                self.assertEqual(model[16:32], source[b"HAEUSER"][16:32])
                for zoom, tail in enumerate(tails):
                    start, stop = archive._textures[zoom]
                    head = stop-start+len(previous[1][2][zoom])
                    def table(raw):
                        result, = (raw[a+24:b] for tag, a, b in _chunks(raw, 32, len(raw))
                                   if tag == b"TEXTURES" and unpack_from("<II", raw, a+16) == (zoom, 4))
                        return result
                    old, new = map(table, (source[b"HAEUSER"], model))
                    cursor = 0
                    for turn in range(4):
                        offset = turn*art._FRAME.size
                        w, h, _, _, _, x0, y0, pos, n, _ = art._FRAME.unpack_from(old, offset)
                        original = archive._archive[start+pos:start+pos+n]
                        shifted = {(x-x0, y-y0+(16 >> zoom)): (d+5, c, a)
                                   for x, y, d, c, a in _pixels(original, w, h)}
                        w, h, _, _, _, x0, y0, pos, n, _ = art._FRAME.unpack_from(new, offset)
                        self.assertEqual(pos, head+cursor)
                        placed = {(x-x0, y-y0): (d, c, a)
                                  for x, y, d, c, a in _pixels(tail[cursor:cursor+n], w, h)}
                        cursor += n
                        self.assertTrue(shifted.keys() < placed.keys())
                        # A near post can cover the middle of the *sprite*.
                        # Check each new sample in local tile coordinates.
                        corners = set()
                        for (x, y), (d, _, _) in placed.items()-shifted.items():
                            dx, dy = (x+.5)*(1 << zoom), (y+.5)*(1 << zoom)
                            height = -(d+dy*16/21)/(16/21+.30)
                            u, v = (dy+height-dx/2)/42, (dy+height+dx/2)/42
                            for _ in range(turn):
                                u, v = -v, u
                            self.assertGreater(abs(u), .37)
                            self.assertGreater(abs(v), .23)
                            corners.add((u < 0, v < 0))
                        self.assertEqual(len(corners), 4)
                        piles = {p: v for p, v in shifted.items() if p[1] > (24 >> zoom)}
                        self.assertTrue(piles)
                        self.assertTrue(piles.items() <= placed.items())
                        self.assertTrue(all(-32 <= d <= 46 for d, c, a in placed.values()))
                    self.assertEqual(cursor, len(tail))

    def test_stock_deck_height_and_stair_fit_in_each_camera_view(self):
        # Invert the signed depth and isometric projection on opaque
        # centre-lane pixels. The median ignores rails and visible piers.
        for food, root in hosts():
            if food:
                continue
            with art.StructureArt(root / "Anlagen.addon") as archive:
                for donor in (3990, 3991, 3998):
                    model = art.entry_fields(archive._entries[donor])[b"HAEUSER"]
                    table, = (model[a+24:b] for tag, a, b in _chunks(model, 32, len(model))
                              if tag == b"TEXTURES" and unpack_from("<II", model, a+16) == (0, 4))
                    for turn in range(4):
                        w, h, _, _, _, cx, cy, offset, length, _ = art._FRAME.unpack_from(table, turn*art._FRAME.size)
                        start = archive._textures[0][0]+offset
                        samples = []
                        for x, y, d, _, opacity in _pixels(archive._archive[start:start+length], w, h):
                            x, y = x-cx+.5, y-cy+.5
                            z = -(d+y*16/21)/(16/21+.30)
                            u, v = (y+z-x/2)/42, (y+z+x/2)/42
                            for _ in range(turn):
                                u, v = -v, u
                            if opacity == 3 and abs(v) < .20 and abs(u) < .48:
                                samples.append((.5-u, z))
                        self.assertGreater(len(samples), 300)
                        deck = 16 if donor == 3998 else elevation._PIXELS * elevation.CLASSIC_LIFT
                        if donor == 3990:
                            old = median(abs(z-t*deck) for t, z in samples)
                            fitted = median(abs(z-t*deck-2*min(7*t, 1-t)) for t, z in samples)
                            self.assertLess(fitted, old)
                        else:
                            self.assertAlmostEqual(median(z for t, z in samples), deck, delta=1)

    def test_exterior_parapets_and_covered_frame(self):
        for piece in range(8):
            vertices = [p for _, face in art._geometry(piece) for p in face]
            high = [v for u, v, h in vertices if h > 25]
            if piece < 6:
                self.assertEqual({v > 0 for v in high}, ({False}, set(), {True})[piece % 3])
            else:
                self.assertGreater(max(h for _, _, h in vertices), 60)
                self.assertTrue(min(high) < 0 < max(high))

    def test_native_frames_round_trip(self):
        for food, root in hosts():
            if food:
                continue
            with art.StructureArt(root / "Anlagen.addon") as archive:
                frames = art._frames(archive._palettes[113])
            self.assertEqual(len(frames), 8 * 4 * 3)
            for (piece, turn, zoom), (cx, cy, height, data) in frames.items():
                pixels = list(_pixels(data, 2*cx, height))
                self.assertTrue(0 < cy < height)
                self.assertGreater(len(pixels), 80)
                self.assertTrue(all(index >= 2 and -32 <= d <= 46 for x, y, d, index, alpha in pixels))
                self.assertIn(3, {alpha for x, y, d, index, alpha in pixels})

    def test_quote_counts_both_ramps_in_each_lane(self):
        for lang in ("en", "de", "nl", "fr", "it", "es"):
            for angle, lanes in enumerate((1, 2, 3, 1)):
                for length, each in ((2, 500), (6, 2100)):
                    meta = (0, lanes-1)
                    text = msg.message(lang, "crossing_ready", tiles=length*lanes,
                                       district=(AUTO_RAISED, angle, *meta))
                    self.assertIn(str(each * lanes), text)
                    self.assertIn((msg._NO_PASSAGE if length == 2 else msg._CHECK_DEPTH)[lang], text)
                    hint = msg.infrastructure_hint(lang, text, AUTO_RAISED, angle, "crossing_ready",
                                                   None, None, length*lanes, meta, arches=True)
                    self.assertIn(msg._ARCHES[angle][lang], hint)
            old = msg.infrastructure_hint(lang, "", AUTO_LOW, 2, "crossing_first", None, None, 0, (0, 0))
            new = msg.infrastructure_hint(lang, "", AUTO_LOW, 2, "crossing_first", None, None, 0,
                                          (0, 0), arches=True)
            self.assertNotIn(msg._CAUSEWAY[lang], old)
            self.assertIn(msg._CAUSEWAY[lang], new)
