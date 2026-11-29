"""The default screenshots directory.

The rule on given Pictures and home directories, for POSIX systems and
Windows, and on Linux the Pictures folder from xdg-user-dir in an isolated
per-user environment. Run from the repository's root with:

  python3 -m unittest discover -s tests/directories -v
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fsboot.screenshotdir import (
    get_default_screenshots_dir,
    get_default_screenshots_dir_for,
)

ROOT_DIR = Path(__file__).resolve().parents[2]


class RuleTestCase(unittest.TestCase):
    def check(
        self,
        pictures_dir: str | None,
        home_dir: str | None,
        expected: str | None,
        windows: bool = False,
    ) -> None:
        with self.subTest(pictures_dir=pictures_dir, home_dir=home_dir):
            self.assertEqual(
                get_default_screenshots_dir_for(
                    pictures_dir, home_dir, windows=windows
                ),
                expected,
            )

    def test_pictures_folder(self) -> None:
        self.check("/home/u/Bilder", "/home/u", "/home/u/Bilder/FS-UAE")
        self.check("/home/u/Bilder/", "/home/u", "/home/u/Bilder/FS-UAE")

    def test_no_pictures_folder(self) -> None:
        self.check(None, "/home/u", "/home/u/Pictures/FS-UAE")
        self.check("", "/home/u", "/home/u/Pictures/FS-UAE")
        self.check("Pictures", "/home/u", "/home/u/Pictures/FS-UAE")

    def test_pictures_folder_is_the_home_directory(self) -> None:
        for pictures_dir in (
            "/home/u",
            "/home/u/",
            "/home/u//",
            "//home//u",
            "/home/./u/.",
        ):
            self.check(pictures_dir, "/home/u", "/home/u/Pictures/FS-UAE")
        self.check("/home/u", "/home/u/", "/home/u/Pictures/FS-UAE")

    def test_dot_dot_is_not_resolved(self) -> None:
        self.check("/home/u/x/..", "/home/u", "/home/u/x/../FS-UAE")

    def test_case_counts_on_posix_systems(self) -> None:
        self.check("/home/U", "/home/u", "/home/U/FS-UAE")

    def test_no_home_directory(self) -> None:
        self.check(None, None, None)
        self.check("/home/u/Bilder", None, "/home/u/Bilder/FS-UAE")
        self.check("/home/u", None, "/home/u/FS-UAE")

    def test_windows(self) -> None:
        home = "C:\\Users\\u"
        self.check(
            "C:\\Users\\u\\Bilder", home, "C:\\Users\\u\\Bilder\\FS-UAE", True
        )
        self.check(
            "\\\\server\\u\\Bilder",
            home,
            "\\\\server\\u\\Bilder\\FS-UAE",
            True,
        )
        for pictures_dir in (
            "C:\\Users\\u",
            "c:/users/U/",
            "C:\\Users\\.\\u\\\\",
            None,
            "",
            "Users\\u\\Bilder",
            "C:Bilder",
        ):
            self.check(
                pictures_dir, home, "C:\\Users\\u\\Pictures\\FS-UAE", True
            )

    def test_windows_ignores_case_of_ascii_letters_only(self) -> None:
        self.check(
            "C:\\Users\\Ø",
            "C:\\Users\\ø",
            "C:\\Users\\Ø\\FS-UAE",
            True,
        )


@unittest.skipUnless(sys.platform == "linux", "xdg-user-dir is for Linux")
class XdgUserDirTestCase(unittest.TestCase):
    """The Pictures folder from xdg-user-dir, in a home of its own."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "home"
        self.config_home = self.home / ".config"
        self.config_home.mkdir(parents=True)
        self.environ = dict(
            os.environ,
            HOME=str(self.home),
            XDG_CONFIG_HOME=str(self.config_home),
        )
        self.environ.pop("XDG_PICTURES_DIR", None)

    def user_dirs(self, text: str) -> None:
        (self.config_home / "user-dirs.dirs").write_text(text, "UTF-8")

    def default_dir(self) -> str | None:
        path = get_default_screenshots_dir(self.environ)
        self.assertEqual(
            sorted(os.listdir(self.home)), [".config"], "created nothing"
        )
        return path

    @unittest.skipIf(shutil.which("xdg-user-dir") is None, "no xdg-user-dir")
    def test_pictures_folder(self) -> None:
        self.user_dirs('XDG_PICTURES_DIR="$HOME/Bilder"\n')

        self.assertEqual(self.default_dir(), f"{self.home}/Bilder/FS-UAE")

    @unittest.skipIf(shutil.which("xdg-user-dir") is None, "no xdg-user-dir")
    def test_no_pictures_entry_gives_the_home_directory(self) -> None:
        # xdg-user-dir prints the home directory without an entry.
        expected = f"{self.home}/Pictures/FS-UAE"
        self.assertEqual(self.default_dir(), expected)
        self.user_dirs('XDG_DOCUMENTS_DIR="$HOME/Dokumenter"\n')
        self.assertEqual(self.default_dir(), expected)

    @unittest.skipIf(shutil.which("xdg-user-dir") is None, "no xdg-user-dir")
    def test_pictures_turned_off(self) -> None:
        # How xdg-user-dirs turns a folder off.
        self.user_dirs('XDG_PICTURES_DIR="$HOME/"\n')

        self.assertEqual(self.default_dir(), f"{self.home}/Pictures/FS-UAE")

    def test_no_xdg_user_dir(self) -> None:
        self.user_dirs('XDG_PICTURES_DIR="$HOME/Bilder"\n')
        self.environ["PATH"] = str(self.home / "nothing")

        self.assertEqual(self.default_dir(), f"{self.home}/Pictures/FS-UAE")

    def test_xdg_user_dir_fails(self) -> None:
        self.user_dirs('XDG_PICTURES_DIR="$HOME/Bilder"\n')
        bin_dir = Path(self.home.parent) / "bin"
        bin_dir.mkdir()
        tool = bin_dir / "xdg-user-dir"
        tool.write_text(f"#!/bin/sh\necho {self.home}/Bilder\nexit 1\n")
        tool.chmod(0o755)
        self.environ["PATH"] = str(bin_dir)

        self.assertEqual(self.default_dir(), f"{self.home}/Pictures/FS-UAE")


