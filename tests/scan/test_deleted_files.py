"""Scanning after files were deleted, or a folder is no longer scanned: the games that need them
are no longer available. Run from the repository's root with:

python3 -m unittest discover -s tests/scan -v
"""

import contextlib
import hashlib
import io
import itertools
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List
from unittest import mock

from fsgs.Database import Database
from fsgs.filedatabase import FileDatabase
from launcher.filescanner import FileScanner
from launcher.gamescanner import GameScanner, ScanHelper

HAVE_ALL_FILES = 4


class DeletedFilesTest(unittest.TestCase):
    """Three game variants, each of one file: First and Second in the folder A, Third in B."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.a = root / "A"
        self.b = root / "B"
        # The stamps are in whole seconds: every call is a second later.
        clock = SimpleNamespace(time=itertools.count(1000).__next__)
        for patcher in (
            mock.patch.object(FileDatabase, "get_path", return_value=str(root / "Files.sqlite")),
            mock.patch.object(Database, "get_path", return_value=str(root / "Launcher.sqlite")),
            mock.patch("fsgs.filedatabase.time", clock),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        self.game_database = sqlite3.connect(":memory:", check_same_thread=False)
        self.addCleanup(self.game_database.close)
        self.game_database.execute("CREATE TABLE game (id INTEGER, uuid BLOB, data TEXT)")
        self.variants: Dict[int, Dict[str, str]] = {}
        for folder, name in ((self.a, "First"), (self.a, "Second"), (self.b, "Third")):
            self.add_variant(folder / f"{name}.adf", name)

    def add_variant(self, path: Path, name: str) -> None:
        path.parent.mkdir(exist_ok=True)
        path.write_text(name)
        variant_id = len(self.variants) + 1
        self.game_database.execute(
            "INSERT INTO game VALUES (?, ?, 'data')", (variant_id, bytes([variant_id]) * 16)
        )
        sha1 = hashlib.sha1(name.encode()).hexdigest()
        self.variants[variant_id] = {
            "_type": "2",
            "file_list": json.dumps([{"name": path.name, "sha1": sha1}]),
            "variant_name": name,
        }

    def scan(self, *folders: Path) -> List[str]:
        """Scans the folders and then the games, as the Scan dialog does, in a thread of its own
        (each thread has its own database objects). Returns the available variants."""
        available: List[str] = []
        errors: List[BaseException] = []

        def run() -> None:
            try:
                available.extend(self.scan_in_thread([str(folder) for folder in folders]))
            except BaseException as e:
                errors.append(e)

        with contextlib.redirect_stdout(io.StringIO()):
            thread = threading.Thread(target=run)
            thread.start()
            thread.join()
        if errors:
            raise errors[0]
        return available

    def scan_in_thread(self, paths: List[str]) -> List[str]:
        FileScanner(paths, purge_other_dirs=True).scan()
        scanner: Any = GameScanner(None, None)
        scanner.fsgs = SimpleNamespace(
            file=FileDatabase.get_instance(),
            game=SimpleNamespace(get_game_values_for_id=lambda _, id: self.variants[id]),
        )
        with Database.get_instance() as database:
            helper = ScanHelper(database)
            scanner.scan_game_database(helper, "Amiga", self.game_database)
            helper.finish()
            cursor = database.cursor()
            cursor.execute(
                "SELECT name FROM game_variant WHERE have = ? ORDER BY name", (HAVE_ALL_FILES,)
            )
            return [row[0] for row in cursor]

    def test_a_game_whose_file_was_deleted_is_not_available(self) -> None:
        self.assertEqual(self.scan(self.a, self.b), ["First", "Second", "Third"])
        (self.a / "Second.adf").unlink()
        self.assertEqual(self.scan(self.a, self.b), ["First", "Third"])

    def test_a_game_in_a_folder_no_longer_scanned_is_not_available(self) -> None:
        self.assertEqual(self.scan(self.a, self.b), ["First", "Second", "Third"])
        self.assertEqual(self.scan(self.a), ["First", "Second"])


if __name__ == "__main__":
    unittest.main()
