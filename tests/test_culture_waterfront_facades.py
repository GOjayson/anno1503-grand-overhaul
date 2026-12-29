"""Verify the rotated overhang and the independent land ornament."""

from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import (
    bridge_models, compose, full_cultures, survey_model, waterfront_facades as facades,
)
from anno1503_overhaul.culture_buildings.fountain import _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.roles import PANEL_TITLE_BYTES
from test_culture_housing_native import hosts


class WaterfrontFacades(unittest.TestCase):
    def test_three_localised_decorations_with_distinct_save_ids(self):
        buttons = facades.choices()
        self.assertEqual({b.ident: b.art_source for b in buttons}, {1355: 3972, 1356: 3960, 1357: 3969})
        self.assertEqual(tuple(b.ident for b in buttons), facades.IDS)
        self.assertFalse(set(facades.IDS) & full_cultures.save_targets().keys())
        for b in buttons:
            self.assertEqual(b.icon, "ornament")
            self.assertEqual(b.named_ids, (b.ident,))
            self.assertCountEqual(b.labels, full_cultures.LABEL_LANGUAGES)
            for lang, title in b.labels.items():
                self.assertLessEqual(len(title.encode("cp1252")), PANEL_TITLE_BYTES)
                size = facades.SIZES[b.ident]
                self.assertIn(f"{title} · {size}x{size}", b.tooltips[lang])
                self.assertLessEqual(len(b.tooltips[lang].encode("cp1252")), 72)

    def test_land_footprints_and_native_depth_in_every_view(self):
        for food, root in hosts():
            if food:
                continue
            for name in compose.ARCHIVES:
                path = root / name
                stock = read_entries(path)
                self.assertFalse(set(facades.IDS) & stock.keys())
                original = {i: stock[i] for i in (*facades.ART.values(), 3974, 3965)}
                output = {_entry_id(e): entry_fields(e) for e in facades.entries(path)}
                self.assertEqual(tuple(output), facades.IDS)
                previous = survey_model._verified(path, blocks=True)
                previous.update(bridge_models.arch_models(path, previous))
                models = facades.facade_models(path, previous)
                with facades.StructureArt(path) as art:
                    offsets = [end-start+sum(len(t[z]) for _, _, t in previous.values())
                               for z, (start, end) in sorted(art._textures.items())]
                    for ident, (model, palette, tails) in models.items():
                        with self.subTest(archive=name, ident=ident):
                            fields = output[ident]
                            n = facades.SIZES[ident]
                            self.assertEqual(fields[b"HEAD"][:2], bytes([n, n]))
                            self.assertEqual(fields[b"HEAD"][28:30], pack("<H", 0x84))
                            self.assertEqual(fields[b"PRODTYPE"], b"ZIERDE\0")
                            self.assertEqual(fields[b"INFRAMIN"], b"INFRA_EVER\0")
                            self.assertNotIn(b"ENTRANCE", fields)
                            self.assertNotIn(b"OBJECTPOS", fields)
                            self.assertEqual(fields[b"WALKMASK"], fields[b"SHOTMASK"])
                            self.assertEqual(fields[b"WALKMASK"], bytes(12)+pack("<I", (1 << (3*n))-1)*(3*n-3))
                            self.assertEqual(fields[b"HAEUSER"], model)
                            self.assertEqual(fields[b"COLORS"], palette)
                            self.assertNotIn(b"rauch", model)
                            self.check_frames(fields, tails, offsets, n)
                    self.assertEqual(original, {i: art._entries[i] for i in original})

    def check_frames(self, fields, tails, offsets, n):
        tables = [t for key, t in survey_model._static(fields) if key == b"TEXTURES"]
        self.assertEqual(len(tables), 3)
        for zoom, (table, data) in enumerate(zip(tables, tails, strict=True)):
            self.assertEqual(unpack_from("<II", table), (zoom, 4))
            start = offsets[zoom]
            for turn, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
                frame = survey_model._FRAME.unpack_from(table, 8+turn*36)
                w, h, slot, bits, encoding, cx, cy, offset, length, flags = frame
                self.assertEqual((slot, bits, encoding, flags), (0, 8, survey_model._ENCODING, 0))
                self.assertEqual(offset, offsets[zoom])
                offsets[zoom] += length
                pixels = list(survey_model._pixels(data[offset-start:offset-start+length], w, h))
                # The most seaward x coordinate has to span the land
                # plot and the full wall even after far-zoom rounding.
                self.assertGreaterEqual(max(sx*(x-cx) for x, *_ in pixels) << zoom, 42*(n+1)-4)
                # In both forward views the pier face reaches below the
                # floor. In the reverse views it moves behind the plot.
                self.assertEqual(((h-cy) << zoom) > 21*n+80, sy == 1)
                self.assertTrue(all(-128 < d < 127 for x, y, d, c, a in pixels))
                if sy == 1:
                    # Check actual elevated pixels beyond the whole wall,
                    # excluding the roof, paving and vertical pier face.
                    # The stock projection gives 21*y_depth + 16*y_screen
                    # near zero at deck height, negative above the deck.
                    scale = 1 << zoom
                    beyond = sum(
                        sx*(x-cx)*scale - 2*d + (y-cy)*scale/2 > 42*n+84
                        for x, y, d, c, a in pixels
                        if -110*21 < (y-cy)*16*scale+21*d < -20*21)
                    self.assertGreater(beyond, 40)
            self.assertEqual(len(data), offsets[zoom]-start)
