"""Filesystem recovery checks; no Anno installation or process is touched."""
from contextlib import ExitStack
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anno1503_overhaul import vanilla

RETAIL_UI_HASHES = vanilla.VANILLA_UI_HASHES


def sha(data):
    return hashlib.sha256(data).hexdigest()


class VanillaRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.source = self.folder / "source"
        self.source.mkdir()
        self.package = self.folder / "food"
        self.package.mkdir()
        self.original = {
            "Anno1503.exe": b"inspected executable",
            "Example.dll": b"original native image",
            "Data/example.dat": b"original data",
            "Anlagen.dat": b"HEAD-original-region-TAIL",
            "ToolGfx/fenster.inc": b"original index",
            "ToolGfx/fenster.tex": b"original texture",
        }
        self.modified = dict(self.original)
        self.modified.update({
            "Example.dll": b"changed native image",
            "Data/example.dat": b"changed data",
            "Anlagen.dat": b"HEAD-modified-region-TAIL",
            "ToolGfx/fenster.inc": b"changed index",
            "ToolGfx/fenster.tex": b"changed texture",
        })
        for name, data in self.modified.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        archive = self.original["Anlagen.dat"]
        self.offset, self.region_size = 5, 15
        self.region = archive[self.offset:self.offset + self.region_size]
        self.spec = dict(
            exe_sha256=sha(self.original["Anno1503.exe"]),
            native_modules=[dict(name="Example.dll", sources={"vanilla": sha(self.original["Example.dll"])})],
            files={"Data/example.dat": dict(sources={"vanilla": sha(self.original["Data/example.dat"])})},
            archives=[dict(name="Anlagen.dat", sources={"vanilla": sha(self.region)},
                           region_offset=self.offset, region_size=self.region_size,
                           source_size=len(archive))],
        )
        raw = json.dumps(self.spec).encode()
        (self.package / "food_patch.json").write_bytes(raw)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(vanilla, "FOOD_SPEC_SHA256", sha(raw)))
        self.stack.enter_context(patch.object(vanilla, "VANILLA_ARCHIVE_HASHES", {"Anlagen.dat": sha(archive)}))
        self.stack.enter_context(patch.object(vanilla, "VANILLA_UI_HASHES", {
            name: sha(data) for name, data in self.original.items() if name.startswith("ToolGfx/")
        }))
        backup = self.source / "FishMod_Backup_0_1"
        entries = []
        for name, data in self.original.items():
            if name == "Anno1503.exe":
                continue
            path = backup / "files" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            offset = self.offset if name == "Anlagen.dat" else None
            path.write_bytes(self.region if offset is not None else data)
            entries.append(dict(name=name, original_sha256=sha(data), region_offset=offset))
        (backup / "backup-manifest.json").write_text(json.dumps(dict(files=entries)))
        self.target = self.folder / "copy"
        shutil.copytree(self.source, self.target)
        (self.target / vanilla.MARKER).write_text(json.dumps(dict(
            schema=1, managed_copy=True, phase="copied",
            source_root=str(self.source), copy_root=str(self.target)
        )))

    def snapshots(self, root):
        return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}

    def test_recovery_uses_verified_originals_and_leaves_source_and_journals_unchanged(self):
        original_source = self.snapshots(self.source)
        plan = vanilla.plan_vanilla_recovery(self.source, self.package)
        self.assertEqual(len(plan), 5)
        result = vanilla.apply_vanilla_recovery(self.target, self.source, self.package, lambda _: None)
        self.assertEqual(result["state"], "vanilla")
        self.assertEqual(set(result["recovered_files"]), set(self.original) - {"Anno1503.exe"})
        for name, data in self.original.items():
            self.assertEqual((self.target / name).read_bytes(), data)
        self.assertEqual(self.snapshots(self.source), original_source)

    def test_localized_bug_fixes_recovers_shared_files_and_preserves_locale_assets(self):
        preserved = {
            "Texte.dat": b"source root translations",
            "Languages/Texte.dat": b"source fallback translations",
            "Languages/Fra/Texte.dat": b"source alternate translations",
            "Languages/Fra/ToolGfx/fenster.inc": b"alternate UI index",
            "Languages/Fra/ToolGfx/fenster.tex": b"alternate UI texture",
            "ToolGfx/fenster.inc": self.modified["ToolGfx/fenster.inc"],
            "ToolGfx/fenster.tex": self.modified["ToolGfx/fenster.tex"],
        }
        for root in (self.source, self.target):
            for name, data in preserved.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        for name in ("Texte.dat", "Languages/Texte.dat", "Languages/Nl/Texte.dat"):
            self.spec["files"][name] = dict(sources={"vanilla": sha(b"pinned Dutch-profile text")})
        raw = json.dumps(self.spec).encode()
        (self.package / "food_patch.json").write_bytes(raw)
        self.stack.enter_context(patch.object(vanilla, "FOOD_SPEC_SHA256", sha(raw)))

        source_before = self.snapshots(self.source)
        with self.assertRaisesRegex(vanilla.VanillaError, "No reviewed stock fingerprint for UI file"):
            vanilla.plan_vanilla_recovery(self.source, self.package)
        plan = vanilla.plan_vanilla_recovery(self.source, self.package, localized_bug_fixes=True)
        self.assertEqual({entry.name for entry in plan}, {"Example.dll", "Data/example.dat", "Anlagen.dat"})
        result = vanilla.apply_vanilla_recovery(self.target, self.source, self.package, lambda _: None,
                                               localized_bug_fixes=True)
        self.assertEqual(set(result["recovered_files"]), {entry.name for entry in plan})
        self.assertEqual(set(result["files"]), {"Anno1503.exe", "Example.dll", "Data/example.dat", "Anlagen.dat"})
        for name, data in preserved.items():
            self.assertEqual((self.target / name).read_bytes(), data)
        self.assertFalse((self.target / "Languages/Nl/Texte.dat").exists())
        self.assertEqual(self.snapshots(self.source), source_before)

    def test_localized_bug_fixes_keeps_exact_shared_fingerprints(self):
        vanilla.apply_vanilla_recovery(self.target, self.source, self.package, lambda _: None,
                                      localized_bug_fixes=True)
        for name in ("Anno1503.exe", "Example.dll", "Data/example.dat", "Anlagen.dat"):
            with self.subTest(name=name):
                path = self.target / name
                path.write_bytes(b"changed outside the journal")
                with self.assertRaises(vanilla.VanillaError):
                    vanilla.verify_vanilla(self.target, self.package, localized_bug_fixes=True)
                path.write_bytes(self.original[name])

    def test_strict_recovery_accepts_every_nonempty_retail_language_set(self):
        labels = {code: b"original " + code.encode() for code in vanilla.LOCALES}
        self.spec["files"]["Languages/Nl/Texte.dat"] = dict(sources={"vanilla": sha(labels["Nl"])})
        raw = json.dumps(self.spec).encode()
        (self.package / "food_patch.json").write_bytes(raw)
        ui_pins = {}
        for code in labels:
            for suffix in ("inc", "tex"):
                name = f"Languages/{code}/ToolGfx/fenster.{suffix}"
                ui_pins[name] = sha(self.original["ToolGfx/fenster." + suffix])
        self.stack.enter_context(patch.dict(vanilla.VANILLA_UI_HASHES, ui_pins))
        self.stack.enter_context(patch.object(vanilla, "FOOD_SPEC_SHA256", sha(raw)))
        self.stack.enter_context(patch.dict(vanilla.TEXT_BASELINES, {
            code: (len(data), hashlib.sha1(data).hexdigest()) for code, data in labels.items()}))
        for length in range(1, len(labels) + 1):
            for codes in itertools.combinations(labels, length):
                with self.subTest(codes=codes):
                    for code in reversed(codes):
                        folder = self.source / "Languages" / code
                        (folder / "ToolGfx").mkdir(parents=True)
                        (folder / "Texte.dat").write_bytes(labels[code])
                        for suffix in ("inc", "tex"):
                            name = "ToolGfx/fenster." + suffix
                            (folder / name).write_bytes(self.original[name])
                    self.assertEqual(vanilla.installed_locales(self.source), codes)
                    plan = vanilla.plan_vanilla_recovery(self.source, self.package)
                    self.assertEqual({e.name for e in plan}, set(self.original) - {"Anno1503.exe"})
                    if length < len(labels):
                        shutil.rmtree(self.source / "Languages")
        # A combined Culture installation verifies the originals in the
        # journal, even while the translated text is active in the copy.
        shutil.copytree(self.source / "Languages", self.target / "Languages")
        vanilla.apply_vanilla_recovery(self.target, self.source, self.package, lambda _: None)
        name = "Languages/Eng/Texte.dat"
        (self.target / name).write_bytes(b"edited")
        with self.assertRaisesRegex(vanilla.VanillaError, name):
            vanilla.verify_vanilla(self.target, self.package)
        files = vanilla.verify_vanilla(self.target, self.package, original_files={name: self.source / name})
        self.assertEqual(files["files"][name], sha(labels["Eng"]))
        (self.source / name).write_bytes(labels["Fra"])
        with self.assertRaisesRegex(vanilla.VanillaError, name):
            vanilla.plan_vanilla_recovery(self.source, self.package)
        (self.source / name).write_bytes(labels["Eng"])
        bad = "Languages/Spa/ToolGfx/fenster.inc"
        (self.source / bad).write_bytes(b"changed")
        with self.assertRaisesRegex(vanilla.VanillaError, bad):
            vanilla.plan_vanilla_recovery(self.source, self.package)
        (self.source / bad).unlink()
        with self.assertRaisesRegex(vanilla.VanillaError, bad):
            vanilla.plan_vanilla_recovery(self.source, self.package)

    def test_retail_ui_pairs_are_separately_pinned_and_unknown_files_fail(self):
        self.assertEqual(vanilla.LOCALES, ("Eng", "Fra", "Ger", "Ita", "Nl", "Spa"))
        with patch.object(vanilla, "VANILLA_UI_HASHES", RETAIL_UI_HASHES):
            for code in (*vanilla.LOCALES, "Unknown"):
                directory = self.source / "Languages" / code / "ToolGfx"
                directory.mkdir(parents=True)
                for suffix in ("inc", "tex"):
                    (directory / ("fenster." + suffix)).touch()
                if code == "Unknown":
                    with self.assertRaisesRegex(vanilla.VanillaError, "Languages/Unknown/ToolGfx/fenster.inc"):
                        vanilla._ui_items(self.source)
                    continue
                items = {name: digest for name, digest, *_ in vanilla._ui_items(self.source)}
                for suffix in ("inc", "tex"):
                    self.assertEqual(items[f"Languages/{code}/ToolGfx/fenster.{suffix}"],
                                     RETAIL_UI_HASHES[f"Languages/Nl/ToolGfx/fenster.{suffix}"])

    def test_wrong_whole_archive_hash_is_detected_before_any_file_publication(self):
        for root in (self.source, self.target):
            path = root / "Anlagen.dat"
            path.write_bytes(b"BAD!" + path.read_bytes()[4:])
        before = self.snapshots(self.target)
        with self.assertRaisesRegex(vanilla.VanillaError, "whole-file"):
            vanilla.apply_vanilla_recovery(self.target, self.source, self.package, lambda _: None)
        self.assertEqual(self.snapshots(self.target), before)

    def test_corrupt_original_backup_is_refused_before_target_changes(self):
        (self.source / "FishMod_Backup_0_1/files/Example.dll").write_bytes(b"corrupt")
        before = self.snapshots(self.target)
        with self.assertRaisesRegex(vanilla.VanillaError, "unavailable"):
            vanilla.apply_vanilla_recovery(self.target, self.source, self.package, lambda _: None)
        self.assertEqual(self.snapshots(self.target), before)

    def test_source_is_never_a_valid_recovery_target(self):
        with self.assertRaisesRegex(vanilla.VanillaError, "independent"):
            vanilla.apply_vanilla_recovery(self.source, self.source, self.package)

    def test_mismatched_marker_refuses_all_writes(self):
        (self.target / vanilla.MARKER).write_text(json.dumps(dict(
            schema=1, managed_copy=True, phase="copied",
            source_root=str(self.folder / "other"), copy_root=str(self.target))))
        before = self.snapshots(self.target)
        with self.assertRaisesRegex(vanilla.VanillaError, "marker"):
            vanilla.apply_vanilla_recovery(self.target, self.source, self.package)
        self.assertEqual(self.snapshots(self.target), before)

    def test_hard_linked_target_is_refused(self):
        path = self.target / "Example.dll"
        path.unlink()
        os.link(self.source / "Example.dll", path)
        with self.assertRaisesRegex(vanilla.VanillaError, "shares"):
            vanilla.apply_vanilla_recovery(self.target, self.source, self.package)

    def test_only_a_new_managed_copy_is_a_valid_recovery_target(self):
        path = self.target / vanilla.MARKER
        original = json.loads(path.read_bytes())
        before = self.snapshots(self.target)
        for changes in ({"managed_copy": False}, {"phase": "installed"}, {"schema": True}):
            with self.subTest(changes=changes):
                path.write_text(json.dumps({**original, **changes}))
                with self.assertRaisesRegex(vanilla.VanillaError, "marker"):
                    vanilla.apply_vanilla_recovery(self.target, self.source, self.package)
                self.assertEqual((self.target / "Example.dll").read_bytes(), self.modified["Example.dll"])
        path.write_text(json.dumps(original))
        self.assertEqual(self.snapshots(self.target), before)

    def test_untrusted_specification_is_refused(self):
        (self.package / "food_patch.json").write_text("{}")
        with self.assertRaisesRegex(vanilla.VanillaError, "specification"):
            vanilla.plan_vanilla_recovery(self.source, self.package)

    def test_path_traversal_in_backup_journal_is_refused(self):
        journal = self.source / "FishMod_Backup_0_1/backup-manifest.json"
        journal.write_text(json.dumps(dict(files=[dict(
            name="../outside", original_sha256=sha(b"outside"), region_offset=None)])))
        with self.assertRaisesRegex(vanilla.VanillaError, "Unsafe"):
            vanilla.plan_vanilla_recovery(self.source, self.package)

    def test_duplicate_keys_in_backup_journal_are_refused(self):
        journal = self.source / "FishMod_Backup_0_1/backup-manifest.json"
        journal.write_text('{"files": [], "files": []}')
        with self.assertRaisesRegex(vanilla.VanillaError, "Duplicate"):
            vanilla.plan_vanilla_recovery(self.source, self.package)

    def test_already_stock_source_needs_no_backup(self):
        for name, data in self.original.items():
            (self.source / name).write_bytes(data)
        shutil.rmtree(self.source / "FishMod_Backup_0_1")
        self.assertEqual(vanilla.plan_vanilla_recovery(self.source, self.package), [])
        self.assertEqual(vanilla.verify_vanilla(self.source, self.package)["state"], "vanilla")


if __name__ == "__main__":
    unittest.main()
