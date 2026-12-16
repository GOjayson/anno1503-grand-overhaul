"""Verify combined recipe inputs and exact restoration of overlapping files."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul import legacy_adapter
from anno1503_overhaul.install_overlays import StagedGameEdits


class OverlayTests(unittest.TestCase):
    def test_region_edit_and_addon_are_restored_as_one_transaction(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "game"
            staging = Path(temporary) / "staging"
            root.mkdir()
            staging.mkdir()
            archive = root / "Anlagen.dat"
            archive.write_bytes(b"0123456789")
            edit = legacy_adapter._transactions().Edit("Anlagen.dat", b"23", b"AB", 10, 2)
            changes = StagedGameEdits(root, staging, None, (edit,))
            self.assertEqual(changes.read("Anlagen.dat"), b"01AB456789")
            changes.apply({"Anlagen.dat": b"01AB456789culture"}, replaces={"Anlagen.dat"})
            changes.apply({"runtime/adapter.dll": b"runtime"}, creates={"runtime/adapter.dll"})

            journal = legacy_adapter.install_prepared(root, None, "vanilla", additional_edits=changes.edits())
            self.assertEqual(len(journal["edits"]), 2)
            self.assertEqual(archive.read_bytes(), b"01AB456789culture")
            self.assertEqual(legacy_adapter.restore(root), "vanilla")
            self.assertEqual(archive.read_bytes(), b"0123456789")
            self.assertFalse((root / "runtime/adapter.dll").exists())

    def test_changed_input_or_unexpected_output_cannot_enter_transaction(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "game"
            staging = Path(temporary) / "staging"
            root.mkdir()
            staging.mkdir()
            view = root / "View.dll"
            view.write_bytes(b"stock")
            changes = StagedGameEdits(root, staging, None)
            self.assertEqual(changes.read("View.dll"), b"stock")
            view.write_bytes(b"foreign")
            with self.assertRaisesRegex(legacy_adapter.AdapterError, "changed"):
                changes.apply({"View.dll": b"overlaid"}, replaces={"View.dll"})
            with self.assertRaisesRegex(legacy_adapter.AdapterError, "unexpected target"):
                changes.apply({"Anno1503.exe": b"foreign"}, replaces={"View.dll"})
            self.assertEqual(changes.edits(), ())


if __name__ == "__main__":
    unittest.main()
