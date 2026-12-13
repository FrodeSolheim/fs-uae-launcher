"""The launcher on macOS finds FS-UAE 3 in the app bundle next to its own:
FS-UAE 3.app (3.3.0 and newer), else FS-UAE.app (older releases). Run from
the repository's root with:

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


class MacOSAppTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.apps = Path(temp.name)

    def add_app(self, app: str, name: str = "fs-uae") -> Path:
        program = self.apps / f"{app}.app" / "Contents" / "MacOS" / name
        program.parent.mkdir(parents=True, exist_ok=True)
        program.write_text("")
        return program

    def find(self, name: str = "fs-uae") -> str:
        finder = pluginexecutablefinder
        with (
            mock.patch.object(finder.System, "macos", True),
            mock.patch.object(finder.System, "windows", False),
            mock.patch.object(finder.fsboot, "is_frozen", return_value=True),
            mock.patch.object(finder.fsboot, "app_dir", return_value=str(self.apps)),
        ):
            exe_file = finder.find_executable_in_own_installation(name)
        return exe_file and os.path.normpath(exe_file)

    def test_fs_uae_3_app(self) -> None:
        program = self.add_app("FS-UAE 3")
        self.assertEqual(self.find(), str(program))

    def test_fs_uae_3_app_before_fs_uae_app(self) -> None:
        program = self.add_app("FS-UAE 3")
        self.add_app("FS-UAE")
        self.assertEqual(self.find(), str(program))

    def test_fs_uae_app_still(self) -> None:
        program = self.add_app("FS-UAE")
        self.assertEqual(self.find(), str(program))

    def test_device_helper_in_fs_uae_3_app(self) -> None:
        program = self.add_app("FS-UAE 3", "fs-uae-device-helper")
        self.assertEqual(self.find("fs-uae-device-helper"), str(program))

    def test_none_without_an_app(self) -> None:
        self.assertIsNone(self.find())


if __name__ == "__main__":
    unittest.main()
