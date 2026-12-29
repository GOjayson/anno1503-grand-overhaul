"""Complete quay plans on quickload in one opt-in single-player profile."""

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Thread

from ..filesystem import safe_child
from ..world_island_catalogue import _chunks
from ..world_island_rotation import definition_dimensions
from .foundation import _fields, _one, _sites, complete_survey
from .quay_pipe import validate_profile


ORIGINAL = b"00000000"
LIMIT = 64 * 1024**2


def _show_failure(reason):
    """Report a refused construction even if the launcher console is hidden."""
    import ctypes

    text = (f"{reason}\n\nThe game will load your original quicksave. No new payment was taken. "
            "After correcting the site, save with F10 and reload with F9.")
    ctypes.windll.user32.MessageBoxW(None, text, "Venetian quay unchanged",
                                   0x30 | 0x40000)  # warning, topmost


def _profile_directory(profile):
    """Use the same Documents folder as the game, including redirection."""
    import ctypes

    validate_profile(profile)
    folder = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, folder) != 0:
        raise OSError("Unable to locate the game's Documents folder.")
    root = safe_child(Path(folder.value), "Anno 1503 History Edition/SaveGame", exists=True)
    path = safe_child(root, profile, exists=True)
    if not path.is_dir():
        raise ValueError("Create the test player in Anno before choosing it for quay construction.")
    return path


def _read(path):
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("The save exceeds the survey size limit.")
    return raw


def _publish(target, payload):
    """Only make a complete new save visible. Never replace a file."""
    if target.exists():
        if _read(target) != payload:
            raise ValueError("A different save occupies the quay slot. Save again to choose a new slot.")
        return
    stream = NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "nt":
            os.rename(temp, target)  # Windows refuses an existing destination
        else:
            os.link(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def _player(rows, directory):
    # A second SPIELER per seat holds no profile. Bind the name to
    # the same seat-zero record as the human alias.
    primary = [list(_fields(body, 8)) for key, body in rows
               if key == b"SPIELER" and body[:8] == bytes(8)]
    player = _one((item for fields in primary if (b"ALIAS", b"HUMAN\0") in fields
                   for item in fields), b"PROFIL")
    if player.lower() != directory.name.lower().encode("ascii") + b"\0":
        raise ValueError("The quicksave belongs to a different player.")


@dataclass(frozen=True)
class QuaySession:
    directory: Path
    dimensions: dict
    food_overhaul: bool
    history: object | None = None

    @classmethod
    def prepare(cls, profile, copy, inputs):
        if not inputs.venetian_water:
            raise ValueError("Quickload construction requires a Venetian water test copy.")
        directory = _profile_directory(profile)
        archive = safe_child(copy, "Anlagen.addon", exists=True)
        return cls(directory, definition_dimensions(archive), inputs.profile == "on")

    def finish(self):
        """The verified View caller holds a read lock on this exact quicksave."""
        source = safe_child(self.directory, "Lastgame.sav", exists=True)
        before = _read(source)
        if not before.startswith(b"ANNOADDON1\0\0"):
            return ORIGINAL
        rows = list(_chunks(before, 16, len(before)))
        if _one(rows, b"ALIASNAME").split(b"\0", 1)[0].lower() != b"lastgame":
            return ORIGINAL
        count = len(_sites(rows))
        result = self.history.confirm(before) if self.history is not None else None
        if not count and result is None:
            return ORIGINAL
        _player(rows, self.directory)
        if result is not None and (count or self.food_overhaul):
            return ORIGINAL
        # Match the length of LastGame so no additional path space is needed.
        # The number is just a name. Reuse requires byte-for-byte equality.
        identity = before if result is None else result
        number = int.from_bytes(sha256(identity).digest()[:8], "little") % 10_000_000
        stem = f"Q{number:07d}"
        if result is None:
            result, _ = complete_survey(
                before, food_overhaul=self.food_overhaul, dimensions=self.dimensions,
                title=f"Venice {number:07d}", mooring=count == 1, district=count > 1,
            )
        if len(result) > LIMIT or _read(source) != before:
            raise ValueError("The quicksave changed or the new save is too large.")
        target = safe_child(self.directory, stem + ".sav")
        _publish(target, result)
        return stem.encode("ascii")

    def serve(self, process, progress, *, live=False):
        from .quay_pipe import serve

        notice = None

        def respond():
            nonlocal notice
            try:
                stem = self.finish()
            except (OSError, ValueError, RuntimeError) as error:
                progress(f"Using the original quicksave. {error}")
                # The game is waiting for eight bytes. Never block its
                # response on a dialog or stack up repeated alerts.
                if notice is None or not notice.is_alive():
                    notice = Thread(target=_show_failure, args=(str(error),), daemon=True)
                    notice.start()
                return ORIGINAL
            if stem != ORIGINAL:
                progress(f"Quay complete. Loading Venice {stem[1:].decode('ascii')}.")
            return stem

        from .quay import TRIM
        if self.history is not None and TRIM in self.dimensions:
            progress("Live quay removal ready. Mark two corners on empty paving. No refund.")
        elif self.history is not None:
            progress("Quicksave before your first quay. For removal, hold 1x2 over the empty deck, F10, wait for the tile count, then F9.")
        elif live:
            progress(f"Place a quay plan as {self.directory.name}. Use F10 then F9 only for pending 4x4 plans.")
        else:
            progress(f"Quay construction enabled for {self.directory.name}. Use F10 then F9 in-game.")
        serve(process, self.directory.name, respond, progress)
