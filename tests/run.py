#!/usr/bin/env python3
"""Compiles every Python file in git, so that syntax newer than the Python
running it is found also where no test imports it; imports every module of the
launcher's, each in a process of its own, so that a module whose imports only
work in some order (a circular import) is found; then runs the launcher's unit
tests: every test_*.py file in git, except the fsui widget tests, which need a
running QApplication. It all runs with a temporary home directory, since some
modules create the launcher's directories when imported. The tests workflow
(.github/workflows/tests.yml) runs it on the oldest Python the launcher
supports and on the one the dists bundle. Run from anywhere, with the
project's environment:

  uv run --locked python tests/run.py [-v]
"""

import os
import subprocess
import sys
import tempfile
import unittest
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Optional, Tuple

REPO_DIR = Path(__file__).resolve().parents[1]
NOT_RUN = ("fsgameutil/", "fsui/test/", "amitools/", "oyoyo/")
# Not imported by the import check: the tests (unittest imports them), the
# build scripts and the third-party packages.
NOT_IMPORTED_DIRS = ("tests/", "build/", "amitools/", "oyoyo/")
# Modules (and the modules in them) that do not import on their own, and why.
NOT_IMPORTED = {
    "fsgs.platforms": "a circular import; fsgs.platform imports them all",
    "fsgs.web": "needs bottle, which is not a dependency",
    "fstd.webapp": "needs bottle, which is not a dependency",
    "fsui.qt.web_view": "needs Qt WebKit, which Qt 6 does not have",
    "fsui.web": "needs Qt WebKit, which Qt 6 does not have",
    "workspace.ui.web": "needs Qt WebKit, which Qt 6 does not have",
    "workspace.ui.web_view": "needs Qt WebKit, which Qt 6 does not have",
}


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


def importable_modules() -> List[str]:
    modules = []
    for name in git_files("*.py"):
        parts = name[: -len(".py")].split("/")
        # A script at the top, or a path that is not a module name.
        if len(parts) == 1 or any(not p.isidentifier() for p in parts):
            continue
        if name.startswith(NOT_IMPORTED_DIRS) or parts[-1] == "__main__":
            continue
        if parts[-1] == "__init__":
            parts.pop()
        module = ".".join(parts)
        if not any(module == m or module.startswith(m + ".") for m in NOT_IMPORTED):
            modules.append(module)
    return modules


def import_failure(module: str) -> Optional[str]:
    process = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if process.returncode == 0:
        return None
    last_line = (process.stderr.strip().splitlines() or ["(no output)"])[-1]
    return f"exit status {process.returncode}: {last_line}"


def import_error(module: str) -> Optional[str]:
    """Why module does not import, or None. A failure is tried once more: an
    import that only works in some order fails every time, and one that
    failed once is reported as a warning."""
    failure = import_failure(module)
    if failure is None:
        return None
    second = import_failure(module)
    if second is None:
        print(f"Warning: {module} failed to import once ({failure})", file=sys.stderr)
    return second


def import_errors() -> List[Tuple[str, str]]:
    modules = importable_modules()
    with ThreadPoolExecutor(os.cpu_count()) as executor:
        errors = list(executor.map(import_error, modules))
    return [(m, e) for m, e in zip(modules, errors, strict=True) if e is not None]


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
    with tempfile.TemporaryDirectory(prefix="fs-uae-launcher-tests-") as home:
        os.environ["HOME"] = home
        for name in list(os.environ):
            if name.startswith("XDG_") or name == "FS_UAE_BASE_DIR":
                del os.environ[name]
        return run_all()


def run_all() -> int:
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
    failed_imports = import_errors()
    for module, error in failed_imports:
        print(f"{module}: {error}", file=sys.stderr)
    if failed_imports:
        print("Modules that do not import on their own", file=sys.stderr)
        return 1
    suite = unittest.defaultTestLoader.loadTestsFromNames(test_modules())
    result = unittest.TextTestRunner(verbosity=verbosity).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