@unittest.skipUnless(sys.platform == "linux", "xdg-user-dir is for Linux")
class LauncherTestCase(unittest.TestCase):
    """screenshots_output_dir as FS-UAE Launcher's list-dirs prints it, in a
    home of its own."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.config_home = self.home / ".config"
        self.config_home.mkdir(parents=True)
        self.env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("FS_UAE_BASE_DIR", "OPENRETRO_BASE_DIR")
        }
        self.env.update(
            HOME=str(self.home),
            XDG_CONFIG_HOME=str(self.config_home),
            XDG_DATA_HOME=str(self.home / ".local/share"),
            PYTHONDONTWRITEBYTECODE="1",
        )
        # Documents is the home directory here (no user-dirs.dirs), where
        # the old default was ~/Screenshots.
        (self.config_home / "user-dirs.dirs").write_text(
            'XDG_PICTURES_DIR="$HOME/Bilder"\n', "UTF-8"
        )

    def screenshots_output_dir(self) -> str:
        process = subprocess.run(
            [sys.executable, str(ROOT_DIR / "fs-uae-launcher"), "list-dirs"],
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        for line in process.stdout.splitlines():
            if line.startswith("screenshots_output_dir "):
                return line.partition(" ")[2]
        self.fail("no screenshots_output_dir")

    @unittest.skipIf(shutil.which("xdg-user-dir") is None, "no xdg-user-dir")
    def test_default(self) -> None:
        self.assertEqual(
            self.screenshots_output_dir(), f"{self.home}/Bilder/FS-UAE"
        )
        self.assertFalse((self.home / "Bilder").exists())
        self.assertFalse((self.home / "Screenshots").exists())

    def test_setting(self) -> None:
        settings = self.home / ".local/share/FS-UAE/Settings.ini"
        settings.parent.mkdir(parents=True)
        path = self.root / "Shots"
        settings.write_text(
            f"[settings]\nscreenshots_output_dir = {path}\n", "UTF-8"
        )

        self.assertEqual(self.screenshots_output_dir(), str(path))


if __name__ == "__main__":
    unittest.main()
