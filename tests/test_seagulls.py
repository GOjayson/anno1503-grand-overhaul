"""Synthetic instruction spans only. No game process or game files."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul import seagulls


class SeagullTests(unittest.TestCase):
    def setUp(self):
        self.image = bytearray(0xB2100)
        for rva, prefix, before, _, suffix in seagulls._SITES:
            self.write(rva, bytes.fromhex(prefix + before + suffix))
        self.original = bytes(self.image)

    def read(self, rva, length):
        return self.image[rva:rva + length]

    def write(self, rva, data):
        self.image[rva:rva + len(data)] = data

    def test_controller_exit_and_flight_destinations(self):
        seagulls._apply(self.read, self.write, lambda: None)

        def branch(at, opcode, target):
            code = bytes.fromhex(opcode)
            self.assertEqual(self.read(at, len(code)), code)
            offset = at + len(code)
            self.assertEqual(offset + 4 + struct.unpack_from('<i', self.image, offset)[0], target)

        branch(0xB20D0, '90 e9', 0xB21D9)
        branch(0x297BF, '90 e9', 0x299F1)
        self.assertEqual(self.read(0x299F1, 4), bytes.fromhex('41 83 f8 00'))
        branch(0x299F5, '0f 85', 0x298B1)
        branch(0x29A0E, '0f 84', 0x298B1)
        branch(0x29A14, 'e9', 0x297C5)

    def test_foreign_species_check_refuses_before_writing(self):
        self.image[0x29A0A] ^= 1
        with self.assertRaisesRegex(RuntimeError, 'Unexpected AnnoWelt'):
            seagulls._apply(self.read, lambda *_: self.fail('unexpected write'), lambda: None)

    def test_partial_write_restores_all_attempted_sites(self):
        def interrupted(rva, data):
            if rva == 0x29A0E and data[1] == 0x84:
                self.write(rva, data[:2])
                raise OSError('interrupted')
            self.write(rva, data)

        with self.assertRaisesRegex(OSError, 'interrupted'):
            seagulls._apply(self.read, interrupted, lambda: None)
        self.assertEqual(self.image, self.original)
