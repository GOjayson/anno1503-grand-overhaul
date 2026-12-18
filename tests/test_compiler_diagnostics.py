"""Compiler errors must outlive the installer workspace without exposing it."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul.compiler_diagnostics import compilation_error


class CompilerDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        local = Path(area.name).resolve()
        env = patch.dict(os.environ, LOCALAPPDATA=str(local))
        env.start()
        self.addCleanup(env.stop)
        self.app = local / 'Anno1503GrandOverhaul'
        self.logs = self.app / 'Logs'

    def test_summary_survives_overlay_cleanup_without_preserving_paths_or_source(self):
        packages = self.app / 'Packages'
        packages.mkdir(parents=True)
        with tempfile.TemporaryDirectory(prefix='overlays-', dir=packages) as overlay:
            source = Path(overlay) / 'multiplayer/world-compiler/WorldSettings.c'
            source.parent.mkdir(parents=True)
            source.write_text('fixture source')
            message = compilation_error('World options',
                f'{source}:1:1: error: Unexpected\nfixture source\n^\n', 1)
        self.assertIn('World options compilation failed (exit code 1)', message)
        self.assertIn('WorldSettings.c:1:1: error: Unexpected', message)
        self.assertNotIn(str(packages), message)
        self.assertNotIn('fixture source', message)
        self.assertFalse(Path(overlay).exists())
        log, = self.logs.iterdir()
        self.assertIn(str(log.relative_to(self.app.parent)), message)
        self.assertEqual(log.read_text().strip(), message.split('\nCompiler summary')[0])

    def test_redact_windows_paths_commands_and_environment_in_diagnostics(self):
        private = r'D:\private name\AppData\Temp\test'
        output = (
            f'{private}\\zig.exe cc ...\n'
            f'{private}\\food_household.c:1:1: \x1b[31merror:\x1b[0m Unexpected\n'
            f"error: failed to open '{private}': AccessDenied\n"
            f'error: cache failure: {private}: DiskQuota\n'
            'error: SECRET_SETTING=hidden\n'
        )
        message = compilation_error('Food display', output, 1)
        self.assertIn('food_household.c:1:1: error: Unexpected', message)
        self.assertIn('AccessDenied', message)
        self.assertIn('DiskQuota', message)
        self.assertNotIn('hidden', message)
        self.assertNotIn('private name', message)
        self.assertNotIn('zig.exe', message)

    def test_unavailable_log_directory_preserves_inline_error(self):
        self.app.mkdir()
        self.logs.write_text('keep')
        message = compilation_error('Multiplayer adapter', 'error: AccessDenied', 4)
        self.assertIn('error: AccessDenied', message)
        self.assertIn('Could not save', message)
        self.assertNotIn('saved to', message)
        self.assertEqual(self.logs.read_text(), 'keep')

    def test_large_repeated_diagnostics_are_bounded_and_do_not_replace_previous_log(self):
        output = 'error: repeated\n' * 40 + ''.join(f'error: {i} {"x"*500}\n' for i in range(10))
        message = compilation_error('Food display', output, 1)
        self.assertEqual(message.count('repeated'), 1)
        self.assertEqual(message.count('error:'), 4)
        self.assertLess(len(message), 2048)
        previous, = self.logs.iterdir()
        original = previous.read_bytes()
        second = compilation_error('World options', '', 3)
        self.assertIn('exit code 3', second)
        self.assertEqual(previous.read_bytes(), original)
        self.assertEqual(len(list(self.logs.iterdir())), 2)
