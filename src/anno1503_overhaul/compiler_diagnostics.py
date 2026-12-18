"""Short compiler failure reports that survive Setup's temporary workspace."""
from pathlib import Path
import re
import uuid

from .beta_paths import application_data
from .filesystem import checked_path


_ERROR = re.compile(r'(?:^|:\s+)(?:fatal )?error:\s*', re.IGNORECASE)
_LOCATION = re.compile(r'[\w.-]+\.(?:c|h|inc|zig):\d+(?::\d+)?$', re.IGNORECASE)
_QUOTED_PATH = re.compile(r"""(['"])[^'"\r\n]*[\\/][^'"\r\n]*\1""")


def _diagnostics(output: str) -> list[str]:
    # Omit commands, echoed source, include stacks and any path prefixes
    # containing the player's profile name. Keep the error and line number.
    lines = []
    for raw in output.splitlines():
        line = re.sub(r'\x1b\[[0-9;]*m', '', raw).strip()
        error = _ERROR.search(line)
        if not error:
            continue
        location = _LOCATION.search(line[max(0, error.start() - 100):error.start()])
        reason = _QUOTED_PATH.sub('[path]', line[error.end():])
        if any(c in reason for c in '\\/@='):
            # Zig can end an unquoted local path with e.g. ": AccessDenied".
            reason = reason.rsplit(': ', 1)[-1]
            if any(c in reason for c in '\\/@='):
                continue
        if not reason or not reason.isprintable():
            continue
        detail = (location[0] + ': ' if location else '') + 'error: ' + reason[:300]
        if detail not in lines:
            lines.append(detail)
        if len(lines) == 4:
            break
    return lines


def compilation_error(label: str, output: str, returncode: int | None) -> str:
    """Keep the useful error on screen even if local storage is unavailable."""
    status = f' (exit code {returncode})' if returncode is not None else ''
    header = f'{label} compilation failed{status}.'
    details = _diagnostics(output) or ['No compiler diagnostic was available.']
    summary = '\n'.join([header, *details])
    try:
        # A fresh summary belongs outside Packages/overlays-* and contains
        # neither the full compiler stream nor files from the staged game.
        folder = checked_path(application_data() / 'Logs', exists=False)
        folder.mkdir(parents=True, exist_ok=True)
        name = f'compiler-{uuid.uuid4().hex[:12]}.log'
        with (checked_path(folder) / name).open('x', encoding='utf-8') as stream:
            stream.write(summary + '\n')
    except (OSError, ValueError, RuntimeError):
        return summary + '\nCould not save the compiler summary. Copy the details above.'
    display = Path('%LOCALAPPDATA%') / 'Anno1503GrandOverhaul' / 'Logs' / name
    return summary + f'\nCompiler summary saved to {display}'
