"""Run the shipping Navy exploration and signal code against native-shaped doubles."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from navy_fixture import fixture_compiler

ROOT = Path(__file__).resolve().parents[1]


class WatchFixture(unittest.TestCase):
    def test_sight_charts_surveys_signals_and_founding(self):
        compiler = fixture_compiler()
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "watch.exe"
            subprocess.run([*compiler, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fno-strict-aliasing", ROOT / "tests/navy_watch_fixture.c",
                            "-o", exe], cwd=work, check=True, timeout=120)
            subprocess.run([exe], cwd=work, check=True, timeout=30)
