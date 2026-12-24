"""Compiler for portable, synthetic Navy fixtures. Never builds a game module."""
import os
from pathlib import Path
import shutil
import sys
import unittest


def fixture_compiler():
    if sys.maxsize <= 2**32:
        raise unittest.SkipTest("The Navy fixtures require a 64-bit host.")
    zig = Path(__file__).resolve().parents[1] / ".local/toolchain/ziglang/zig.exe"
    if os.name == "nt" and zig.is_file():
        return [str(zig), "cc"]
    compiler = shutil.which(os.environ.get("CC", "cc"))
    if not compiler:
        raise unittest.SkipTest("A C11 compiler is required for the Navy fixtures.")
    # Windows CI uses clang with the Microsoft CRT. Keep the same standard
    # C library calls as the MinGW build in the simulated game code.
    return [compiler, "-D_CRT_SECURE_NO_WARNINGS"] if os.name == "nt" else [compiler]
