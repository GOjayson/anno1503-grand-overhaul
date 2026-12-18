"""Isolate the bundled Zig compiler from other builds and the user's caches."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import tempfile

from .beta_paths import application_data
from .compiler_diagnostics import compilation_error
from .filesystem import checked_path


_RETRYABLE = re.compile(r'(?m)(?:^|: )error: (?:Unexpected|SharingViolation|FileBusy)\s*$')


def _environment(work: Path) -> dict[str, str]:
    # Keep compiler objects, manifests and temporary files on one volume.
    # Ignore overrides intended for a separately installed Zig toolchain.
    env = os.environ.copy()
    for key in ('ZIG_LIB_DIR', 'ZIG_LIBC'):
        env.pop(key, None)
    for key, name in (('ZIG_GLOBAL_CACHE_DIR', 'g'), ('ZIG_LOCAL_CACHE_DIR', 'l'), ('TEMP', 't')):
        directory = work / name
        directory.mkdir()
        env[key] = str(directory)
    env['TMP'] = env['TMPDIR'] = env['TEMP']
    return env


def compile_dll(command: list[str], *, cwd: Path, label: str, timeout=None, creationflags=0):
    """Run one reviewed cc command, retrying a temporary object failure once.

    Only the compiler runs again. Callers still check the original sources,
    exports and reviewed binary fingerprints before applying any game edits.
    """
    try:
        return _run(command, cwd, timeout, creationflags)
    except subprocess.TimeoutExpired:
        reason = f'Compiler timed out after {timeout} seconds.'
    except OSError as exc:
        # File and process exceptions can include the complete command and
        # personal paths. Keep only the error type and system error number.
        number = getattr(exc, 'winerror', None) or exc.errno
        reason = type(exc).__name__ + (f' (system error {number})' if number else '')
    raise RuntimeError(compilation_error(label, 'error: ' + reason, None)) from None


def _run(command, cwd, timeout, creationflags):
    index = command.index('-o') + 1
    destination = Path(command[index])
    for attempt in range(2):
        if attempt:
            parent = checked_path(Path(tempfile.gettempdir()))
        else:
            parent = application_data()
            parent.mkdir(parents=True, exist_ok=True)
        # A scanner may still hold a temporary object open during cleanup.
        # Never share a cache or accept a partial DLL from another attempt.
        with tempfile.TemporaryDirectory(prefix='cc-', dir=parent, ignore_cleanup_errors=True) as tmp:
            work = checked_path(Path(tmp))
            output = work / destination.name
            args = command.copy()
            args[index] = str(output)
            result = subprocess.run(
                args, cwd=cwd, env=_environment(work), stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, encoding='utf-8', errors='replace',
                timeout=timeout, creationflags=creationflags,
            )
            if result.returncode:
                if not attempt and _RETRYABLE.search(result.stdout):
                    continue
                return result
            if not output.is_file():
                return subprocess.CompletedProcess(args, 1, 'error: Compiler produced no output DLL.')
            data = checked_path(output).read_bytes()
            with destination.open('xb') as stream:
                stream.write(data)
            return result
