"""The launcher finds FS-UAE 5 in its own installation (or, in development
mode, in the sibling project folder), never takes it for FS-UAE 3 or the other
way around, and starts the version chosen in the settings when both are found.
Run from the repository's root with:

  python3 -m unittest discover -s tests/executables -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import List, Optional
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from fsgs.amiga import fsuae  # noqa: E402
from fsgs.plugins import pluginexecutablefinder as finder  # noqa: E402


class FSUAE5TestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def add(self, name: str) -> str:
        program = self.root / name
        program.parent.mkdir(parents=True, exist_ok=True)
        program.write_text("")
        return str(program)

    def install(self, launcher_dir: str, system: str = "linux", development: bool = False) -> None:
        """The launcher in launcher_dir, on this system."""
        exe_dir = self.root / launcher_dir
        exe_dir.mkdir(parents=True, exist_ok=True)
        for patch in (
            mock.patch.object(finder.System, "macos", system == "macos"),
            mock.patch.object(finder.System, "windows", system == "windows"),
            mock.patch.object(finder.fsboot, "is_frozen", return_value=not development),
            mock.patch.object(finder.fsboot, "development", return_value=development),
            mock.patch.object(finder.fsboot, "executable_dir", return_value=str(exe_dir)),
            mock.patch.object(finder.fsboot, "app_dir", return_value=str(self.root)),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def check(self, fs_uae_3: Optional[str], fs_uae_5: Optional[str]) -> None:
        self.assertEqual(self.found("fs-uae"), fs_uae_3)
        self.assertEqual(self.found(finder.FS_UAE_5), fs_uae_5)

    def found(self, name: str) -> Optional[str]:
        exe_file = finder.find_executable(name)
        return exe_file and os.path.normpath(exe_file)

    def ignore_case(self) -> None:
        """Files are found in any case, as on Windows and macOS."""

        def exists(name: str) -> bool:
            parent = Path(os.path.normpath(name)).parent
            names = os.listdir(parent) if parent.is_dir() else []
            return os.path.basename(name).lower() in [x.lower() for x in names]

        patch = mock.patch.object(finder.path, "exists", exists)
        patch.start()
        self.addCleanup(patch.stop)

    def test_linux_download(self) -> None:
        self.install("Libs/x86_64-linux-gnu")
        self.check(self.add("Libs/x86_64-linux-gnu/fs-uae-3"), self.add("FS-UAE"))

    def test_linux_packages(self) -> None:
        self.install("usr/bin")
        self.add("FS-UAE")
        self.check(self.add("usr/bin/fs-uae-3"), self.add("usr/bin/fs-uae-5"))

    def test_windows(self) -> None:
        self.install("Libs/x86_64-pc-windows-msvc", "windows")
        self.ignore_case()
        libs = "Libs/x86_64-w64-mingw32"
        self.check(self.add(f"{libs}/fs-uae-3.exe"), self.add(f"{libs}/FS-UAE.exe"))

    def test_macos(self) -> None:
        self.install("FS-UAE Launcher.app/Contents/MacOS", "macos")
        self.ignore_case()
        self.check(
            self.add("FS-UAE 3.app/Contents/MacOS/fs-uae"),
            self.add("FS-UAE.app/Contents/MacOS/FS-UAE"),
        )

    def test_development(self) -> None:
        self.install("fs-uae-launcher", development=True)
        self.check(self.add("fs-uae-3/fs-uae"), self.add("fs-uae/od-fs/fs-uae"))

    def test_fs_uae_5_is_not_taken_for_fs_uae_3(self) -> None:
        self.install("Libs/x86_64-pc-windows-msvc", "windows")
        self.ignore_case()
        self.check(None, self.add("Libs/x86_64-w64-mingw32/FS-UAE.exe"))

    def test_old_fs_uae_3_is_not_taken_for_fs_uae_5(self) -> None:
        self.install("FS-UAE Launcher.app/Contents/MacOS", "macos")
        self.ignore_case()
        self.check(self.add("FS-UAE.app/Contents/MacOS/fs-uae"), None)

    def start_version(self, version: str) -> Optional[str]:
        settings = mock.Mock()
        settings.get.return_value = version
        with mock.patch.object(fsuae.Settings, "instance", return_value=settings):
            exe_file = fsuae.FSUAE.find_executable()
        return exe_file and os.path.normpath(exe_file)

    def test_the_chosen_version_is_started(self) -> None:
        self.install("usr/bin")
        fs_uae_3 = self.add("usr/bin/fs-uae-3")
        self.assertFalse(fsuae.FSUAE.can_choose_version())
        self.assertEqual(self.start_version("5"), fs_uae_3)

        fs_uae_5 = self.add("usr/bin/fs-uae-5")
        self.assertTrue(fsuae.FSUAE.can_choose_version())
        self.assertEqual(self.start_version(""), fs_uae_3)
        self.assertEqual(self.start_version("3"), fs_uae_3)
        self.assertEqual(self.start_version("5"), fs_uae_5)

    def config_args(self, version: str) -> List[str]:
        """What FS-UAE of the version is started with after the configuration."""
        settings = mock.Mock()
        settings.get.return_value = version
        with mock.patch.object(fsuae.Settings, "instance", return_value=settings):
            with mock.patch.object(fsuae.FSUAE, "start_with_args") as start:
                _, config_file = fsuae.FSUAE.start_with_config(["[fs-uae]"])
        os.unlink(config_file)
        args = start.call_args[0][0]
        self.assertEqual(args[0], config_file)
        return args[1:]

    def test_only_fs_uae_5_is_started_without_its_workspace(self) -> None:
        self.install("usr/bin")
        self.add("usr/bin/fs-uae-3")
        self.assertEqual(self.config_args("5"), [])
        self.add("usr/bin/fs-uae-5")
        self.assertEqual(self.config_args("3"), [])
        self.assertEqual(self.config_args("5"), ["--workspace=0"])

    def test_fs_uae_5_alone_is_not_started(self) -> None:
        self.install("usr/bin")
        self.add("usr/bin/fs-uae-5")
        self.assertFalse(fsuae.FSUAE.can_choose_version())
        self.assertIsNone(self.start_version("5"))


if __name__ == "__main__":
    unittest.main()
