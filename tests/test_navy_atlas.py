"""Verify the Navy tree overlays without opening the game."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from anno1503_overhaul import food_artwork as art, navy_atlas, navy_badges


def sheet(tile):
    """Tiny synthetic atlas with different research and route palette IDs."""
    chunk = art._chunk
    names = b'FORSCHUNGMILITAR2,2\0SCHIFF_ROUTE,3\0'
    index = chunk('ANNO', chunk('ACCESS', names))
    colors = b''.join(bytes([i, i, i, 0]) for i in range(256))
    texture = b''
    for palette in (1, 2):
        texture += chunk('COLOR', struct.pack('<II', 0, palette) + chunk('BODY', colors))
    for ident, size in ((2, tile), (3, 32)):
        head = struct.pack('<HHHH', size, size, ident-1, 8)
        body = art._encode(size, size, [1] * (size * size))
        texture += chunk('TEXTURE', struct.pack('<II', 0, ident) +
                         chunk('HEAD', head) + chunk('BODY', body))
    return index, chunk('ANNO', texture)


class NavyAtlasTests(unittest.TestCase):
    def test_group_order_scale_and_transparency(self):
        for size, down, right, elbow, tab in (
                (50, (15, 24), (20, 15), (85, 24), (26, 28)),
                (39, (12, 19), (16, 12), (66, 19), (20, 22))):
            with self.subTest(tile=size):
                inc, tex = sheet(size)
                index, texture = navy_atlas._append(inc, tex, navy_badges.frames())
                self.assertEqual(art._access(index), art._access(inc) + [('NAVY_CAPTAIN', 4)])
                self.assertEqual(texture[16:len(tex)], tex[16:])
                frames = art._frames(texture)
                self.assertEqual(set(frames), set(range(2, 31)))
                images = []
                shapes = ([(size, size)]*4 + [down]*2 + [right]*2 + [elbow]*2
                          + [tab]*16 + [(2, 2)])
                for i, dims in enumerate(shapes, 4):
                    frame = frames[i]
                    self.assertEqual(struct.unpack_from('<H', art._parts(frame)['HEAD'], 4)[0], 2)
                    w, h, pixels = art._decode(frame, additional_sizes=[dims])
                    self.assertEqual((w, h), dims)
                    self.assertIn(-1, pixels)
                    self.assertGreater(max(pixels), 0)
                    if i < 8:
                        self.assertEqual(pixels[(size//2)*size + size//2], -1)
                        self.assertNotEqual(pixels[0], -1)
                    images.append(tuple(pixels))
                self.assertEqual(len(set(images)), 27)
                with self.assertRaisesRegex(ValueError, 'new captain'):
                    navy_atlas._append(index, texture, navy_badges.frames())

    def test_reject_unknown_input(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root/'ToolGfx').mkdir()
            for suffix, data in zip(('inc', 'tex'), sheet(50)):
                (root/'ToolGfx'/('fenster.'+suffix)).write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'stock captain'):
                navy_atlas.outputs(root)

    def test_installed_sheets_preserve_existing_frames(self):
        stock = ROOT / '.local/game-copies/Grand Overhaul'
        if not (stock/'ToolGfx/fenster.inc').is_file():
            self.skipTest('The optional stock reference is unavailable.')
        outputs = navy_atlas.outputs(stock)
        self.assertEqual(set(outputs), set(navy_atlas.names(stock)))
        for name, data in outputs.items():
            before = (stock/name).read_bytes()
            if name.endswith('.inc'):
                self.assertEqual(art._access(data)[:-1], art._access(before))
                continue
            with self.subTest(sheet=name):
                self.assertEqual(data[16:len(before)], before[16:])
                start = max(art._frames(before)) + 1
                entry = art._access(outputs[name[:-4]+'.inc'])[-1]
                self.assertEqual(entry, ('NAVY_CAPTAIN', start))
                frames = art._frames(data)
                self.assertEqual(max(frames), start + len(navy_badges.frames()) - 1)
                size = 39 if name.endswith('fenster8.tex') else 50
                self.assertEqual(art._decode(frames[start])[:2], (size, size))
