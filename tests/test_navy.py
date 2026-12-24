"""Navy prototype boundaries and real captain command tests."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from navy_fixture import fixture_compiler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from anno1503_overhaul import navy, navy_native
from anno1503_overhaul.features import default_catalog
from anno1503_overhaul.filesystem import clone_game, read_copy_marker
from anno1503_overhaul.world_runtime_build import PE


class NavyTests(unittest.TestCase):
    def test_not_implicitly_enabled(self):
        feature = default_catalog()['navy_overhaul']
        self.assertFalse(feature.default_enabled)
        self.assertFalse(feature.available)

    def test_refuse_unknown_or_already_edited_input(self):
        for name in ('View.dll', 'AnnoWelt.dll', 'Anno1503.exe'):
            with self.assertRaises(ValueError):
                navy_native.transform(name, b'MZ' + bytes(500))
        with tempfile.TemporaryDirectory() as root:
            with patch.object(navy, 'clone_game') as clone:
                with self.assertRaises(ValueError):
                    navy.build(Path(root), Path(root))
                clone.assert_not_called()

    def test_existing_game_cannot_be_adopted(self):
        with patch('anno1503_overhaul.processes.require_game_closed',
                   side_effect=RuntimeError('game already open')), \
                patch('anno1503_overhaul.client_context.start_game') as start:
            with self.assertRaisesRegex(RuntimeError,'already open'):
                navy.launch(navy.DEFAULT)
            start.assert_not_called()

    def test_no_build_on_mismatched_runtime(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(navy, 'clone_game') as clone, \
                    patch.object(navy, '_check'), \
                    patch('anno1503_overhaul.vanilla.verify_vanilla'), \
                    patch.object(navy, 'outputs', return_value={navy.LIBRARY: b'unknown'}):
                with self.assertRaisesRegex(ValueError, 'Unreviewed Navy'):
                    navy.build(Path(root), Path(root)/'new')
                clone.assert_not_called()

    def test_build_uses_original_parent_and_recovers_only_the_new_clone(self):
        with tempfile.TemporaryDirectory() as root:
            source, stock, dest = (Path(root).resolve()/n for n in ('Ubisoft', 'stock', 'Navy'))
            source.mkdir()
            exe = source/'Anno1503.exe'
            exe.write_bytes(b'game')
            sheets = {'Languages/Nl/ToolGfx/fenster.inc': b'new', 'ToolGfx/fenster.tex': b'new'}
            for name in (*navy.IMPORTS, *sheets):
                (source/name).parent.mkdir(parents=True, exist_ok=True)
                (source/name).write_bytes(b'original')
            clone_game(source, stock)
            images = {name: b'new' for name in navy.EXPECTED}
            hashes = {name: hashlib.sha256(data).hexdigest() for name, data in images.items()}
            def recover(folder, original, baseline):
                self.assertEqual((folder, original, baseline), (dest, source, navy.BASELINE))
                for name in (*navy.IMPORTS, *sheets):
                    (folder/name).write_bytes(b'recovered')
            with patch.object(navy, '_check'), patch.object(navy, 'verify', return_value=dest), \
                    patch.object(navy.navy_atlas, 'outputs', return_value=sheets), \
                    patch.object(navy, 'STOCK_SHA256', {exe.name: navy.file_sha(exe)}), \
                    patch.object(navy, 'EXPECTED', hashes), \
                    patch.object(navy, 'outputs', return_value=images), \
                    patch('anno1503_overhaul.food_launch.verified_ubisoft_native', return_value=('vanilla', {})), \
                    patch('anno1503_overhaul.vanilla.verify_vanilla'), \
                    patch('anno1503_overhaul.vanilla.apply_vanilla_recovery', side_effect=recover) as restore:
                self.assertEqual(navy.build(stock, dest), dest)
                restore.assert_called_once()
                self.assertEqual(navy._launch_inputs(dest, source)['source_root'], source)
                with self.assertRaisesRegex(ValueError, 'does not match'):
                    navy._launch_inputs(dest, stock)
                with self.assertRaisesRegex(ValueError, 'directly'):
                    navy._source_inputs(stock)
            self.assertEqual(read_copy_marker(dest)['source_root'], str(source))
            self.assertFalse(exe.samefile(dest/exe.name))
            for name in (*navy.IMPORTS, *sheets):
                self.assertEqual((source/name).read_bytes(), b'original')
                self.assertEqual((stock/name).read_bytes(), b'original')
                self.assertEqual((dest/name).read_bytes(), b'new')
                self.assertEqual((dest/'.navy-original'/name).read_bytes(), b'recovered')

    def test_changed_installation_refused(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            host = folder/'test-file'
            host.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Unexpected Navy'):
                navy._check(folder, {'test-file': hashlib.sha256(b'after').hexdigest()})
            self.assertEqual(host.read_bytes(), b'changed')

    def test_controller(self):
        cc = fixture_compiler()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'commands.exe'
            subprocess.run([*cc, '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-fno-strict-aliasing', str(ROOT/'tests/navy_captains_fixture.c'),
                            '-o', str(path)], cwd=temp, check=True, timeout=120)
            subprocess.run([path], cwd=temp, check=True, timeout=15)

    def test_exact_native_linkage(self):
        stock = navy.DEFAULT.with_name('Grand Overhaul')
        if not all((stock/name).is_file() for name in navy.IMPORTS):
            self.skipTest('The optional stock HE reference copy is unavailable.')
        for name, names in navy.IMPORTS.items():
            raw = (stock/name).read_bytes()
            mod = navy_native.transform(name, raw)
            self.assertEqual(hashlib.sha256(mod).hexdigest(), navy.EXPECTED[name])
            with self.assertRaises(ValueError):
                navy_native.transform(name, mod)
            before, after = PE(raw), PE(mod)
            old = before.read(*before.directory(1))
            table = after.read(*after.directory(1))
            self.assertEqual(old[:-20],table[:-40])
            self.assertEqual(table[-20:],bytes(20))
            data, code = after.sections[-2:]
            self.assertEqual(data['flags'],0xc0000040)
            self.assertEqual(code['flags'],0x60000020)
            rva = code['rva']
            iat = int.from_bytes(table[-24:-20], 'little')
            for i, symbol in enumerate(names):
                if symbol == 'navy_conflict':
                    # Preserve the three nonvolatile arguments for the HE avoidance call.
                    self.assertEqual(after.read(rva,9),bytes.fromhex('4c89f9 4889fa 4989f0'))
                    rva += 9
                self.assertEqual(after.read(rva,2),b'\xff\x25')
                dst = rva+6+int.from_bytes(after.read(rva+2,4),'little',signed=True)
                self.assertEqual(dst,iat+8*i)
                entry = int.from_bytes(after.read(dst,8),'little')
                self.assertEqual(after.read(entry+2,len(symbol)+1),symbol.encode()+b'\0')
                padding = -(rva+6) % 8
                self.assertEqual(after.read(rva+6,padding),b'\xcc'*padding)
                rva += 6+padding


if __name__ == '__main__':
    unittest.main()
