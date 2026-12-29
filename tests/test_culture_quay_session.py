"""Quicksave to mooring or district, with no installed game dependency."""

from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation, quay_session
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.world_island_catalogue import _chunks
import test_culture_district as district
import test_culture_foundation as lab
from test_culture_mooring import SIZES


def quicksave(data, profile=b"harbour"):
    fields = bytearray()
    for key, body in _chunks(data, 16, len(data)):
        if key == b"ALIASNAME":
            body = b"Lastgame".ljust(128, b"\0")
        if key == b"SPIELER":
            body = body.replace(lab.field(b"ALIAS", b"HUMAN"), lab.field(b"ALIAS", b"HUMAN\0"))
            body += lab.field(b"PROFIL", profile + b"\0")
        fields.extend(_chunk(key, body))
    # Real saves also have secondary records for the same seats.
    return _chunk(b"ANNOADDON1", bytes(fields) + lab.player(0, b""))


class QuaySessionTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / "Harbour"
        self.root.mkdir()
        self.source = self.root / "Lastgame.sav"
        self.profiles = patch.dict(foundation.GOODS,
                                   {f: sha256(v).hexdigest() for f, v in lab.WARES.items()})
        self.profiles.start()
        self.addCleanup(self.profiles.stop)

    def test_exact_native_result_both_profiles_and_repeat_load(self):
        for food in (False, True):
            session = quay_session.QuaySession(self.root, SIZES, food)
            for multiple in (False, True):
                src = quicksave((district.save if multiple else lab.save)(food=food))
                self.source.write_bytes(src)
                stem = session.finish().decode("ascii")
                self.assertRegex(stem, r"^Q[0-9]{7}$")
                result, _ = foundation.complete_survey(
                    src, dimensions=SIZES, food_overhaul=food, title="Venice " + stem[1:],
                    district=multiple, mooring=not multiple)
                target = self.root / (stem + ".sav")
                self.assertEqual(target.read_bytes(), result)
                self.assertEqual(session.finish(), stem.encode("ascii"))
                self.assertEqual(self.source.read_bytes(), src)
        self.assertEqual(len(list(self.root.iterdir())), 5)

    def test_ordinary_load_and_unsafe_site_do_not_create_files(self):
        session = quay_session.QuaySession(self.root, SIZES, False)
        for src in (lab.save(), quicksave(lab.save(marker=b"")), b"classic save"):
            self.source.write_bytes(src)
            self.assertEqual(session.finish(), quay_session.ORIGINAL)
        for src in (quicksave(lab.save(), b"other"), quicksave(lab.save(food=True)),
                    quicksave(lab.save(research=())), quicksave(lab.save(boat=(210, 90))),
                    quicksave(district.save(sites=((10, 10), (15, 10))))):
            self.source.write_bytes(src)
            with self.assertRaises(ValueError):
                session.finish()
            self.assertEqual(self.source.read_bytes(), src)
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_source_change_and_conflicting_destination(self):
        src = quicksave(lab.save())
        self.source.write_bytes(src)
        session = quay_session.QuaySession(self.root, SIZES, False)
        with patch.object(quay_session, "_read", side_effect=[src, b"changed"]), self.assertRaises(ValueError):
            session.finish()
        self.assertEqual(list(self.root.iterdir()), [self.source])
        target = self.root / (session.finish().decode("ascii") + ".sav")
        target.write_bytes(b"other game")
        with self.assertRaises(ValueError):
            session.finish()
        self.assertEqual(target.read_bytes(), b"other game")
        self.assertEqual(self.source.read_bytes(), src)

    def test_refusal_explains_the_boundary_without_blocking_quickload(self):
        source = quicksave(district.save(sites=((10, 32), (14, 32))))
        self.source.write_bytes(source)
        session = quay_session.QuaySession(self.root, SIZES, False)
        messages = []

        def request(process, profile, respond, progress):
            self.assertEqual(profile, self.root.name)
            self.assertEqual(respond(), quay_session.ORIGINAL)
            self.assertEqual(respond(), quay_session.ORIGINAL)

        with patch("anno1503_overhaul.culture_buildings.quay_pipe.serve", request), \
                patch.object(quay_session, "Thread") as thread:
            session.serve(object(), messages.append)
            thread.assert_called_once()
            self.assertIn("terrain boundary", thread.call_args.kwargs["args"][0])
            self.assertTrue(thread.call_args.kwargs["daemon"])
            thread.return_value.start.assert_called_once()
        self.assertEqual(self.source.read_bytes(), source)
        self.assertEqual(list(self.root.iterdir()), [self.source])
