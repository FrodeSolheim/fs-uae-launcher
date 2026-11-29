"""Checks that the files copied from FS-UAE 5's repository are unchanged.

manifest.json, next to this file, lists each copy with the file it was
copied from and its SHA-256 hash, and the folders that hold copies only.
A copy edited here fails until the change is made in FS-UAE 5's repository
and the files are synced again (od-fs/tests/directories/copies/sync.py
there), or the edit is undone. Run with:

  python3 -m unittest discover -s <this folder> -v
"""

import hashlib
import json
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
MANIFEST = TEST_DIR / "manifest.json"


def file_hash(data: bytes) -> str:
    # Windows line endings count as Unix ones, as in the sync script.
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


class CopiedFilesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        text = MANIFEST.read_text(encoding="UTF-8")
        self.manifest = json.loads(text)

    def test_copies_are_unchanged(self) -> None:
        problems = []
        for name, entry in self.manifest["files"].items():
            path = TEST_DIR / name
            source = entry["source"]
            if not path.is_file():
                problems.append(f"{name}: missing (copied from {source})")
            elif file_hash(path.read_bytes()) != entry["sha256"]:
                problems.append(f"{name}: changed (copied from {source})")
        self.assertEqual(problems, [], self.message())

    def test_no_other_files_with_the_copies(self) -> None:
        files = self.manifest["files"]
        copies = {(TEST_DIR / name).resolve() for name in files}
        problems = []
        for directory in self.manifest["directories"]:
            for path in sorted((TEST_DIR / directory).iterdir()):
                if path.resolve() not in copies:
                    problems.append(f"{directory}/{path.name}: not a copy")
        self.assertEqual(problems, [], self.message())

    def message(self) -> str:
        commit = self.manifest["source_commit"][:12]
        return f"copied from commit {commit}; see this test's docstring"


if __name__ == "__main__":
    unittest.main()
