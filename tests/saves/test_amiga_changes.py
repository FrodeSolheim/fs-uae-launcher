"""What an Amiga game saves on its unpacked drives (fsgs.amiga.launchhandler, with
fsgameutil.drivechanges, whose own tests are FS-UAE's) is kept in the state directory. Run from the
repository's root with:

  python3 -m unittest discover -s tests/saves -v
"""

import contextlib
import io
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from fsbc.task import TaskFailure  # noqa: E402
from fsgs.amiga import launchhandler  # noqa: E402
from fsgs.GameChangeHandler import GameChangeHandler  # noqa: E402


def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class AmigaChangesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.state = self.temp / "State"
        self.run_dir = self.temp / "fs-uae-x"

    def unpack(self, run_dir: Path) -> None:
        for path, data in {"DH0/Highs": b"0", "DH0/Old": b"old", "Disk.adf": b"disk"}.items():
            (run_dir / path).parent.mkdir(parents=True, exist_ok=True)
            (run_dir / path).write_bytes(data)

    def launch(self, play=lambda: None) -> dict[str, bytes]:
        """A launch, with play in place of FS-UAE. Returns the files it started with."""
        paths = mock.Mock()
        paths.get_state_dir.return_value = str(self.state)
        self.run_dir.mkdir()
        handler = launchhandler.LaunchHandler(
            None, "Game", defaultdict(str), paths, temp_dir=str(self.run_dir)
        )
        started = {}

        def run() -> None:
            started.update(files(self.run_dir))
            play()

        names = "cdroms configurations controllers hard_drives kickstarts save_states themes"
        directories = mock.Mock(
            **{f"get_{name}_dir.return_value": str(self.temp / name) for name in names.split()}
        )
        # Everything is unpacked in the last step before the changes.
        skipped = dict.fromkeys(
            ("prepare_roms", "prepare_floppies", "prepare_cdroms", "prepare_hard_drives"),
            mock.DEFAULT,
        )
        with (
            mock.patch.multiple(handler, **skipped),
            mock.patch.object(handler, "copy_hd_files", lambda: self.unpack(self.run_dir)),
            mock.patch.object(handler, "run", run),
            mock.patch.object(launchhandler, "FSGSDirectories", directories),
            mock.patch.object(launchhandler, "current_task", mock.Mock(stop_flag=False)),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            handler.run_sequence()
        return started

    def write(self, path: str, data: bytes) -> None:
        (self.run_dir / path).write_bytes(data)

    def test_changes_are_kept_and_the_emulators_files_left_alone(self) -> None:
        self.state.mkdir()
        (self.state / "Saved State 1.uss").write_bytes(b"state")
        (self.state / "Saved State 1.png").write_bytes(b"picture")
        (self.state / "Disk.sdf").write_bytes(b"overlay")

        def play() -> None:
            self.write("DH0/Highs", b"9")
            (self.run_dir / "DH0" / "Old").unlink()

        self.launch(play)
        self.assertFalse(self.run_dir.exists())
        kept = {
            "Saved State 1.uss": b"state",
            "Saved State 1.png": b"picture",
            "Disk.sdf": b"overlay",
            "DH0/Highs": b"9",
            "DH0/Old": b"FILE_IS_DELETED",
        }
        self.assertEqual(files(self.state), kept)
        self.assertEqual(self.launch(), {"DH0/Highs": b"9", "Disk.adf": b"disk"})
        self.assertEqual(files(self.state), kept)

    def test_nothing_saved_leaves_no_state_directory(self) -> None:
        self.state.mkdir()
        self.launch()
        self.assertFalse(self.state.exists())

    def test_what_an_older_launcher_has_kept(self) -> None:
        # GameChangeHandler, which launchers before 3.3.0 used for the Amiga too.
        drive = self.temp / "older"
        self.unpack(drive)
        with contextlib.redirect_stdout(io.StringIO()):
            older = GameChangeHandler(str(drive))
            older.init(str(self.state))
            (drive / "DH0" / "Highs").write_bytes(b"9")
            (drive / "DH0" / "Old").unlink()
            older.update(str(self.state))
        self.assertEqual(self.launch(), {"DH0/Highs": b"9", "Disk.adf": b"disk"})

    def test_what_cannot_be_kept_stays_in_the_temporary_directory(self) -> None:
        # A file is where the state directory should go.
        def play() -> None:
            self.state.write_bytes(b"")
            self.write("DH0/Highs", b"9")

        with self.assertRaises(TaskFailure) as raised:
            self.launch(play)
        self.assertIn("Highs", raised.exception.message)
        self.assertIn(str(self.run_dir), raised.exception.message)
        self.assertEqual((self.run_dir / "DH0" / "Highs").read_bytes(), b"9")

    def test_a_game_is_not_started_without_its_saves(self) -> None:
        self.launch(lambda: self.write("DH0/Highs", b"9"))
        played = mock.Mock()
        with (
            mock.patch("fsgameutil.drivechanges.shutil.copyfile", side_effect=OSError("damaged")),
            self.assertRaises(TaskFailure),
        ):
            self.launch(played)
        played.assert_not_called()


if __name__ == "__main__":
    unittest.main()
