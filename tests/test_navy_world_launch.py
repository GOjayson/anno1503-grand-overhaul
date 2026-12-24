from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul import navy, navy_world as nw, navy_world_launch as launcher, unified_launch


class NavyLaunchTests(unittest.TestCase):
    def test_existing_process_blocks_both_modes(self):
        for run in (launcher.launch, navy.launch):
            with patch('anno1503_overhaul.processes.require_game_closed',
                       side_effect=RuntimeError('game already open')), \
                    patch('anno1503_overhaul.client_context.start_game') as start:
                with self.assertRaisesRegex(RuntimeError, 'already open'):
                    run(nw.DEFAULT)
                start.assert_not_called()

    def test_combined_copy_cannot_start_as_standalone(self):
        with patch('anno1503_overhaul.processes.require_game_closed'), \
                patch.object(navy, 'read_copy_marker', return_value={'navy_world': navy.VERSION}), \
                patch('anno1503_overhaul.client_context.start_game') as start:
            with self.assertRaisesRegex(ValueError, 'combined'):
                navy.launch(nw.DEFAULT)
            start.assert_not_called()

    def test_activation_checks_exact_host_and_menu(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work).resolve()
            for item in (nw.RUNTIME, nw.PLAN):
                path = folder / nw.PACKAGE / item
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'fixture')
            inputs = dict(source=folder, copy=folder, native_sha256=navy.EXPECTED,
                          runtime_sha256=nw.RUNTIME_SHA256)
            tx = dict(REQUIRED_NATIVE=set(), exported_rvas=Mock())
            with patch.object(unified_launch, '_transaction', return_value=tx):
                with self.assertRaisesRegex(ValueError, 'different builds'):
                    launcher.prepare_activation(dict(inputs, native_sha256={}))
                activate = launcher.prepare_activation(inputs)
            self.assertEqual(tx['REQUIRED_NATIVE'], {'navyoverhaul.dll', 'annodisplay.dll'})
            self.assertEqual(tx['managed_specification']['expanded_engine_patch_count'], 173)
            self.assertEqual(tx['DLL'], folder / nw.PACKAGE / nw.RUNTIME)
            tx['exported_rvas'].assert_called_once()
            child, probe = Mock(pid=1503), Mock()
            child.poll.return_value = None
            probe.processes.return_value = [1503, 1504]
            with self.assertRaisesRegex(RuntimeError, 'process changed'):
                activate(child, probe)
            probe.processes.return_value = [1503]
            probe.inspect.return_value = dict(pid=1503, process_creation_time=88, state='menu',
                                              menu_proof_verified=True, hwnd=7, frame_pointer=8)
            # Pure in-memory stand-in. No process access or game activation.
            tx['main'] = lambda: tx['confirm_menu'](1503, 89)
            with self.assertRaisesRegex(RuntimeError, 'menu changed'):
                activate(child, probe)
            tx['main'] = lambda: dict(hooks_installed=True, engine_patch_status=172,
                                      all_engine_instruction_bytes_verified=True,
                                      pid=1503, process_creation_time=88)
            with self.assertRaisesRegex(RuntimeError, 'incomplete'):
                activate(child, probe)
            self.assertEqual(tx['verify'](None), inputs)
