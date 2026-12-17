"""Verify retail scene inputs and select a deterministic installed donor."""

from hashlib import sha1, sha256
from pathlib import Path

from . import vanilla
from .filesystem import safe_child
from .world_scene_baselines import SCENES


_BLOCK = 3 * 1024 * 1024


def matches_scene(data: bytes, fingerprint: tuple[int, str]) -> bool:
    size, digest = fingerprint
    if size < 1 or len(data) != size:
        return False
    if len(digest) == 64:
        return sha256(data).hexdigest() == digest
    # Ubisoft stores consecutive SHA-1 hashes for files exceeding 3 MiB.
    return "".join(sha1(data[start:start + _BLOCK], usedforsecurity=False).hexdigest()
                   for start in range(0, size, _BLOCK)) == digest


def read_scene(game: Path, relative: str) -> tuple[str, bytes]:
    """Validate all installed versions of a donor before selecting one.

    Subsequent transforms use only the shared game records inside the scene,
    not its translated title. Prefer the previously supported Dutch donor on
    mixed installations so existing installations keep their exact outputs.
    """
    locales = vanilla.installed_locales(game)
    if not locales:
        raise ValueError("World Settings needs a supported game language with endless-game scenes.")
    selected = None
    for locale in locales:
        name = f"Languages/{locale}/Scenes/{relative}"
        path = safe_child(game, name)
        if not path.is_file():
            raise ValueError("Missing stock endless-game scene. Verify the installed game files: " + name)
        expected = SCENES[relative][locale]
        with path.open("rb") as stream:
            data = stream.read(expected[0] + 1)
        if not matches_scene(data, expected):
            raise ValueError("The installed endless-game scene differs from the supported version: " + name)
        if selected is None or locale == "Nl":
            selected = name, data
    return selected
