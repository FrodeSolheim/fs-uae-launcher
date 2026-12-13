"""FS-UAE Launcher run from its git checkout (development mode) finds
FS-UAE 3's programs where FS-UAE 3's own build leaves them: in the root of
the fs-uae-3 project folder next to the launcher's. Run from the
repository's root with:

  python3 -m unittest discover -s tests/executables -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from fsgs.plugins import pluginexecutablefinder  # noqa: E402


@unittest.skipIf(sys.platform == "win32", "the programs have no .exe here")
class DevelopmentExecutablesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.projects = Path(temp.name)

    def add_program(self, project: str, name: str) -> Path:
        program = self.projects / project / name
        program.parent.mkdir(parents=True, exist_ok=True)
        program.write_text("")
        return program

    def find(self, name: str, launcher: str = "fs-uae-launcher") -> str:
        launcher_dir = self.projects / launcher
        launcher_dir.mkdir(exist_ok=True)
        with mock.patch.object(
            pluginexecutablefinder.fsboot,
            "executable_dir",
            return_value=str(launcher_dir),
        ):
            finder = pluginexecutablefinder
            exe_file = finder.find_executable_in_development_project_dir(name)
        return exe_file and os.path.normpath(exe_file)

    def test_fs_uae_3_programs_in_the_fs_uae_3_project(self) -> None:
        for name in ["fs-uae", "fs-uae-device-helper"]:
            with self.subTest(name=name):
                program = self.add_program("fs-uae-3", name)
                self.assertEqual(self.find(name), str(program))

    def test_fs_uae_3_before_the_old_fs_uae_3_branch(self) -> None:
        self.add_program("fs-uae", "fs-uae")
        program = self.add_program("fs-uae-3", "fs-uae")
        self.assertEqual(self.find("fs-uae"), str(program))

    def test_the_old_fs_uae_3_branch_still(self) -> None:
        program = self.add_program("fs-uae", "fs-uae-device-helper")
        self.assertEqual(self.find("fs-uae-device-helper"), str(program))

    def test_private_projects_first_for_a_private_launcher(self) -> None:
        self.add_program("fs-uae-3", "fs-uae")
        program = self.add_program("fs-uae-3-private", "fs-uae")
        self.assertEqual(
            self.find("fs-uae", launcher="fs-uae-launcher-private"),
            str(program),
        )

    def test_none_when_not_built(self) -> None:
        self.assertIsNone(self.find("fs-uae"))


if __name__ == "__main__":
    unittest.main()
