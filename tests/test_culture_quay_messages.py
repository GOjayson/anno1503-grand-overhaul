"""Short localized feedback for native states and planner errors."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import live_plan
from anno1503_overhaul.culture_buildings.full_cultures import LABEL_LANGUAGES
from anno1503_overhaul.culture_buildings.quay import (
    AUTO_LOW, AUTO_RAISED, BERTH, DRAW, L_ALTERNATE, L_CLOCKWISE, PLAN_SIZES, REMOVE_BRIDGE, RESTYLE,
)
from anno1503_overhaul.culture_buildings.quay_messages import _MESSAGES, message
from test_culture_live_plan import Snapshot, SHAPES
from test_culture_reclamation import island


class QuayMessages(unittest.TestCase):
    def test_auto_bridge_costs_clearance_and_removal(self):
        for language in LABEL_LANGUAGES:
            for tool, quote in ((AUTO_LOW, (2500, 40, 20, 10)), (AUTO_RAISED, (3700, 56, 36, 18))):
                settings = dict(tiles=10, shape=(1, 10, None), district=(tool, 0, int(tool == AUTO_RAISED), 0))
                for state in ("crossing_ready", "bricks", "coins", "wood", "tools"):
                    line = message(language, state, **settings)
                    for amount in quote:
                        self.assertIn(str(amount), line.split())
                    self.assertEqual(_MESSAGES["canal_lane"][language] in line, tool == AUTO_RAISED)
                done = message(language, "crossing_done", **settings)
                self.assertNotIn(str(quote[0]), done)
            shallow = message(language, "crossing_ready", tiles=10, district=(AUTO_RAISED, 0, 0, 0))
            self.assertNotIn(_MESSAGES["canal_lane"][language], shallow)
            removed = message(language, "unbridge_ready", tiles=10, shape=(1, 1, None),
                              district=(REMOVE_BRIDGE, 1, 0, 0))
            self.assertIn("10", removed)
            self.assertNotIn("3700", removed)

    def test_district_previews_show_actual_width_join_charge_style_and_gap_direction(self):
        for language in LABEL_LANGUAGES:
            for tool in (L_CLOCKWISE, L_ALTERNATE):
                for angle in range(4):
                    label = message(language, "draw_next", district=(tool, angle, 0, 0))
                    self.assertIn(str(angle + 1), label.split())
            for tool in (L_CLOCKWISE, L_ALTERNATE, DRAW):
                label = message(language, "draw_ready", tiles=11, shape=(5, 5, None),
                                district=(tool, 1, 0, 2))
                self.assertIn("+2", label)
                self.assertIn("2200", label)
                self.assertNotIn("2600", label)
                self.assertIn("11", label.split())
            for suffix in ("ready", "done"):
                styles = {message(language, f"restyle_{suffix}", tiles=4, district=(RESTYLE, 0, n, 0))
                          for n in range(4)}
                self.assertEqual(len(styles), 4)
                berths = {message(language, f"berth_{suffix}", tiles=5, district=(BERTH, 0, n, 0))
                          for n in range(2)}
                self.assertEqual(len(berths), 2)
                self.assertTrue(all("5" in label for label in berths))

    def test_district_planner_exceptions(self):
        for text, key in (
            ("Choose two longer arms for the L-shaped quay.", "elbow_short"),
            ("Align both bridge ends on one straight line.", "crossing_line"),
            ("Leave a bridge span between the two ramps.", "crossing_length"),
            ("Choose a clear, owned bridge landing at each end.", "crossing_landing"),
            ("Choose a shallow bridge landing.", "crossing_landing"),
            ("Place the bridge on clear water.", "crossing_water"),
            ("Keep the bridge crossing separate from adjacent bridges.", "crossing_near"),
            ("Select a complete bridge including both ends.", "unbridge_complete"),
            ("Click the same paving tile to confirm the wall style.", "restyle_next"),
            ("This wall already has the selected style.", "restyle_same"),
            ("Select a straight strip of quay wall without corners.", "berth_line"),
            ("Select the complete empty gap in one quay wall.", "berth_gap"),
        ):
            for lang in LABEL_LANGUAGES:
                self.assertEqual(message(lang, text), _MESSAGES[key][lang])

    def test_corner_tool_quotes_use_wet_area_and_dredging_rates(self):
        for lang in LABEL_LANGUAGES:
            with self.subTest(lang=lang):
                drawn = message(lang, "draw_ready", shape=(5, 1, None), tiles=3, offshore=True)
                self.assertIn("5×1", drawn)
                for value in (3, 900, 14, 9, 5):
                    self.assertIn(str(value), drawn.split())
                for state in ("canal_ready", "bricks"):
                    deep = message(lang, state, shape=(10, 3, True), tiles=30)
                    self.assertIn(_MESSAGES["canal_lane"][lang], deep)
                    for value in (12000, 180, 120, 60):
                        self.assertIn(str(value), deep.split())
                narrow = message(lang, "canal_done", shape=(3, 3, False), tiles=9)
                self.assertIn(_MESSAGES["canal_narrow"][lang], narrow)
                self.assertNotIn("3600", narrow)
                for text, key in (("The walls of separate quays cannot overlap.", "join_gap"),
                                  ("No shoal to dredge here.", "canal_deep"),
                                  ("Select at most 256 new quay tiles.", "job_limit")):
                    self.assertEqual(message(lang, text), _MESSAGES[key][lang])

    def test_all_messages_fit_the_banner_in_six_languages(self):
        for key, row in _MESSAGES.items():
            self.assertEqual(tuple(row), LABEL_LANGUAGES)
            for lang in LABEL_LANGUAGES:
                with self.subTest(key=key, lang=lang):
                    line = message(lang, key, tiles=65536 if key == "remove_confirm" else 0)
                    if key != "remove_confirm":
                        self.assertEqual(line, row[lang])
                    self.assertTrue(line.isprintable() and line.strip())
                    # The longer removal notices can wrap, like the full construction quote.
                    self.assertLessEqual(len(line), 124 if key in ("remove_confirm", "remove_blocked") else 75)
                    if lang != "en":
                        self.assertNotEqual(line, message("en", key, tiles=65536 if key == "remove_confirm" else 0))

    def test_show_full_completion_price_only_on_ready_or_shortage(self):
        for lang in LABEL_LANGUAGES:
            for reason in ("ready", "bricks", "tools", "wood", "coins"):
                for size, amounts in ((2, (400, 6, 4, 2)), (4, (800, 12, 8, 4)), (8, (1600, 24, 16, 8)),
                                      (16, (3200, 48, 32, 16)), (64, (12800, 192, 128, 64)),
                                      (32, (6400, 96, 64, 32))):
                    text = message(lang, reason, tiles=size)
                    for value in amounts:
                        self.assertIn(str(value), text.split())
            for reason in ("built", "fish", "land", "pending", "ships"):
                self.assertEqual(message(lang, reason, tiles=16), message(lang, reason))

    def test_native_results_are_distinct(self):
        keys = ("ready", "built", "no_shore", "boundary", "occupied", "ships", "coins",
                "tools", "wood", "bricks", "unavailable", "pending", "invalid", "stale")
        for lang in LABEL_LANGUAGES:
            self.assertEqual(len({message(lang, key) for key in keys}), len(keys))
            self.assertIn("6", message(lang, "ships"))
            self.assertIn("4×4", message(lang, "pending"))
            self.assertNotEqual(message(lang, "pending"), message(lang, "change_size"))

    def test_live_cost_hints_and_removal_in_every_language(self):
        for lang in LABEL_LANGUAGES:
            for key in ("ready", "coins", "bricks", "wood", "tools"):
                island = message(lang, key, tiles=64, offshore=True)
                coast = message(lang, key, tiles=64, dry=12)
                self.assertIn("×1.5" if lang == "en" else "×1,5", island)
                for value in ("19200", "288", "192", "96"):
                    self.assertIn(value, island.split())
                for value in ("12800", "192", "128", "64"):
                    self.assertIn(value, coast.split())
            self.assertEqual(message(lang, "built", offshore=True), message(lang, "island_built"))
            for reason, key in (("The coast blocks the wall.", "shore_fit"),
                                ("The plan would split the paving.", "shore_fit"),
                                ("Level land only.", "level_land"),
                                ("Leave clear water around an offshore island.", "island_fit")):
                self.assertEqual(message(lang, reason), message(lang, key))

    def test_removal_requires_aim_then_save_then_confirm_without_construction_costs(self):
        singular = ("tile", "Feld", "vakje", "case", "casella", "casilla")
        plural = ("tiles", "Felder", "vakjes", "cases", "caselle", "casillas")
        for lang, one, many in zip(LABEL_LANGUAGES, singular, plural, strict=True):
            with self.subTest(lang=lang):
                hint = message(lang, "remove")
                self.assertLess(hint.index("1×2"), hint.index("F10"))
                self.assertLess(hint.index("F10"), hint.index("F9"))
                for key in ("remove", "remove_blocked"):
                    self.assertEqual(message(lang, key), message(lang, key, tiles=64, offshore=True))
                for size, unit in ((1, one), (64, many), (8192, many)):
                    notice = message(lang, "remove_confirm", tiles=size, offshore=True)
                    self.assertIn(f"({size} {unit})", notice)
                    self.assertIn("F9", notice)
                    self.assertNotIn("F10", notice)
                    self.assertNotIn("·", notice)
                    self.assertNotIn("{", notice)
                    self.assertEqual(notice, message(lang, "remove_confirm", tiles=size))
        self.assertEqual(message("en", "remove_confirm", tiles=82),
                         "F9 removes the whole quay (82 tiles) in a new save. No refund. Move away to cancel.")

    def test_live_planner_reports_fish_under_deck_and_outer_wall(self):
        for ident, (_, height) in PLAN_SIZES.items():
            for y in (9 + height, 10 + height):
                with self.subTest(ident=ident, y=y):
                    state = Snapshot(island())
                    state.place(10, y, 11)
                    with self.assertRaises(ValueError) as error:
                        live_plan.plan(*state.request(ident=ident), SHAPES)
                    self.assertEqual(message("nl", str(error.exception)), message("nl", "fish"))

    def test_planner_errors_explain_the_specific_cause(self):
        for reason, key in (
            ("Finish the earlier paid surveys with F10 then F9 before building live.", "prepaid"),
            ("The chosen site contains an object.", "occupied"),
            ("Shore occupied by object 1551 at (98, 232)", "occupied"),
            ("Water is too deep for a single foundation. Start on a shallower shore.", "deep"),
            ("The seaward edge needs deeper water. Choose a shore with room for a wall.", "shallow"),
            ("The city must own the complete shore and underwater slope", "unowned"),
            ("Place one full edge against level, owned land or an intact quay wall.", "no_shore"),
            ("Land or a cliff at (108, 233) blocks the plan. Keep all 16 tiles in water.", "land"),
            ("Finish or remove the pending 4×4 plans before changing foundation size.", "change_size"),
            ("Leave four tiles for the underwater slope.", "boundary"),
            ("Move ships at least six tiles away from the entire work site and save again.", "ships"),
            ("Leave at least eight open water tiles between pier walls", "clearance"),
            ("Join surveys along full edges to form a solid rectangle", "layout"),
            ("Cover the entire 8-tile wall with aligned 4×4 plans.", "wall"),
            ("Use one aligned 2×2 plan to extend this short wall.", "short_wall"),
            ("No plan fits the entire 6-tile wall. Extend the other edge.", "other_wall"),
            ("Canal dredging still requires F10 then F9.", "dredge"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(message("nl", reason), message("nl", key))
                self.assertNotEqual(message("nl", reason), message("nl", "invalid"))
        self.assertIn("Visgrond", message("nl", "Reclamation would cover a fish resource"))

    def test_unknown_error_stays_in_log_and_unknown_language_uses_english(self):
        for lang in LABEL_LANGUAGES:
            self.assertEqual(message(lang, "unexpected response 1823"), message(lang, "invalid"))
        self.assertEqual(message("unknown", "fish"), message("en", "fish"))
        self.assertEqual(message("NL", "fish"), message("nl", "fish"))
