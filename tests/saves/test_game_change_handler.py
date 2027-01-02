"""GameChangeHandler keeps a game's changes to its hard drive in a state
directory and merges them back in the next time: files written, and files
deleted, which it records with a marker file. Run from the repository's root
with:

  python3 -m unittest discover -s tests/saves -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from fsgs.GameChangeHandler import GameChangeHandler  # noqa: E402


class GameChangeHandlerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.state_dir = self.temp / "State"

    def new_drive(self, name: str) -> Path:
        """A fresh copy of the drive, as unpacked for a new start."""
        drive = self.temp / name
        (drive / "S").mkdir(parents=True)
        (drive / "S" / "Startup-Sequence").write_bytes(b"Game\n")
        (drive / "Highscores").write_bytes(b"AAA 1000\n")
        return drive

    def run_game(self, name: str, play) -> Path:
        drive = self.new_drive(name)
        handler = GameChangeHandler(str(drive))
        handler.init(str(self.state_dir))
        play(drive)
        handler.update(str(self.state_dir))
        return drive

    def test_deleted_file_stays_deleted(self) -> None:
        self.run_game("Run1", lambda d: os.remove(d / "Highscores"))
        drive = self.run_game("Run2", lambda d: None)
        self.assertFalse((drive / "Highscores").exists())
        self.assertTrue((drive / "S" / "Startup-Sequence").exists())

    def test_changed_file_is_kept(self) -> None:
        self.run_game("Run1", lambda d: (d / "Highscores").write_bytes(b"ZZZ 9999\n"))
        drive = self.run_game("Run2", lambda d: None)
        self.assertEqual((drive / "Highscores").read_bytes(), b"ZZZ 9999\n")

    def test_deleted_file_can_be_written_again(self) -> None:
        self.run_game("Run1", lambda d: os.remove(d / "Highscores"))
        self.run_game("Run2", lambda d: (d / "Highscores").write_bytes(b"NEW 1\n"))
        drive = self.run_game("Run3", lambda d: None)
        self.assertEqual((drive / "Highscores").read_bytes(), b"NEW 1\n")

    def test_restoring_does_not_write_to_a_linked_file(self) -> None:
        self.run_game("Run1", lambda d: (d / "Highscores").write_bytes(b"ZZZ 9999\n"))
        drive = self.new_drive("Run2")
        original = self.temp / "Original"
        os.link(drive / "Highscores", original)
        GameChangeHandler(str(drive)).init(str(self.state_dir))
        self.assertEqual((drive / "Highscores").read_bytes(), b"ZZZ 9999\n")
        self.assertEqual(original.read_bytes(), b"AAA 1000\n")


if __name__ == "__main__":
    unittest.main()
