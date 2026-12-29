"""Waterfront finish and live tool measurements across game languages."""

from pathlib import Path
from struct import iter_unpack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import lagoon, live_plan, live_trim, quay as q, quay_messages as msg
from anno1503_overhaul.culture_buildings.full_cultures import LABEL_LANGUAGES
from anno1503_overhaul.culture_buildings.quay_canal import _shipping
from test_culture_live_plan import SHAPES
from test_culture_quay_join import _ocean, _read


class ConstructionStyles(unittest.TestCase):
    def test_square_and_draw_quotes_match_the_selected_wall(self):
        state = _ocean()
        dims = SHAPES | {q.BERTH: (1, 1)}
        ref = _read(state)[0], None
        styles = []
        for angle in range(4):
            request = state.request(10, 10, angle, q.SURVEY, islands=True)
            fixed = live_plan.plan(*request, dims, infrastructure=True)
            draw = live_trim.job(*state.request(13, 13, angle, q.DRAW, islands=True),
                                 dims, ref, (10, 10), infrastructure=True)
            self.assertEqual((fixed[12:16], draw[16:20]), (bytes((1, 1, 0, 0)), bytes((16, 0, 1, 0))))
            mask = {1, 2, 0, 3981}
            straight = {v & 16383 for v in live_plan.actions(fixed).values()} - mask
            styles.append(straight)
            body = draw[20:20+2*draw[10]*draw[11]]
            self.assertEqual(straight, {v & 16383 for v, in iter_unpack("<H", body)} - mask)
        self.assertIn(3975, styles[0])
        self.assertEqual(styles[1:], [{3974}, {3982, 3983}, {3977}])

    def test_crossing_and_style_feedback(self):
        for lang in LABEL_LANGUAGES:
            for angle in range(4):
                title = msg.infrastructure_hint(lang, "", q.AUTO_LOW, angle, "crossing_first",
                                                None, None, 0, bytes(2))
                self.assertIn(msg._ROTATE[lang], title)
                self.assertIn(str(angle+1), title)
                style = msg.infrastructure_hint(lang, "", q.DRAW, angle, "draw_next",
                                                None, None, 0, bytes(2))
                self.assertIn(msg._WALL_STYLES[angle][lang] if angle else msg._AUTO[lang], style)
            quote = msg.message(lang, "crossing_ready", tiles=2, district=(q.AUTO_RAISED, 0, 0, 0))
            self.assertIn("500", quote)
            self.assertIn(msg._NO_PASSAGE[lang], quote)

    def test_obstruction_hint_names_the_yellow_marker_in_all_languages(self):
        labels = {"en": "Yellow tile", "de": "Gelbes Feld", "nl": "Geel vakje",
                  "fr": "Case jaune", "it": "Casella gialla", "es": "Casilla amarilla"}
        self.assertEqual(set(labels), set(LABEL_LANGUAGES))
        for lang, label in labels.items():
            for tool, reason in ((q.BERTH, "berth_blocked"), (q.AUTO_RAISED, "occupied")):
                hint = msg.infrastructure_hint(lang, "", tool, 0, reason, None, (8, 12), 0, bytes(2))
                self.assertIn(f"{label} (8, 12)", hint)


class ChannelMeasurements(unittest.TestCase):
    def test_shallowest_cross_section_and_open_width_in_both_directions(self):
        for transpose in (False, True):
            def point(i, j):
                return (j, i) if transpose else (i, j)
            for span in range(1, 13):
                lane = point, 2, 9, 2, 2+span
                levels = bytearray([8]*16*16)
                self.assertEqual(lagoon.channel(lane, levels, 16), lagoon.Channel(span, span, span >= 8))
                for shoulder in (0, span//2, span-1):
                    x, y = point(7, 2+shoulder)
                    levels[y*16+x] = 16
                    measurement = lagoon.channel(lane, levels, 16)
                    self.assertLess(measurement.deep, span)
                    self.assertEqual(_shipping(lane, levels, 16), measurement.navigable)
                    levels[y*16+x] = 8

    def test_shallow_canal_does_not_promise_ship_clearance(self):
        for lang in LABEL_LANGUAGES:
            for deep in (2, 4):
                survey = lagoon.Channel(8, deep, deep == 4)
                title = msg.infrastructure_hint(lang, "", q.CANAL, 0, "canal_measured",
                                                survey, None, 0, bytes(2))
                self.assertIn(msg._MESSAGES["canal_lane" if deep == 4 else "canal_narrow"][lang], title)
                self.assertIn(msg._MEASURE[lang].format(8, deep), title)


if __name__ == "__main__":
    unittest.main()
