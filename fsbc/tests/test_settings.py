"""Tests for the global settings (fsbc/settings.py), saved to Settings.ini by
merging this process's changes into the file as it is on disk. Run from the
repository root with:

  python3 -m unittest fsbc.tests.test_settings -v
"""

import os
import tempfile
import unittest

from fsbc.settings import Settings
from launcher.version import VERSION


class SettingsMergeTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = temp.name
        self.path = os.path.join(self.dir, "Settings.ini")

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="UTF-8") as f:
            f.write(text)

    def read(self) -> str:
        with open(self.path, encoding="UTF-8") as f:
            return f.read()

    def settings(self) -> Settings:
        settings = Settings(path=self.path)
        settings.verbose = False
        settings.load()
        return settings

    def test_a_key_changed_on_disk_after_loading_survives(self) -> None:
        self.write("[settings]\nfullscreen = 1\nmonitor = left\n")
        settings = self.settings()
        self.write("[settings]\nfullscreen = 0\nmonitor = left\n")
        settings.set("monitor", "right")
        settings.save()
        self.assertEqual(
            self.read(),
            "[settings]\nfullscreen = 0\nmonitor = right\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_other_sections_and_the_order_are_kept(self) -> None:
        self.write(
            "[launcher]\nversion = 3.1.66\nother = 1\n\n"
            "[fs-uae]\nb = 2\na = 1\n\n"
            "[settings]\nzoom = 1\nmonitor = left\nfullscreen = 1\n"
        )
        settings = self.settings()
        settings.set("monitor", "right")
        settings.set("audio_frequency", "48000")
        settings.save()
        self.assertEqual(
            self.read(),
            f"[launcher]\nversion = {VERSION}\nother = 1\n\n"
            "[fs-uae]\nb = 2\na = 1\n\n"
            "[settings]\nzoom = 1\nmonitor = right\nfullscreen = 1\n"
            "audio_frequency = 48000\n\n",
        )

    def test_a_key_set_to_empty_is_removed(self) -> None:
        self.write("[settings]\nfullscreen = 1\nmonitor = left\n")
        settings = self.settings()
        settings.set("fullscreen", "")
        settings.save()
        self.assertEqual(
            self.read(),
            "[settings]\nmonitor = left\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_a_missing_file_and_folder_are_created(self) -> None:
        self.path = os.path.join(self.dir, "Data", "Settings.ini")
        settings = self.settings()
        settings.set("monitor", "right")
        settings.save()
        self.assertEqual(
            self.read(),
            "[settings]\nmonitor = right\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )
        self.assertEqual(
            os.listdir(os.path.dirname(self.path)), ["Settings.ini"]
        )

    def test_a_section_in_extra_replaces_the_section_on_disk(self) -> None:
        self.write(
            "[settings]\nmonitor = left\n\n"
            "[config]\nfloppy_drive_0 = a.adf\namiga_model = A500\n"
        )
        settings = self.settings()
        settings.save(
            extra={"config/amiga_model": "A1200", "config/empty": ""}
        )
        self.assertEqual(
            self.read(),
            "[settings]\nmonitor = left\n\n"
            "[config]\namiga_model = A1200\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_a_section_in_extra_keeps_its_place(self) -> None:
        self.write(
            "[config]\namiga_model = A500\n\n"
            "[settings]\nmonitor = left\n\n"
            "[launcher]\nversion = 3.1.66\n"
        )
        settings = self.settings()
        settings.save(extra={"config/amiga_model": "A1200"})
        self.assertEqual(
            self.read(),
            "[config]\namiga_model = A1200\n\n"
            "[settings]\nmonitor = left\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_nothing_changed_writes_nothing(self) -> None:
        self.write("[settings]\nmonitor = left\n")
        settings = self.settings()
        settings.set("monitor", "right")
        settings.save()
        self.write("[settings]\nmonitor = other\n")
        settings.save()
        self.assertEqual(self.read(), "[settings]\nmonitor = other\n")

    def test_a_renamed_key_is_saved_under_its_new_name(self) -> None:
        self.write("[settings]\ndatabase_arcade = 1\nmonitor = left\n")
        settings = self.settings()
        self.assertEqual(settings.get("arcade_database"), "1")
        settings.save()
        self.assertEqual(
            self.read(),
            "[settings]\nmonitor = left\narcade_database = 1\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_x_whdload_version_becomes_whdload_version(self) -> None:
        self.write("[settings]\nx_whdload_version = 18.5\n")
        settings = self.settings()
        self.assertEqual(settings.get("whdload_version"), "18.5")
        settings.save()
        self.assertEqual(
            self.read(),
            "[settings]\nwhdload_version = 18.5\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_the_new_name_wins_over_the_old_one(self) -> None:
        self.write(
            "[settings]\nx_whdload_version = 18.5\nwhdload_version = 19.2\n"
        )
        settings = self.settings()
        self.assertEqual(settings.get("whdload_version"), "19.2")
        settings.save()
        self.assertEqual(
            self.read(),
            "[settings]\nwhdload_version = 19.2\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_settings_from_before_2_9_10_lose_fullscreen_mode(self) -> None:
        self.write(
            "[settings]\nfullscreen_mode = window\nmonitor = left\n\n"
            "[launcher]\nversion = 2.8.3\n"
        )
        settings = self.settings()
        self.assertEqual(settings.get("fullscreen_mode"), "")
        settings.save()
        self.assertEqual(
            self.read(),
            "[settings]\nmonitor = left\n\n"
            f"[launcher]\nversion = {VERSION}\n\n",
        )

    def test_a_file_that_cannot_be_read_is_not_written_over(self) -> None:
        self.write("not an ini file\n")
        settings = self.settings()
        settings.set("monitor", "right")
        settings.save()
        self.assertEqual(settings.get("monitor"), "right")
        self.assertEqual(self.read(), "not an ini file\n")

    def test_a_file_that_cannot_be_opened_is_not_written_over(self) -> None:
        self.write("[settings]\nmonitor = left\n")
        settings = self.settings()
        os.chmod(self.path, 0)
        self.addCleanup(os.chmod, self.path, 0o644)
        if os.access(self.path, os.R_OK):
            self.skipTest("the file can still be read (root)")
        settings.set("monitor", "right")
        settings.save()
        os.chmod(self.path, 0o644)
        self.assertEqual(self.read(), "[settings]\nmonitor = left\n")


if __name__ == "__main__":
    unittest.main()
