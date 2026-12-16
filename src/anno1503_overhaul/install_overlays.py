"""Compose reviewed file overlays into a single restorable game transaction."""

from hashlib import sha256
from pathlib import Path

from . import legacy_adapter
from .filesystem import checked_path, file_sha, safe_child


class StagedGameEdits:
    """Expose the effective game data while retaining the original preimages."""

    def __init__(self, root: Path, staging: Path, prepared: dict | None, additional_edits=()):
        self.root = checked_path(root)
        self.staging = checked_path(staging)
        if (not self.staging.is_dir() or any(self.staging.iterdir())
                or self.staging == self.root
                or self.staging.is_relative_to(self.root)
                or self.root.is_relative_to(self.staging)):
            raise legacy_adapter.AdapterError('Composition requires an empty workspace outside the game copy.')
        self.transaction = legacy_adapter._transactions()
        self._edits = {}
        self._inputs = {}
        for edit in [*(legacy_adapter._validated_edits(self.root, prepared) if prepared else ()),
                     *additional_edits]:
            key = edit.name.casefold()
            if key in self._edits:
                raise legacy_adapter.AdapterError('Selected features modify the same game file: ' + edit.name)
            self._edits[key] = edit

    def _original(self, name: str) -> bytes | None:
        path = safe_child(self.root, name)
        return path.read_bytes() if path.exists() else None

    def _complete(self, edit, original: bytes | None) -> bytes:
        if edit.offset is None:
            if original != edit.before:
                raise legacy_adapter.AdapterError('Game file changed before composing overlays: ' + edit.name)
            return edit.after
        start = edit.offset
        end = start + len(edit.before)
        if original is None or len(original) != edit.file_size or original[start:end] != edit.before:
            raise legacy_adapter.AdapterError('Game archive changed before composing overlays: ' + edit.name)
        return original[:start] + edit.after + original[end:]

    def path(self, name: str) -> Path:
        """Give a builder a local path to the exact staged bytes for this input."""
        self.transaction._name(name)
        edit = self._edits.get(name.casefold())
        if edit is None:
            target = safe_child(self.root, name, exists=True)
            digest = file_sha(target)
        else:
            if name != edit.name:
                raise legacy_adapter.AdapterError('Conflicting spelling of a selected game file: ' + name)
            target = safe_child(self.staging, name)
            value = self._complete(edit, self._original(name))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(value)
            digest = sha256(value).hexdigest()
        if self._inputs.setdefault(name, digest) != digest:
            raise legacy_adapter.AdapterError('An overlay input changed during preparation: ' + name)
        return target

    def read(self, name: str) -> bytes:
        data = self.path(name).read_bytes()
        if sha256(data).hexdigest() != self._inputs[name]:
            raise legacy_adapter.AdapterError('An overlay input changed during preparation: ' + name)
        return data

    def apply(self, outputs: dict[str, bytes], *, replaces=(), creates=()) -> None:
        """Apply a reviewed layer with explicit inventory of its permitted targets."""
        allowed_existing, allowed_new = set(replaces), set(creates)
        names = set(outputs)
        if (len({name.casefold() for name in names}) != len(names)
                or allowed_existing & allowed_new or names != allowed_existing | allowed_new):
            raise legacy_adapter.AdapterError('The overlay has an unexpected target inventory.')
        staged = {}
        for name, after in outputs.items():
            self.transaction._name(name)
            if not isinstance(after, bytes) or not after:
                raise legacy_adapter.AdapterError('Invalid prepared overlay payload: ' + name)
            key = name.casefold()
            preceding = self._edits.get(key)
            original = self._original(name)
            if preceding is not None and preceding.name != name:
                raise legacy_adapter.AdapterError('Conflicting spelling of a selected game file: ' + name)
            effective = original if preceding is None else self._complete(preceding, original)
            if name in allowed_new:
                if effective is not None:
                    raise legacy_adapter.AdapterError('An introduced overlay file already exists: ' + name)
            elif effective is None or sha256(effective).hexdigest() != self._inputs.get(name):
                raise legacy_adapter.AdapterError('An overlay input is missing, unchecked or changed: ' + name)
            staged[key] = self.transaction.Edit(name, original, after,
                                                None if original is None else len(original))
        self._edits.update(staged)
        self._inputs.clear()

    def edits(self) -> tuple:
        """Return one journal edit per target, including composed archives."""
        return tuple(self._edits.values())
