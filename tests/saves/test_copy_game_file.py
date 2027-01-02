"""The files a game is started with are copies, so that what it writes to them
does not change the user's own files; only CD images can be hard links. Run from
the repository's root with:

  python3 -m unittest discover -s tests/saves -v
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from fsgs.amiga.launchhandler import LaunchHandler  # noqa: E402
from fsgs.FSGameSystemContext import FileContext  # noqa: E402

SHA1 = "0" * 40


class Context:
    config: dict[str, str] = {}


class CopyGameFileTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.original = self.temp / "Original"
        self.original.write_bytes(b"AAA 1000\n")
        self.run_dir = self.temp / "Run"
        self.run_dir.mkdir()
        self.copy = self.run_dir / "Copy"
        # FileContext has only a weak reference to it.
        self.context = Context()
        self.files = FileContext(self.context)

    def find_files(self, paths: dict[str, Path]) -> None:
        patch = mock.patch.object(self.files, "find_by_sha1", lambda sha1: str(paths[sha1]))
        patch.start()
        self.addCleanup(patch.stop)

    def test_writing_to_a_copy_does_not_change_the_original(self) -> None:
        self.find_files({SHA1: self.original})
        for src in (str(self.original), f"sha1://{SHA1}"):
            with self.subTest(src=src):
                self.files.copy_game_file(src, str(self.copy))
                self.assertEqual(self.copy.read_bytes(), b"AAA 1000\n")
                self.copy.write_bytes(b"ZZZ 9999\n")
                self.assertEqual(self.original.read_bytes(), b"AAA 1000\n")

    def test_a_link_when_asked_for(self) -> None:
        self.files.copy_game_file(str(self.original), str(self.copy), link=True)
        self.assertTrue(os.path.samefile(self.original, self.copy))

    def test_a_copy_when_a_link_cannot_be_made(self) -> None:
        with mock.patch("os.link", side_effect=OSError):
            self.files.copy_game_file(str(self.original), str(self.copy), link=True)
        self.assertEqual(self.copy.read_bytes(), b"AAA 1000\n")
        self.assertFalse(os.path.samefile(self.original, self.copy))

    def test_cd_tracks_are_links_and_cue_sheets_are_not(self) -> None:
        track, cue = self.temp / "track", self.temp / "cue"
        track.write_bytes(b"track")
        cue.write_bytes(b"the user's cue sheet")
        self.find_files({"1" * 40: track, "2" * 40: cue})
        file_list = [
            {"name": "Game.bin", "sha1": "1" * 40},
            {"name": "Game.cue", "sha1": "2" * 40},
        ]
        handler = LaunchHandler.__new__(LaunchHandler)
        handler.temp_dir = str(self.run_dir)
        handler.config = {"cdrom_drive_0": "game://uuid/Game.cue"}
        handler.fsgs = SimpleNamespace(
            file=self.files, amiga=SimpleNamespace(get_cdroms_dir=lambda: str(self.temp))
        )
        values = {
            "file_list": json.dumps(file_list),
            "cue_sheets": json.dumps([{"name": "Game.cue", "data": "the database's"}]),
        }
        handler.fsgs.get_game_database = lambda: SimpleNamespace(
            get_game_values_for_uuid=lambda uuid: values
        )
        handler.prepare_cdroms()
        self.assertTrue(os.path.samefile(track, self.run_dir / "Game.bin"))
        self.assertEqual((self.run_dir / "Game.cue").read_bytes(), b"the database's")
        self.assertEqual(cue.read_bytes(), b"the user's cue sheet")


if __name__ == "__main__":
    unittest.main()
