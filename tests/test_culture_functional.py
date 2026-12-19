"""Exercise the cultural player recipe merger without any installed game assets."""

from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul.culture_buildings import functional
from anno1503_overhaul.culture_buildings.fountain import _chunk, _chunks, _entry_id, entry_fields


def model(palette_slot, *, animated=False, tail_flags=4):
    header = pack("<HH12x", 0, 9 if animated else 2)
    parts = [_chunk(b"BODY2", bytes(44))]
    if animated:
        parts += [_chunk(b"ANIM", bytes(24)), _chunk(b"SOUND2", bytes(128))]
    parts.append(_chunk(b"GFXDATA", bytes(80) + pack("<HH", palette_slot, tail_flags)))
    count = 64 if animated else 4
    for zoom in range(3):
        frames = []
        for index in range(count):
            frame = bytearray(36)
            pack_into("<H", frame, 4, palette_slot)
            pack_into("<II", frame, 24, 1000 * (zoom + 1) + index, 100)
            frames.append(frame)
        parts.append(_chunk(b"TEXTURES", pack("<II", zoom, count) + b"".join(frames)))
    parts.append(_chunk(b"TITLE", b"Synthetic Model\0"))
    return _chunk(b"ENTRY", header + b"".join(parts))


def entry(ident, fields):
    payload = pack("<II", 0, ident) + b"".join(_chunk(tag, body) for tag, body in fields.items())
    return _chunk(b"ENTRY", payload)


class FunctionalRecipeTests(unittest.TestCase):
    def setUp(self):
        self.auxiliary = _chunk(b"ENTRY", pack("<I", 1) + bytes(12))
        stock_head = bytearray(56)
        stock_head[:2] = bytes((3, 4))
        stock_head[11] = 1
        stock_head[12] = 2
        stock_head[19] = 0x7e
        self.stock = {
            b"HEAD": bytes(stock_head), b"HAEUSER": model(0) + self.auxiliary,
            b"COLORS": pack("<II", 100, 200), b"VERSION2": bytes(range(24)),
            b"PRODTYPE": b"FISCHER\0", b"PROD3": bytes(range(68)),
            b"WARE": b"NAHRUNG\0UNUSED\0", b"ROHSTOFF": b"FISCH\0UNUSED\0",
            b"INFRAMIN": b"INFRA_EVER\0", b"ENTRANCE": pack("<4f", 1, 2, 3, 4),
            b"OBJECTPOS": b"Synthetic player object positions",
            b"WALKMASK": bytes(48), b"SHOTMASK": bytes(range(48)), b"OWNMASK": bytes([1] * 48),
        }
        donor_head = bytearray(56)
        donor_head[:2] = bytes((4, 3))
        self.art = self.stock.copy()
        self.art.update({
            b"HEAD": bytes(donor_head), b"HAEUSER": model(1),
            b"COLORS": pack("<II", 999, 300),
            b"PROD3": bytes(68), b"INFRAMIN": b"Different",
        })

    def test_functional_fishery_keeps_player_geometry_recipe_and_props(self):
        entries = {809: entry(809, {b"WARE": b"ALKOHOL\0NAHRUNG\0"}), 810: entry(810, self.stock),
                   3510: entry(3510, self.art)}
        inventory = b"".join(pack("<I", ident) + data for ident, data in sorted(entries.items()) if ident != 809)
        with patch.object(functional, "FUNCTIONAL", {3510: 810}), patch.object(
            functional, "INPUT_DIGESTS", {sha256(inventory).hexdigest()}
        ):
            result = functional.functional_entry(entries, 3510, 1999)
            self.assertEqual(_entry_id(result), 1999)
            with self.assertRaisesRegex(ValueError, "occupied"):
                functional.functional_entry(entries, 3510, 810)
            modified = dict(entries)
            modified[810] = entry(810, {**self.stock, b"WARE": b"Different"})
            with self.assertRaisesRegex(ValueError, "preimages"):
                functional.functional_entry(modified, 3510, 1999)

        fields = entry_fields(result)
        self.assertEqual(set(fields), set(self.stock))
        for tag in fields.keys() - {b"HEAD", b"HAEUSER", b"COLORS"}:
            self.assertEqual(fields[tag], self.stock[tag], tag)
        self.assertEqual(fields[b"HEAD"], self.stock[b"HEAD"][:11] + bytes(2) + self.stock[b"HEAD"][13:])
        self.assertEqual(fields[b"COLORS"], pack("<III", 100, 200, 300))
        self.assertTrue(fields[b"HAEUSER"].endswith(self.auxiliary))
        self.assert_frame_selection(fields[b"HAEUSER"], (3, 0, 1, 2))

    def test_three_palette_slots_are_a_hard_limit(self):
        self.stock[b"COLORS"] = pack("<III", 0, 0, 88)
        self.stock[b"HAEUSER"] = model(2)
        graphics, colors = functional._player_facade(self.stock, self.art, 3313)
        self.assertEqual(colors, pack("<III", 300, 0, 88))
        self.assert_frame_selection(graphics, (0, 1, 2, 3), palette=0)
        self.stock[b"COLORS"] = pack("<III", 10, 11, 12)
        with self.assertRaisesRegex(ValueError, "No free model palette"):
            functional._player_facade(self.stock, self.art, 3313)
        self.stock[b"COLORS"] += pack("<I", 13)
        with self.assertRaisesRegex(ValueError, "palette table size"):
            functional._player_facade(self.stock, self.art, 3313)

    def test_animated_facade_retains_four_native_angles_with_stock_model_behavior(self):
        self.art[b"HAEUSER"] = model(1, animated=True, tail_flags=8)
        graphics, colors = functional._player_facade(self.stock, self.art, 3516)
        self.assertEqual(colors, pack("<III", 100, 200, 300))
        self.assertTrue(graphics.endswith(self.auxiliary))
        self.assert_frame_selection(graphics, (0, 16, 32, 48))

    def assert_frame_selection(self, graphics, expected, palette=2):
        _, start, end = next(_chunks(graphics, 0, len(graphics)))
        self.assertEqual(graphics[start + 16:start + 32], pack("<HH12x", 0, 2))
        for tag, begin, stop in _chunks(graphics, start + 32, end):
            self.assertNotIn(tag, (b"ANIM", b"SOUND2"))
            if tag == b"GFXDATA":
                self.assertEqual(unpack_from("<HH", graphics, stop - 4), (palette, 4))
            if tag != b"TEXTURES":
                continue
            zoom, count = unpack_from("<II", graphics, begin + 16)
            self.assertEqual(count, 4)
            for angle, selected in enumerate(expected):
                frame = begin + 24 + 36 * angle
                self.assertEqual(unpack_from("<H", graphics, frame + 4)[0], palette)
                self.assertEqual(unpack_from("<II", graphics, frame + 24),
                                 (1000 * (zoom + 1) + selected, 100))


if __name__ == "__main__":
    unittest.main()
