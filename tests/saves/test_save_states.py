"""Saved states for games the launcher unpacks (fsgs.amiga.launchhandler): FS-UAE is told the
folder, and states are not turned off. Run from the repository's root with:

  python3 -m unittest discover -s tests/saves -v
"""

import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from fsgs.amiga import launchhandler  # noqa: E402
from fsgs.amiga.configwriter import ConfigWriter  # noqa: E402


class SaveStatesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def handler(self, **config: str) -> launchhandler.LaunchHandler:
        run_dir = self.temp / "fs-uae-x"
        run_dir.mkdir()
        paths = mock.Mock()
        paths.get_state_dir.return_value = str(self.temp / "State")
        return launchhandler.LaunchHandler(
            None, "Game", defaultdict(str, config), paths, temp_dir=str(run_dir)
        )

    def directories(self) -> mock.Mock:
        """The user's folders, in the temporary one."""
        names = "cdroms configurations controllers hard_drives kickstarts save_states themes"
        return mock.Mock(
            **{f"get_{name}_dir.return_value": str(self.temp / name) for name in names.split()}
        )

    def test_fs_uae_is_told_the_run_folder(self) -> None:
        handler = self.handler()
        # Only the start of prepare: stopped after the ROMs.
        with (
            mock.patch.object(handler, "prepare_roms"),
            mock.patch.object(launchhandler, "FSGSDirectories", self.directories()),
            mock.patch.object(launchhandler, "current_task", mock.Mock(stop_flag=True)),
        ):
            handler.prepare()
        folder = str(self.temp / "fs-uae-x").replace("\\", "\\\\")
        lines = ConfigWriter(handler.config).create_fsuae_config()
        self.assertIn(f"run_dir = {folder}", lines)

    def test_an_unpacked_drive_does_not_turn_states_off(self) -> None:
        handler = self.handler(hard_drive_0="hd://template/empty/DH0")
        handler.prepare_hard_drive(0)
        self.assertEqual(handler.config["hard_drive_0"], str(self.temp / "fs-uae-x" / "DH0"))
        self.assertNotIn("save_states", handler.config)

    def test_the_users_own_choice_is_kept(self) -> None:
        handler = self.handler(hard_drive_0="hd://template/empty/DH0", save_states="0")
        handler.prepare_hard_drive(0)
        self.assertEqual(handler.config["save_states"], "0")


if __name__ == "__main__":
    unittest.main()
