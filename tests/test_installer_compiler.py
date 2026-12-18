"""Compiler workspaces and retry policy, independent of Zig and game files."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul import compiler, food_household, multiplayer_recipe


class InstallerCompilerTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name).resolve()
        self.dest = self.root / 'food_household.dll'
        self.command = ['zig.exe', 'cc', '-shared', '-o', str(self.dest), 'food_household.c']
        self.temp = self.root / 'second parent'
        self.temp.mkdir()
        patcher = patch('tempfile.gettempdir', return_value=str(self.temp))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.inherited = {k: 'unusable' for k in (
            'ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR', 'ZIG_LIB_DIR', 'ZIG_LIBC',
            'TEMP', 'TMP', 'TMPDIR')}
        patcher = patch.dict(os.environ, LOCALAPPDATA=str(self.root), **self.inherited)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_isolated_caches_and_outputs_on_retry(self):
        attempts = []

        def compile_once(args, *, env, cwd, **options):
            output = Path(args[args.index('-o') + 1])
            work = output.parent
            self.assertEqual(self.root, cwd)
            self.assertEqual(output.name, self.dest.name)
            self.assertFalse(output.exists())
            self.assertFalse(self.dest.exists())
            self.assertNotIn('ZIG_LIB_DIR', env)
            self.assertNotIn('ZIG_LIBC', env)
            self.assertEqual(env['TEMP'], env['TMPDIR'])
            self.assertEqual(env['TMP'], env['TEMP'])
            paths = {Path(env[k]) for k in ('TMP', 'ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR')}
            self.assertEqual(len(paths), 3)
            for path in paths:
                self.assertEqual(path.parent, work)
                self.assertEqual(list(path.iterdir()), [])
            attempts.append(work)
            if len(attempts) == 1:
                output.write_bytes(b'partial')
                return subprocess.CompletedProcess(args, 1, 'food_household.c:1:1: error: Unexpected\r\n')
            output.write_bytes(b'complete')
            return subprocess.CompletedProcess(args, 0, '')

        with patch.object(compiler.subprocess, 'run', side_effect=compile_once):
            result = compiler.compile_dll(self.command, cwd=self.root, label='Food display')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0].parent, self.root / 'Anno1503GrandOverhaul')
        self.assertEqual(attempts[1].parent, self.temp)
        self.assertTrue(all(not path.exists() for path in attempts))
        self.assertEqual(self.dest.read_bytes(), b'complete')
        self.assertEqual(self.command[self.command.index('-o') + 1], str(self.dest))
        for key, value in self.inherited.items():
            self.assertEqual(os.environ[key], value)

    def test_explicit_file_lock_errors_retry_only_once(self):
        for reason in ('SharingViolation', 'FileBusy'):
            failure = subprocess.CompletedProcess([], 1, f'error: {reason}\n')
            with self.subTest(reason=reason), patch.object(compiler.subprocess, 'run',
                    return_value=failure) as run:
                result = compiler.compile_dll(self.command, cwd=self.root, label='Food display')
                self.assertEqual(run.call_count, 2)
                self.assertIs(result, failure)
                self.assertFalse(self.dest.exists())

    def test_never_retry_syntax_errors_or_missing_output(self):
        for status, output in ((1, 'file.c:1:1: error: Unexpected token'), (0, ''), (1, '')):
            with self.subTest(output=output), patch.object(compiler.subprocess, 'run',
                    return_value=subprocess.CompletedProcess([], status, output)) as run:
                result = compiler.compile_dll(self.command, cwd=self.root, label='Food display')
                self.assertNotEqual(result.returncode, 0)
                run.assert_called_once()
                self.assertFalse(self.dest.exists())

    def test_timeout_and_process_errors_do_not_reveal_command_or_paths(self):
        for error in (subprocess.TimeoutExpired(['private-command'], 120),
                      PermissionError(13, 'Access denied', 'private-path')):
            with (self.subTest(error=type(error).__name__),
                  patch.object(compiler.subprocess, 'run', side_effect=error) as run,
                  self.assertRaisesRegex(RuntimeError, 'Food display compilation failed') as exc):
                compiler.compile_dll(self.command, cwd=self.root, label='Food display', timeout=120)
            run.assert_called_once()
            self.assertNotIn('private-', str(exc.exception))
            self.assertNotIn('exit code', str(exc.exception))
            self.assertIn('Compiler summary saved', str(exc.exception))

    def test_persistent_failure_is_bounded_and_food_shows_diagnostic(self):
        failure = subprocess.CompletedProcess([], 1, 'food_household.c:1:1: error: Unexpected')
        with (patch.object(food_household, '_compiler', return_value=(Path('zig.exe'), {})),
              patch.object(compiler.subprocess, 'run', return_value=failure) as run,
              self.assertRaisesRegex(food_household.FoodHouseholdError, 'Food display compilation failed') as exc):
            food_household.compile_payload('zig.exe')
        self.assertEqual(run.call_count, 2)
        self.assertIn('food_household.c:1:1: error: Unexpected', str(exc.exception))
        log, = (self.root / 'Anno1503GrandOverhaul/Logs').glob('compiler-*.log')
        self.assertIn('error: Unexpected', log.read_text())

    def test_adapter_shows_compiler_error_after_staging_disappears(self):
        result = subprocess.CompletedProcess([], 2, 'multiplayer_adapter.c:3:8: error: missing header')
        with (tempfile.TemporaryDirectory(dir=self.root) as scratch,
              patch.object(subprocess, 'CREATE_NO_WINDOW', 0, create=True),
              patch.object(multiplayer_recipe, 'compile_dll', return_value=result),
              self.assertRaisesRegex(RuntimeError, 'Multiplayer adapter compilation failed') as exc):
            multiplayer_recipe._compile_adapter(Path('zig.exe'), Path(scratch), (), None)
        self.assertFalse(Path(scratch).exists())
        self.assertIn('missing header', str(exc.exception))
        log, = (self.root / 'Anno1503GrandOverhaul/Logs').glob('compiler-*.log')
        self.assertIn('multiplayer_adapter.c:3:8', log.read_text())
