#!/usr/bin/env python3
"""Compiles every Python file in git, so that syntax newer than the Python
running it is found also where no test imports it, then runs the launcher's
unit tests: every test_*.py file in git, except the fsui widget tests, which
need a running QApplication. The tests workflow (.github/workflows/tests.yml)
runs it on the oldest Python the launcher supports and on the one the dists
bundle. Run from anywhere, with the project's environment:

  uv run --locked python tests/run.py [-v]
"""

import os
import subprocess
import sys
import unittest
import warnings
from pathlib import Path
from typing import List

REPO_DIR = Path(__file__).resolve().parents[1]
NOT_RUN = ("fsgameutil/", "fsui/test/", "amitools/", "oyoyo/")


def git_files(pattern: str) -> List[str]:
    return subprocess.run(
        ["git", "-C", str(REPO_DIR), "ls-files", pattern],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()


def syntax_errors() -> List[str]:
    errors = []
    for name in git_files("*.py"):
        try:
            compile((REPO_DIR / name).read_bytes(), name, "exec")
        except SyntaxError as e:
            errors.append(f"{name}:{e.lineno}: {e.msg}")
    return errors


def test_modules() -> List[str]:
    modules = []
    for name in git_files("*test_*.py"):
        if name.startswith(NOT_RUN):
            continue
        modules.append(name[: -len(".py")].replace("/", "."))
    return modules


def main() -> int:
    os.chdir(REPO_DIR)
    sys.path.insert(0, str(REPO_DIR))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    verbosity = 2 if "-v" in sys.argv[1:] else 1
    with warnings.catch_warnings():
        # Invalid escape sequences in old code.
        warnings.simplefilter("ignore", SyntaxWarning)
        errors = syntax_errors()
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        print(
            f"Syntax errors on Python {sys.version.split()[0]}",
            file=sys.stderr,
        )
        return 1
    suite = unittest.defaultTestLoader.loadTestsFromNames(test_modules())
    result = unittest.TextTestRunner(verbosity=verbosity).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
