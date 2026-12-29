"""Water-facing facades and the stone finishing of blind cuts."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import culture_menu, live_trim, quay, quay_messages
from anno1503_overhaul.culture_buildings.construction_labels import describe, footprint, job_badge
from anno1503_overhaul.culture_buildings.quay_canal import canal
from anno1503_overhaul.culture_buildings.quay_join import join, restyle
from anno1503_overhaul.culture_buildings.quay_shape import _STRAIGHT
from test_culture_wall_sections import SIZES, _apply, _block, _read, _water, wall


class Frontages(unittest.TestCase):
    def test_six_locales_share_one_slot_per_facade_and_keep_old_copy_separate(self):
        args = dict(live=True, blocks=True, islands=True, trim=True, canals=True, districts=True, city=True)
        old = quay.water_categories(**args)
        new = quay.water_categories(**args, frontages=True)
        self.assertEqual(new[1:], old[1:])
        self.assertEqual(new[0].buildings[:-3], old[0].buildings)
        selector = culture_menu._selector(new)
        for b, size in zip(new[0].buildings[-3:], (2, 3, 3)):
            self.assertEqual(footprint(b), (size, size))
            self.assertEqual(job_badge(b), "waves")
            self.assertEqual(len(describe(b)), 6)
            self.assertTrue(all(v.count(f"{size}x{size}") == 1 for v in describe(b).values()))
            self.assertEqual([g.key for g in selector.grids for c in g.cells if c.ident == b.ident],
                             ["VENETIAND2"])
        for lang in new[0].labels:
            old_tip = quay_messages.message(lang, "restyle_first")
            tip = quay_messages.infrastructure_hint(lang, old_tip, quay.RESTYLE, 3, "restyle_first",
                                                     None, None, 0, bytes(2), frontages=True)
            self.assertIn(quay_messages._WALL_STYLES[3][lang], tip)
            self.assertNotEqual(tip, old_tip)

    def setUp(self):
        state = _water()
        self.base = _read(state)[0]
        self.deck, _, _ = _apply(state, self.base, join, _block(10, 16, 12, 12), dimensions=SIZES)

    def test_clockwise_outer_posts_and_flush_inner_returns_at_all_rotations(self):
        rim = wall(self.deck)
        self.assertEqual(sum(word & 0x3fff == 3981 for word in rim.values()), 4)
        for (x, y), word in rim.items():
            if word & 0x3fff == 3981:
                self.assertEqual(sorted(rim[p] & 0x3fff for dx, dy in _STRAIGHT
                                        if (p := (x+dx, y+dy)) in rim), [3974, 3975])
        for angle, (dx, dy) in enumerate(_STRAIGHT):
            with self.subTest(angle=angle):
                x = 16 + (6 if dx == -1 else -7 if dx else 0)
                y = 22 + (6 if dy == -1 else -7 if dy else 0)

                def point(depth, across):
                    return x+depth*dx+across*dy, y+depth*dy-across*dx

                area = {point(d, a) for d in range(1, 5) for a in range(-2, 3)}
                survey = live_trim.TrimSelection(infrastructure=True)
                cut, _, (_, shipping) = _apply(self.deck, self.base, canal, area, dimensions=SIZES,
                                               survey=survey.measure)
                self.assertFalse(shipping)
                self.assertTrue(survey.channel.landing)
                self.assertEqual(survey.channel.width, 3)
                for lang in quay_messages._LANDING:
                    title = quay_messages.message(lang, "canal_ready", tiles=20, shape=(5, 4, False),
                                                  landing=survey.channel.landing)
                    text = quay_messages.infrastructure_hint(lang, title, quay.CANAL, 0, "canal_ready",
                                                              survey.channel, None, 20, bytes(2), frontages=True)
                    self.assertIn(quay_messages._LANDING[lang], text)
                    self.assertNotIn(quay_messages._DEPTH_NEEDED[lang], text)
                saved = wall(cut)
                self.assertEqual(saved[point(4, 0)], 3977 | angle << 14)
                for a in (-2, 2):
                    self.assertEqual(saved[point(4, a)] & 0x3fff, 3981)
                    self.assertIn(saved[point(1, a)] & 0x3fff, (3982, 3983))
                    for d in (2, 3):
                        self.assertEqual(saved[point(d, a)] & 0x3fff, 3974)
                post = point(4, 0)
                changed, edits, _ = _apply(cut, self.base, restyle, post, post, 1, dimensions=SIZES)
                self.assertEqual(edits, {post: 3974 | angle << 14})
                self.assertEqual(wall(changed), saved | edits)
                restored, _, _ = _apply(changed, self.base, join, area, dimensions=SIZES)
                self.assertEqual(wall(restored), rim)

    def test_mark_keeps_neutral_prompt_without_hiding_single_face_price_or_errors(self):
        class History:
            def get(_, identity, **kw):
                return self.base, bytes(len(self.base))

        def proposal(ident, point, mode):
            selection = live_trim.TrimSelection(infrastructure=True)
            head, body = self.deck.request(*point, mode, ident, islands=True)
            selection.hover(b"test", head)
            self.assertEqual(selection.propose(head, body, SIZES, History()), live_trim.MARK)
            result = selection.propose(b"QPV2"+head[4:], body, SIZES, History())
            return result, selection, head, body

        reply, *_ = proposal(quay.CANAL, (15, 27), 0)
        self.assertEqual(reply, live_trim.MARK)
        reply, selection, head, body = proposal(quay.RESTYLE, (10, 28), 1)
        self.assertEqual(reply, live_trim.MARK)
        with self.assertRaisesRegex(ValueError, "already"):
            selection.propose(head, body, SIZES, History())
        reply, *_ = proposal(quay.RESTYLE, (10, 28), 3)
        self.assertEqual(reply[:4], b"QWAL")

    def test_through_channel_remains_a_channel(self):
        measure = live_trim.TrimSelection(infrastructure=True)
        _apply(self.deck, self.base, canal, _block(14, 16, 5, 12), dimensions=SIZES, survey=measure.measure)
        self.assertFalse(measure.channel.landing)
